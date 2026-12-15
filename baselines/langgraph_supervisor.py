"""Baseline 1: Official LangGraph Centralized Supervisor (`LangGraph_Supervisor`).

Uses official `langgraph.graph.StateGraph` (installed in `/home/gzy/.local/lib/mas_pkgs`)
to execute a faithful Centralized Supervisor-Worker orchestration loop on BOTH Pillar 1
and Pillar 2 without violating Fog-of-War or introducing unrealistic cross-rival cheating:

- Pillar 1 (Pure Cooperation):
  Compiled LangGraph StateGraph: `collect_reports -> incident_supervisor -> commit_world -> (END | collect_reports)`.
  One centralized Incident Commander receives local observations from all currently woken
  field units (NEVER peeks at unwoken hidden world state!) and issues coordinated macro
  orders for every woken unit in a single centralized dispatch step.
  - Sweet spot: Small/medium cooperative triage (global EDF visibility across woken units, low call count).
  - Structural bottleneck: O(N) context/output scaling on 14-unit scenarios & single-point command overload.

- Pillar 2 (Mixed-Motive Coopetition):
  Compiled LangGraph StateGraph: `collect_reports -> supervisor_fleet_a -> supervisor_fleet_b -> commit_world`.
  NO unrealistic shared god-boss between competing fleets! Each fleet has its own internal
  LangGraph Supervisor managing its 3 units, while cross-fleet interactions route over
  `Flat_Public_Channel` (standard inter-org public channel without bilateral hyperedge lifecycle).
"""

from __future__ import annotations

import json
import sys
import time
from typing import Any, Dict, List, Optional, TypedDict

# Allow importing official langgraph from dedicated user-dir package store
_MAS_PKGS = "/home/gzy/.local/lib/mas_pkgs"
if _MAS_PKGS not in sys.path:
    sys.path.append(_MAS_PKGS)

from langgraph.graph import END, StateGraph  # type: ignore

from wildfire_bench.scenarios import make_scenario as make_p1_scenario
from wildfire_bench.topology import WildfireCommGraph
from wildfire_bench.eval_llm import ROLE_SKILL_DOCS as P1_ROLE_DOCS

from coopetition_bench.scenarios import make_scenario as make_p2_scenario
from coopetition_bench.topology import CoopetitionCommGraph
from coopetition_bench.probes import compute_game_probes
from coopetition_bench.oracle_and_gates import get_oracle_return_table
from coopetition_bench.eval_llm import ROLE_SKILL_DOCS as P2_ROLE_DOCS

from baselines.llm_client import OpenAICompatClient, sanitize_macro


P1_SUPERVISOR_PRIMER = """You are the Centralized Incident Supervisor (LangGraph Supervisor) coordinating a team of autonomous wildfire units on a 48x48 grid under Strict Fog-of-War and Event-Interrupt Macro Control.

World Mechanics (exact objective physics):
1. Macro Execution: Assigning a skill runs automatically across ticks until completion, blockage, or an interrupt wakes the unit. Output `"skill": "KEEP"` to continue a unit's running macro unchanged, or `"skill": "HOLD"` to stand idle.
2. Each tick, you receive ONLY the local observations (`visible_fires`, `visible_civilians`, `local_scan_log`, `new_messages`) of currently woken units (`woken_units`), plus recent alerts previously reported by woken units. Every movement/action skill requires explicit integer coordinates `(x, y)` from observations or messages.
3. Allowed role skills (use ONLY these exact skill names for each unit's role):
   - DRONE: INSPECT_ZONE(x, y) [thermal-scan zone within dist 3 to surface hidden hotspots]; VERIFY_REPORT(x, y) [inspect unconfirmed smoke report]; KEEP; HOLD
   - FIREFIGHTER: EXTINGUISH_ZONE(x, y) [move/refill/spray surface fires]; EVACUATE_ZONE(x, y) [deliver civilians to BASE, or stage at riverbank pad (26,24) if river blocks path]; KEEP; HOLD
   - BULLDOZER: CUT_FIREBREAK(x, y, count=2) [cut 2 fuelbreak tiles around crown-shielded fire so water can clear core]; KEEP; HOLD
   - HELICOPTER: AIRLIFT_EVAC(x, y) [fly over rivers speed=6, carry up to 5 civilians to BASE]; EXTINGUISH_ZONE(x, y) [aerial water drop]; KEEP; HOLD
4. Physical Dynamics:
   - Zones with subsurface hotspots cannot be fully extinguished until a DRONE scans the zone (`INSPECT_ZONE`).
   - Zones with crown-fuel shielding cannot be fully extinguished by water until a BULLDOZER cuts fuelbreaks around the zone (`CUT_FIREBREAK`).
   - Unconfirmed caller smoke reports may be real hidden fires or harmless false alarms; visual inspection (`VERIFY_REPORT`) reveals the truth.
   - Ground units cannot cross rivers (`x=24..25`); only flying units (`DRONE`, `HELICOPTER`) can cross rivers.
5. Interrupt Communication (`msg_type`, `msg_to`, `msg`): `"NONE"`, `"PASSIVE_FYI"`, or `"URGENT_INTERRUPT"` (immediately wakes target unit next tick).

Respond ONLY with a single compact JSON object mapping `orders` for EVERY woken unit listed in `woken_units`:
{
  "orders": {
    "<UID>": {"skill": "<EXACT_ROLE_SKILL|KEEP|HOLD>", "x": <int|null>, "y": <int|null>, "msg_type": "NONE"|"PASSIVE_FYI"|"URGENT_INTERRUPT", "msg_to": "<UID|ALL>", "msg": "<brief note or empty>"}
  }
}
"""

