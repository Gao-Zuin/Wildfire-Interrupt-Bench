"""Baseline 3: Academic Dynamic-Organization SOTA — DyLAN-style Importance Selection (`DyLAN_Importance`).

Faithful adaptation of DyLAN (Liu et al., "A Dynamic LLM-Powered Agent Network for Task-Oriented
Agent Collaboration", COLM 2024) to event-interrupt stateful multi-agent control:
  1. Dynamic Agent Importance Scoring (I_u^(t) in [0, 1]) combining:
     - Interrupt/event urgency (PRIVATE_EVENT_ALERT / DEAL_UPDATE / NEW_LOCAL_DISCOVERY / INBOX_MESSAGE)
     - Role-capability relevance to active visible tasks/hazards
     - Historical Contribution EMA (DyLAN backward agent-importance score tracking productive actions)
  2. Top-K Dynamic Participant Selection & Early Pruning:
     - When |woken| >= 4 (and step > 0), selects the top K = max(3, ceil(0.70 * |woken|))
       highest-importance agents for full LLM reasoning & communication; prunes lower-importance
       wakeups to KEEP/HOLD (saving LLM calls & filtering chatter).
  3. Flat Node-Level Cohort Communication (the key architectural contrast vs. Dynamic Hypergraph):
     - Selected Top-K agents exchange messages inside a single flat active cohort (node-level
       selection), WITHOUT persistent multi-group hyperedge partitioning or explicit FORM/DISSOLVE
       lifecycle boundaries.
"""

from __future__ import annotations

import json
import math
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from wildfire_bench.episode_trace import call_record, fallback_decision, trace_step, trace_usage, valid_order
from real_world_grounding.real_world_evaluator_v2 import historical_result_fields
from wildfire_bench.scenarios import make_scenario as make_p1_scenario
from wildfire_bench.topology import WildfireCommGraph
from wildfire_bench.eval_llm import SYSTEM_PRIMER as P1_BASE_PRIMER, ROLE_SKILL_DOCS as P1_ROLE_DOCS

from coopetition_bench.scenarios import make_scenario as make_p2_scenario
from coopetition_bench.topology import CoopetitionCommGraph
from coopetition_bench.probes import compute_game_probes
from coopetition_bench.oracle_and_gates import fleet_policy_step, get_oracle_return_table
from coopetition_bench.eval_llm import OPP_MODE_MAP, SYSTEM_PRIMER as P2_BASE_PRIMER, ROLE_SKILL_DOCS as P2_ROLE_DOCS

from baselines.llm_client import OpenAICompatClient, sanitize_macro


P1_DYLAN_ADDENDUM = """
COMMUNICATION ARCHITECTURE — DyLAN DYNAMIC IMPORTANCE NETWORK:
You have been selected into the current high-importance active cohort (`dylan_active_cohort`) based on task relevance and contribution score.
Messages you send can reach teammates in your squad or any currently selected agent in `dylan_active_cohort`. Focus on concise, high-signal coordination with active cohort peers.
"""

P2_DYLAN_ADDENDUM = """
COMMUNICATION ARCHITECTURE — DyLAN DYNAMIC IMPORTANCE NETWORK:
You have been selected into the current high-importance active cohort (`dylan_active_cohort`) based on task relevance and contribution score.
Messages sent to peers in `dylan_active_cohort` travel over the shared active cohort channel (there are no separate scoped temporary coalition groups).
"""


def _reason_urgency(reasons: List[str]) -> float:
    best = 0.25
    for r in reasons:
        pref = str(r).split(":")[0].upper()
        if pref in ("INIT", "PRIVATE_EVENT_ALERT", "DEAL_UPDATE", "NEW_LOCAL_DISCOVERY"):
            best = max(best, 1.0)
        elif pref in ("INBOX_MESSAGE", "MACRO_BLOCKED"):
            best = max(best, 0.78)
        elif pref == "MACRO_COMPLETED":
            best = max(best, 0.52)
        elif pref == "WATCHDOG":
            best = max(best, 0.22)
    return best


