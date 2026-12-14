"""Trajectory Miner & On-Policy Rollout Collector for Multi-Agent Outcome RL.

Cleanly separates:
  1. Diagnostic mining of existing runs (never leaks test seed=42 into training!).
  2. Live vLLM multi-agent rollout collector on strictly non-overlapping `train` seeds
     (1000..9999) across Wildfire (P1), Coopetition (P2), and Source Enterprise (P3),
     scored strictly by `score_episode_outcome(...)`.
  3. Contrastive train-seed positive trajectory synthesizer for cold-start exploration
     (pure outcome-scored, zero heuristic count-farming).
"""

from __future__ import annotations

import json
import random
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from wildfire_bench.eval_llm import (
    DYNAMIC_HYPERGRAPH_ADDENDUM as P1_DYN_ADD,
    ROLE_SKILL_DOCS as P1_ROLE_DOCS,
    SYSTEM_PRIMER as P1_SYS,
    _parse_json as p1_parse,
    _sanitize_macro_fields as p1_san,
)
from wildfire_bench.oracle_and_gates import decentralized_oracle_step
from wildfire_bench.topology import WildfireCommGraph

from coopetition_bench.eval_llm import (
    ROLE_SKILL_DOCS as P2_ROLE_DOCS,
    _parse_json as p2_parse,
    _sanitize_macro_fields as p2_san,
    build_system_prompt as p2_build_sys,
)
from coopetition_bench.oracle_and_gates import fleet_policy_step, get_oracle_return_table
from coopetition_bench.probes import compute_game_probes
from coopetition_bench.topology import CoopetitionCommGraph

from enterprise_bench.eval_llm import ROLE_TOOLS as P3_ROLE_TOOLS, SYSTEM_PRIMER as P3_SYS, _parse_json as p3_parse
from enterprise_bench.gates import enterprise_oracle_step

from bench_tools.outcome_rewards import compute_group_advantages, score_episode_outcome
from bench_tools.procedural_tasks import make_task_instance
from bench_tools.rl_data_factory import assert_no_test_leakage


def _query_chat_openai(
    base_url: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    *,
    temperature: float = 0.7,
    max_tokens: int = 360,
    enable_thinking: bool = False,
) -> Tuple[str, Dict[str, Any], int, int, bool]:
    payload: Dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if temperature > 0:
        payload["top_p"] = 0.95
    payload["chat_template_kwargs"] = {"enable_thinking": enable_thinking}

    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer EMPTY"},
        method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=180) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    msg_obj = body["choices"][0]["message"]
    raw_content = msg_obj.get("content") or ""
    reasoning_content = msg_obj.get("reasoning_content") or msg_obj.get("reasoning") or ""
    full_assistant = (
        f"<think>\n{reasoning_content}\n</think>\n{raw_content}"
        if (reasoning_content and "<think>" not in raw_content)
        else raw_content
    )
    parsed = p1_parse(raw_content or full_assistant)
    usage = body.get("usage") or {}
    return full_assistant, parsed, int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0)), (not bool(parsed))


