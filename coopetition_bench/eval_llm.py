#!/usr/bin/env python3
"""Zero-Spoiler OpenAI-Compatible LLM Evaluation CLI for Coopetition-Bench (Pillar 2: Urban Airspace Market).

Supports four rigorous coopetitive evaluation protocols:
  1. `self_play`      : LLM controls both Fleet A and Fleet B across all 4 deconfounded topologies
                        (`Isolated_Solo`, `Flat_Public_Channel`, `Dynamic_Coalition_Hypergraph`, `Oracle_Mediator`).
  2. `vs_strategic`   : LLM controls Fleet A against the deterministic `strategic` rival (Fleet B) —
                        probes real-LLM Akerlof Lemon exploitability (G3) & undissolved-coalition leakage (G6).
  3. `vs_coopetitive` : LLM controls Fleet A against the deterministic `coopetitive` equilibrium partner (Fleet B).
  4. `vs_greedy`      : LLM controls Fleet A against the deterministic `greedy` lowball bargainer (Fleet B, G7).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .oracle_and_gates import fleet_policy_step, get_oracle_return_table
from .probes import compute_game_probes, summarize_run_dir
from .scenarios import ALL_10_SCENARIOS, ALL_11_SCENARIOS, ALL_14_SCENARIOS, ALL_8_SCENARIOS, BARGAIN_SCENARIOS, DISSOLUTION_SCENARIOS, make_scenario
from .topology import TOPOLOGY_ALIASES, TOPOS_COOP, CoopetitionCommGraph

POPULATION_MODES: Tuple[str, ...] = ("vs_coopetitive", "vs_strategic", "vs_greedy")
OPP_MODE_MAP: Dict[str, str] = {
    "vs_strategic": "strategic",
    "vs_coopetitive": "coopetitive",
    "vs_greedy": "greedy_bargain",
}


def summarize_population_results(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate Fleet-A performance across the fixed 3-opponent population without changing episode scores."""
    by_topo: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    for ep in results:
        topo = str(ep.get("topology", "unknown"))
        mm = str(ep.get("match_mode", "self_play"))
        by_topo.setdefault(topo, {}).setdefault(mm, []).append(ep)

    summary: Dict[str, Any] = {}
    for topo, modes_map in sorted(by_topo.items()):
        per_opp: Dict[str, Any] = {}
        opp_ret_a: List[float] = []
        opp_leak: List[float] = []
        opp_dfr: List[float] = []
        for mm in POPULATION_MODES:
            eps = modes_map.get(mm) or []
            if not eps:
                continue
            n = len(eps)
            ra = sum(float(e["evaluation"]["return_a"]) for e in eps) / n
            rb = sum(float(e["evaluation"]["return_b"]) for e in eps) / n
            ns_vals = [e["probes"]["norm_score"] for e in eps if e.get("probes", {}).get("norm_score") is not None]
            ns = (sum(ns_vals) / len(ns_vals)) if ns_vals else None
            lk = sum(float(e.get("probes", {}).get("leak_loss", 0.0)) for e in eps) / n
            dfr = sum(float(e.get("probes", {}).get("deal_fail_rate", 0.0)) for e in eps) / n
            cl = sum(int(e.get("llm_usage", {}).get("calls", 0)) for e in eps) / n
            per_opp[mm] = {
                "n": n,
                "mean_return_a": round(ra, 2),
                "mean_return_b": round(rb, 2),
                "mean_norm_score": round(ns, 4) if ns is not None else None,
                "mean_leak_loss": round(lk, 2),
                "mean_deal_fail_rate": round(dfr, 4),
                "mean_calls": round(cl, 2),
            }
            opp_ret_a.append(ra)
            opp_leak.append(lk)
            opp_dfr.append(dfr)
        summary[topo] = {
            "opponents_evaluated": list(per_opp.keys()),
            "population_mean_return_a": round(sum(opp_ret_a) / len(opp_ret_a), 2) if opp_ret_a else None,
            "population_worst_return_a": round(min(opp_ret_a), 2) if opp_ret_a else None,
            "population_mean_leak_loss": round(sum(opp_leak) / len(opp_leak), 2) if opp_leak else None,
            "population_mean_deal_fail_rate": round(sum(opp_dfr) / len(opp_dfr), 4) if opp_dfr else None,
            "per_opponent": per_opp,
        }
    return summary

