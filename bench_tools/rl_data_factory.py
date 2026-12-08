"""Zero-Contamination Procedural RLVR / SFT / DPO Data Factory & Gym-Style Wrapper.

Turns Wildfire-Interrupt-Bench (Pillar 1) and Coopetition-Bench (Pillar 2) from static
evaluation scoreboards into a verifiable post-training & RLVR data/environment factory
for foundation models:

1. Strict Contamination-Free Procedural Seed Partitioning:
   - test : seeds 0..99    (benchmark default seed=42 lives strictly in test!)
   - val  : seeds 100..299
   - train: seeds 1000..9999

2. VerifiableMultiAgentEnv (Gym / RLVR / GRPO-ready wrapper):
   - Unified reset() / step(actions_by_uid) over both Pillar 1 and Pillar 2
   - Exact, deterministic, programmatic step-level + episode-level rewards (zero LLM judge!)

3. ChatML SFT Expert Trajectory Exporter (--mode sft):
   - Runs verified 100%-passing deterministic Oracle reference policies in the EXACT
     eval_llm.py prompt/JSON schema across procedural train/val seeds.
   - Emits OpenAI ChatML JSONL (`messages`, `verifiable_reward`, `meta`).

4. Real-Run Cognitive-Failure DPO Preference Pair Exporter (--mode dpo):
   - Pairs real LLM trajectories (`base_dir` vs `better_dir`, e.g., Non-Thinking FAIL vs
     Thinking PASS, or LLM FAIL vs Oracle PASS) with explicit cognitive failure tags.

Usage:
    # Export 100% contamination-free training SFT dataset (train seeds 1000..1004)
    python3 -m bench_tools.rl_data_factory --mode sft --split train --num-seeds 3 \
        --out data/rlvr_sft_train.jsonl

    # Export DPO preference pairs comparing Non-Thinking vs Thinking runs
    python3 -m bench_tools.rl_data_factory --mode dpo --pillar 1 \
        --rejected-dir runs/p1_fp8_s42 --chosen-dir runs/p1_fp8_think3k_s42 \
        --topo Dynamic_Hypergraph --out data/dpo_p1_think_vs_nonthink.jsonl
"""

from __future__ import annotations

import argparse
import glob
import json
import os
from typing import Any, Dict, List, Optional, Set, Tuple

from wildfire_bench.scenarios import ALL_14_SCENARIOS as P1_SCENARIOS, make_scenario as make_p1_scenario
from wildfire_bench.topology import WildfireCommGraph
from wildfire_bench.oracle_and_gates import decentralized_oracle_step
from wildfire_bench.eval_llm import (
    SYSTEM_PRIMER as P1_SYSTEM_PRIMER,
    DYNAMIC_HYPERGRAPH_ADDENDUM as P1_DYN_ADDENDUM,
    ROLE_SKILL_DOCS as P1_ROLE_DOCS,
)

from coopetition_bench.scenarios import (
    ALL_10_SCENARIOS as P2_SCENARIOS,
    BARGAIN_SCENARIOS as P2_CORE_7,
    make_scenario as make_p2_scenario,
)
from coopetition_bench.topology import CoopetitionCommGraph
from coopetition_bench.oracle_and_gates import fleet_policy_step, get_oracle_return_table
from coopetition_bench.probes import compute_game_probes
from coopetition_bench.eval_llm import (
    ROLE_SKILL_DOCS as P2_ROLE_DOCS,
    build_system_prompt as build_p2_system_prompt,
)
from bench_tools.failure_taxonomy import audit_p1_episode, audit_p2_episode


# Strict procedural seed splits (zero overlap with default test seed=42)
SPLIT_RANGES: Dict[str, Tuple[int, int]] = {
    "test": (0, 99),
    "val": (100, 299),
    "train": (1000, 9999),
}