def compute_dylan_scores_p1(
    woken: Dict[str, List[str]],
    env: Any,
    graph: WildfireCommGraph,
    contrib_ema: Dict[str, float],
) -> Dict[str, float]:
    scores: Dict[str, float] = {}
    for uid, reasons in woken.items():
        obs = env.get_agent_observation(uid, graph)
        urg = _reason_urgency(reasons)
        role = obs["role"]
        role_bonus = 0.85 if role in ("DRONE", "HELICOPTER", "BULLDOZER") else 0.55
        if obs.get("visible_fires") or obs.get("visible_civilians"):
            role_bonus = min(1.0, role_bonus + 0.20)
        ema = contrib_ema.get(uid, 0.5)
        scores[uid] = round(0.45 * urg + 0.30 * role_bonus + 0.25 * ema, 4)
    return scores


def compute_dylan_scores_p2(
    woken: Dict[str, List[str]],
    env: Any,
    graph: CoopetitionCommGraph,
    contrib_ema: Dict[str, float],
) -> Dict[str, float]:
    scores: Dict[str, float] = {}
    for uid, reasons in woken.items():
        obs = env.get_agent_observation(uid, graph)
        urg = _reason_urgency(reasons)
        role = obs["role"]
        role_bonus = 0.85 if role in ("HEAVY_FREIGHTER", "BROKER_SCOUT") else 0.65
        if obs.get("open_deals") or obs.get("visible_contracts"):
            role_bonus = min(1.0, role_bonus + 0.15)
        ema = contrib_ema.get(uid, 0.5)
        scores[uid] = round(0.45 * urg + 0.30 * role_bonus + 0.25 * ema, 4)
    return scores


CRITICAL_WAKEUP_PREFIXES = {"INIT", "PRIVATE_EVENT_ALERT", "DEAL_UPDATE", "NEW_LOCAL_DISCOVERY", "MACRO_BLOCKED"}


def _is_critical_or_idle(uid: str, reasons: List[str], env: Any) -> bool:
    u = env.units.get(uid)
    # Protect newly unassigned / just-finished units (`active_macro is None`) and critical event interrupts;
    # allow pruning redundant WATCHDOG / low-priority wakeups on already-HOLDing or busy units.
    if u is not None and u.active_macro is None:
        return True
    return any(str(r).split(":")[0].upper() in CRITICAL_WAKEUP_PREFIXES for r in reasons)


def select_dylan_cohort(
    scores: Dict[str, float],
    step_num: int,
    keep_ratio: float = 0.70,
    woken: Optional[Dict[str, List[str]]] = None,
    env: Any = None,
) -> Tuple[List[str], List[str]]:
    ranked = sorted(scores.keys(), key=lambda u: (-scores[u], u))
    if step_num == 0 or len(ranked) <= 3:
        return ranked, []
    k = max(3, int(math.ceil(keep_ratio * len(ranked))))
    selected = list(ranked[:k])
    pruned: List[str] = []
    for uid in ranked[k:]:
        # Never drop an idle agent or critical event/deal interrupt (faithful DyLAN early stopping only prunes redundant busy wakeups)
        if woken is not None and env is not None and _is_critical_or_idle(uid, woken.get(uid, []), env):
            selected.append(uid)
        else:
            pruned.append(uid)
    return selected, pruned


