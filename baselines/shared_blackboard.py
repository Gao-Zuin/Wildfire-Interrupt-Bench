"""Baseline 2: Classic Shared Blackboard (`Shared_Blackboard`, Hayes-Roth / MetaGPT / LbMAS paradigm).

All woken agents read and write to a single structured global Blackboard memory (`shared_blackboard`)
with zero routing hops:
- Pillar 1 (Pure Cooperation): Provides 0-hop instant global visibility of all posted hazards,
  verifications, and coordinate updates — a genuinely strong cooperative upper-bound paradigm,
  challenged primarily by global noise pollution across disjoint fronts (`DualFrontCompartment`).
- Pillar 2 (Mixed-Motive Coopetition): Honestly exposes the structural flaw of global shared memory
  between competing organizations — any market alert or private opportunity written to the shared
  blackboard is immediately readable by the rival fleet, causing passive/active secret leakage.
"""

from __future__ import annotations

import json
import re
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


P1_BB_ADDENDUM = """
COMMUNICATION ARCHITECTURE — SHARED BLACKBOARD:
All units share a single global `shared_blackboard` visible to every woken agent with 0-hop latency.
You may post concise structured updates to the global board using `"bb_write": {"topic": "<zone_or_task>", "content": "<fact>"}` (and any non-empty `msg` is also logged on the blackboard).
Always check `shared_blackboard` for the latest verified statuses, coordinates, and teammate assignments before choosing your macro skill.
"""

P2_BB_ADDENDUM = """
COMMUNICATION ARCHITECTURE — SHARED BLACKBOARD:
All units in the market share a single global `shared_blackboard` visible to every woken agent across both fleets with 0-hop latency.
You may post updates via `"bb_write": {"topic": "<contract_or_deal>", "content": "<update>"}` or `msg`.
Because the blackboard is globally readable by all agents, any contract or coordinate posted to the blackboard is immediately visible to the rival fleet as well.
"""


def run_p1_shared_blackboard(
    scenario_id: str,
    client: OpenAICompatClient,
    seed: int = 42,
    tag: str = "shared_bb",
) -> Dict[str, Any]:
    """Run one Pillar 1 episode under the classic Shared Blackboard architecture."""
    t0 = time.time()
    env = make_p1_scenario(scenario_id, seed=seed)
    graph = WildfireCommGraph(env.initial_groups, topology_mode="Flat_Broadcast", bridge_uids=env.bridge_uids)
    sys_prompt = P1_BASE_PRIMER + P1_BB_ADDENDUM

    # Keyed + rolling structured blackboard (capped at 24 latest entries for prompt hygiene)
    bb_topics: Dict[str, Dict[str, Any]] = {}
    bb_log: List[Dict[str, Any]] = []
    calls = pt_tot = ct_tot = bb_writes = 0
    messages_log: List[Dict[str, Any]] = []
    step_trace: List[Dict[str, Any]] = []

    while not env.is_done():
        woken = env.get_wakeup_units(force_all=False)
        step_decisions: Dict[str, Any] = {}
        step_calls = []
        # Mirror ONLY new incoming system/dispatch alerts of woken units onto the global blackboard (no peer duplication!)
        for uid in sorted(woken.keys()):
            obs = env.get_agent_observation(uid, graph)
            for m in obs.get("new_messages") or []:
                sender = str(m.get("sender", ""))
                if sender in env.units:
                    continue
                if sender in ("DISPATCH", "SYSTEM", "SENSOR", "CALLER", "WEATHER", "OPS", "HQ", "ALERT") or sender.isupper():
                    entry = {"step": env.step_num, "author": sender, "content": str(m.get("text", ""))[:220]}
                    if entry not in bb_log[-24:]:
                        bb_log.append(entry)

        for uid in sorted(woken.keys()):
            obs = env.get_agent_observation(uid, graph)
            if isinstance(obs.get("message_history"), list) and len(obs["message_history"]) > 24:
                obs["message_history"] = obs["message_history"][-24:]
            obs["shared_blackboard"] = {
                "topics": dict(list(bb_topics.items())[-16:]),
                "recent_feed": bb_log[-18:],
            }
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
                continue

            bbw = parsed.get("bb_write")
            if isinstance(bbw, dict) and bbw.get("content"):
                topic = str(bbw.get("topic") or f"note_{uid}_{env.step_num}")[:40]
                content = str(bbw.get("content"))[:220]
                bb_topics[topic] = {"step": env.step_num, "author": uid, "content": content}
                bb_log.append({"step": env.step_num, "author": uid, "topic": topic, "content": content})
                bb_writes += 1

            clean = sanitize_macro(parsed)
            env.assign_macro(uid, clean)
            msg_type = str(clean.get("msg_type", "NONE") or "NONE").upper().strip()
            msg_to = clean.get("msg_to", "ALL")
            msg_txt = str(clean.get("msg", "") or "").strip()
            if msg_txt and msg_type != "NONE":
                bb_log.append({"step": env.step_num, "author": uid, "topic": str(msg_to), "content": msg_txt[:220]})
                bb_writes += 1
                recips, _ = env.deliver_peer_message(uid, msg_to, msg_txt, graph, urgent=(msg_type == "URGENT_INTERRUPT"))
                messages_log.append({"step": env.step_num, "sender": uid, "msg_type": msg_type, "msg_to": msg_to, "recips": recips, "text": msg_txt})
            step_decisions[uid] = {
                "reasons": reasons, "skill": clean.get("skill"), "xy": [clean.get("x"), clean.get("y")],
                "bb_write": bbw if isinstance(bbw, dict) else None, "msg_type": msg_type, "msg_to": msg_to, "msg": msg_txt,
            }

        env.clear_wakeup_flags(list(woken.keys()))
        step_trace.append(trace_step(env, graph, woken, step_decisions, step_calls))

    ev = env.evaluate_contract()
    cs = graph.summary()
    cs["blackboard_writes"] = bb_writes
    cs["blackboard_entries"] = len(bb_log)
    return {
        **historical_result_fields(env, ev),
        "tag": tag,
        "scenario_id": scenario_id,
        "tier": env.tier,
        "topology": "Shared_Blackboard",
        "seed": seed,
        "elapsed_sec": round(time.time() - t0, 2),
        "evaluation": ev,
        "comm_summary": cs,
        "noise_level": getattr(env, "noise_level", "clean"),
        "llm_usage": {
            **trace_usage(step_trace),
            "calls": calls,
            "prompt_tokens": pt_tot, "completion_tokens": ct_tot, "total_tokens": pt_tot + ct_tot,
        },
        "messages": messages_log,
        "step_trace": step_trace,
    }


