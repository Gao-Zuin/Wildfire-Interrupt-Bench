#!/usr/bin/env python3
"""3-Layer Evaluation & Physical Sanity Suite for Authentic Real-World Wildfire Benchmarks (v2).

Decouples physical feasibility from online if/else difficulty capping:
  - Layer 1 (`audit_physical_sanity`):
      Pure deterministic physical invariant checker (terrain passability, bank-matched
      bulldozers for crown fires, drone reachability, cross-river airlift feasibility,
      event timing bounds, zero mid-carry heli grounding). Zero heuristic bias.
  - Layer 2 (`compute_real_world_triage_score`):
      Continuous real-world operational score (0..100) tailored to mega-fires where
      chronic resource scarcity forces WUI triage rather than toy 100%-extinguish binary cliffs:
        * 40% WUI Life Safety (timely/staged civilian evacuations)
        * 35% Priority-Weighted Containment (3.0x WUI populated zones vs 1.0x wilderness)
        * 15% Spread & Burned-Acreage Control (penalizes runaway fire growth)
        * 10% Resource Discipline (penalizes false-alarm diversions & idle neglect)
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wildfire_bench.engine import RIVER, STAGING, WATER, WildfireInterruptEnv, cheb


def _find_river_x(env: WildfireInterruptEnv) -> Optional[int]:
    mid_y = env.height // 2
    for x in range(env.width):
        if env.terrain[mid_y][x] == RIVER:
            return x
    return None


def _bank_of(x: int, river_x: Optional[int]) -> str:
    if river_x is None:
        return "all"
    return "west" if x < river_x else "east"


def audit_physical_sanity(env: WildfireInterruptEnv) -> Dict[str, Any]:
    """Layer 1: Pure physical legality & reachability audit (zero if/else heuristic assumptions)."""
    issues: List[str] = []
    river_x = _find_river_x(env)

    if env.step_num == 0 and env.axis == "RealWorld_ICS209_V2":
        # Bounds alone cannot detect clipping that silently merged distinct cells.
        if len({(u.x, u.y) for u in env.units.values()}) != len(env.units):
            issues.append("S0: Initial unit locations collide")
        if set(env.fires) != set(env.fire_region_map):
            issues.append("S0: Fire grid and region map differ")
        if len(env.fires) != getattr(env, "initial_fire_cells", len(env.fires)):
            issues.append("S0: Initial fire count changed during map transformation")
        mid = env.height // 2
        pad = next(([x, mid] for x, cell in enumerate(env.terrain[mid])
                    if cell == STAGING and x > 0 and env.terrain[mid][x-1] == RIVER), None)
        for c in env.civilians.values():
            if c.relay_staging is not None and list(c.relay_staging) != pad:
                issues.append(f"S0: Relay pad mismatch for {c.civ_id}")

    # S1: Bounds & passability for all initial and reinforcement units
    all_units_meta: List[Tuple[str, str, int, int, int]] = []  # (uid, role, x, y, join_step)
    for uid, u in env.units.items():
        all_units_meta.append((uid, u.role, u.x, u.y, 0))
        if not env.in_bounds(u.x, u.y):
            issues.append(f"S1: Unit {uid} out of bounds ({u.x},{u.y})")
        elif u.role in ("FIREFIGHTER", "BULLDOZER") and env.terrain[u.y][u.x] in (RIVER, WATER):
            issues.append(f"S1: Ground unit {uid} spawned on water/river ({u.x},{u.y})")

    offline_uids: Dict[str, int] = {}
    for ev in env.dynamic_events:
        if ev.trigger_step <= 0 or ev.trigger_step >= env.max_steps:
            issues.append(f"S7: Event {ev.event_id} trigger_step={ev.trigger_step} outside (0, {env.max_steps})")
        p = ev.payload or {}
        if ev.kind == "UNIT_OFFLINE":
            for uid in p.get("unit_ids", []):
                offline_uids[uid] = min(offline_uids.get(uid, 9999), ev.trigger_step)
        elif ev.kind == "REINFORCEMENT_JOIN":
            for us in p.get("units", []):
                ux, uy = int(us["x"]), int(us["y"])
                all_units_meta.append((us["unit_id"], us["role"], ux, uy, ev.trigger_step))
                if not env.in_bounds(ux, uy):
                    issues.append(f"S1: Reinforcement {us['unit_id']} out of bounds ({ux},{uy})")
                elif us["role"] in ("FIREFIGHTER", "BULLDOZER") and env.terrain[uy][ux] in (RIVER, WATER):
                    issues.append(f"S1: Ground reinforcement {us['unit_id']} on water ({ux},{uy})")

    # S2: Fires & hotspots validity
    for (fx, fy) in env.fires:
        if not env.in_bounds(fx, fy) or env.terrain[fy][fx] in (RIVER, WATER):
            issues.append(f"S2: Initial fire ({fx},{fy}) invalid/water")
    for rid, reg in env.regions.items():
        for (hx, hy) in reg.hidden_hotspots:
            if not env.in_bounds(hx, hy) or env.terrain[hy][hx] in (RIVER, WATER):
                issues.append(f"S2: Initial hotspot ({hx},{hy}) in {rid} invalid/water")

    # Track bank-level specialist availability
    dozer_banks = {_bank_of(x, river_x) for _, role, x, _, _ in all_units_meta if role == "BULLDOZER"}
    drone_exists = any(role == "DRONE" for _, role, _, _, _ in all_units_meta)
    surviving_helis = [
        (uid, jstep) for uid, role, _, _, jstep in all_units_meta
        if role == "HELICOPTER" and uid not in offline_uids
    ]

    # S3 & S4: Civilians validity & cross-river airlift reachability
    all_civs: List[Tuple[str, int, int, Tuple[int, int], int, int]] = [
        (cid, c.x, c.y, c.target_shelter, 0, c.deadline_step) for cid, c in env.civilians.items()
    ]
    for ev in env.dynamic_events:
        p = ev.payload or {}
        if ev.kind == "SPAWN_CIVS":
            for cs in p.get("civilians", []):
                dl = int(cs.get("deadline_step", env.max_steps))
                if dl > env.max_steps:
                    issues.append(f"S7: Civ {cs['id']} deadline {dl} > max_steps {env.max_steps}")
                all_civs.append((cs["id"], int(cs["x"]), int(cs["y"]), tuple(cs["target_shelter"]), ev.trigger_step, dl))
        elif ev.kind == "SPAWN_FIRE":
            dl = int(p.get("deadline_step", env.max_steps))
            if dl > env.max_steps:
                issues.append(f"S7: Spawned fire {p.get('region_id')} deadline {dl} > max_steps {env.max_steps}")
            for fx, fy, _ in p.get("cells", []):
                if not env.in_bounds(int(fx), int(fy)) or env.terrain[int(fy)][int(fx)] in (RIVER, WATER):
                    issues.append(f"S2: Spawned fire cell ({fx},{fy}) in {p.get('region_id')} invalid/water")
            if p.get("crown_shielded"):
                cx = int(p["center"][0])
                bk = _bank_of(cx, river_x)
                if bk not in dozer_banks:
                    issues.append(f"S5: Crown fire {p.get('region_id')} on {bk} bank has no bulldozer on that bank")
            if p.get("hidden_hotspots") and not drone_exists:
                issues.append(f"S6: Spawned hotspots in {p.get('region_id')} but zero drones exist")
        elif ev.kind == "WIND_SHIFT_ESCALATION":
            rid = p.get("region_id")
            if rid in env.regions and p.get("crown_shielded"):
                bk = _bank_of(env.regions[rid].center[0], river_x)
                if bk not in dozer_banks:
                    issues.append(f"S5: Escalated crown fire {rid} on {bk} bank has no bulldozer")

    for rid, reg in env.regions.items():
        if reg.crown_shielded and _bank_of(reg.center[0], river_x) not in dozer_banks:
            issues.append(f"S5: Initial crown fire {rid} has no bulldozer on its bank")
        if reg.hidden_hotspots and not drone_exists:
            issues.append(f"S6: Initial hotspots in {rid} but zero drones exist")

    for cid, cx, cy, sh, sp_t, dl in all_civs:
        if not env.in_bounds(cx, cy) or env.terrain[cy][cx] in (RIVER, WATER):
            issues.append(f"S3: Civilian {cid} on water/out-of-bounds ({cx},{cy})")
        if _bank_of(cx, river_x) != _bank_of(sh[0], river_x):
            # Needs a helicopter alive for enough steps before deadline!
            heli_ready = any(jstep <= dl - 3 for _, jstep in surviving_helis) or any(
                (uid in offline_uids and offline_uids[uid] >= sp_t + 8)
                for uid, role, _, _, _ in all_units_meta if role == "HELICOPTER"
            )
            if not heli_ready:
                issues.append(f"S4: Cross-river civilian {cid} (t={sp_t}..{dl}) has no available helicopter")

    # S8: Check early offline helicopter isn't adjacent to an initial civilian (mid-carry death trap)
    for uid, off_t in offline_uids.items():
        if uid in env.units and env.units[uid].role == "HELICOPTER" and off_t <= 5:
            u = env.units[uid]
            for cid, c in env.civilians.items():
                if cheb((u.x, u.y), (c.x, c.y)) <= off_t * 3:
                    issues.append(f"S8: Early-offline HELI {uid} (t={off_t}) starts too close to {cid} (risk of mid-carry disable)")

    return {
        "sanity_pass": len(issues) == 0,
        "n_issues": len(issues),
        "issues": issues,
        "map_size": f"{env.width}x{env.height}",
        "n_units": len(env.units),
        "n_initial_regions": len(env.regions),
        "n_dynamic_events": len(env.dynamic_events),
    }


def compute_real_world_triage_score(
    env: WildfireInterruptEnv,
    priority_map: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Layer 2: Concise, Zero-Bloat Operational Triage Scorer (0..100).

    High-discrimination, 2-axis + zero-based penalty formula (ZERO unearned base floor):
      Score = max(0, 100 * (0.55 * S_life + 0.45 * S_fire) - P_false)
        1. S_life (55%): Strict WUI Life Safety
             - Delivered on time: 1.00 | Delivered late: 0.20 | Undelivered/carried: 0.00
        2. S_fire (45%): Priority-Weighted Strict Full-Clear Containment (WUI 3.0x / Breach 2.0x / Wild 1.0x)
             - Cleared on time: 1.00 | Cleared late: 0.40 | Uncleared: 0.00 (no unearned partial/spread floor)
        3. P_false (0..15 pts): Zero-Based False-Alarm Diversion Penalty
             - 0 penalty when disciplined; deducts up to 15 pts when main units waste steps on unverified false alarms.
    """
    pmap: Dict[str, float] = dict(getattr(env, "region_priority_weights", {}) or {})
    if priority_map:
        pmap.update(priority_map)

    # 1. Strict WUI Life Safety (55%)
    n_civs = len(env.civilians)
    if n_civs == 0:
        evac_frac = 1.0
        lives_on_time = 1.0
    else:
        evac_pts = 0.0
        on_time_cnt = 0
        for c in env.civilians.values():
            if c.state == "delivered":
                if c.delivery_step is not None and c.delivery_step <= c.deadline_step:
                    evac_pts += 1.0
                    on_time_cnt += 1
                else:
                    evac_pts += 0.20
        evac_frac = evac_pts / n_civs
        lives_on_time = on_time_cnt / n_civs

    # 2. Priority-Weighted Strict Full-Clear Containment (45%)
    tot_w = 0.0
    got_w = 0.0
    wui_tot = 0
    wui_clr = 0
    wild_tot = 0
    wild_clr = 0
    for rid, reg in env.regions.items():
        if rid in pmap:
            w = float(pmap[rid])
        elif "WUI" in rid or "Town" in rid:
            w = 3.0
        elif "Breach" in rid:
            w = 2.0
        else:
            w = 1.0
        tot_w += w
        is_wui = w >= 2.0
        if is_wui:
            wui_tot += 1
        else:
            wild_tot += 1

        if reg.cleared_step is not None and not reg.breached_deadline:
            got_w += w * 1.0
            if is_wui:
                wui_clr += 1
            else:
                wild_clr += 1
        elif reg.cleared_step is not None:
            got_w += w * 0.40
            if is_wui:
                wui_clr += 1
            else:
                wild_clr += 1
    containment_frac = (got_w / tot_w) if tot_w > 0 else 1.0

    # Diagnostic spread metric (logged for analysis only; NOT added as unearned floor)
    rem_fire_cells = sum(1 for inten in env.fires.values() if inten > 0)
    baseline_fire_budget = max(16, len(env.regions) * 6)
    spread_frac = max(0.0, 1.0 - rem_fire_cells / float(baseline_fire_budget))

    # 3. Zero-Based False-Alarm Diversion Penalty (0..15 pts)
    div_steps = sum(u.diverted_to_false_alarm_steps for u in env.units.values())
    discipline_frac = max(0.0, 1.0 - div_steps / max(8.0, len(env.units) * 1.5))
    false_alarm_penalty = min(15.0, 15.0 * (1.0 - discipline_frac))

    triage_score = max(
        0.0,
        100.0 * (0.55 * evac_frac + 0.45 * containment_frac) - false_alarm_penalty,
    )
    ev = env.evaluate_contract()
    return {
        "triage_score": round(triage_score, 2),
        "evac_life_safety_pct": round(100.0 * evac_frac, 1),
        "lives_on_time_pct": round(100.0 * lives_on_time, 1),
        "wui_containment_pct": round(100.0 * containment_frac, 1),
        "wui_cleared": f"{wui_clr}/{wui_tot}",
        "wilderness_cleared": f"{wild_clr}/{wild_tot}",
        "spread_control_pct": round(100.0 * spread_frac, 1),
        "discipline_pct": round(100.0 * discipline_frac, 1),
        "false_alarm_penalty": round(false_alarm_penalty, 2),
        "remaining_fire_cells": rem_fire_cells,
        "strict_all_clear": bool(ev.get("strict_success")),
        "progress_pct": round(100.0 * float(ev.get("progress", 0.0)), 1),
        "steps_used": f"{env.step_num}/{env.max_steps}",
    }