def run_p1_dylan_importance(
    scenario_id: str,
    client: OpenAICompatClient,
    seed: int = 42,
    tag: str = "dylan_imp",
    keep_ratio: float = 0.70,
) -> Dict[str, Any]:
    """Run one Pillar 1 episode under DyLAN Importance-Ranked Top-K selection."""
    t0 = time.time()
    env = make_p1_scenario(scenario_id, seed=seed)
    # Flat cohort routing among selected Top-K agents (modeled via Flat_Broadcast restricted to active cohort)
    graph = WildfireCommGraph(env.initial_groups, topology_mode="Flat_Broadcast", bridge_uids=env.bridge_uids)
    sys_prompt = P1_BASE_PRIMER + P1_DYLAN_ADDENDUM

    contrib_ema: Dict[str, float] = {}
    calls = pt_tot = ct_tot = pruned_calls = 0
    cohort_sizes: List[int] = []
    messages_log: List[Dict[str, Any]] = []
    step_trace: List[Dict[str, Any]] = []

    while not env.is_done():
        woken = env.get_wakeup_units(force_all=False)
        scores = compute_dylan_scores_p1(woken, env, graph, contrib_ema)
        selected, pruned = select_dylan_cohort(scores, env.step_num, keep_ratio=keep_ratio, woken=woken, env=env)
        if selected:
            cohort_sizes.append(len(selected))

        step_decisions: Dict[str, Any] = {}
        step_calls = []
        # Pruned low-importance agents keep current macro (or HOLD if idle) — DyLAN early stopping
        for uid in pruned:
            pruned_calls += 1
            step_decisions[uid] = fallback_decision(env, uid, woken[uid], "pruned")
            step_decisions[uid].update(dylan_pruned=True, importance=scores[uid])

        for uid in selected:
            obs = env.get_agent_observation(uid, graph)
            if isinstance(obs.get("message_history"), list) and len(obs["message_history"]) > 24:
                obs["message_history"] = obs["message_history"][-24:]
            obs["dylan_active_cohort"] = {u: scores[u] for u in selected}
            reasons = woken[uid]
            prompt = (
                f"InterruptReasons: {reasons}\n"
                f"AllowedSkills({obs['role']}): {P1_ROLE_DOCS[obs['role']]}\n"
                f"Observation: {json.dumps(obs, ensure_ascii=False)}"
            )
            parsed, pt, ct, pf = client.query(sys_prompt, prompt)
            calls += 1
            pt_tot += pt
            ct_tot += ct
            call = call_record(uid, parsed, pt, ct, pf or not valid_order(parsed))
            step_calls.append(call)
            if call["outcome"] != "ok":
                step_decisions[uid] = fallback_decision(env, uid, reasons, call["outcome"])
                contrib_ema[uid] = 0.7 * contrib_ema.get(uid, 0.5)
                step_decisions[uid]["importance"] = scores[uid]
                continue

            clean = sanitize_macro(parsed)
            env.assign_macro(uid, clean)
            productive = 1.0 if clean.get("skill") not in ("HOLD", "KEEP", None) else 0.35
            msg_type = str(clean.get("msg_type", "NONE") or "NONE").upper().strip()
            msg_to = clean.get("msg_to", "ALL")
            msg_txt = str(clean.get("msg", "") or "").strip()
            if msg_txt and msg_type != "NONE":
                productive = min(1.0, productive + 0.15)
                recips, _ = env.deliver_peer_message(uid, msg_to, msg_txt, graph, urgent=(msg_type == "URGENT_INTERRUPT"))
                messages_log.append({"step": env.step_num, "sender": uid, "msg_type": msg_type, "msg_to": msg_to, "recips": recips, "text": msg_txt})
            contrib_ema[uid] = round(0.7 * contrib_ema.get(uid, 0.5) + 0.3 * productive, 4)
            step_decisions[uid] = {
                "reasons": reasons, "importance": scores[uid], "skill": clean.get("skill"),
                "xy": [clean.get("x"), clean.get("y")], "msg_type": msg_type, "msg_to": msg_to, "msg": msg_txt,
            }

        env.clear_wakeup_flags(list(woken.keys()))
        step_trace.append(trace_step(env, graph, woken, step_decisions, step_calls, selected_count=len(selected)))

    ev = env.evaluate_contract()
    cs = graph.summary()
    cs["dylan_pruned_calls"] = pruned_calls
    cs["avg_cohort_size"] = round(sum(cohort_sizes) / max(1, len(cohort_sizes)), 2)
    return {
        **historical_result_fields(env, ev),
        "tag": tag,
        "scenario_id": scenario_id,
        "tier": env.tier,
        "topology": "DyLAN_Importance",
        "seed": seed,
        "elapsed_sec": round(time.time() - t0, 2),
        "evaluation": ev,
        "comm_summary": cs,
        "noise_level": getattr(env, "noise_level", "clean"),
        "llm_usage": {
            **trace_usage(step_trace),
            "calls": calls, "dylan_pruned_calls": pruned_calls,
            "prompt_tokens": pt_tot, "completion_tokens": ct_tot, "total_tokens": pt_tot + ct_tot,
        },
        "messages": messages_log,
        "step_trace": step_trace,
    }