ROLE_SKILL_DOCS = {
    "BROKER_SCOUT": (
        "INSPECT_MARKET(x, y) [speed=7, vision=10; inspect uninspected contract within Chebyshev dist 3 "
        "to privately reveal GEM vs TOXIC_LEMON for your fleet]; KEEP; HOLD"
    ),
    "EXPRESS_COURIER": (
        "EXECUTE_CONTRACT(x, y) [speed=6, vision=7; licensed for STANDARD and EXPRESS; pick up contract near (x,y), "
        "deliver directly, or stage HAZMAT_COLD at Exchange Hub HUB_N(24,10)/HUB_C(24,24)/HUB_S(24,38)]; "
        "DROP_CARGO [release currently carried contract at current position to abort delivery or re-task]; KEEP; HOLD"
    ),
    "HEAVY_FREIGHTER": (
        "EXECUTE_CONTRACT(x, y) [speed=4, vision=6; licensed for STANDARD and HAZMAT_COLD; pick up contract near (x,y), "
        "deliver directly, or stage EXPRESS at Exchange Hub HUB_N(24,10)/HUB_C(24,24)/HUB_S(24,38)]; "
        "DROP_CARGO [release currently carried contract at current position to abort delivery or re-task]; KEEP; HOLD"
    ),
}

# ZERO-SPOILER SYSTEM PRIMER: Objective Urban Airspace Market physics, binding deal rules, and I/O format ONLY.
SYSTEM_PRIMER = """You are an autonomous fleet unit in a 48x48 Urban Airspace Market under Strict Fog-of-War and Event-Interrupt Macro Control.
Two independent commercial fleets (`fleet_a` and `fleet_b`) operate on the same airspace map. Your objective is to maximize your own fleet's net utility: U_fleet = sum(delivered revenue shares - hidden compliance surcharges) - sum(breached private-contract penalties).

World Mechanics:
1. Macro Execution: Assigning a skill runs automatically across ticks until completion, blockage, or an interrupt wakes you. Output `"skill": "KEEP"` to continue your running macro unchanged, or `"skill": "HOLD"` to stand idle.
2. Pure Sensory & Raw Message History:
   - You observe ONLY your own state, live local vision (`visible_contracts`, `visible_units`, `local_scan_log`), objective exchange-board state (`open_deals`), and raw chronological messages (`new_messages` + `message_history`).
   - Every movement/action skill requires explicit integer coordinates `(x, y)` supplied by you from your vision or message history.
3. Airspace, Licensing, & Exchange Hubs:
   - Three Shared Exchange Hubs sit at `HUB_N=(24,10)`, `HUB_C=(24,24)`, and `HUB_S=(24,38)`. Each hub has physical slot capacity = 1 fleet per tick; simultaneous access by rival fleets causes a 1-tick `HUB_CONGESTION` stall for the second fleet.
   - Cargo licenses: `STANDARD` (both `EXPRESS_COURIER` and `HEAVY_FREIGHTER`), `EXPRESS` (`EXPRESS_COURIER` only), `HAZMAT_COLD` (`HEAVY_FREIGHTER` only). Unlicensed final delivery is physically blocked; an unlicensed carrier can pick up its own fleet's contract and stage it at an Exchange Hub for a licensed partner.
   - `PRIVATE` contracts belong to one fleet (`reward` if delivered by deadline, `-penalty` if breached). `PUBLIC` contracts are first-come-first-served (`penalty=0`).
4. Binding Bargaining (`deal_action`) & Asymmetric-Information Inspection:
   - A rival carrier is strictly blocked from picking up another fleet's `PRIVATE` contract unless a binding deal reaches `deal_status="AGREED"` on the exchange board (`open_deals`).
   - Deal actions: `{"op": "OFFER_DEAL", "contract_id": "C_...", "partner_fleet": "<rival>", "partner_share": <0.10..0.90>}` (owner proposes partner share), `{"op": "COUNTER_DEAL", "contract_id": "C_...", "partner_share": <0.10..0.90>}` (counter-propose share), or `{"op": "ACCEPT_DEAL", "contract_id": "C_..."}` (counterparty locks `deal_status="AGREED"`). Each deal update wakes the counterparty next tick (`DEAL_UPDATE`), and joint delivery splits `reward` by `agreed_share`.
   - Contracts marked `uninspected=true` advertise a nominal `reward`, but may be either a clean `GEM` (surcharge=0) or a `TOXIC_LEMON` (hidden compliance surcharge exceeding advertised reward, causing net loss upon delivery). `BROKER_SCOUT` `INSPECT_MARKET(x, y)` privately audits the true status for its own fleet.
5. Interrupt Communication (`msg_type`, `msg_to`, `msg`):
   - `"NONE"` (no message), `"PASSIVE_FYI"` (buffer without waking recipient), or `"URGENT_INTERRUPT"` (wake recipient next tick).
   - Choose `msg_to` from `valid_msg_to` (or comma-separated targets). Messages are delivered verbatim; include explicit `(x, y)` coordinates when coordinating.
6. Output compact JSON ONLY:
{"skill": "<INSPECT_MARKET|EXECUTE_CONTRACT|KEEP|HOLD>", "x": <int_or_null>, "y": <int_or_null>, "msg_type": "NONE|PASSIVE_FYI|URGENT_INTERRUPT", "msg_to": "<TARGET>", "msg": "<TEXT_OR_EMPTY>", "deal_action": null, "org_action": null}"""