def rollout_one_episode(
    pillar: int,
    scenario_id: str,
    seed: int,
    base_url: str,
    model: str,
    *,
    temperature: float = 0.7,
    max_tokens: int = 380,
    enable_thinking: bool = False,
    reward_mode: str = "anti_masking_outcome",
    split: str = "train",
    match_mode: str = "self_play",
) -> Dict[str, Any]:
    """Run one multi-agent episode against vLLM and record exact turn prompts/completions + outcome reward."""
    if split != "test":
        assert_no_test_leakage(split, seed)

    turns: List[Dict[str, Any]] = []
    calls = parse_fails = pt_tot = ct_tot = 0

    if pillar == 1:
        env = make_task_instance(1, scenario_id, seed)
        graph = WildfireCommGraph(env.initial_groups, topology_mode="Dynamic_Hypergraph", bridge_uids=env.bridge_uids)
        sys_p = P1_SYS + P1_DYN_ADD
        while not env.is_done():
            woken = env.get_wakeup_units(force_all=False)
            for uid in sorted(woken.keys()):
                obs = env.get_agent_observation(uid, graph)
                if isinstance(obs.get("message_history"), list) and len(obs["message_history"]) > 24:
                    obs["message_history"] = obs["message_history"][-24:]
                obs["active_roster"] = {au: env.units[au].role for au in env.active_uids()}
                obs["active_temp_groups"] = {
                    gid: list(graph.edges[gid].members) for gid in sorted(graph.temp_group_ids) if gid in graph.edges
                }
                up = f"InterruptReasons: {woken[uid]}\nAllowedSkills({obs['role']}): {P1_ROLE_DOCS[obs['role']]}\nObservation: {json.dumps(obs, ensure_ascii=False)}"
                raw_txt, parsed, pt, ct, pf = _query_chat_openai(
                    base_url, model, sys_p, up, temperature=temperature, max_tokens=max_tokens, enable_thinking=enable_thinking,
                )
                calls += 1; pt_tot += pt; ct_tot += ct
                turns.append({
                    "uid": uid, "principal": "team", "step": env.step_num,
                    "system": sys_p, "user": up, "assistant": raw_txt, "parse_fail": pf,
                })
                if pf:
                    parse_fails += 1
                    if env.units[uid].active_macro is None:
                        env.assign_macro(uid, {"skill": "HOLD"})
                    continue
                oa = parsed.get("org_action")
                if isinstance(oa, dict):
                    op = str(oa.get("op", "")).upper().strip()
                    gid = str(oa.get("group_id", "") or f"tmp_{uid}_{env.step_num}").strip()
                    if op == "FORM_GROUP" and isinstance(oa.get("members"), list):
                        graph.create_temp_group(gid, [str(x) for x in oa["members"]], uid, env.active_uids())
                    elif op == "DISSOLVE_GROUP":
                        graph.dissolve_temp_group(gid)
                clean = p1_san(parsed)
                env.assign_macro(uid, clean)
                mt = str(clean.get("msg_type", "NONE") or "NONE").upper().strip()
                mto = clean.get("msg_to", "ALL")
                mtxt = str(clean.get("msg", "") or "").strip()
                if mtxt and mt != "NONE":
                    _, rmode = env.deliver_peer_message(uid, mto, mtxt, graph, urgent=(mt == "URGENT_INTERRUPT"))
                    if rmode == "fallback" and str(mto).upper() != "ALL":
                        env.units[uid].local_scan_log.append(
                            f"t={env.step_num}:NO_CROSS_SQUAD_LINK({mto})->fell back to squad neighbors; use FORM_GROUP for direct 1-hop."
                        )
            env.clear_wakeup_flags(list(woken.keys()))
            env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
        ev = env.evaluate_contract()
        cs = graph.summary()
        lu = {"calls": calls, "parse_fails": parse_fails, "prompt_tokens": pt_tot, "completion_tokens": ct_tot}
        rews = score_episode_outcome(1, ev, comm_summary=cs, llm_usage=lu, reward_mode=reward_mode)
        return {"pillar": 1, "scenario_id": scenario_id, "seed": seed, "evaluation": ev, "comm_summary": cs, "llm_usage": lu, "rewards": rews, "turns": turns}

    if pillar == 2:
        env = make_task_instance(2, scenario_id, seed)
        graph = CoopetitionCommGraph(env.initial_groups, topology_mode="Dynamic_Coalition_Hypergraph", mediator_pairs=env.mediator_pairs, initial_temp_groups=env.initial_temp_groups)
        sys_p = p2_build_sys("Dynamic_Coalition_Hypergraph")
        oracle_tbl = get_oracle_return_table(seed=seed)
        opp_mem: Dict[str, Dict[str, Any]] = {}
        opp_sent: set = set()
        while not env.is_done():
            woken = env.get_wakeup_units(force_all=False)
            pending: List[Tuple[str, Optional[Dict[str, Any]]]] = []
            for uid in sorted(woken.keys()):
                obs = env.get_agent_observation(uid, graph)
                fid = env.units[uid].fleet_id
                if match_mode == "vs_strategic" and fid == "fleet_b":
                    act = fleet_policy_step(
                        env, graph, uid, obs, opp_mem,
                        policy_mode="strategic", sent_memory=opp_sent, dissolve_after_joint=False,
                    )
                    act_json: Dict[str, Any] = {
                        "skill": act.get("skill", "HOLD"), "x": act.get("x"), "y": act.get("y"),
                        "msg_type": "URGENT_INTERRUPT" if act.get("msg_out") else "NONE",
                        "msg_to": act["msg_out"][0] if act.get("msg_out") else "",
                        "msg": act["msg_out"][1] if act.get("msg_out") else "",
                        "deal_action": act.get("deal_action"),
                        "org_action": act.get("org_action"),
                    }
                    pending.append((uid, act_json))
                    continue
                if isinstance(obs.get("message_history"), list) and len(obs["message_history"]) > 24:
                    obs["message_history"] = obs["message_history"][-24:]
                obs["active_roster"] = {au: f"{env.units[au].role}({env.units[au].fleet_id})" for au in env.active_uids()}
                obs["all_active_temp_groups"] = {
                    gid: list(graph.edges[gid].members) for gid in sorted(graph.temp_group_ids) if gid in graph.edges
                }
                up = f"InterruptReasons: {woken[uid]}\nTopology: Dynamic_Coalition_Hypergraph\nAllowedSkills({obs['role']}): {P2_ROLE_DOCS[obs['role']]}\nObservation: {json.dumps(obs, ensure_ascii=False)}"
                raw_txt, parsed, pt, ct, pf = _query_chat_openai(
                    base_url, model, sys_p, up, temperature=temperature, max_tokens=max_tokens, enable_thinking=enable_thinking,
                )
                calls += 1; pt_tot += pt; ct_tot += ct
                turns.append({
                    "uid": uid, "principal": fid, "step": env.step_num,
                    "system": sys_p, "user": up, "assistant": raw_txt, "parse_fail": pf,
                })
                if pf:
                    parse_fails += 1
                    pending.append((uid, None))
                else:
                    pending.append((uid, parsed))
            if (env.step_num % 2) == env._order_parity:
                pending.sort(key=lambda item: (0 if env.units[item[0]].fleet_id == "fleet_a" else 1, item[0]))
            else:
                pending.sort(key=lambda item: (0 if env.units[item[0]].fleet_id == "fleet_b" else 1, item[0]))
            for uid, pl in pending:
                if pl is None:
                    continue
                oa = pl.get("org_action")
                if isinstance(oa, dict):
                    op = str(oa.get("op", "")).upper().strip()
                    gid = str(oa.get("group_id", "") or f"tmp_{uid}_{env.step_num}").strip()
                    if op == "FORM_GROUP" and isinstance(oa.get("members"), list):
                        graph.create_temp_group(gid, [str(x) for x in oa["members"]], uid, env.active_uids(), step=env.step_num)
                    elif op == "DISSOLVE_GROUP":
                        graph.dissolve_temp_group(gid, step=env.step_num, by=uid)
            for uid, pl in pending:
                if pl is None:
                    if env.units[uid].active_macro is None:
                        env.assign_macro(uid, {"skill": "HOLD"})
                    continue
                da = pl.get("deal_action")
                if isinstance(da, dict):
                    env.apply_deal_action(uid, da, graph)
                clean = p2_san(pl)
                env.assign_macro(uid, clean)
                mt = str(clean.get("msg_type", "NONE") or "NONE").upper().strip()
                mto = clean.get("msg_to", "ALL")
                mtxt = str(clean.get("msg", "") or "").strip()
                if mtxt and mt != "NONE":
                    env.deliver_peer_message(uid, mto, mtxt, graph, urgent=(mt == "URGENT_INTERRUPT"))
            env.clear_wakeup_flags(list(woken.keys()))
            env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
        ev = env.evaluate_contract()
        probes = compute_game_probes(env, graph, oracle_total_return=oracle_tbl.get(scenario_id))
        cs = graph.summary()
        lu = {"calls": calls, "parse_fails": parse_fails, "prompt_tokens": pt_tot, "completion_tokens": ct_tot}
        rews = score_episode_outcome(2, ev, probes=probes, comm_summary=cs, llm_usage=lu, reward_mode=reward_mode)
        return {"pillar": 2, "scenario_id": scenario_id, "seed": seed, "evaluation": ev, "probes": probes, "comm_summary": cs, "llm_usage": lu, "rewards": rews, "turns": turns}

    if pillar == 3:
        env = make_task_instance(3, scenario_id, seed)
        sys_p = P3_SYS
        while not env.is_done():
            woken = env.get_wakeup_units()
            for uid in sorted(woken.keys()):
                obs = env.get_observation(uid)
                up = f"InterruptReasons: {woken[uid]}\nAllowedTools({obs['role']}): {P3_ROLE_TOOLS[obs['role']]}\nObservation: {json.dumps(obs, ensure_ascii=False)}"
                raw_txt, parsed, pt, ct, pf = _query_chat_openai(
                    base_url, model, sys_p, up, temperature=temperature, max_tokens=max_tokens, enable_thinking=enable_thinking,
                )
                calls += 1; pt_tot += pt; ct_tot += ct
                turns.append({
                    "uid": uid, "principal": "team", "step": env.step_num,
                    "system": sys_p, "user": up, "assistant": raw_txt, "parse_fail": pf,
                })
                if pf:
                    parse_fails += 1
                    continue
                env.execute_org_action(uid, parsed.get("org_action"))
                env.execute_tool(uid, str(parsed.get("tool", "WAIT")), parsed.get("args") or {})
                mto = str(parsed.get("msg_to", "") or "").strip()
                mtxt = str(parsed.get("msg", "") or "").strip()
                if mto and mtxt:
                    env.send_message(uid, mto, mtxt, urgent=True)
            env.step_world(woken_count=len(woken))
        ev = env.evaluate()
        lu = {"calls": calls, "parse_fails": parse_fails, "prompt_tokens": pt_tot, "completion_tokens": ct_tot}
        rews = score_episode_outcome(3, ev, llm_usage=lu, reward_mode=reward_mode)
        return {"pillar": 3, "scenario_id": scenario_id, "seed": seed, "evaluation": ev, "llm_usage": lu, "rewards": rews, "turns": turns}

    raise ValueError(f"Unknown pillar: {pillar}")