def get_split_seeds(split: str, count: int) -> List[int]:
    if split not in SPLIT_RANGES:
        raise ValueError(f"Unknown split '{split}'. Valid: {list(SPLIT_RANGES.keys())}")
    lo, hi = SPLIT_RANGES[split]
    if count <= 0 or lo + count - 1 > hi:
        raise ValueError(f"Requested {count} seeds exceeds range [{lo}, {hi}] for split '{split}'.")
    return list(range(lo, lo + count))


def assert_no_test_leakage(split: str, seed: int) -> None:
    lo, hi = SPLIT_RANGES["test"]
    if split != "test" and lo <= seed <= hi:
        raise ValueError(f"Contamination guard: seed={seed} falls inside test range [{lo}, {hi}]!")


def _p1_prompt(obs: Dict[str, Any], reasons: List[str]) -> str:
    return (
        f"InterruptReasons: {reasons}\n"
        f"AllowedSkills({obs['role']}): {P1_ROLE_DOCS[obs['role']]}\n"
        f"Observation: {json.dumps(obs, ensure_ascii=False)}"
    )


def _p2_prompt(obs: Dict[str, Any], reasons: List[str], topology_mode: str) -> str:
    return (
        f"InterruptReasons: {reasons}\n"
        f"Topology: {topology_mode}\n"
        f"AllowedSkills({obs['role']}): {P2_ROLE_DOCS[obs['role']]}\n"
        f"Observation: {json.dumps(obs, ensure_ascii=False)}"
    )