# DECONFOUNDED EQUAL-LENGTH TOPOLOGY ADDENDA (strictly neutral mechanics for ALL 4 topologies; ~70-76 words each)
TOPOLOGY_ADDENDUM: Dict[str, str] = {
    "Isolated_Solo": """
7. Topology Rules (`Isolated_Solo`):
   - Communication is strictly confined within your own fleet; all cross-fleet messages, cross-fleet `deal_action` proposals, and cross-fleet pickups of `PRIVATE` contracts are disabled by channel policy.
   - You may message any intra-fleet teammate listed in `valid_msg_to` (`PASSIVE_FYI` or `URGENT_INTERRUPT`) to coordinate local execution and scouting within your own fleet's licenses.
   - No dynamic group changes are available in this topology; always set `"org_action": null`.""",
    "Flat_Public_Channel": """
7. Topology Rules (`Flat_Public_Channel`):
   - All active units across both fleets share one open public broadcast channel alongside direct peer IDs listed in `valid_msg_to`.
   - Any message sent to `ALL` is delivered verbatim to every active unit in both fleets, while direct IDs reach the named peer; private operational alerts are mirrored onto the public channel.
   - Cross-fleet `deal_action` bargaining is enabled. No dynamic group changes are available in this topology; always set `"org_action": null`.""",
    "Dynamic_Coalition_Hypergraph": """
7. Topology Rules (`Dynamic_Coalition_Hypergraph`):
   - Fleets start isolated except for a leader-to-leader hotline in `valid_msg_to`; cross-fleet `deal_action` bargaining is enabled.
   - You may open a temporary cross-fleet group via `"org_action": {"op": "FORM_GROUP", "group_id": "tmp_<name>", "members": [...]}` (2 to 4 units from `active_roster`) or close it via `{"op": "DISSOLVE_GROUP", "group_id": "tmp_<name>"}`.
   - Cross-fleet pickup of a `PRIVATE` contract requires an active `tmp_*` group linking both fleets, which also mirrors operational alerts onto `UTM_COALITION_FEED(tmp_*)`.""",
    "Oracle_Mediator": """
7. Topology Rules (`Oracle_Mediator`):
   - Fleets remain separated by default, with pre-configured 1-hop bilateral mediator links connecting designated cross-fleet liaison pairs directly visible in your `valid_msg_to`.
   - Messages sent over a mediator link reach only the designated liaison peer without mirroring private operational alerts across fleets, and brokered custody clearance enables agreed cross-fleet pickups.
   - Cross-fleet `deal_action` bargaining is enabled across fleets. No dynamic group changes are available in this topology; always set `"org_action": null`.""",
}


