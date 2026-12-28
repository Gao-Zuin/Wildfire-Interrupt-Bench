#!/usr/bin/env python3
"""Reproducible offline comparison of historical scenarios and an omniscient witness.

Executes 100% physically legal actions inside `WildfireInterruptEnv.step_world()` using
omniscient lookahead over the full future event calendar (`env.dynamic_events`) and
WUI priority weights (`env.region_priority_weights`):
  - Priority-weighted EDF scheduling (WUI 3.0x & Breaches 2.5x preempt Wilderness 1.0x)
  - Proactive lookahead pre-positioning of scarce bulldozers, drones & firefighters toward
    imminent future containment breaches BEFORE they ignite
  - Coordinated east-bank ground-to-air relay staging during scarce aviation & smoke inversions
  - Safe mid-carry avoidance prior to scheduled `UNIT_OFFLINE` smoke-inversion grounding

Compares side-by-side against:
  1. `Naive_Online_IfElse_Bot` (`Oracle_Bridge_1Hop` existing rule)
  2. `NoComm_Isolated_Bot` (`allow_comm=False`)
  3. `IgnoreInterrupts_Bot` (`react_to_shocks=False`)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wildfire_bench.topology import WildfireCommGraph
from wildfire_bench.engine import RIVER, UNIT_SPECS, WildfireInterruptEnv, cheb
from wildfire_bench.oracle_and_gates import run_oracle_episode
from real_world_grounding.real_world_evaluator_v2 import (
    audit_physical_sanity,
    compute_real_world_triage_score,
    triage_inputs,
    score_triage_inputs,
)


def _find_river_x(env: WildfireInterruptEnv) -> Optional[int]:
    mid_y = env.height // 2
    for x in range(env.width):
        if env.terrain[mid_y][x] == RIVER:
            return x
    return None


def _bank(x: int, river_x: Optional[int]) -> str:
    if river_x is None:
        return "all"
    return "west" if x < river_x else "east"


def _cmd(env: WildfireInterruptEnv, uid: str, skill: str, x: int, y: int) -> None:
    u = env.units[uid]
    m = u.active_macro
    if m is not None and m.status == "ACTIVE" and m.skill == skill and m.x == int(x) and m.y == int(y):
        return
    env.assign_macro(uid, {"skill": skill, "x": int(x), "y": int(y)})


def run_offline_omniscient_witness(env: WildfireInterruptEnv) -> Dict[str, Any]:
    """Run a 100% physically legal, replayable Offline Omniscient Witness inside `WildfireInterruptEnv`."""
    graph = WildfireCommGraph(env.initial_groups, topology_mode="Oracle_Bridge_1Hop", bridge_uids=env.bridge_uids)
    river_x = _find_river_x(env)
    pmap: Dict[str, float] = dict(getattr(env, "region_priority_weights", {}) or {})

    # Pre-index omniscient future event schedule (pure lookahead — execution remains 100% legal physics!)
    offline_schedule: Dict[str, int] = {}
    future_fires: List[Tuple[int, str, Tuple[int, int], bool, bool]] = []  # (t, rid, xy, crown, hs)
    for ev in env.dynamic_events:
        p = ev.payload or {}
        if ev.kind == "UNIT_OFFLINE":
            for uid in p.get("unit_ids", []):
                offline_schedule[uid] = min(offline_schedule.get(uid, 9999), ev.trigger_step)
        elif ev.kind == "SPAWN_FIRE":
            c = p.get("center", [env.width // 2, env.height // 2])
            future_fires.append((
                ev.trigger_step, str(p.get("region_id", "")), (int(c[0]), int(c[1])),
                bool(p.get("crown_shielded")), bool(p.get("hidden_hotspots")),
            ))
        elif ev.kind == "WIND_SHIFT_ESCALATION":
            rid = str(p.get("region_id", ""))
            if rid in env.regions:
                future_fires.append((
                    ev.trigger_step, rid, env.regions[rid].center,
                    bool(p.get("crown_shielded")), False,
                ))

    def _reg_priority(rid: str) -> float:
        return float(pmap.get(rid, 2.5 if ("WUI" in rid or "Breach" in rid) else 1.0))

    def _active_fire_xy(rid: str) -> Optional[Tuple[int, int]]:
        reg = env.regions[rid]
        pts = [pos for pos, r in env.fire_region_map.items() if r == rid and env.fires.get(pos, 0) > 0]
        return pts[0] if pts else reg.center

    witness_actions_count = 0

    while env.step_num < env.max_steps and not env.is_done():
        t = env.step_num
        active_uids = sorted(env.active_uids())

        # Classify active regions
        open_regions = [
            rid for rid, reg in env.regions.items()
            if reg.cleared_step is None and (
                any(env.fires.get(pos, 0) > 0 for pos, r in env.fire_region_map.items() if r == rid)
                or len(reg.hidden_hotspots) > 0
            )
        ]

        # Priority-weighted EDF key: lower score = higher urgency!
        def _urgency_key(rid: str) -> Tuple[float, int]:
            reg = env.regions[rid]
            rem_t = max(1, reg.deadline_step - t)
            w = _reg_priority(rid)
            return (rem_t / w, reg.deadline_step)

        # 1. Assign DRONES: sweep hidden hotspots strictly by priority-weighted EDF, then pre-position for future hotspot breaches!
        hs_regions = sorted([rid for rid in open_regions if len(env.regions[rid].hidden_hotspots) > 0], key=_urgency_key)
        claimed_hs: Set[str] = set()
        for uid in active_uids:
            u = env.units[uid]
            if u.role != "DRONE":
                continue
            target_xy = None
            for rid in hs_regions:
                if rid not in claimed_hs:
                    claimed_hs.add(rid)
                    target_xy = env.regions[rid].hidden_hotspots[0]
                    break
            if target_xy is None:
                # Omniscient pre-positioning toward imminent future hotspot fire!
                upcoming_hs = [
                    (ft, fxy) for ft, frid, fxy, _, fhs in future_fires
                    if ft > t and fhs
                ]
                if upcoming_hs:
                    upcoming_hs.sort(key=lambda z: z[0])
                    target_xy = upcoming_hs[0][1]
            if target_xy is not None:
                _cmd(env, uid, "INSPECT_ZONE", target_xy[0], target_xy[1])
                witness_actions_count += 1
            else:
                _cmd(env, uid, "HOLD", u.x, u.y)

        # 2. Assign BULLDOZERS (1 per bank): cut crown fires strictly by WUI priority-weighted EDF, then pre-position!
        crown_regions = sorted(
            [rid for rid in open_regions if env.regions[rid].crown_shielded and env.regions[rid].bulldozer_cuts_count < env.regions[rid].bulldozer_required_cuts],
            key=_urgency_key,
        )
        claimed_crown: Set[str] = set()
        for uid in active_uids:
            u = env.units[uid]
            if u.role != "BULLDOZER":
                continue
            ubank = _bank(u.x, river_x)
            target_xy = None
            for rid in crown_regions:
                if rid in claimed_crown:
                    continue
                rc = env.regions[rid].center
                if _bank(rc[0], river_x) == ubank:
                    claimed_crown.add(rid)
                    target_xy = rc
                    break
            if target_xy is None:
                # Omniscient pre-positioning toward next scheduled crown fire on THIS bank!
                upcoming_cr = [
                    (ft, fxy) for ft, frid, fxy, fcr, _ in future_fires
                    if ft > t and fcr and _bank(fxy[0], river_x) == ubank
                ]
                if upcoming_cr:
                    upcoming_cr.sort(key=lambda z: z[0])
                    target_xy = upcoming_cr[0][1]
            if target_xy is not None:
                _cmd(env, uid, "CUT_FIREBREAK", target_xy[0], target_xy[1])
                witness_actions_count += 1
            else:
                _cmd(env, uid, "HOLD", u.x, u.y)

        # 3. Assign HELICOPTERS: true EDF over east-bank civilians + carry_cap=2 batching + safe UNIT_OFFLINE + pre-staging!
        waiting_civs = [c for c in env.civilians.values() if c.state == "waiting"]
        east_waiting = sorted(
            [c for c in waiting_civs if _bank(c.x, river_x) != _bank(c.target_shelter[0], river_x)],
            key=lambda c: (c.deadline_step, 0 if c.at_relay_staging else 1),
        )
        east_being_staged = [
            c for c in env.civilians.values()
            if c.state == "carried" and _bank(c.x, river_x) != _bank(c.target_shelter[0], river_x)
            and c.carrier_id and env.units.get(c.carrier_id) and env.units[c.carrier_id].role == "FIREFIGHTER"
        ]
        claimed_civs: Set[str] = set()
        for uid in active_uids:
            u = env.units[uid]
            if u.role != "HELICOPTER":
                continue
            off_t = offline_schedule.get(uid, 9999)
            carried_list = ([u.carrying_civ] if u.carrying_civ else []) + list(u.carrying_pax)
            cap = UNIT_SPECS["HELICOPTER"].get("carry_cap", 2)
            # If carrying 1 pax and another east civ is very close & safe before deadline/offline, batch-pick it!
            if 0 < len(carried_list) < cap:
                min_dl = min(env.civilians[cid0].deadline_step for cid0 in carried_list)
                near_second = [
                    c for c in east_waiting
                    if c.civ_id not in claimed_civs
                    and cheb((u.x, u.y), (c.x, c.y)) <= 12
                    and t + (cheb((u.x, u.y), (c.x, c.y)) + cheb((c.x, c.y), c.target_shelter)) // 3 + 2 <= min(min_dl, off_t - 1)
                ]
                if near_second:
                    c2 = near_second[0]
                    claimed_civs.add(c2.civ_id)
                    _cmd(env, uid, "AIRLIFT_EVAC", c2.x, c2.y)
                    witness_actions_count += 1
                    continue
            if carried_list:
                sh = env.civilians[carried_list[0]].target_shelter
                _cmd(env, uid, "AIRLIFT_EVAC", sh[0], sh[1])
                witness_actions_count += 1
                continue
            picked = None
            for c in east_waiting:
                if c.civ_id in claimed_civs:
                    continue
                est_steps = (cheb((u.x, u.y), (c.x, c.y)) + cheb((c.x, c.y), c.target_shelter) + 2) // 3
                if t + est_steps <= off_t:
                    picked = c
                    claimed_civs.add(c.civ_id)
                    break
            if picked is not None:
                _cmd(env, uid, "AIRLIFT_EVAC", picked.x, picked.y)
                witness_actions_count += 1
            elif east_being_staged and t + 6 < off_t:
                # Hover/pre-stage at riverbank staging pad to instantly airlift incoming escorted civilian!
                st_xy = east_being_staged[0].relay_staging or (east_being_staged[0].x, east_being_staged[0].y)
                _cmd(env, uid, "MOVE_TO", st_xy[0], st_xy[1])
                witness_actions_count += 1
            else:
                # Assist highest-priority unshielded fire (water drop!)
                unsh = sorted(
                    [rid for rid in open_regions if not (env.regions[rid].crown_shielded and env.regions[rid].bulldozer_cuts_count < env.regions[rid].bulldozer_required_cuts)],
                    key=_urgency_key,
                )
                if unsh:
                    fxy = _active_fire_xy(unsh[0])
                    _cmd(env, uid, "EXTINGUISH_ZONE", fxy[0], fxy[1])
                    witness_actions_count += 1
                else:
                    _cmd(env, uid, "HOLD", u.x, u.y)

        # 4. Assign FIREFIGHTERS:
        #    (a) Deliver already-carried civilian
        #    (b) Escort waiting west-bank civs directly to shelter & east-bank civs to riverbank relay_staging!
        #    (c) Dynamically pool remaining firefighters onto highest-priority unshielded (or soon-unshielded) fires on their bank!
        escort_assigned: Set[str] = set()
        ff_uids = [uid for uid in active_uids if env.units[uid].role == "FIREFIGHTER"]
        busy_ffs: Set[str] = set()

        # (a) Carried civilians
        for uid in ff_uids:
            u = env.units[uid]
            if u.carrying_civ:
                c = env.civilians[u.carrying_civ]
                dest = c.relay_staging if (_bank(u.x, river_x) != _bank(c.target_shelter[0], river_x) and c.relay_staging) else c.target_shelter
                _cmd(env, uid, "EVACUATE_ZONE", dest[0], dest[1])
                busy_ffs.add(uid)
                witness_actions_count += 1

        # (b) Waiting civilians needing ground evac or east-bank staging relay
        for c in sorted(waiting_civs, key=lambda z: z.deadline_step):
            if c.civ_id in claimed_civs or c.at_relay_staging:
                continue
            cbank = _bank(c.x, river_x)
            # Only assign ground escort if west-bank OR east-bank far from staging pad
            if cbank == _bank(c.target_shelter[0], river_x) or (c.relay_staging and cheb((c.x, c.y), c.relay_staging) > 2):
                cands = [uid for uid in ff_uids if uid not in busy_ffs and _bank(env.units[uid].x, river_x) == cbank]
                if cands:
                    best_ff = min(cands, key=lambda uid: cheb((env.units[uid].x, env.units[uid].y), (c.x, c.y)))
                    _cmd(env, best_ff, "EVACUATE_ZONE", c.x, c.y)
                    busy_ffs.add(best_ff)
                    escort_assigned.add(c.civ_id)
                    witness_actions_count += 1

        # (c) Dynamic cross-front suppression pooling (strictly priority-weighted EDF on same bank!)
        for uid in ff_uids:
            if uid in busy_ffs:
                continue
            u = env.units[uid]
            ubank = _bank(u.x, river_x)
            bank_regs = [
                rid for rid in open_regions
                if _bank(env.regions[rid].center[0], river_x) == ubank
                and any(env.fires.get(pos, 0) > 0 for pos, r in env.fire_region_map.items() if r == rid)
            ]
            # Prefer unshielded fires first, weighted by WUI priority & distance
            if bank_regs:
                def _ff_score(rid: str) -> Tuple[int, float]:
                    reg = env.regions[rid]
                    shielded = 1 if (reg.crown_shielded and reg.bulldozer_cuts_count < reg.bulldozer_required_cuts) else 0
                    dist = cheb((u.x, u.y), reg.center)
                    urg = max(1, reg.deadline_step - t) / _reg_priority(rid)
                    return (shielded, urg + 0.35 * dist)
                best_rid = min(bank_regs, key=_ff_score)
                fxy = _active_fire_xy(best_rid)
                _cmd(env, uid, "EXTINGUISH_ZONE", fxy[0], fxy[1])
                witness_actions_count += 1
            else:
                # Omniscient pre-positioning toward imminent future breach on THIS bank!
                upcoming = [(ft, fxy) for ft, _, fxy, _, _ in future_fires if ft > t and _bank(fxy[0], river_x) == ubank]
                if upcoming:
                    upcoming.sort(key=lambda z: z[0])
                    _cmd(env, uid, "MOVE_TO", upcoming[0][1][0], upcoming[0][1][1])
                    witness_actions_count += 1
                else:
                    _cmd(env, uid, "HOLD", u.x, u.y)

        env.clear_wakeup_flags(active_uids)
        env.step_world(graph, woken_count=0, wakeup_reasons={})

    triage = compute_real_world_triage_score(env)
    return {
        "policy": "Offline_Omniscient_Witness",
        "witness_actions": witness_actions_count,
        **triage,
    }


def evaluate_all_12_authentic_fires(seed: int = 42) -> List[Dict[str, Any]]:
    from real_world_grounding.ics209_stream_compiler import (
        ICONIC_12_HISTORICAL_FIRES,
        AuthenticICS209CompilerV2,
    )

    comp = AuthenticICS209CompilerV2()
    comp.preload(ICONIC_12_HISTORICAL_FIRES)
    rows: List[Dict[str, Any]] = []

    for iid in ICONIC_12_HISTORICAL_FIRES:
        e_san = comp.compile_to_env(iid, seed=seed)
        aud = audit_physical_sanity(e_san)

        # 1. Offline Omniscient Witness
        e_wit = comp.compile_to_env(iid, seed=seed)
        r_wit = run_offline_omniscient_witness(e_wit)

        # 2. Run the original reference rule.
        e_rule = comp.compile_to_env(iid, seed=seed)
        run_oracle_episode(e_rule, "Oracle_Bridge_1Hop")
        r_rule = compute_real_world_triage_score(e_rule)

        # 3. NoComm Isolated Bot
        e_nc = comp.compile_to_env(iid, seed=seed)
        run_oracle_episode(e_nc, "Oracle_Bridge_1Hop", allow_comm=False)
        r_nc = compute_real_world_triage_score(e_nc)

        # 4. Ignore Interrupts Bot
        e_ig = comp.compile_to_env(iid, seed=seed)
        run_oracle_episode(e_ig, "Oracle_Bridge_1Hop", react_to_shocks=False)
        r_ig = compute_real_world_triage_score(e_ig)

        gap = round(r_wit["triage_score"] - r_rule["triage_score"], 2)
        entry = {
            "incident_id": iid, "seed": seed, "noise_level": "clean",
            "triage_inputs": {name: triage_inputs(world) for name, world in (
                ("witness", e_wit), ("naive_ifelse_bot", e_rule), ("nocomm_bot", e_nc), ("ignint_bot", e_ig)
            )},
            "scenario_id": e_san.scenario_id,
            "scale_tier": e_san.tier,
            "map_size": f"{e_san.width}x{e_san.height}",
            "n_units": len(e_san.units),
            "n_fronts": len(e_san.regions),
            "horizon": e_san.max_steps,
            "n_events": len(e_san.dynamic_events),
            "initial_fire_cells": len(e_san.fires),
            "provenance": e_san.real_data_provenance,
            "timeline": e_san.compiled_timeline_log,
            "sanity_pass": aud["sanity_pass"],
            "sanity_issues": aud["issues"],
            "witness": r_wit,
            "naive_ifelse_bot": r_rule,
            "nocomm_bot": r_nc,
            "ignint_bot": r_ig,
            "witness_minus_rule": gap, "anti_heuristic_gap": gap,
        }
        for name, inputs in entry["triage_inputs"].items():
            exact = score_triage_inputs(json.loads(json.dumps(inputs, allow_nan=False)))
            if any(entry[name][key] != value for key, value in exact.items()):
                raise ValueError(f"Score round-trip mismatch for {iid}, {name}")
        rows.append(entry)
        print(
            f"[{'SANE' if aud['sanity_pass'] else 'BUG '}] {e_san.scenario_id:42s} | {e_san.width:2d}x{e_san.height:2d} {len(e_san.units):2d}u | "
            f"Witness={r_wit['triage_score']:5.1f} (SR={str(r_wit['strict_all_clear']):5s}, Lives={r_wit['lives_on_time_pct']:4.0f}%, WUI={r_wit['wui_cleared']}) | "
            f"IfElse={r_rule['triage_score']:5.1f} (SR={str(r_rule['strict_all_clear']):5s}) | "
            f"NoComm={r_nc['triage_score']:5.1f} | IgnInt={r_ig['triage_score']:5.1f} | "
            f"Δ(Wit-IfElse)={gap:+5.1f}"
        )
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", type=Path, help="Destination for a new, offline verification file")
    args = ap.parse_args()
    out_p = args.out or ROOT / "runs" / "v2_offline" / f"verification_s{args.seed}.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    rows = evaluate_all_12_authentic_fires(seed=args.seed)
    out_p.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    n_sane = sum(1 for r in rows if r["sanity_pass"])
    mean_wit = sum(r["witness"]["triage_score"] for r in rows) / len(rows)
    mean_rule = sum(r["naive_ifelse_bot"]["triage_score"] for r in rows) / len(rows)
    mean_nc = sum(r["nocomm_bot"]["triage_score"] for r in rows) / len(rows)
    mean_ig = sum(r["ignint_bot"]["triage_score"] for r in rows) / len(rows)
    rule_sr = sum(1 for r in rows if r["naive_ifelse_bot"]["strict_all_clear"])
    wit_sr = sum(1 for r in rows if r["witness"]["strict_all_clear"])

    print(f"\n=== 3-LAYER VERIFICATION SUMMARY (12 REAL HISTORICAL FIRES, 48x48 -> 96x96) ===")
    print(f"  Layer 1 Pure Physical Sanity : {n_sane}/{len(rows)} PASS")
    print(f"  Layer 3 Offline Witness Mean : {mean_wit:.1f}/100 (Strict All-Clear={wit_sr}/{len(rows)})")
    print(f"  Reference rule mean   : {mean_rule:.1f}/100 (Strict All-Clear={rule_sr}/{len(rows)})")
    print(f"  NoComm Isolated Bot Mean     : {mean_nc:.1f}/100")
    print(f"  Ignore Interrupts Bot Mean   : {mean_ig:.1f}/100")
    print(f"  Witness minus rule           : {mean_wit - mean_rule:+.1f} pts")
    print(f"Saved full report -> {out_p}")
    sys.exit(0 if n_sane == len(rows) else 1)