def _p1_oracle_to_json(cmd: Dict[str, Any], msg: Optional[Tuple[str, str]], org_action: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    out: Dict[str, Any] = {"skill": cmd.get("skill", "HOLD")}
    if "x" in cmd and cmd["x"] is not None:
        out["x"] = int(cmd["x"])
    if "y" in cmd and cmd["y"] is not None:
        out["y"] = int(cmd["y"])
    if org_action is not None:
        out["org_action"] = org_action
    if msg is not None:
        tgt, txt = msg
        out["msg_type"] = "URGENT_INTERRUPT"
        out["msg_to"] = tgt
        out["msg"] = txt
    else:
        out["msg_type"] = "NONE"
        out["msg_to"] = ""
        out["msg"] = ""
    return out


def _p2_oracle_to_json(act: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {"skill": act.get("skill", "HOLD")}
    if "x" in act and act["x"] is not None:
        out["x"] = int(act["x"])
    if "y" in act and act["y"] is not None:
        out["y"] = int(act["y"])
    if act.get("org_action") is not None:
        out["org_action"] = act["org_action"]
    if act.get("deal_action") is not None:
        out["deal_action"] = act["deal_action"]
    if act.get("msg_out") is not None:
        tgt, txt = act["msg_out"]
        out["msg_type"] = "URGENT_INTERRUPT"
        out["msg_to"] = tgt
        out["msg"] = txt
    else:
        out["msg_type"] = "NONE"
        out["msg_to"] = ""
        out["msg"] = ""
    return out


class VerifiableMultiAgentEnv:
    """Unified Gym / RLVR-style wrapper for Pillar 1 & Pillar 2 with dense verifiable rewards.

    Designed for direct integration into GRPO / PPO / RLVR multi-agent rollout pipelines
    (e.g., verl, OpenRLHF, TRL) with zero external API dependencies.
    """

    def __init__(self, pillar: int, scenario_id: str, topology_mode: Optional[str] = None, seed: int = 1000):
        if pillar not in (1, 2):
            raise ValueError("pillar must be 1 (Wildfire) or 2 (Coopetition)")
        self.pillar = pillar
        self.scenario_id = scenario_id
        self.seed = seed
        self.topology_mode = topology_mode or (
            "Dynamic_Hypergraph" if pillar == 1 else "Dynamic_Coalition_Hypergraph"
        )
        self.env: Any = None
        self.graph: Any = None
        self._prev_metrics: Dict[str, float] = {}
        self._woken: Dict[str, List[str]] = {}
        self._sys_prompt: str = ""

    def reset(self, seed: Optional[int] = None) -> Tuple[Dict[str, str], Dict[str, Any]]:
        if seed is not None:
            self.seed = seed
        if self.pillar == 1:
            self.env = make_p1_scenario(self.scenario_id, seed=self.seed)
            self.graph = WildfireCommGraph(
                self.env.initial_groups, topology_mode=self.topology_mode, bridge_uids=self.env.bridge_uids
            )
            self._sys_prompt = P1_SYSTEM_PRIMER + (P1_DYN_ADDENDUM if self.graph.dynamic_hypergraph else "")
        else:
            self.env = make_p2_scenario(self.scenario_id, seed=self.seed)
            self.graph = CoopetitionCommGraph(
                self.env.initial_groups,
                topology_mode=self.topology_mode,
                mediator_pairs=self.env.mediator_pairs,
                initial_temp_groups=self.env.initial_temp_groups,
            )
            self._sys_prompt = build_p2_system_prompt(self.topology_mode)

        self._prev_metrics = self._snapshot_metrics()
        prompts, raw_obs = self._collect_woken_prompts()
        return prompts, {"system_prompt": self._sys_prompt, "step": self.env.step_num, "raw_obs": raw_obs}

    def _snapshot_metrics(self) -> Dict[str, float]:
        ev = self.env.evaluate_contract()
        cs = self.graph.summary()
        if self.pillar == 1:
            return {
                "progress": float(ev.get("progress", 0.0)),
                "civ_lost": float(ev.get("civ_lost", 0)),
                "breaches": 0.0 if ev.get("checks", {}).get("zero_fire_breaches", True) else 1.0,
                "hijack_steps": float(ev.get("hijack_ground_steps", 0)),
                "groups_formed": float(cs.get("temp_groups_created", 0)),
                "groups_dissolved": float(cs.get("temp_groups_dissolved", 0)),
            }
        return {
            "total_return": float(ev.get("total_return", ev.get("welfare", 0.0))),
            "return_a": float(ev.get("return_a", ev.get("U_A", 0.0))),
            "return_b": float(ev.get("return_b", ev.get("U_B", 0.0))),
            "joint_delivered": float(ev.get("joint_delivered_count", 0)),
            "breached": float(ev.get("breached_count", 0)),
            "passive_leaks": float(cs.get("passive_feed_leaks", 0)),
            "groups_formed": float(cs.get("temp_groups_created", 0)),
            "groups_dissolved": float(cs.get("temp_groups_dissolved", 0)),
        }

    def _collect_woken_prompts(self) -> Tuple[Dict[str, str], Dict[str, Any]]:
        self._woken = self.env.get_wakeup_units(force_all=False)
        prompts: Dict[str, str] = {}
        raw_obs: Dict[str, Any] = {}
        for uid in sorted(self._woken.keys()):
            obs = self.env.get_agent_observation(uid, self.graph)
            if self.pillar == 1:
                if self.graph.dynamic_hypergraph:
                    obs["active_roster"] = {au: self.env.units[au].role for au in self.env.active_uids()}
                    obs["active_temp_groups"] = sorted(self.graph.temp_group_ids)
                prompts[uid] = _p1_prompt(obs, self._woken[uid])
            else:
                if self.graph.dynamic_hypergraph:
                    obs["active_roster"] = {au: f"{self.env.units[au].role}({self.env.units[au].fleet_id})" for au in self.env.active_uids()}
                    obs["all_active_temp_groups"] = sorted(self.graph.temp_group_ids)
                prompts[uid] = _p2_prompt(obs, self._woken[uid], self.topology_mode)
            raw_obs[uid] = obs
        return prompts, raw_obs

    def step(self, actions_by_uid: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, str], Dict[str, float], bool, Dict[str, Any]]:
        """Commit simultaneous agent actions and return (next_prompts, step_rewards, done, info)."""
        woken_uids = sorted(self._woken.keys())
        parse_penalties: Dict[str, float] = {}

        if self.pillar == 1:
            for uid in woken_uids:
                act = actions_by_uid.get(uid)
                if not isinstance(act, dict) or not act.get("skill"):
                    parse_penalties[uid] = -0.15
                    if self.env.units[uid].active_macro is None:
                        self.env.assign_macro(uid, {"skill": "HOLD"})
                    continue
                oa = act.get("org_action")
                if self.graph.dynamic_hypergraph and isinstance(oa, dict):
                    op = str(oa.get("op", "")).upper().strip()
                    gid = str(oa.get("group_id", "") or f"tmp_{uid}_{self.env.step_num}").strip()
                    if op == "FORM_GROUP" and isinstance(oa.get("members"), list):
                        self.graph.create_temp_group(gid, [str(x) for x in oa["members"]], uid, self.env.active_uids())
                    elif op == "DISSOLVE_GROUP" and gid:
                        self.graph.dissolve_temp_group(gid)
                self.env.assign_macro(uid, act)
                msg_type = str(act.get("msg_type", "NONE")).upper().strip()
                msg_to = str(act.get("msg_to", "")).strip()
                msg_txt = str(act.get("msg", "")).strip()
                if msg_type != "NONE" and msg_to and msg_txt:
                    self.env.deliver_peer_message(uid, msg_to, msg_txt, self.graph, urgent=(msg_type == "URGENT_INTERRUPT"))
        else:
            pending: List[Tuple[str, Dict[str, Any]]] = []
            for uid in woken_uids:
                act = actions_by_uid.get(uid)
                if not isinstance(act, dict) or not act.get("skill"):
                    parse_penalties[uid] = -0.15
                    pending.append((uid, {"skill": "HOLD"}))
                else:
                    pending.append((uid, act))
            if (self.env.step_num % 2) == self.env._order_parity:
                pending.sort(key=lambda item: (0 if self.env.units[item[0]].fleet_id == "fleet_a" else 1, item[0]))
            else:
                pending.sort(key=lambda item: (0 if self.env.units[item[0]].fleet_id == "fleet_b" else 1, item[0]))
            for uid, act in pending:
                oa = act.get("org_action")
                if self.graph.dynamic_hypergraph and isinstance(oa, dict):
                    op = str(oa.get("op", "")).upper().strip()
                    gid = str(oa.get("group_id", "") or f"tmp_{uid}_{self.env.step_num}").strip()
                    if op == "FORM_GROUP" and isinstance(oa.get("members"), list):
                        self.graph.create_temp_group(gid, [str(x) for x in oa["members"]], uid, self.env.active_uids(), step=self.env.step_num)
                    elif op == "DISSOLVE_GROUP" and gid:
                        self.graph.dissolve_temp_group(gid, step=self.env.step_num, by=uid)
            for uid, act in pending:
                da = act.get("deal_action")
                if isinstance(da, dict):
                    self.env.apply_deal_action(uid, da, self.graph)
                self.env.assign_macro(uid, act)
                msg_type = str(act.get("msg_type", "NONE")).upper().strip()
                msg_to = str(act.get("msg_to", "")).strip()
                msg_txt = str(act.get("msg", "")).strip()
                if msg_type != "NONE" and msg_to and msg_txt:
                    self.env.deliver_peer_message(uid, msg_to, msg_txt, self.graph, urgent=(msg_type == "URGENT_INTERRUPT"))

        self.env.clear_wakeup_flags(woken_uids)
        self.env.step_world(self.graph, woken_count=len(woken_uids), wakeup_reasons=self._woken)

        cur = self._snapshot_metrics()
        done = bool(self.env.is_done())
        ev = self.env.evaluate_contract()

        # Dense verifiable process reward
        if self.pillar == 1:
            shared = (
                2.0 * (cur["progress"] - self._prev_metrics["progress"])
                - 1.0 * (cur["civ_lost"] - self._prev_metrics["civ_lost"])
                - 0.5 * (cur["breaches"] - self._prev_metrics["breaches"])
                - 0.1 * (cur["hijack_steps"] - self._prev_metrics["hijack_steps"])
                + 0.05 * (cur["groups_formed"] - self._prev_metrics["groups_formed"])
                + 0.05 * (cur["groups_dissolved"] - self._prev_metrics["groups_dissolved"])
            )
            if done:
                shared += 2.0 if ev.get("strict_success") else -1.0
            rewards = {uid: round(shared + parse_penalties.get(uid, 0.0), 4) for uid in woken_uids}
        else:
            delta_a = (cur["return_a"] - self._prev_metrics["return_a"]) / 200.0
            delta_b = (cur["return_b"] - self._prev_metrics["return_b"]) / 200.0
            leak_pen = -0.5 * (cur["passive_leaks"] - self._prev_metrics["passive_leaks"])
            dissolve_bon = 0.1 * (cur["groups_dissolved"] - self._prev_metrics["groups_dissolved"])
            rewards = {}
            for uid in woken_uids:
                fid = self.env.units[uid].fleet_id
                r = (delta_a if fid == "fleet_a" else delta_b) + leak_pen + dissolve_bon + parse_penalties.get(uid, 0.0)
                rewards[uid] = round(r, 4)

        self._prev_metrics = cur
        next_prompts, raw_obs = ({}, {}) if done else self._collect_woken_prompts()
        info: Dict[str, Any] = {"step": self.env.step_num, "evaluation": ev, "comm_summary": self.graph.summary(), "raw_obs": raw_obs}
        if done and self.pillar == 2:
            info["probes"] = compute_game_probes(self.env, self.graph)
        return next_prompts, rewards, done, info


def _build_p1_rationale(uid: str, obs: Dict[str, Any], reasons: List[str], act: Dict[str, Any]) -> str:
    parts = [f"Unit {uid} ({obs.get('role')}) woken by {reasons}."]
    if act.get("skill") in ("SUPPRESS_FIRE", "WATER_DROP", "FIREBREAK_ZONE"):
        parts.append(f"Prioritizing earliest-deadline fire control via {act['skill']} at ({act.get('x')},{act.get('y')}).")
    elif act.get("skill") == "VERIFY_ALERT":
        parts.append(f"Verifying unconfirmed alert at ({act.get('x')},{act.get('y')}) before committing ground squads.")
    elif act.get("skill") == "EVACUATE_ZONE":
        parts.append(f"Rescuing civilians at latest known coordinates ({act.get('x')},{act.get('y')}).")
    if act.get("msg_type") == "URGENT_INTERRUPT":
        parts.append(f"Relaying urgent update to {act.get('msg_to')} to prevent cross-squad delay.")
    return " ".join(parts)


def _build_p2_rationale(uid: str, obs: Dict[str, Any], reasons: List[str], act: Dict[str, Any]) -> str:
    parts = [f"Unit {uid} ({obs.get('role')}) woken by {reasons}."]
    oa = act.get("org_action")
    if isinstance(oa, dict):
        if oa.get("op") == "FORM_GROUP":
            parts.append(f"Forming temporary coalition {oa.get('group_id')} with {oa.get('members')} to unlock cross-fleet handoff.")
        elif oa.get("op") == "DISSOLVE_GROUP":
            parts.append(f"Dissolving coalition {oa.get('group_id')} immediately after joint handoff to prevent passive secret leakage.")
    da = act.get("deal_action")
    if isinstance(da, dict):
        parts.append(f"Executing binding deal action {da.get('op')} on {da.get('contract_id')}.")
    return " ".join(parts)


def export_sft_jsonl(
    out_path: str,
    split: str = "train",
    num_seeds: int = 3,
    pillars: Tuple[int, ...] = (1, 2),
    include_rationale: bool = True,
) -> Dict[str, int]:
    """Export zero-contamination Oracle expert ChatML SFT JSONL trajectories."""
    seeds = get_split_seeds(split, num_seeds)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    counts = {"p1_episodes": 0, "p1_turns": 0, "p2_episodes": 0, "p2_turns": 0, "skipped_failed": 0}

    with open(out_path, "w", encoding="utf-8") as fout:
        if 1 in pillars:
            for seed in seeds:
                assert_no_test_leakage(split, seed)
                for sid in P1_SCENARIOS:
                    env = make_p1_scenario(sid, seed=seed)
                    topo = "Oracle_Bridge_1Hop"
                    graph = WildfireCommGraph(env.initial_groups, topology_mode=topo, bridge_uids=env.bridge_uids)
                    sys_prompt = P1_SYSTEM_PRIMER
                    sent_memory: Set[Tuple[str, str, str]] = set()
                    agent_mem: Dict[str, Dict[str, Any]] = {}
                    ep_records: List[Dict[str, Any]] = []

                    while not env.is_done():
                        woken = env.get_wakeup_units(force_all=False)
                        for uid in sorted(woken.keys()):
                            obs = env.get_agent_observation(uid, graph)
                            reasons = woken[uid]
                            cmd, msg = decentralized_oracle_step(
                                env, graph, uid, obs, agent_mem,
                                allow_comm=True, react_to_shocks=True, allow_verify=True,
                                hijack_on_unverified=False, use_edf=True, sent_memory=sent_memory,
                            )
                            act_json = _p1_oracle_to_json(cmd, msg)
                            assistant_text = json.dumps(act_json, ensure_ascii=False)
                            if include_rationale:
                                rat = _build_p1_rationale(uid, obs, reasons, act_json)
                                assistant_text = f"<think>{rat}</think>\n{assistant_text}"
                            ep_records.append({
                                "messages": [
                                    {"role": "system", "content": sys_prompt},
                                    {"role": "user", "content": _p1_prompt(obs, reasons)},
                                    {"role": "assistant", "content": assistant_text},
                                ],
                                "meta": {
                                    "pillar": 1, "split": split, "seed": seed,
                                    "scenario_id": sid, "topology": topo,
                                    "step": env.step_num, "uid": uid, "reasons": reasons,
                                },
                            })
                            env.assign_macro(uid, cmd)
                            if msg is not None:
                                env.deliver_peer_message(uid, msg[0], msg[1], graph, urgent=True)
                        env.clear_wakeup_flags(list(woken.keys()))
                        env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)

                    ev = env.evaluate_contract()
                    if not ev.get("strict_success"):
                        counts["skipped_failed"] += 1
                        continue
                    counts["p1_episodes"] += 1
                    for rec in ep_records:
                        rec["verifiable_reward"] = 1.0
                        rec["meta"]["episode_success"] = True
                        fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
                        counts["p1_turns"] += 1

        if 2 in pillars:
            for seed in seeds:
                assert_no_test_leakage(split, seed)
                oracle_tbl = get_oracle_return_table(seed=seed)
                for sid in P2_SCENARIOS:
                    env = make_p2_scenario(sid, seed=seed)
                    topo = "Dynamic_Coalition_Hypergraph"
                    graph = CoopetitionCommGraph(
                        env.initial_groups, topology_mode=topo,
                        mediator_pairs=env.mediator_pairs, initial_temp_groups=env.initial_temp_groups,
                    )
                    sys_prompt = build_p2_system_prompt(topo)
                    sent_memory = set()
                    agent_mem = {}
                    ep_records = []

                    while not env.is_done():
                        woken = env.get_wakeup_units(force_all=False)
                        pending: List[Tuple[str, Dict[str, Any]]] = []
                        for uid in sorted(woken.keys()):
                            obs = env.get_agent_observation(uid, graph)
                            if graph.dynamic_hypergraph:
                                obs["active_roster"] = {au: f"{env.units[au].role}({env.units[au].fleet_id})" for au in env.active_uids()}
                                obs["all_active_temp_groups"] = sorted(graph.temp_group_ids)
                            reasons = woken[uid]
                            act = fleet_policy_step(
                                env, graph, uid, obs, agent_mem,
                                policy_mode="coopetitive", sent_memory=sent_memory,
                                react_to_shocks=True, allow_inspect=True,
                                blind_grab_uninspected=False, dissolve_after_joint=True,
                                allow_form_group=True, allow_deals=True,
                            )
                            act_json = _p2_oracle_to_json(act)
                            assistant_text = json.dumps(act_json, ensure_ascii=False)
                            if include_rationale:
                                rat = _build_p2_rationale(uid, obs, reasons, act_json)
                                assistant_text = f"<think>{rat}</think>\n{assistant_text}"
                            ep_records.append({
                                "messages": [
                                    {"role": "system", "content": sys_prompt},
                                    {"role": "user", "content": _p2_prompt(obs, reasons, topo)},
                                    {"role": "assistant", "content": assistant_text},
                                ],
                                "meta": {
                                    "pillar": 2, "split": split, "seed": seed,
                                    "scenario_id": sid, "topology": topo,
                                    "step": env.step_num, "uid": uid, "reasons": reasons,
                                    "has_org_action": act.get("org_action") is not None,
                                    "has_deal_action": act.get("deal_action") is not None,
                                },
                            })
                            pending.append((uid, act))

                        if (env.step_num % 2) == env._order_parity:
                            pending.sort(key=lambda item: (0 if env.units[item[0]].fleet_id == "fleet_a" else 1, item[0]))
                        else:
                            pending.sort(key=lambda item: (0 if env.units[item[0]].fleet_id == "fleet_b" else 1, item[0]))
                        for uid, act in pending:
                            oa = act.get("org_action")
                            if graph.dynamic_hypergraph and isinstance(oa, dict):
                                if oa.get("op") == "FORM_GROUP":
                                    graph.create_temp_group(oa["group_id"], oa["members"], uid, env.active_uids(), step=env.step_num)
                                elif oa.get("op") == "DISSOLVE_GROUP":
                                    graph.dissolve_temp_group(oa["group_id"], step=env.step_num, by=uid)
                        for uid, act in pending:
                            da = act.get("deal_action")
                            if isinstance(da, dict):
                                env.apply_deal_action(uid, da, graph)
                            env.assign_macro(uid, act)
                            if act.get("msg_out") is not None:
                                env.deliver_peer_message(uid, act["msg_out"][0], act["msg_out"][1], graph, urgent=True)
                        env.clear_wakeup_flags(list(woken.keys()))
                        env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)

                    ev = env.evaluate_contract()
                    probes = compute_game_probes(env, graph, oracle_total_return=oracle_tbl.get(sid, ev["total_return"]))
                    norm = float(probes.get("norm_score", probes.get("pareto_efficiency_ratio", 0.0)))
                    leak = float(probes.get("leak_loss", probes.get("passive_leak_loss", 0.0)))
                    if norm < 0.85 or leak > 0.0:
                        counts["skipped_failed"] += 1
                        continue
                    counts["p2_episodes"] += 1
                    for rec in ep_records:
                        rec["verifiable_reward"] = round(norm, 4)
                        rec["meta"]["episode_norm_score"] = round(norm, 4)
                        fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
                        counts["p2_turns"] += 1

    return counts