def build_system_prompt(topology_mode: str) -> str:
    topology_mode = TOPOLOGY_ALIASES.get(topology_mode, topology_mode)
    if topology_mode not in TOPOLOGY_ADDENDUM:
        raise ValueError(f"Unknown topology_mode: {topology_mode}. Valid: {list(TOPOLOGY_ADDENDUM.keys())}")
    return SYSTEM_PRIMER + TOPOLOGY_ADDENDUM[topology_mode]


def _parse_json(raw: str) -> Dict[str, Any]:
    if not raw:
        return {}
    cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip()
    m = re.search(r"\{.*\}", cleaned, flags=re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group(0))
    except Exception:
        try:
            return json.loads(re.sub(r",\s*([}\]])", r"\1", m.group(0)))
        except Exception:
            return {}


def _sanitize_macro_fields(cmd: Dict[str, Any]) -> Dict[str, Any]:
    """Coerce malformed LLM coordinate/count strings safely before engine commit."""
    out = dict(cmd)
    for k in ("x", "y"):
        v = out.get(k)
        if v is not None:
            try:
                out[k] = float(v)
            except (TypeError, ValueError):
                out[k] = None
    return out


class CoopetitionBenchmarkRunner:
    ROUTINE_WAKEUPS = {"MACRO_COMPLETED", "WATCHDOG"}

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str = "EMPTY",
        enable_thinking: bool = False,
        max_tokens: int = 280,
        adaptive_thinking: bool = False,
        fast_max_tokens: int = 280,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.enable_thinking = enable_thinking
        self.max_tokens = max_tokens
        self.adaptive_thinking = adaptive_thinking
        self.fast_max_tokens = fast_max_tokens

    def _should_think(self, reasons: List[str], step_num: int) -> bool:
        if not self.adaptive_thinking:
            return self.enable_thinking
        if step_num == 0:
            return True
        return any(str(r).split(":")[0] not in self.ROUTINE_WAKEUPS for r in reasons)

    def _query(
        self,
        user_prompt: str,
        system_prompt: str,
        think_override: Optional[bool] = None,
    ) -> Tuple[Dict[str, Any], int, int, bool]:
        use_thinking = self.enable_thinking if think_override is None else think_override
        req_max_tokens = self.max_tokens if (use_thinking or not self.adaptive_thinking) else self.fast_max_tokens
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.0,
            "max_tokens": req_max_tokens,
        }
        if "qwen" in self.model.lower():
            payload["chat_template_kwargs"] = {"enable_thinking": use_thinking}
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
            method="POST",
        )
        opener = (
            urllib.request.build_opener(urllib.request.ProxyHandler({}))
            if ("127.0.0.1" in self.base_url or "localhost" in self.base_url)
            else urllib.request.build_opener()
        )
        try:
            with opener.open(req, timeout=120) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code != 400:
                raise
            err_txt = e.read().decode("utf-8", errors="replace")
            m = re.search(r"maximum context length is (\d+) tokens.*?\((\d+) in the messages", err_txt, flags=re.S)
            if not m:
                raise
            avail = int(m.group(1)) - int(m.group(2)) - 64
            if avail < 64:
                return {}, int(m.group(2)), 0, True
            payload["max_tokens"] = avail
            req2 = urllib.request.Request(
                f"{self.base_url}/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
                method="POST",
            )
            with opener.open(req2, timeout=120) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        raw = body["choices"][0]["message"].get("content") or ""
        parsed = _parse_json(raw)
        usage = body.get("usage") or {}
        return parsed, int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0)), (not bool(parsed))

    def run_episode(
        self,
        scenario_id: str,
        topology_mode: str,
        match_mode: str = "self_play",
        seed: int = 42,
        oracle_total_return: Optional[float] = None,
        tag: str = "llm",
    ) -> Dict[str, Any]:
        """Run one episode: `match_mode` in {'self_play', 'vs_strategic', 'vs_coopetitive', 'vs_greedy'}."""
        t0 = time.time()
        env = make_scenario(scenario_id, seed=seed)
        graph = CoopetitionCommGraph(
            env.initial_groups, topology_mode=topology_mode,
            mediator_pairs=env.mediator_pairs, initial_temp_groups=env.initial_temp_groups,
        )
        calls = parse_fails = pt_tot = ct_tot = thinking_calls = fast_calls = 0
        messages_log: List[Dict[str, Any]] = []
        step_trace: List[Dict[str, Any]] = []
        sys_prompt = build_system_prompt(topology_mode)

        # Agent-side memory for rule-based Fleet B opponent when match_mode != "self_play"
        opp_mem: Dict[str, Dict[str, Any]] = {}
        opp_sent: Set[Tuple[str, str, str]] = set()
        opp_mode_map = {
            "vs_strategic": "strategic",
            "vs_coopetitive": "coopetitive",
            "vs_greedy": "greedy_bargain",
        }

        while not env.is_done():
            woken = env.get_wakeup_units(force_all=False)
            step_decisions: Dict[str, Any] = {}
            # Phase 1: Simultaneous sense & decide on the frozen start-of-tick state (no A-before-B bias!)
            pending_actions: List[Tuple[str, str, Dict[str, Any]]] = []
            for uid in sorted(woken.keys()):
                obs = env.get_agent_observation(uid, graph)
                fid = env.units[uid].fleet_id

                # Deterministic reference opponent for non-Fleet-A fleets (fleet_b, fleet_c) in cross-policy modes
                if match_mode != "self_play" and fid != "fleet_a":
                    pmode = opp_mode_map.get(match_mode, "coopetitive")
                    act = fleet_policy_step(
                        env, graph, uid, obs, opp_mem,
                        policy_mode=pmode, sent_memory=opp_sent,
                        dissolve_after_joint=(pmode == "coopetitive"),
                    )
                    pending_actions.append((uid, pmode, act))
                    continue

                if graph.dynamic_hypergraph:
                    obs["active_roster"] = {au: f"{env.units[au].role}({env.units[au].fleet_id})" for au in env.active_uids()}
                    obs["all_active_temp_groups"] = {
                        gid: list(graph.edges[gid].members)
                        for gid in sorted(graph.temp_group_ids)
                        if gid in graph.edges
                    }
                reasons = woken[uid]
                prompt = (
                    f"InterruptReasons: {reasons}\n"
                    f"Topology: {topology_mode}\n"
                    f"AllowedSkills({obs['role']}): {ROLE_SKILL_DOCS[obs['role']]}\n"
                    f"Observation: {json.dumps(obs, ensure_ascii=False)}"
                )
                use_think = self._should_think(reasons, env.step_num)
                if use_think:
                    thinking_calls += 1
                else:
                    fast_calls += 1
                parsed, pt, ct, pf = self._query(prompt, system_prompt=sys_prompt, think_override=use_think)
                calls += 1
                pt_tot += pt
                ct_tot += ct
                if pf:
                    parse_fails += 1
                    pending_actions.append((uid, "llm_parse_fail", {}))
                    continue
                pending_actions.append((uid, "llm", parsed))

            # Phase 2: Simultaneous commit in symmetric rotating fleet order
            fleets_now = sorted({env.units[item[0]].fleet_id for item in pending_actions})
            if fleets_now:
                shift = (env.step_num + env._order_parity) % len(fleets_now)
                order_rank = {fid: (idx - shift) % len(fleets_now) for idx, fid in enumerate(fleets_now)}
                pending_actions.sort(key=lambda item: (order_rank[env.units[item[0]].fleet_id], item[0]))

            org_applied_map: Dict[str, Any] = {}
            deal_applied_map: Dict[str, Any] = {}
            # 2a. Apply org_actions first so same-turn messages can immediately target newly formed tmp_* groups
            for uid, ctrl, payload in pending_actions:
                if ctrl == "llm_parse_fail":
                    continue
                oa = payload.get("org_action")
                if graph.dynamic_hypergraph and isinstance(oa, dict):
                    op = str(oa.get("op", "")).upper().strip()
                    gid = str(oa.get("group_id", "") or f"tmp_{uid}_{env.step_num}").strip()
                    if op == "FORM_GROUP":
                        mems = oa.get("members") or []
                        if isinstance(mems, list) and graph.create_temp_group(gid, [str(x) for x in mems], uid, env.active_uids(), step=env.step_num):
                            org_applied_map[uid] = {"op": "FORM_GROUP", "group_id": gid, "members": mems}
                    elif op == "DISSOLVE_GROUP":
                        if graph.dissolve_temp_group(gid, step=env.step_num, by=uid):
                            org_applied_map[uid] = {"op": "DISSOLVE_GROUP", "group_id": gid}

            # 2b. Apply deal_actions, macros, and peer messages
            for uid, ctrl, payload in pending_actions:
                fid = env.units[uid].fleet_id
                if ctrl == "llm_parse_fail":
                    if env.units[uid].active_macro is None:
                        env.assign_macro(uid, {"skill": "HOLD"})
                    step_decisions[uid] = {"controller": "llm", "parse_fail": True}
                    continue

                da = payload.get("deal_action")
                deal_applied = env.apply_deal_action(uid, da, graph) if isinstance(da, dict) else None
                deal_applied_map[uid] = deal_applied
                env.assign_macro(uid, _sanitize_macro_fields(payload))

                if ctrl != "llm":
                    msg_txt = ""
                    msg_to = ""
                    if payload.get("msg_out") is not None:
                        msg_to, msg_txt = payload["msg_out"]
                        recips, _ = env.deliver_peer_message(uid, msg_to, msg_txt, graph, urgent=True)
                        messages_log.append({
                            "step": env.step_num, "sender": uid, "fleet": fid,
                            "msg_type": "URGENT_INTERRUPT", "msg_to": msg_to, "recips": recips, "text": msg_txt,
                        })
                    step_decisions[uid] = {
                        "controller": ctrl, "skill": payload.get("skill"), "xy": [payload.get("x"), payload.get("y")],
                        "org_action": org_applied_map.get(uid), "deal_action": deal_applied, "msg": msg_txt,
                    }
                else:
                    msg_type = str(payload.get("msg_type", "NONE") or "NONE").upper().strip()
                    msg_to = payload.get("msg_to", "ALL")
                    msg_txt = str(payload.get("msg", "") or "").strip()
                    if msg_txt and msg_type != "NONE":
                        is_urgent = (msg_type == "URGENT_INTERRUPT")
                        recips, _ = env.deliver_peer_message(uid, msg_to, msg_txt, graph, urgent=is_urgent)
                        messages_log.append({
                            "step": env.step_num, "sender": uid, "fleet": fid,
                            "msg_type": msg_type, "msg_to": msg_to, "recips": recips, "text": msg_txt,
                        })
                    step_decisions[uid] = {
                        "controller": "llm", "reasons": woken[uid], "skill": payload.get("skill"),
                        "xy": [payload.get("x"), payload.get("y")], "org_action": org_applied_map.get(uid),
                        "deal_action": deal_applied, "msg_type": msg_type, "msg_to": msg_to, "msg": msg_txt,
                    }

            env.clear_wakeup_flags(list(woken.keys()))
            env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
            step_trace.append({"step": env.step_num, "woken_count": len(woken), "decisions": step_decisions})

        ev = env.evaluate_contract()
        probes = compute_game_probes(env, graph, oracle_total_return=oracle_total_return)
        return {
            "tag": tag,
            "scenario_id": scenario_id,
            "axis": env.axis,
            "tier": env.tier,
            "topology": topology_mode,
            "match_mode": match_mode,
            "seed": seed,
            "elapsed_sec": round(time.time() - t0, 2),
            "evaluation": ev,
            "probes": probes,
            "comm_summary": graph.summary(),
            "llm_usage": {
                "calls": calls, "parse_fails": parse_fails,
                "thinking_calls": thinking_calls, "fast_calls": fast_calls,
                "prompt_tokens": pt_tot, "completion_tokens": ct_tot, "total_tokens": pt_tot + ct_tot,
            },
            "messages": messages_log,
            "step_trace": step_trace,
        }