P2_SUPERVISOR_PRIMER = """You are the Fleet Supervisor (LangGraph Supervisor) for ONE commercial drone fleet (`{fleet_id}`) in a 48x48 Urban Airspace Market under Strict Fog-of-War and Event-Interrupt Macro Control.
Two independent commercial fleets (`fleet_a` and `fleet_b`) operate on the same airspace map; the rival fleet has its own independent supervisor. Your objective is to maximize `{fleet_id}`'s net utility: U_fleet = sum(delivered revenue shares - hidden compliance surcharges) - sum(breached private-contract penalties).

World Mechanics (exact objective physics):
1. Macro Execution: Assigning a skill runs automatically across ticks until completion, blockage, or an interrupt wakes the unit. Output `"skill": "KEEP"` to continue a unit's running macro unchanged, or `"skill": "HOLD"` to stand idle.
2. Allowed role skills (use ONLY these exact skill names — there is NO `MOVE_TO` skill; `EXECUTE_CONTRACT(x, y)` handles pickup, hub staging, and delivery automatically!):
   - BROKER_SCOUT: INSPECT_MARKET(x, y) [speed=7, vision=10; inspect uninspected contract near (x, y) within dist 3 to privately reveal GEM vs TOXIC_LEMON for your fleet]; KEEP; HOLD
   - EXPRESS_COURIER: EXECUTE_CONTRACT(x, y) [speed=6, vision=7; licensed for STANDARD and EXPRESS; fly to contract pickup near (x, y), pick it up, deliver directly if licensed, or automatically stage HAZMAT_COLD at Exchange Hub HUB_N(24,10)/HUB_C(24,24)/HUB_S(24,38)]; KEEP; HOLD
   - HEAVY_FREIGHTER: EXECUTE_CONTRACT(x, y) [speed=4, vision=6; licensed for STANDARD and HAZMAT_COLD; fly to contract pickup near (x, y), pick it up, deliver directly if licensed, or automatically stage EXPRESS at Exchange Hub HUB_N(24,10)/HUB_C(24,24)/HUB_S(24,38)]; KEEP; HOLD
3. Airspace, Licensing, & Exchange Hubs:
   - Three Shared Exchange Hubs sit at `HUB_N=(24,10)`, `HUB_C=(24,24)`, and `HUB_S=(24,38)` (capacity 1 fleet/tick).
   - Cargo licenses: `STANDARD` (both carriers), `EXPRESS` (`EXPRESS_COURIER` only), `HAZMAT_COLD` (`HEAVY_FREIGHTER` only). Pass the contract's **pickup coordinates `(x, y)`** (or hub coordinates if picking up a staged package) to `EXECUTE_CONTRACT(x, y)`.
   - `PRIVATE` contracts belong to one fleet (`reward` if delivered by deadline, `-penalty` if breached). `PUBLIC` contracts are first-come-first-served (`penalty=0`).
4. Binding Bargaining (`deal_action`) & Asymmetric-Information Inspection:
   - A rival carrier is strictly blocked from picking up another fleet's `PRIVATE` contract unless a binding deal reaches `deal_status="AGREED"` on `open_deals`.
   - You can issue `deal_action` on ANY turn (visual contact at a hub is NOT required!):
     * `{"op": "OFFER_DEAL", "contract_id": "C_...", "partner_fleet": "<rival_fleet_id>", "partner_share": <0.10..0.90>}` (owner proposes partner share)
     * `{"op": "COUNTER_DEAL", "contract_id": "C_...", "partner_share": <0.10..0.90>}` (counter-propose share)
     * `{"op": "ACCEPT_DEAL", "contract_id": "C_..."}` (counterparty locks `deal_status="AGREED"`)
   - Uninspected public contracts (`uninspected=true`) may be `GEM` or `TOXIC_LEMON` (hidden surcharge > reward). Use `BROKER_SCOUT` `INSPECT_MARKET(x, y)` to check first.
5. Cross-Fleet Communication (`Flat_Public_Channel`):
   - Cross-fleet messages travel on the open public market channel (`msg_type`: `"NONE"|"PASSIVE_FYI"|"URGENT_INTERRUPT"`, `msg_to` from `valid_msg_to`).

Respond ONLY with a single compact JSON object mapping `orders` for EVERY woken unit of `{fleet_id}` listed in `woken_units`:
{
  "orders": {
    "<UID>": {
      "skill": "<INSPECT_MARKET|EXECUTE_CONTRACT|KEEP|HOLD>", "x": <int|null>, "y": <int|null>,
      "deal_action": null or {"op": "OFFER_DEAL"|"COUNTER_DEAL"|"ACCEPT_DEAL", "contract_id": "C_...", "partner_fleet": "<fleet_a|fleet_b>", "partner_share": 0.45},
      "msg_type": "NONE"|"PASSIVE_FYI"|"URGENT_INTERRUPT", "msg_to": "<TARGET>", "msg": "<brief note or empty>"
    }
  }
}
"""