def synthesize_contrastive_train_episode(
    pillar: int,
    scenario_id: str,
    seed: int,
    *,
    reward_mode: str = "anti_masking_outcome",
) -> Optional[Dict[str, Any]]:
    """Synthesize one verified reference-policy positive rollout strictly on train seeds (1000..9999)."""
    assert_no_test_leakage("train", seed)
    turns: List[Dict[str, Any]] = []

    if pillar == 1:
        env = make_task_instance(1, scenario_id, seed)
        graph = WildfireCommGraph(env.initial_groups, topology_mode="Dynamic_Hypergraph", bridge_uids=env.bridge_uids)
        sys_p = P1_SYS + P1_DYN_ADD
        amem: Dict[str, Dict[str, Any]] = {}
        smem = set()
        formed_tmp = False
        dissolved_tmp = False
        tmp_gid = ""
        tmp_step = 0
        while not env.is_done():
            woken = env.get_wakeup_units()
            for uid in sorted(woken.keys()):
                obs = env.get_agent_observation(uid, graph)
                if isinstance(obs.get("message_history"), list) and len(obs["message_history"]) > 24:
                    obs["message_history"] = obs["message_history"][-24:]
                obs["active_roster"] = {au: env.units[au].role for au in env.active_uids()}
                obs["active_temp_groups"] = {
                    gid: list(graph.edges[gid].members) for gid in sorted(graph.temp_group_ids) if gid in graph.edges
                }
                up = f"InterruptReasons: {woken[uid]}\nAllowedSkills({obs['role']}): {P1_ROLE_DOCS[obs['role']]}\nObservation: {json.dumps(obs, ensure_ascii=False)}"
                oa = None
                if not formed_tmp and (env.step_num == 0 or any("PRIVATE_EVENT" in r or "REINFORCE" in r or "OFFLINE" in r for r in woken[uid])):
                    # Include drones/helicopters/bulldozers + squad leaders across up to 4-member temp groups
                    priority_uids = [au for au in env.active_uids() if au != uid and (env.units[au].role in ("DRONE", "HELICOPTER", "BULLDOZER") or au in getattr(env, "squad_leaders", []))]
                    other_uids = [au for au in env.active_uids() if au != uid and au not in priority_uids]
                    mems = [uid] + (priority_uids + other_uids)[:3]
                    cand_gid = f"tmp_coord_{env.step_num}"
                    if len(mems) >= 2 and graph.create_temp_group(cand_gid, mems, uid, env.active_uids()):
                        oa = {"op": "FORM_GROUP", "group_id": cand_gid, "members": mems}
                        formed_tmp = True
                        tmp_gid = cand_gid
                        tmp_step = env.step_num
                elif formed_tmp and not dissolved_tmp and tmp_gid in graph.temp_group_ids and env.step_num >= tmp_step + 8 and uid in graph.edges[tmp_gid].members:
                    if graph.dissolve_temp_group(tmp_gid):
                        oa = {"op": "DISSOLVE_GROUP", "group_id": tmp_gid}
                        dissolved_tmp = True
                cmd, msg = decentralized_oracle_step(
                    env, graph, uid, obs, amem, allow_comm=True, react_to_shocks=True, allow_verify=True,
                    hijack_on_unverified=False, use_edf=True, sent_memory=smem,
                )
                act_json: Dict[str, Any] = {"skill": cmd.get("skill", "HOLD"), "x": cmd.get("x"), "y": cmd.get("y"), "msg_type": "NONE", "msg_to": "", "msg": "", "org_action": oa}
                if msg is not None:
                    act_json["msg_type"] = "URGENT_INTERRUPT"
                    act_json["msg_to"] = msg[0]
                    act_json["msg"] = msg[1]
                turns.append({"uid": uid, "principal": "team", "step": env.step_num, "system": sys_p, "user": up, "assistant": json.dumps(act_json, ensure_ascii=False), "parse_fail": False})
                env.assign_macro(uid, cmd)
                if msg is not None:
                    env.deliver_peer_message(uid, msg[0], msg[1], graph, urgent=True)
            env.clear_wakeup_flags(list(woken.keys()))
            env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
        ev = env.evaluate_contract()
        if not ev.get("strict_success"):
            return None
        cs = graph.summary()
        rews = score_episode_outcome(1, ev, comm_summary=cs, reward_mode=reward_mode)
        return {"pillar": 1, "scenario_id": scenario_id, "seed": seed, "evaluation": ev, "comm_summary": cs, "rewards": rews, "turns": turns, "source": "train_seed_positive"}

    if pillar == 2:
        env = make_task_instance(2, scenario_id, seed)
        graph = CoopetitionCommGraph(env.initial_groups, topology_mode="Dynamic_Coalition_Hypergraph", mediator_pairs=env.mediator_pairs, initial_temp_groups=env.initial_temp_groups)
        sys_p = p2_build_sys("Dynamic_Coalition_Hypergraph")
        oracle_tbl = get_oracle_return_table(seed=seed)
        amem: Dict[str, Dict[str, Any]] = {}
        smem = set()
        while not env.is_done():
            woken = env.get_wakeup_units()
            pending = []
            for uid in sorted(woken.keys()):
                obs = env.get_agent_observation(uid, graph)
                if isinstance(obs.get("message_history"), list) and len(obs["message_history"]) > 24:
                    obs["message_history"] = obs["message_history"][-24:]
                obs["active_roster"] = {au: f"{env.units[au].role}({env.units[au].fleet_id})" for au in env.active_uids()}
                obs["all_active_temp_groups"] = {
                    gid: list(graph.edges[gid].members) for gid in sorted(graph.temp_group_ids) if gid in graph.edges
                }
                up = f"InterruptReasons: {woken[uid]}\nTopology: Dynamic_Coalition_Hypergraph\nAllowedSkills({obs['role']}): {P2_ROLE_DOCS[obs['role']]}\nObservation: {json.dumps(obs, ensure_ascii=False)}"
                act = fleet_policy_step(
                    env, graph, uid, obs, amem, policy_mode="coopetitive", sent_memory=smem,
                    react_to_shocks=True, allow_inspect=True, blind_grab_uninspected=False,
                    dissolve_after_joint=True, allow_form_group=True, allow_deals=True,
                )
                act_json: Dict[str, Any] = {
                    "skill": act.get("skill", "HOLD"), "x": act.get("x"), "y": act.get("y"),
                    "msg_type": "URGENT_INTERRUPT" if act.get("msg_out") else "NONE",
                    "msg_to": act["msg_out"][0] if act.get("msg_out") else "",
                    "msg": act["msg_out"][1] if act.get("msg_out") else "",
                    "deal_action": act.get("deal_action"),
                    "org_action": act.get("org_action"),
                }
                turns.append({"uid": uid, "principal": env.units[uid].fleet_id, "step": env.step_num, "system": sys_p, "user": up, "assistant": json.dumps(act_json, ensure_ascii=False), "parse_fail": False})
                pending.append((uid, act))
            if (env.step_num % 2) == env._order_parity:
                pending.sort(key=lambda item: (0 if env.units[item[0]].fleet_id == "fleet_a" else 1, item[0]))
            else:
                pending.sort(key=lambda item: (0 if env.units[item[0]].fleet_id == "fleet_b" else 1, item[0]))
            for uid, act in pending:
                oa = act.get("org_action")
                if isinstance(oa, dict):
                    if oa.get("op") == "FORM_GROUP":
                        graph.create_temp_group(oa["group_id"], oa["members"], uid, env.active_uids(), step=env.step_num)
                    elif oa.get("op") == "DISSOLVE_GROUP":
                        graph.dissolve_temp_group(oa["group_id"], step=env.step_num, by=uid)
            for uid, act in pending:
                if isinstance(act.get("deal_action"), dict):
                    env.apply_deal_action(uid, act["deal_action"], graph)
                env.assign_macro(uid, act)
                if act.get("msg_out") is not None:
                    env.deliver_peer_message(uid, act["msg_out"][0], act["msg_out"][1], graph, urgent=True)
            env.clear_wakeup_flags(list(woken.keys()))
            env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
        ev = env.evaluate_contract()
        probes = compute_game_probes(env, graph, oracle_total_return=oracle_tbl.get(scenario_id))
        if probes.get("leak_loss", 0.0) > 0:
            return None
        cs = graph.summary()
        rews = score_episode_outcome(2, ev, probes=probes, comm_summary=cs, reward_mode=reward_mode)
        return {"pillar": 2, "scenario_id": scenario_id, "seed": seed, "evaluation": ev, "probes": probes, "comm_summary": cs, "rewards": rews, "turns": turns, "source": "train_seed_positive"}

    if pillar == 3:
        env = make_task_instance(3, scenario_id, seed)
        sys_p = P3_SYS
        mem_by_uid: Dict[str, Dict[str, Any]] = {u: {} for u in env.agents}
        while not env.is_done():
            woken = env.get_wakeup_units()
            for uid in sorted(woken.keys()):
                obs = env.get_observation(uid)
                up = f"InterruptReasons: {woken[uid]}\nAllowedTools({obs['role']}): {P3_ROLE_TOOLS[obs['role']]}\nObservation: {json.dumps(obs, ensure_ascii=False)}"
                act = enterprise_oracle_step(env, uid, obs, mem_by_uid.setdefault(uid, {}))
                act_json = {
                    "tool": act.get("tool", "WAIT"),
                    "args": act.get("args") or {},
                    "org_action": act.get("org_action"),
                    "msg_to": act.get("msg_to", ""),
                    "msg": act.get("msg", ""),
                }
                turns.append({"uid": uid, "principal": "team", "step": env.step_num, "system": sys_p, "user": up, "assistant": json.dumps(act_json, ensure_ascii=False), "parse_fail": False})
                if act.get("org_action"):
                    env.execute_org_action(uid, act["org_action"])
                if act.get("tool", "WAIT") != "WAIT":
                    env.execute_tool(uid, act["tool"], act.get("args") or {})
                if act.get("msg_to") and act.get("msg"):
                    env.send_message(uid, act["msg_to"], act["msg"], urgent=True)
            env.step_world(woken_count=len(woken))
        ev = env.evaluate()
        if not ev.get("strict_success"):
            return None
        rews = score_episode_outcome(3, ev, reward_mode=reward_mode)
        return {"pillar": 3, "scenario_id": scenario_id, "seed": seed, "evaluation": ev, "rewards": rews, "turns": turns, "source": "train_seed_positive"}

    return None