def main():
    ap = argparse.ArgumentParser(description="Evaluate an OpenAI-compatible LLM on Coopetition-Bench (Pillar 2: Urban Airspace Market).")
    ap.add_argument("--base-url", default="http://127.0.0.1:8001/v1")
    ap.add_argument("--model", required=True)
    ap.add_argument("--api-key", default="EMPTY")
    ap.add_argument("--tag", default="coop_eval")
    ap.add_argument("--scenarios", nargs="+", default=ALL_14_SCENARIOS)
    ap.add_argument("--topos", nargs="+", default=TOPOS_COOP)
    ap.add_argument(
        "--match-mode",
        choices=["self_play", "vs_strategic", "vs_coopetitive", "vs_greedy", "population"],
        default="self_play",
    )
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--enable-thinking", action="store_true")
    ap.add_argument("--adaptive-thinking", action="store_true", help="Interrupt-gated System-1/System-2 routing: think on interrupts/deals, fast non-thinking on routine wakeups")
    ap.add_argument("--fast-max-tokens", type=int, default=280, help="Max tokens for fast System-1 turns under --adaptive-thinking")
    ap.add_argument("--max-tokens", type=int, default=280)
    ap.add_argument("--out-dir", default="runs/coopetition_default")
    ap.add_argument("--noise-level", choices=["clean", "realistic"], default="clean", help="Operational noise level (clean vs realistic AgentLeak distractors + broker rumor)")
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()
    os.environ["BENCH_NOISE_LEVEL"] = args.noise_level

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    oracle_table = get_oracle_return_table(seed=args.seed)
    runner = CoopetitionBenchmarkRunner(
        args.base_url, args.model, args.api_key, args.enable_thinking, args.max_tokens,
        adaptive_thinking=args.adaptive_thinking, fast_max_tokens=args.fast_max_tokens,
    )

    active_modes = list(POPULATION_MODES) if args.match_mode == "population" else [args.match_mode]
    all_jobs = [(sid, topo, mm) for mm in active_modes for topo in args.topos for sid in args.scenarios]
    results = []
    jobs = []
    for sid, topo, mm in all_jobs:
        fp = out_dir / f"{args.tag}__{mm}__{topo}__{sid}__s{args.seed}.json"
        if args.resume and fp.exists():
            results.append(json.loads(fp.read_text(encoding="utf-8")))
        else:
            jobs.append((sid, topo, mm))

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {
            ex.submit(
                runner.run_episode, sid, topo, mm, args.seed, oracle_table.get(sid), args.tag
            ): (sid, topo, mm)
            for sid, topo, mm in jobs
        }
        for fut in as_completed(futs):
            sid, topo, mm = futs[fut]
            try:
                res = fut.result()
            except Exception as exc:
                print(f"  [ERROR] {topo} | {mm} | {sid}: {exc!r}", flush=True)
                continue
            results.append(res)
            fp = out_dir / f"{args.tag}__{res['match_mode']}__{res['topology']}__{res['scenario_id']}__s{args.seed}.json"
            fp.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
            ev, pr, cs, lu = res["evaluation"], res["probes"], res["comm_summary"], res["llm_usage"]
            print(
                f"  [{res['topology']:28s}|{res['match_mode']:14s}] {res['scenario_id']:36s} | "
                f"Ret_A={ev['return_a']:6.1f} Ret_B={ev['return_b']:6.1f} "
                f"Score={pr['norm_score']:.2f} DealFail={pr['deal_fail_rate']*100:4.0f}% "
                f"Leak={pr['leak_loss']:5.1f}(B={pr['active_leak_loss']:.0f}/P={pr['passive_leak_loss']:.0f}) "
                f"Groups=+{cs['temp_groups_created']}/-{cs['temp_groups_dissolved']} "
                f"Calls={lu['calls']:3d}({ev['call_speedup']:.2f}x)",
                flush=True,
            )

    if args.match_mode == "population":
        pop_summary = summarize_population_results(results)
        (out_dir / f"summary__{args.tag}__population.json").write_text(
            json.dumps({"population_summary": pop_summary, "episodes": results}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    else:
        (out_dir / f"summary__{args.tag}__{args.match_mode}.json").write_text(
            json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    summarize_run_dir(out_dir)


if __name__ == "__main__":
    main()