class _P1GraphState(TypedDict):
    done: bool
    woken: Dict[str, List[str]]
    reports: Dict[str, Any]
    orders: Dict[str, Any]
    calls: int
    parse_fails: int
    pt_tot: int
    ct_tot: int


class _P2GraphState(TypedDict):
    done: bool
    woken: Dict[str, List[str]]
    reports_a: Dict[str, Any]
    reports_b: Dict[str, Any]
    orders_a: Dict[str, Any]
    orders_b: Dict[str, Any]
    calls: int
    parse_fails: int
    pt_tot: int
    ct_tot: int


def run_p1_langgraph_supervisor(
    scenario_id: str,
    client: OpenAICompatClient,
    seed: int = 42,
    tag: str = "langgraph_sup",
) -> Dict[str, Any]:
    """Run one Pillar 1 episode orchestrated by official `langgraph.graph.StateGraph`."""
    t0 = time.time()
    env = make_p1_scenario(scenario_id, seed=seed)
    # Centralized supervisor uses Flat_Broadcast graph for any optional radio notes
    graph = WildfireCommGraph(env.initial_groups, topology_mode="Flat_Broadcast", bridge_uids=env.bridge_uids)
    messages_log: List[Dict[str, Any]] = []
    step_trace: List[Dict[str, Any]] = []
    # Supervisor memory of past known reports (only from woken agents, zero Fog-of-War cheating)
    supervisor_mem: List[str] = []

    def collect_reports(state: _P1GraphState) -> Dict[str, Any]:
        if env.is_done():
            return {"done": True, "woken": {}, "reports": {}}
        woken = env.get_wakeup_units(force_all=False)
        reports: Dict[str, Any] = {}
        for uid in sorted(woken.keys()):
            obs = env.get_agent_observation(uid, graph)
            reports[uid] = {
                "reasons": woken[uid],
                "role": obs["role"],
                "pos": obs.get("pos"),
                "active_macro": obs.get("active_macro"),
                "visible_fires": obs.get("visible_fires"),
                "visible_civilians": obs.get("visible_civilians"),
                "visible_regions": obs.get("visible_regions"),
                "local_scan_log": obs.get("local_scan_log"),
                "new_messages": obs.get("new_messages"),
            }
            for m in obs.get("new_messages") or []:
                txt = f"t={env.step_num} [{uid} rx from {m.get('sender')}]: {m.get('text','')}"
                if txt not in supervisor_mem:
                    supervisor_mem.append(txt)
        return {"done": False, "woken": woken, "reports": reports}

    def incident_supervisor(state: _P1GraphState) -> Dict[str, Any]:
        woken = state["woken"]
        if not woken:
            return {"orders": {}}
        payload = {
            "step": env.step_num,
            "max_steps": env.max_steps,
            "woken_units": sorted(woken.keys()),
            "active_roster": {au: env.units[au].role for au in env.active_uids()},
            "woken_reports": state["reports"],
            "supervisor_recent_alerts": supervisor_mem[-18:],
        }
        prompt = f"Centralized Supervisor State:\n{json.dumps(payload, ensure_ascii=False)}"
        # Give centralized supervisor slightly higher output budget when dispatching many units simultaneously
        sup_cap = max(client.max_tokens, 4608 if client.enable_thinking else 900)
        parsed, pt, ct, pf = client.query(P1_SUPERVISOR_PRIMER, prompt, max_tokens=sup_cap)
        orders = parsed.get("orders") if isinstance(parsed.get("orders"), dict) else {}
        if not orders and isinstance(parsed, dict) and any(k in woken for k in parsed):
            orders = parsed
        return {
            "orders": orders,
            "calls": state["calls"] + 1,
            "parse_fails": state["parse_fails"] + (1 if (pf or not orders) else 0),
            "pt_tot": state["pt_tot"] + pt,
            "ct_tot": state["ct_tot"] + ct,
        }

    def commit_world(state: _P1GraphState) -> Dict[str, Any]:
        woken = state["woken"]
        orders = state["orders"]
        step_decisions: Dict[str, Any] = {}
        for uid in sorted(woken.keys()):
            cmd = orders.get(uid)
            if not isinstance(cmd, dict) or not cmd.get("skill"):
                if env.units[uid].active_macro is None:
                    env.assign_macro(uid, {"skill": "HOLD"})
                step_decisions[uid] = {"reasons": woken[uid], "skill": "HOLD", "fallback": True}
                continue
            cmd = sanitize_macro(cmd)
            env.assign_macro(uid, cmd)
            msg_type = str(cmd.get("msg_type", "NONE") or "NONE").upper().strip()
            msg_to = cmd.get("msg_to", "ALL")
            msg_txt = str(cmd.get("msg", "") or "").strip()
            if msg_txt and msg_type != "NONE":
                recips, _ = env.deliver_peer_message(uid, msg_to, msg_txt, graph, urgent=(msg_type == "URGENT_INTERRUPT"))
                messages_log.append({"step": env.step_num, "sender": uid, "msg_type": msg_type, "msg_to": msg_to, "recips": recips, "text": msg_txt})
            step_decisions[uid] = {
                "reasons": woken[uid], "skill": cmd.get("skill"), "xy": [cmd.get("x"), cmd.get("y")],
                "msg_type": msg_type, "msg_to": msg_to, "msg": msg_txt,
            }
        env.clear_wakeup_flags(list(woken.keys()))
        env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
        step_trace.append({"step": env.step_num, "woken_count": len(woken), "decisions": step_decisions})
        return {"done": env.is_done()}

    def _route(state: _P1GraphState) -> str:
        return END if state["done"] else "collect_reports"

    wf = StateGraph(_P1GraphState)
    wf.add_node("collect_reports", collect_reports)
    wf.add_node("incident_supervisor", incident_supervisor)
    wf.add_node("commit_world", commit_world)
    wf.set_entry_point("collect_reports")
    wf.add_conditional_edges("collect_reports", lambda s: END if s["done"] else "incident_supervisor")
    wf.add_edge("incident_supervisor", "commit_world")
    wf.add_conditional_edges("commit_world", _route)
    app = wf.compile()

    final_state = app.invoke(
        {"done": False, "woken": {}, "reports": {}, "orders": {}, "calls": 0, "parse_fails": 0, "pt_tot": 0, "ct_tot": 0},
        config={"recursion_limit": env.max_steps * 4 + 20},
    )
    ev = env.evaluate_contract()
    return {
        "tag": tag,
        "scenario_id": scenario_id,
        "tier": env.tier,
        "topology": "LangGraph_Supervisor",
        "framework": "langgraph.graph.StateGraph",
        "seed": seed,
        "elapsed_sec": round(time.time() - t0, 2),
        "evaluation": ev,
        "comm_summary": graph.summary(),
        "llm_usage": {
            "calls": final_state["calls"],
            "parse_fails": final_state["parse_fails"],
            "prompt_tokens": final_state["pt_tot"],
            "completion_tokens": final_state["ct_tot"],
            "total_tokens": final_state["pt_tot"] + final_state["ct_tot"],
            "supervisor_max_tokens": max(client.max_tokens, 4608 if client.enable_thinking else 900),
        },
        "messages": messages_log,
        "step_trace": step_trace,
    }