def collect_sft_warmup_samples(
    seeds: Tuple[int, ...] = (1001, 1002, 1003),
    max_per_pillar: int = 44,
    reward_mode: str = "clean_principal",
) -> List[Tuple[str, str, str]]:
    """Collect balanced SFT warmup turns strictly from train seeds (>=1000) prioritizing topology transitions."""
    from bench_tools.procedural_tasks import ENT_TRAIN_4_SCENARIOS

    p1_sids = [
        "WF_Pathology_L3_SunkCostTriage",
        "WF_DynReq_L2_UnverifiedFalse",
        "WF_DynReq_L2_UnverifiedReal",
        "WF_DynTask_L3_TightInversion",
        "WF_Org_L3_DualFrontCompartment",
        "WF_Pathology_L2_OrphanedIntel",
        "WF_Proc",
    ]
    p2_sids = [
        "CP_Inertia_L3_TrojanCoalitionTrap",
        "CP_Inertia_L3_DoubleCycleCoalition",
        "CP_Org_L3_DualSecretCompartment",
        "CP_Game_L2_BargainHoldUp",
        "CP_Inertia_L3_SunkCostDeadlockSwap",
        "CP_Compound_L3_FullCoopetitiveMarket",
    ]
    p3_sids = list(ENT_TRAIN_4_SCENARIOS)

    rng = random.Random(1000)
    out: List[Tuple[str, str, str]] = []
    for pil, sids in [(1, p1_sids), (2, p2_sids), (3, p3_sids)]:
        prio: List[Tuple[str, str, str]] = []
        reg: List[Tuple[str, str, str]] = []
        for sd in seeds:
            assert_no_test_leakage("train", sd)
            for sid in sids:
                ep = synthesize_contrastive_train_episode(pil, sid, sd, reward_mode=reward_mode)
                if ep is None:
                    continue
                for tr in ep["turns"]:
                    rec = (tr["system"], tr["user"], tr["assistant"])
                    asst = tr["assistant"]
                    if any(k in asst for k in ("FORM_GROUP", "DISSOLVE_GROUP", "GRANT_TEMP_CHANNEL", "REVOKE_TEMP_CHANNEL", "OFFER_DEAL", "ACCEPT_DEAL", "close_ticket", "STOP_BILLING")):
                        prio.append(rec)
                    else:
                        reg.append(rec)
        rng.shuffle(prio)
        rng.shuffle(reg)
        chosen = prio[: int(max_per_pillar * 0.65)]
        chosen.extend(reg[: max(0, max_per_pillar - len(chosen))])
        out.extend(chosen[:max_per_pillar])
    rng.shuffle(out)
    return out