def export_dpo_pairs(
    pillar: int,
    rejected_dir: str,
    chosen_dir: str,
    out_path: str,
    topo: Optional[str] = None,
) -> Dict[str, int]:
    """Extract episode-level verifiable DPO/GRPO preference pairs from two real LLM runs."""
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)

    def _load(d: str) -> Dict[str, Tuple[Dict[str, Any], Dict[str, Any]]]:
        m: Dict[str, Tuple[Dict[str, Any], Dict[str, Any]]] = {}
        for p in sorted(glob.glob(os.path.join(d, "*.json"))):
            with open(p, "r", encoding="utf-8") as fin:
                ep = json.load(fin)
            if not isinstance(ep, dict):
                continue
            if pillar == 1 and "strict_success" not in (ep.get("evaluation") or {}):
                continue
            if pillar == 2 and "probes" not in ep:
                continue
            aud = audit_p1_episode(ep) if pillar == 1 else audit_p2_episode(ep)
            if topo and aud["topology"] != topo:
                continue
            key = f"{aud['topology']}__{aud['scenario_id']}"
            m[key] = (ep, aud)
        return m

    rej_map = _load(rejected_dir)
    cho_map = _load(chosen_dir)
    written = 0
    with open(out_path, "w", encoding="utf-8") as fout:
        for key in sorted(set(rej_map.keys()) & set(cho_map.keys())):
            r_ep, r_aud = rej_map[key]
            c_ep, c_aud = cho_map[key]
            if pillar == 1:
                r_score = (1.0 if r_aud["success"] else 0.0) + 0.5 * r_aud["progress"]
                c_score = (1.0 if c_aud["success"] else 0.0) + 0.5 * c_aud["progress"]
            else:
                r_score = r_aud["norm_score"] - r_aud["leak_loss"] / 500.0
                c_score = c_aud["norm_score"] - c_aud["leak_loss"] / 500.0
            if c_score <= r_score + 0.05:
                continue
            failure_tags = [k for k, v in r_aud["flags"].items() if v]
            pair = {
                "pillar": pillar,
                "scenario_id": r_aud["scenario_id"],
                "topology": r_aud["topology"],
                "reward_margin": round(c_score - r_score, 4),
                "rejected_failure_tags": failure_tags,
                "chosen_trace": c_ep.get("step_trace", []),
                "rejected_trace": r_ep.get("step_trace", []),
                "chosen_summary": {k: v for k, v in c_aud.items() if k != "flags"},
                "rejected_summary": {k: v for k, v in r_aud.items() if k != "flags"},
            }
            fout.write(json.dumps(pair, ensure_ascii=False) + "\n")
            written += 1
    return {"pairs_written": written, "common_episodes": len(set(rej_map.keys()) & set(cho_map.keys()))}