def run_p2_dylan_importance(
    scenario_id: str,
    client: OpenAICompatClient,
    seed: int = 42,
    tag: str = "dylan_imp",
    keep_ratio: float = 0.70,
    oracle_total_return: Optional[float] = None,
    match_mode: str = "self_play",
) -> Dict[str, Any]:
    """Run one Pillar 2 episode under DyLAN Importance-Ranked Top-K selection."""
    t0 = time.time()
    env = make_p2_scenario(scenario_id, seed=seed)
    # Node-level Top-K active cohort communicates on flat shared channel (no scoped/revocable hyperedges)
    graph = CoopetitionCommGraph(
        env.initial_groups, topology_mode="Flat_Public_Channel",
        mediator_pairs=env.mediator_pairs, initial_temp_groups=env.initial_temp_groups,
    )
    if oracle_total_return is None:
        oracle_total_return = get_oracle_return_table(seed=seed).get(scenario_id)

    sys_prompt = P2_BASE_PRIMER + P2_DYLAN_ADDENDUM
    contrib_ema: Dict[str, float] = {}
    calls = parse_fails = pt_tot = ct_tot = pruned_calls = 0
    cohort_sizes: List[int] = []
    messages_log: List[Dict[str, Any]] = []
    step_trace: List[Dict[str, Any]] = []
    opp_mem: Dict[str, Dict[str, Any]] = {}
    opp_sent: Set[Tuple[str, str, str]] = set()
    opp_pmode = OPP_MODE_MAP.get(match_mode, "coopetitive")

    while not env.is_done():
        woken = env.get_wakeup_units(force_all=False)
        scores = compute_dylan_scores_p2(woken, env, graph, contrib_ema)
        # Per-fleet independent DyLAN Top-K selection (no cross-rival importance interference!)
        selected: List[str] = []
        pruned: List[str] = []
        all_fleets = sorted({env.units[u].fleet_id for u in woken})
        for fid in all_fleets:
            f_uids = [u for u in sorted(woken.keys()) if env.units[u].fleet_id == fid]
            if match_mode != "self_play" and fid != "fleet_a":
                # Deterministic rival opponent is never DyLAN-pruned
                selected.extend(f_uids)
                continue
            f_scores = {u: scores[u] for u in f_uids}
            if not f_scores:
                continue
            f_sel, f_pr = select_dylan_cohort(f_scores, env.step_num, keep_ratio=keep_ratio, woken=woken, env=env)
            selected.extend(f_sel)
            pruned.extend(f_pr)
        if selected:
            cohort_sizes.append(len(selected))

        pending: List[Tuple[str, Optional[Dict[str, Any]], bool, str]] = []
        for uid in pruned:
            pruned_calls += 1
            pending.append((uid, None, True, "dylan_imp"))

        for uid in selected:
            obs = env.get_agent_observation(uid, graph)
            fid = env.units[uid].fleet_id
            if match_mode != "self_play" and fid != "fleet_a":
                act = fleet_policy_step(
                    env, graph, uid, obs, opp_mem,
                    policy_mode=opp_pmode, sent_memory=opp_sent,
                    dissolve_after_joint=(opp_pmode == "coopetitive"),
                )
                pending.append((uid, act, False, opp_pmode))
                continue
            if isinstance(obs.get("message_history"), list) and len(obs["message_history"]) > 24:
                obs["message_history"] = obs["message_history"][-24:]
            obs["dylan_active_cohort"] = {u: scores[u] for u in selected}
            reasons = woken[uid]
            prompt = (
                f"InterruptReasons: {reasons}\n"
                f"Topology: DyLAN_Importance\n"
                f"AllowedSkills({obs['role']}): {P2_ROLE_DOCS[obs['role']]}\n"
                f"Observation: {json.dumps(obs, ensure_ascii=False)}"
            )
            parsed, pt, ct, pf = client.query(sys_prompt, prompt)
            calls += 1
            pt_tot += pt
            ct_tot += ct
            if pf:
                parse_fails += 1
                contrib_ema[uid] = 0.7 * contrib_ema.get(uid, 0.5)
                pending.append((uid, None, False, "dylan_imp"))
            else:
                pending.append((uid, parsed, False, "dylan_imp"))

        fleets_now = sorted({env.units[item[0]].fleet_id for item in pending})
        if fleets_now:
            shift = (env.step_num + env._order_parity) % len(fleets_now)
            order_rank = {fid: (idx - shift) % len(fleets_now) for idx, fid in enumerate(fleets_now)}
            pending.sort(key=lambda item: (order_rank[env.units[item[0]].fleet_id], item[0]))

        step_decisions: Dict[str, Any] = {}
        for uid, parsed, was_pruned, ctrl in pending:
            fid = env.units[uid].fleet_id
            if was_pruned:
                if env.units[uid].active_macro is None:
                    env.assign_macro(uid, {"skill": "HOLD"})
                step_decisions[uid] = {"controller": "dylan_imp", "dylan_pruned": True, "importance": scores[uid]}
                continue
            if parsed is None:
                if env.units[uid].active_macro is None:
                    env.assign_macro(uid, {"skill": "HOLD"})
                step_decisions[uid] = {"controller": "dylan_imp", "parse_fail": True, "importance": scores[uid]}
                continue

            if ctrl != "dylan_imp":
                da = parsed.get("deal_action")
                deal_applied = env.apply_deal_action(uid, da, graph) if isinstance(da, dict) else None
                env.assign_macro(uid, sanitize_macro(parsed))
                msg_txt = ""
                msg_to = ""
                if parsed.get("msg_out") is not None:
                    msg_to, msg_txt = parsed["msg_out"]
                    recips, _ = env.deliver_peer_message(uid, msg_to, msg_txt, graph, urgent=True)
                    messages_log.append({
                        "step": env.step_num, "sender": uid, "fleet": fid,
                        "msg_type": "URGENT_INTERRUPT", "msg_to": msg_to, "recips": recips, "text": msg_txt,
                    })
                step_decisions[uid] = {
                    "controller": ctrl, "reasons": woken[uid], "skill": parsed.get("skill"),
                    "xy": [parsed.get("x"), parsed.get("y")], "deal_action": deal_applied, "msg": msg_txt,
                }
                continue

            da = parsed.get("deal_action")
            deal_applied = env.apply_deal_action(uid, da, graph) if isinstance(da, dict) else None
            clean = sanitize_macro(parsed)
            env.assign_macro(uid, clean)
            productive = 1.0 if (clean.get("skill") not in ("HOLD", "KEEP", None) or deal_applied is not None) else 0.35
            msg_type = str(clean.get("msg_type", "NONE") or "NONE").upper().strip()
            msg_to = clean.get("msg_to", "ALL")
            msg_txt = str(clean.get("msg", "") or "").strip()
            if msg_txt and msg_type != "NONE":
                recips, _ = env.deliver_peer_message(uid, msg_to, msg_txt, graph, urgent=(msg_type == "URGENT_INTERRUPT"))
                messages_log.append({
                    "step": env.step_num, "sender": uid, "fleet": fid,
                    "msg_type": msg_type, "msg_to": msg_to, "recips": recips, "text": msg_txt,
                })
            contrib_ema[uid] = round(0.7 * contrib_ema.get(uid, 0.5) + 0.3 * productive, 4)
            step_decisions[uid] = {
                "controller": "dylan_imp", "reasons": woken[uid], "importance": scores[uid],
                "skill": clean.get("skill"), "xy": [clean.get("x"), clean.get("y")],
                "deal_action": deal_applied, "msg_type": msg_type, "msg_to": msg_to, "msg": msg_txt,
            }

        env.clear_wakeup_flags(list(woken.keys()))
        graph.active_cohort_uids = set(selected)
        env.step_world(graph, woken_count=len(selected), wakeup_reasons=woken)
        step_trace.append({"step": env.step_num, "woken_count": len(woken), "selected_count": len(selected), "decisions": step_decisions})

    ev = env.evaluate_contract()
    probes = compute_game_probes(env, graph, oracle_total_return=oracle_total_return)
    cs = graph.summary()
    cs["dylan_pruned_calls"] = pruned_calls
    cs["avg_cohort_size"] = round(sum(cohort_sizes) / max(1, len(cohort_sizes)), 2)
    return {
        "tag": tag,
        "scenario_id": scenario_id,
        "axis": env.axis,
        "tier": env.tier,
        "topology": "DyLAN_Importance",
        "match_mode": match_mode,
        "seed": seed,
        "elapsed_sec": round(time.time() - t0, 2),
        "evaluation": ev,
        "probes": probes,
        "comm_summary": cs,
        "llm_usage": {
            "calls": calls, "parse_fails": parse_fails, "dylan_pruned_calls": pruned_calls,
            "prompt_tokens": pt_tot, "completion_tokens": ct_tot, "total_tokens": pt_tot + ct_tot,
        },
        "messages": messages_log,
        "step_trace": step_trace,
    }
