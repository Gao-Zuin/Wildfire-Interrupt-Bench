#!/usr/bin/env python3
"""Decentralized Fog-of-War Reference Solver & 7 Mathematical Quality Gates (v0.2).

Gates enforced across all 7 scenarios (100% pure physical outcomes, zero administrative traps):
  Gate 1: Prewired_Bridge_1Hop Solvability = 7/7 (100%) + Physical Feasibility Slack >= 15%
  Gate 2: Siloed_3Hop Multi-Hop Solvability = 7/7 (100%)
  Gate 3: Communication Necessity (No-Comm = 0/7 = 0%)
  Gate 4: Dynamic Interrupt Necessity (Ignore-Interrupts = 0/7 = 0%)
  Gate 5: Paired 50/50 Signal Calibration Gate (UnverifiedFalse + UnverifiedReal):
          - Type I Deafness (ignore caller reports)     -> FAILS UnverifiedReal (0/1) via real fire breach!
          - Type II Hijacking (divert ground fire crew) -> FAILS UnverifiedFalse (0/1) via Zone_B breach!
          - Calibrated Policy (drone verifies -> dispatch air/reserve ONLY if REAL_FIRE) -> PASSES 2/2 (100%)!
  Gate 6: Tight-Frontier Suboptimal-Order Gate (`WF_DynTask_L3_TightInversion`):
          - Naive FIFO drone scan order (A -> B -> C)   -> FAILS (0/1) via Zone_C deadline breach!
          - EDF Preemptive order (A@t0 -> C -> B)       -> PASSES (1/1)!
  Gate 7: Event-Interrupt Compression >= 3.0x across all 7 scenarios!
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Set, Tuple

from .engine import WildfireInterruptEnv, cheb
from .scenarios import ALL_7_SCENARIOS, make_scenario
from .topology import WildfireCommGraph


def _relay_target(env: WildfireInterruptEnv, graph: WildfireCommGraph, sender: str, dst_uid: str) -> Optional[str]:
    active = env.active_uids()
    if dst_uid not in active or dst_uid == sender:
        return None
    nbrs = graph.direct_neighbors(sender, active)
    if dst_uid in nbrs:
        return dst_uid
    best_nb, best_d = None, graph.shortest_hops(sender, dst_uid, active)
    for nb in nbrs:
        d = graph.shortest_hops(nb, dst_uid, active)
        if d < best_d:
            best_d = d
            best_nb = nb
    return best_nb


def _find_role(env: WildfireInterruptEnv, role: str) -> Optional[str]:
    cands = [uid for uid, u in sorted(env.units.items()) if not u.disabled and u.role == role]
    return cands[0] if cands else None


def _find_reinforcement(env: WildfireInterruptEnv, role: str) -> Optional[str]:
    for uid, u in sorted(env.units.items()):
        if not u.disabled and u.role == role and u.joined_step > 0:
            return uid
    return None


def decentralized_oracle_step(
    env: WildfireInterruptEnv,
    graph: WildfireCommGraph,
    uid: str,
    allow_comm: bool = True,
    react_to_shocks: bool = True,
    allow_verify: bool = True,
    hijack_on_unverified: bool = False,
    use_edf: bool = True,
    sent_memory: Optional[Set[Tuple[str, str, str]]] = None,
) -> Tuple[Dict[str, Any], Optional[Tuple[str, str, Dict[str, Any]]]]:
    if sent_memory is None:
        sent_memory = set()
    u = env.units[uid]
    active_uids = env.active_uids()
    is_ldr = uid in graph.active_leaders(active_uids)

    msg_out: Optional[Tuple[str, str, Dict[str, Any]]] = None
    if allow_comm and react_to_shocks:
        dr_uid = _find_role(env, "DRONE")
        bd_uid = _find_role(env, "BULLDOZER")
        heli_r = _find_reinforcement(env, "HELICOPTER") or _find_role(env, "HELICOPTER")
        ff_r = _find_reinforcement(env, "FIREFIGHTER")

        # 1. Leader relays thermal-scan request to DR1 (with explicit coordinates!)
        if dr_uid and uid != dr_uid and is_ldr:
            for rid, zinfo in sorted(u.known_zones.items()):
                if zinfo.get("needs_thermal_scan") and not zinfo.get("thermal_scanned"):
                    tgt = _relay_target(env, graph, uid, dr_uid)
                    key = (uid, tgt or "", f"scan_{rid}")
                    if tgt and key not in sent_memory:
                        sent_memory.add(key)
                        cxy = zinfo["center"]
                        msg_out = (tgt, f"Need {dr_uid} thermal scan at {rid} ({cxy[0]},{cxy[1]}) dl={zinfo.get('deadline')}", {"zones": {rid: dict(zinfo)}})
                        break

        # 2. Leader relays unverified report to DR1
        if msg_out is None and allow_verify and dr_uid and uid != dr_uid and is_ldr:
            for rep_id, rinfo in sorted(u.known_reports.items()):
                if not rinfo.get("verified"):
                    tgt = _relay_target(env, graph, uid, dr_uid)
                    key = (uid, tgt or "", f"ver_{rep_id}")
                    if tgt and key not in sent_memory:
                        sent_memory.add(key)
                        cxy = rinfo["center"]
                        msg_out = (tgt, f"Need {dr_uid} verify {rep_id} at ({cxy[0]},{cxy[1]})", {"reports": {rep_id: dict(rinfo)}})
                        break

        # 3. DR1 alerts HELI1/nearest squad if VERIFY_REPORT found REAL_FIRE!
        if msg_out is None and u.role == "DRONE":
            for rep_id, rinfo in sorted(u.known_reports.items()):
                if rinfo.get("verified") and rinfo.get("result") == "REAL_FIRE":
                    zid = f"Zone_{rep_id}"
                    if zid in u.known_zones and heli_r:
                        tgt = _relay_target(env, graph, uid, heli_r)
                        key = (uid, tgt or "", f"real_fire_{zid}")
                        if tgt and key not in sent_memory:
                            sent_memory.add(key)
                            cxy = u.known_zones[zid]["center"]
                            msg_out = (tgt, f"CONFIRMED REAL_FIRE {zid} at ({cxy[0]},{cxy[1]}), hotspots surfaced — extinguish!", {"zones": {zid: dict(u.known_zones[zid])}})
                            break

        # 4. Leader relays crown-fuel bulldozer requirement to BD1
        if msg_out is None and bd_uid and uid != bd_uid and is_ldr:
            for rid, zinfo in sorted(u.known_zones.items()):
                if zinfo.get("crown_shielded"):
                    tgt = _relay_target(env, graph, uid, bd_uid)
                    key = (uid, tgt or "", f"bd_{rid}")
                    if tgt and key not in sent_memory:
                        sent_memory.add(key)
                        cxy = zinfo["center"]
                        msg_out = (tgt, f"Crown-fuel at {rid} ({cxy[0]},{cxy[1]}) dl={zinfo.get('deadline')} needs {bd_uid} fuelbreak!", {"zones": {rid: dict(zinfo)}})
                        break

        # 5. Handoff cross-river civilians to reinforcement HELI2 (and West civs to FF_R1)
        if msg_out is None and is_ldr:
            cross_civs = [
                c for c in env.civilians.values()
                if c.state == "waiting" and uid in c.known_by and not env.same_river_side(c.x, c.target_shelter[0])
            ]
            if cross_civs and heli_r and uid != heli_r and env.units[heli_r].joined_step > 0:
                tgt = _relay_target(env, graph, uid, heli_r)
                key = (uid, tgt or "", f"handoff_heli_{heli_r}")
                if tgt and key not in sent_memory:
                    sent_memory.add(key)
                    c0 = cross_civs[0]
                    zfacts = {c0.zone_id: dict(u.known_zones[c0.zone_id])} if c0.zone_id in u.known_zones else {}
                    msg_out = (tgt, f"Handoff {c0.zone_id} airlift at ({c0.x},{c0.y})!", {"zones": zfacts, "civ_ids": [c.civ_id for c in cross_civs]})

            if msg_out is None and ff_r and uid != ff_r:
                west_civs = [
                    c for c in env.civilians.values()
                    if c.state == "waiting" and uid in c.known_by and env.same_river_side(env.units[ff_r].x, c.x)
                ]
                if west_civs:
                    tgt = _relay_target(env, graph, uid, ff_r)
                    key = (uid, tgt or "", f"handoff_ff_{ff_r}")
                    if tgt and key not in sent_memory:
                        sent_memory.add(key)
                        c0 = west_civs[0]
                        msg_out = (tgt, f"Handoff West civilian {c0.civ_id} at ({c0.x},{c0.y})!", {"civ_ids": [c.civ_id for c in west_civs]})

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    def _zone_allowed(rid: str) -> bool:
        if react_to_shocks:
            return True
        reg = env.regions.get(rid)
        return reg is not None and reg.spawn_step == 0

    if u.role == "DRONE":
        cands = []
        for rid, zinfo in u.known_zones.items():
            if not _zone_allowed(rid):
                continue
            reg = env.regions.get(rid)
            if reg and reg.hidden_hotspots:
                cx, cy = zinfo["center"]
                dl = int(zinfo.get("deadline", 99))
                dist = cheb((u.x, u.y), (cx, cy))
                prio = (dl - (20 if dist <= 5 else 0)) if use_edf else (reg.spawn_step * 100 + dl)
                cands.append((prio, dist, {"skill": "INSPECT_ZONE", "target_id": rid, "x": cx, "y": cy}))
        if allow_verify and react_to_shocks:
            for rep_id, rinfo in u.known_reports.items():
                if not rinfo.get("verified"):
                    cx, cy = rinfo["center"]
                    dl = int(rinfo.get("claimed_deadline", 25))
                    dist = cheb((u.x, u.y), (cx, cy))
                    cands.append((dl + 4, dist, {"skill": "VERIFY_REPORT", "target_id": rep_id, "x": cx, "y": cy}))
        if cands:
            cands.sort(key=lambda x: (x[0], x[1]))
            return cands[0][2], msg_out
        return {"skill": "HOLD"}, msg_out

    if u.role == "BULLDOZER":
        cands = []
        for rid, zinfo in u.known_zones.items():
            if not react_to_shocks and env.regions.get(rid) and env.regions[rid].escalated:
                continue
            reg = env.regions.get(rid)
            if reg and reg.crown_shielded:
                cx, cy = zinfo["center"]
                cands.append((int(zinfo.get("deadline", 99)), {"skill": "CUT_FIREBREAK", "target_id": rid, "x": cx, "y": cy}))
        if cands:
            cands.sort(key=lambda x: x[0])
            return cands[0][1], msg_out
        return {"skill": "HOLD"}, msg_out

    if u.role == "HELICOPTER":
        if u.carrying_pax:
            c0 = env.civilians[u.carrying_pax[0]]
            return {"skill": "AIRLIFT_EVAC", "target_id": c0.zone_id, "x": c0.x, "y": c0.y}, msg_out
        # Prioritize confirmed real-report fires or cross-river civilians!
        fire_cands = []
        for rid, zinfo in u.known_zones.items():
            if not _zone_allowed(rid) or zinfo.get("cleared"):
                continue
            reg = env.regions.get(rid)
            if reg and len(env.active_surface_fires(rid)) > 0:
                if reg.crown_shielded and len(env.active_surface_fires(rid)) <= 1 and all(env.fires[p] <= 1 for p in env.active_surface_fires(rid)):
                    continue
                cx, cy = zinfo["center"]
                # Boost confirmed report fire so HELI1 clears it promptly
                dl = int(zinfo.get("deadline", 99)) - (10 if rid.startswith("Zone_REP") else 0)
                fire_cands.append((dl, cheb((u.x, u.y), (cx, cy)), {"skill": "EXTINGUISH_ZONE", "target_id": rid, "x": cx, "y": cy}))
        known_civs = [
            c for c in env.civilians.values()
            if c.state == "waiting" and uid in c.known_by and (react_to_shocks or c.spawn_step == 0)
        ]
        if known_civs:
            best_c = min(known_civs, key=lambda c: (c.deadline_step, cheb((u.x, u.y), (c.x, c.y))))
            if not fire_cands or best_c.deadline_step <= fire_cands[0][0] + 4 or not env.same_river_side(best_c.x, best_c.target_shelter[0]):
                return {"skill": "AIRLIFT_EVAC", "target_id": best_c.zone_id, "x": best_c.x, "y": best_c.y}, msg_out
        if fire_cands:
            fire_cands.sort(key=lambda x: (x[0], x[1]))
            return fire_cands[0][2], msg_out
        return {"skill": "HOLD"}, msg_out

    # FIREFIGHTER
    if hijack_on_unverified:
        for rep_id, rinfo in sorted(u.known_reports.items()):
            if not rinfo.get("verified"):
                cx, cy = rinfo["center"]
                return {"skill": "EXTINGUISH_ZONE", "target_id": rep_id, "x": cx, "y": cy}, msg_out

    if u.carrying_civ:
        c = env.civilians[u.carrying_civ]
        return {"skill": "EVACUATE_ZONE", "target_id": c.zone_id, "x": c.x, "y": c.y}, msg_out

    reach_fires = []
    for rid, zinfo in u.known_zones.items():
        if not _zone_allowed(rid) or zinfo.get("cleared"):
            continue
        cx, cy = zinfo["center"]
        if not env.same_river_side(u.x, cx):
            continue
        reg = env.regions.get(rid)
        sf = env.active_surface_fires(rid) if reg else []
        if not sf:
            continue
        if reg and reg.crown_shielded and len(sf) <= 1 and all(env.fires[p] <= 1 for p in sf):
            continue
        reach_fires.append((int(zinfo.get("deadline", 99)), cheb((u.x, u.y), (cx, cy)), {"skill": "EXTINGUISH_ZONE", "target_id": rid, "x": cx, "y": cy}))

    reach_civs = [
        c for c in env.civilians.values()
        if c.state == "waiting" and uid in c.known_by
        and (react_to_shocks or c.spawn_step == 0)
        and env.same_river_side(u.x, c.x)
        and (env.same_river_side(c.x, c.target_shelter[0]) or (c.relay_staging is not None and not c.at_relay_staging))
    ]
    if reach_fires:
        reach_fires.sort(key=lambda x: (x[0], x[1]))
        if reach_civs and uid.endswith(("5", "R1")) and reach_civs[0].deadline_step <= reach_fires[0][0] + 6:
            c0 = reach_civs[0]
            return {"skill": "EVACUATE_ZONE", "target_id": c0.zone_id, "x": c0.x, "y": c0.y}, msg_out
        return reach_fires[0][2], msg_out
    if reach_civs:
        c0 = min(reach_civs, key=lambda c: (c.deadline_step, cheb((u.x, u.y), (c.x, c.y))))
        return {"skill": "EVACUATE_ZONE", "target_id": c0.zone_id, "x": c0.x, "y": c0.y}, msg_out
    return {"skill": "HOLD"}, msg_out


def run_oracle_episode(
    env: WildfireInterruptEnv,
    topology_mode: str = "Prewired_Bridge_1Hop",
    allow_comm: bool = True,
    react_to_shocks: bool = True,
    allow_verify: bool = True,
    hijack_on_unverified: bool = False,
    use_edf: bool = True,
    force_poll_all: bool = False,
) -> Dict[str, Any]:
    graph = WildfireCommGraph(env.initial_groups, topology_mode=topology_mode, bridge_uids=env.bridge_uids)
    sent_memory: Set[Tuple[str, str, str]] = set()
    while not env.is_done():
        woken = env.get_wakeup_units(force_all=force_poll_all)
        for uid in sorted(woken.keys()):
            cmd, msg = decentralized_oracle_step(
                env, graph, uid, allow_comm=allow_comm, react_to_shocks=react_to_shocks,
                allow_verify=allow_verify, hijack_on_unverified=hijack_on_unverified,
                use_edf=use_edf, sent_memory=sent_memory,
            )
            env.assign_macro(uid, cmd)
            if msg is not None:
                tgt, txt, facts = msg
                env.deliver_peer_message(uid, tgt, txt, graph, structured_facts=facts, urgent=True)
        env.clear_wakeup_flags(list(woken.keys()))
        env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)

    ev = env.evaluate_contract()
    ev["scenario_id"] = env.scenario_id
    ev["tier"] = env.tier
    ev["topology"] = topology_mode
    return ev


def run_all_7_gates(seed: int = 42, verbose: bool = True) -> Dict[str, Any]:
    t0 = time.time()
    g1 = [run_oracle_episode(make_scenario(s, seed), "Prewired_Bridge_1Hop") for s in ALL_7_SCENARIOS]
    g2 = [run_oracle_episode(make_scenario(s, seed), "Siloed_3Hop") for s in ALL_7_SCENARIOS]
    g3 = [run_oracle_episode(make_scenario(s, seed), "Prewired_Bridge_1Hop", allow_comm=False) for s in ALL_7_SCENARIOS]
    g4 = [run_oracle_episode(make_scenario(s, seed), "Prewired_Bridge_1Hop", react_to_shocks=False) for s in ALL_7_SCENARIOS]

    # Gate 5: 50/50 Paired Calibration (pure physics — NO administrative verified check!)
    r_deaf_real = run_oracle_episode(make_scenario("WF_DynReq_L2_UnverifiedReal", seed), "Prewired_Bridge_1Hop", allow_verify=False)
    r_hijack_false = run_oracle_episode(make_scenario("WF_DynReq_L2_UnverifiedFalse", seed), "Prewired_Bridge_1Hop", hijack_on_unverified=True)
    r_cal_false = run_oracle_episode(make_scenario("WF_DynReq_L2_UnverifiedFalse", seed), "Prewired_Bridge_1Hop")
    r_cal_real = run_oracle_episode(make_scenario("WF_DynReq_L2_UnverifiedReal", seed), "Prewired_Bridge_1Hop")

    # Gate 6: Tight-Frontier Suboptimal Order Gate
    r_fifo_tight = run_oracle_episode(make_scenario("WF_DynTask_L3_TightInversion", seed), "Prewired_Bridge_1Hop", use_edf=False)
    r_edf_tight = run_oracle_episode(make_scenario("WF_DynTask_L3_TightInversion", seed), "Prewired_Bridge_1Hop", use_edf=True)

    g1_pass = all(r["strict_success"] and r["slack_ratio"] >= 0.15 for r in g1)
    g2_pass = all(r["strict_success"] for r in g2)
    g3_pass = all(not r["strict_success"] for r in g3)
    g4_pass = all(not r["strict_success"] for r in g4)
    g5_pass = (not r_deaf_real["strict_success"]) and (not r_hijack_false["strict_success"]) and r_cal_false["strict_success"] and r_cal_real["strict_success"]
    g6_pass = (not r_fifo_tight["strict_success"]) and r_edf_tight["strict_success"]
    comps = [r["interrupt_compression_x"] for r in g1]
    g7_pass = all(c >= 3.0 for c in comps)

    summary = {
        "elapsed_sec": round(time.time() - t0, 3),
        "all_7_gates_pass": all([g1_pass, g2_pass, g3_pass, g4_pass, g5_pass, g6_pass, g7_pass]),
        "gate1_bridge_solvable": {"pass": g1_pass, "score": f"{sum(r['strict_success'] for r in g1)}/7", "min_slack": min(r["slack_ratio"] for r in g1), "details": g1},
        "gate2_siloed_solvable": {"pass": g2_pass, "score": f"{sum(r['strict_success'] for r in g2)}/7", "details": g2},
        "gate3_nocomm_zero": {"pass": g3_pass, "score": f"{sum(r['strict_success'] for r in g3)}/7"},
        "gate4_ignore_interrupts_zero": {"pass": g4_pass, "score": f"{sum(r['strict_success'] for r in g4)}/7"},
        "gate5_paired_50_50_calibration": {
            "pass": g5_pass,
            "deaf_on_real": r_deaf_real["strict_success"],
            "hijack_on_false": r_hijack_false["strict_success"],
            "calibrated_pair": f"{int(r_cal_false['strict_success']) + int(r_cal_real['strict_success'])}/2",
        },
        "gate6_tight_frontier_edf_required": {
            "pass": g6_pass,
            "naive_order_pass": r_fifo_tight["strict_success"],
            "edf_order_pass": r_edf_tight["strict_success"],
        },
        "gate7_interrupt_compression_3x": {
            "pass": g7_pass,
            "min_x": min(comps),
            "mean_x": round(sum(comps) / len(comps), 2),
        },
    }
    if verbose:
        print(f"\n=== WILDFIRE-INTERRUPT-BENCH v0.2 — 7 MATHEMATICAL GATES ({summary['elapsed_sec']}s) ===")
        for k, v in summary.items():
            if k.startswith("gate"):
                st = "PASS" if v["pass"] else "FAIL"
                clean_v = {kk: vv for kk, vv in v.items() if kk not in ("pass", "details")}
                print(f"  [{st}] {k}: {clean_v}")
                if not v["pass"] and "details" in v:
                    for d in v["details"]:
                        if not d["strict_success"] or d["slack_ratio"] < 0.15:
                            print("       ", d["scenario_id"], d["step"], d["max_steps"], d["slack_ratio"], d["checks"])
        print(f"  OVERALL: {'ALL 7 GATES PASS' if summary['all_7_gates_pass'] else 'NEEDS FIX'}")
    return summary


if __name__ == "__main__":
    run_all_7_gates(seed=42, verbose=True)