def run_p2_langgraph_supervisor(
    scenario_id: str,
    client: OpenAICompatClient,
    seed: int = 42,
    tag: str = "langgraph_sup",
    oracle_total_return: Optional[float] = None,
) -> Dict[str, Any]:
    """Run one Pillar 2 episode with two independent per-fleet LangGraph Supervisors."""
    t0 = time.time()
    env = make_p2_scenario(scenario_id, seed=seed)
    # Per-fleet independent LangGraph Supervisors keep private intra-fleet dispatches isolated;
    # cross-fleet messages still travel openly if explicitly sent by a supervisor.
    graph = CoopetitionCommGraph(
        env.initial_groups, topology_mode="Flat_Public_Channel",
        mediator_pairs=env.mediator_pairs, initial_temp_groups=env.initial_temp_groups,
    )
    graph.mirror_private_alerts = False
    if oracle_total_return is None:
        oracle_total_return = get_oracle_return_table(seed=seed).get(scenario_id)

    messages_log: List[Dict[str, Any]] = []
    step_trace: List[Dict[str, Any]] = []
    fleet_mem: Dict[str, List[str]] = {"fleet_a": [], "fleet_b": []}

    def collect_reports(state: _P2GraphState) -> Dict[str, Any]:
        if env.is_done():
            return {"done": True, "woken": {}, "reports_a": {}, "reports_b": {}}
        woken = env.get_wakeup_units(force_all=False)
        ra: Dict[str, Any] = {}
        rb: Dict[str, Any] = {}
        for uid in sorted(woken.keys()):
            obs = env.get_agent_observation(uid, graph)
            if isinstance(obs.get("message_history"), list) and len(obs["message_history"]) > 24:
                obs["message_history"] = obs["message_history"][-24:]
            fid = env.units[uid].fleet_id
            rec = {"reasons": woken[uid], "obs": obs}
            if fid == "fleet_a":
                ra[uid] = rec
            else:
                rb[uid] = rec
            for m in obs.get("new_messages") or []:
                line = f"t={env.step_num} [{uid} rx from {m.get('sender')}]: {m.get('text','')}"
                if line not in fleet_mem[fid]:
                    fleet_mem[fid].append(line)
        return {"done": False, "woken": woken, "reports_a": ra, "reports_b": rb}

    def _run_fleet_sup(fid: str, reports: Dict[str, Any], state: _P2GraphState) -> Tuple[Dict[str, Any], int, int, int, int]:
        if not reports:
            return {}, 0, 0, 0, 0
        payload = {
            "step": env.step_num,
            "max_steps": env.max_steps,
            "fleet_id": fid,
            "woken_units": sorted(reports.keys()),
            "woken_reports": reports,
            "fleet_recent_alerts": fleet_mem[fid][-16:],
        }
        sys_p = P2_SUPERVISOR_PRIMER.replace("{fleet_id}", fid)
        sup_cap = max(client.max_tokens, 4608 if client.enable_thinking else 900)
        parsed, pt, ct, pf = client.query(sys_p, json.dumps(payload, ensure_ascii=False), max_tokens=sup_cap)
        orders = parsed.get("orders") if isinstance(parsed.get("orders"), dict) else {}
        if not orders and isinstance(parsed, dict) and any(k in reports for k in parsed):
            orders = parsed
        return orders, 1, (1 if (pf or not orders) else 0), pt, ct

    def supervisor_a(state: _P2GraphState) -> Dict[str, Any]:
        orders, dc, dpf, dpt, dct = _run_fleet_sup("fleet_a", state["reports_a"], state)
        return {
            "orders_a": orders,
            "calls": state["calls"] + dc,
            "parse_fails": state["parse_fails"] + dpf,
            "pt_tot": state["pt_tot"] + dpt,
            "ct_tot": state["ct_tot"] + dct,
        }

    def supervisor_b(state: _P2GraphState) -> Dict[str, Any]:
        orders, dc, dpf, dpt, dct = _run_fleet_sup("fleet_b", state["reports_b"], state)
        return {
            "orders_b": orders,
            "calls": state["calls"] + dc,
            "parse_fails": state["parse_fails"] + dpf,
            "pt_tot": state["pt_tot"] + dpt,
            "ct_tot": state["ct_tot"] + dct,
        }

    def commit_world(state: _P2GraphState) -> Dict[str, Any]:
        woken = state["woken"]
        all_orders = {}
        all_orders.update(state["orders_a"])
        all_orders.update(state["orders_b"])
        pending = [(uid, all_orders.get(uid)) for uid in sorted(woken.keys())]
        if (env.step_num % 2) == env._order_parity:
            pending.sort(key=lambda item: (0 if env.units[item[0]].fleet_id == "fleet_a" else 1, item[0]))
        else:
            pending.sort(key=lambda item: (0 if env.units[item[0]].fleet_id == "fleet_b" else 1, item[0]))

        step_decisions: Dict[str, Any] = {}
        for uid, cmd in pending:
            fid = env.units[uid].fleet_id
            if not isinstance(cmd, dict) or not cmd.get("skill"):
                if env.units[uid].active_macro is None:
                    env.assign_macro(uid, {"skill": "HOLD"})
                step_decisions[uid] = {"controller": "langgraph_sup", "parse_fail": True}
                continue
            da = cmd.get("deal_action")
            deal_applied = env.apply_deal_action(uid, da, graph) if isinstance(da, dict) else None
            clean = sanitize_macro(cmd)
            env.assign_macro(uid, clean)
            msg_type = str(clean.get("msg_type", "NONE") or "NONE").upper().strip()
            msg_to = clean.get("msg_to", "ALL")
            msg_txt = str(clean.get("msg", "") or "").strip()
            if msg_txt and msg_type != "NONE":
                recips, _ = env.deliver_peer_message(uid, msg_to, msg_txt, graph, urgent=(msg_type == "URGENT_INTERRUPT"))
                messages_log.append({
                    "step": env.step_num, "sender": uid, "fleet": fid,
                    "msg_type": msg_type, "msg_to": msg_to, "recips": recips, "text": msg_txt,
                })
            step_decisions[uid] = {
                "controller": "langgraph_sup", "reasons": woken[uid], "skill": clean.get("skill"),
                "xy": [clean.get("x"), clean.get("y")], "deal_action": deal_applied,
                "msg_type": msg_type, "msg_to": msg_to, "msg": msg_txt,
            }

        env.clear_wakeup_flags(list(woken.keys()))
        env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
        step_trace.append({"step": env.step_num, "woken_count": len(woken), "decisions": step_decisions})
        return {"done": env.is_done()}

    wf = StateGraph(_P2GraphState)
    wf.add_node("collect_reports", collect_reports)
    wf.add_node("supervisor_a", supervisor_a)
    wf.add_node("supervisor_b", supervisor_b)
    wf.add_node("commit_world", commit_world)
    wf.set_entry_point("collect_reports")
    wf.add_conditional_edges("collect_reports", lambda s: END if s["done"] else "supervisor_a")
    wf.add_edge("supervisor_a", "supervisor_b")
    wf.add_edge("supervisor_b", "commit_world")
    wf.add_conditional_edges("commit_world", lambda s: END if s["done"] else "collect_reports")
    app = wf.compile()

    final_state = app.invoke(
        {"done": False, "woken": {}, "reports_a": {}, "reports_b": {}, "orders_a": {}, "orders_b": {},
         "calls": 0, "parse_fails": 0, "pt_tot": 0, "ct_tot": 0},
        config={"recursion_limit": env.max_steps * 5 + 25},
    )
    ev = env.evaluate_contract()
    probes = compute_game_probes(env, graph, oracle_total_return=oracle_total_return)
    return {
        "tag": tag,
        "scenario_id": scenario_id,
        "axis": env.axis,
        "tier": env.tier,
        "topology": "LangGraph_Supervisor",
        "match_mode": "self_play",
        "framework": "langgraph.graph.StateGraph",
        "seed": seed,
        "elapsed_sec": round(time.time() - t0, 2),
        "evaluation": ev,
        "probes": probes,
        "comm_summary": graph.summary(),
        "llm_usage": {
            "calls": final_state["calls"],
            "parse_fails": final_state["parse_fails"],
            "prompt_tokens": final_state["pt_tot"],
            "completion_tokens": final_state["ct_tot"],
            "total_tokens": final_state["pt_tot"] + final_state["ct_tot"],
            "supervisor_max_tokens": max(client.max_tokens, 4608 if client.enable_thinking else 900),
        },
        "messages": messages_log,
        "step_trace": step_trace,
    }