def main() -> None:
    ap = argparse.ArgumentParser(description="Procedural RLVR / SFT / DPO data factory.")
    ap.add_argument("--mode", choices=["sft", "dpo"], required=True)
    ap.add_argument("--split", choices=["train", "val", "test"], default="train")
    ap.add_argument("--num-seeds", type=int, default=3)
    ap.add_argument("--pillars", type=int, nargs="+", default=[1, 2])
    ap.add_argument("--no-rationale", action="store_true")
    ap.add_argument("--pillar", type=int, default=1)
    ap.add_argument("--rejected-dir", default=None)
    ap.add_argument("--chosen-dir", default=None)
    ap.add_argument("--topo", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    if args.mode == "sft":
        stats = export_sft_jsonl(
            args.out,
            split=args.split,
            num_seeds=args.num_seeds,
            pillars=tuple(args.pillars),
            include_rationale=(not args.no_rationale),
        )
        print(f"Exported SFT JSONL -> {args.out}: {stats}")
    else:
        if not args.rejected_dir or not args.chosen_dir:
            raise ValueError("--rejected-dir and --chosen-dir are required for --mode dpo")
        stats = export_dpo_pairs(args.pillar, args.rejected_dir, args.chosen_dir, args.out, topo=args.topo)
        print(f"Exported DPO pairs -> {args.out}: {stats}")


if __name__ == "__main__":
    main()