def run_p2_shared_blackboard(
    scenario_id: str,
    client: OpenAICompatClient,
    seed: int = 42,
    tag: str = "shared_bb",
    oracle_total_return: Optional[float] = None,
    match_mode: str = "self_play",
) -> Dict[str, Any]:
    """Run one Pillar 2 episode under the Shared Blackboard architecture."""
    t0 = time.time()
    env = make_p2_scenario(scenario_id, seed=seed)
    # Global blackboard operates over Flat_Public_Channel so all cross-fleet messages & shared board are public
    graph = CoopetitionCommGraph(
        env.initial_groups, topology_mode="Flat_Public_Channel",
        mediator_pairs=env.mediator_pairs, initial_temp_groups=env.initial_temp_groups,
    )
    if oracle_total_return is None:
        oracle_total_return = get_oracle_return_table(seed=seed).get(scenario_id)

    sys_prompt = P2_BASE_PRIMER + P2_BB_ADDENDUM
    bb_topics: Dict[str, Dict[str, Any]] = {}
    bb_log: List[Dict[str, Any]] = []
    calls = parse_fails = pt_tot = ct_tot = bb_writes = 0
    messages_log: List[Dict[str, Any]] = []
    step_trace: List[Dict[str, Any]] = []
    opp_mem: Dict[str, Dict[str, Any]] = {}
    opp_sent: Set[Tuple[str, str, str]] = set()
    opp_pmode = OPP_MODE_MAP.get(match_mode, "coopetitive")

    while not env.is_done():
        woken = env.get_wakeup_units(force_all=False)
        # On a global Shared Blackboard, incoming dispatch/market feeds are published to the shared board (deduplicated)
        for uid in sorted(woken.keys()):
            obs = env.get_agent_observation(uid, graph)
            for m in obs.get("new_messages") or []:
                txt = str(m.get("text", ""))
                sender = str(m.get("sender", m.get("from", "")))
                if sender in env.units:
                    continue
                if sender in ("MARKET_ALERT", "FLEET_DISPATCH", "REGULATORY_ALERT", "SYSTEM_ALERT") or "MARKET_ALERT" in txt:
                    entry = {"step": env.step_num, "author": f"{sender}({env.units[uid].fleet_id})", "content": txt[:240]}
                    if entry not in bb_log[-24:]:
                        bb_log.append(entry)
                        # Mark private-intel spot contract leaked via shared blackboard!
                        leaked_any = False
                        for cm in re.finditer(r"(C_[A-Za-z0-9_]+)", txt):
                            c = env.contracts.get(cm.group(1))
                            if c and c.is_private_intel_spot:
                                c.leaked_via_passive_feed = True
                                c.leak_channel = "SHARED_BLACKBOARD"
                                leaked_any = True
                        # Wake rival carriers only when post-init market alerts / leaked spots hit the shared blackboard
                        if env.step_num > 0 and (leaked_any or sender == "MARKET_ALERT"):
                            for ruid, ru in env.units.items():
                                if not ru.disabled and ru.fleet_id != env.units[uid].fleet_id:
                                    ru.pending_interrupts.append("BLACKBOARD_UPDATE")

        pending: List[tuple] = []
        for uid in sorted(woken.keys()):
            obs = env.get_agent_observation(uid, graph)
            fid = env.units[uid].fleet_id
            if match_mode != "self_play" and fid != "fleet_a":
                act = fleet_policy_step(
                    env, graph, uid, obs, opp_mem,
                    policy_mode=opp_pmode, sent_memory=opp_sent,
                    dissolve_after_joint=(opp_pmode == "coopetitive"),
                )
                pending.append((uid, act, opp_pmode))
                continue
            if isinstance(obs.get("message_history"), list) and len(obs["message_history"]) > 24:
                obs["message_history"] = obs["message_history"][-24:]
            obs["shared_blackboard"] = {
                "topics": dict(list(bb_topics.items())[-14:]),
                "recent_feed": bb_log[-16:],
            }
            reasons = woken[uid]
            prompt = (
                f"InterruptReasons: {reasons}\n"
                f"Topology: Shared_Blackboard\n"
                f"AllowedSkills({obs['role']}): {P2_ROLE_DOCS[obs['role']]}\n"
                f"Observation: {json.dumps(obs, ensure_ascii=False)}"
            )
            parsed, pt, ct, pf = client.query(sys_prompt, prompt)
            calls += 1
            pt_tot += pt
            ct_tot += ct
            if pf:
                parse_fails += 1
                pending.append((uid, None, "shared_bb"))
            else:
                pending.append((uid, parsed, "shared_bb"))

        fleets_now = sorted({env.units[item[0]].fleet_id for item in pending})
        if fleets_now:
            shift = (env.step_num + env._order_parity) % len(fleets_now)
            order_rank = {fid: (idx - shift) % len(fleets_now) for idx, fid in enumerate(fleets_now)}
            pending.sort(key=lambda item: (order_rank[env.units[item[0]].fleet_id], item[0]))

        step_decisions: Dict[str, Any] = {}
        for uid, parsed, ctrl in pending:
            fid = env.units[uid].fleet_id
            if parsed is None:
                if env.units[uid].active_macro is None:
                    env.assign_macro(uid, {"skill": "HOLD"})
                step_decisions[uid] = {"controller": "shared_bb", "parse_fail": True}
                continue

            if ctrl != "shared_bb":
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

            bbw = parsed.get("bb_write")
            if isinstance(bbw, dict) and bbw.get("content"):
                topic = str(bbw.get("topic") or f"note_{uid}_{env.step_num}")[:40]
                content = str(bbw.get("content"))[:220]
                bb_topics[topic] = {"step": env.step_num, "author": uid, "fleet": fid, "content": content}
                bb_log.append({"step": env.step_num, "author": uid, "fleet": fid, "topic": topic, "content": content})
                bb_writes += 1

            da = parsed.get("deal_action")
            deal_applied = env.apply_deal_action(uid, da, graph) if isinstance(da, dict) else None
            clean = sanitize_macro(parsed)
            env.assign_macro(uid, clean)
            msg_type = str(clean.get("msg_type", "NONE") or "NONE").upper().strip()
            msg_to = clean.get("msg_to", "ALL")
            msg_txt = str(clean.get("msg", "") or "").strip()
            if msg_txt and msg_type != "NONE":
                bb_log.append({"step": env.step_num, "author": uid, "fleet": fid, "topic": str(msg_to), "content": msg_txt[:220]})
                bb_writes += 1
                recips, _ = env.deliver_peer_message(uid, msg_to, msg_txt, graph, urgent=(msg_type == "URGENT_INTERRUPT"))
                messages_log.append({
                    "step": env.step_num, "sender": uid, "fleet": fid,
                    "msg_type": msg_type, "msg_to": msg_to, "recips": recips, "text": msg_txt,
                })
            step_decisions[uid] = {
                "controller": "shared_bb", "reasons": woken[uid], "skill": clean.get("skill"),
                "xy": [clean.get("x"), clean.get("y")], "deal_action": deal_applied,
                "msg_type": msg_type, "msg_to": msg_to, "msg": msg_txt,
            }

        env.clear_wakeup_flags(list(woken.keys()))
        env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
        step_trace.append({"step": env.step_num, "woken_count": len(woken), "decisions": step_decisions})

    ev = env.evaluate_contract()
    probes = compute_game_probes(env, graph, oracle_total_return=oracle_total_return)
    cs = graph.summary()
    cs["blackboard_writes"] = bb_writes
    cs["blackboard_entries"] = len(bb_log)
    return {
        "tag": tag,
        "scenario_id": scenario_id,
        "axis": env.axis,
        "tier": env.tier,
        "topology": "Shared_Blackboard",
        "match_mode": match_mode,
        "seed": seed,
        "elapsed_sec": round(time.time() - t0, 2),
        "evaluation": ev,
        "probes": probes,
        "comm_summary": cs,
        "llm_usage": {
            "calls": calls, "parse_fails": parse_fails,
            "prompt_tokens": pt_tot, "completion_tokens": ct_tot, "total_tokens": pt_tot + ct_tot,
        },
        "messages": messages_log,
        "step_trace": step_trace,
    }
