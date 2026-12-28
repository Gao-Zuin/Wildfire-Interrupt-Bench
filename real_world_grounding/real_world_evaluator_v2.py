#!/usr/bin/env python3
"""3-Layer Evaluation & Physical Sanity Suite for Authentic Real-World Wildfire Benchmarks (v2).

Decouples physical feasibility from online if/else difficulty capping:
  - Layer 1 (`audit_physical_sanity`):
      Pure deterministic physical invariant checker (terrain passability, bank-matched
      bulldozers for crown fires, drone reachability, cross-river airlift feasibility,
      event timing bounds and initial aircraft placement). This is a necessary check,
      not a proof that all time windows can be met simultaneously.
  - Layer 2 (`compute_real_world_triage_score`):
      Weight timely civilian evacuation at 55% and priority-weighted fire containment
      at 45%, then subtract up to 15 points for diversion to false alarms. Spread
      is diagnostic only. Recompute using the exact same archived terminal inputs.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wildfire_bench.engine import RIVER, WATER, WildfireInterruptEnv, cheb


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


SCORE_VERSION = "ics209-triage-55-45-v1"


def triage_inputs(env: WildfireInterruptEnv, priority_map: Optional[Dict[str, float]] = None,
                  evaluation: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Serialize the unrounded sufficient statistics, before any display rounding."""
    weights = dict(getattr(env, "region_priority_weights", {}))
    weights.update(priority_map or {})
    ev = evaluation if evaluation is not None else env.evaluate_contract()
    regions = {}
    for rid, region in env.regions.items():
        default = 2.5 if "Breach" in rid else (3.0 if "WUI" in rid or "Town" in rid else 1.0)
        regions[rid] = dict(weight=float(weights.get(rid, default)),
                            deadline_step=region.deadline_step, cleared_step=region.cleared_step,
                            breached_deadline=region.breached_deadline)
    return {
        "version": SCORE_VERSION, "scenario_id": env.scenario_id, "seed": env.seed,
        "noise_level": getattr(env, "noise_level", "clean"),
        "civilians": {cid: dict(state=c.state, delivery_step=c.delivery_step, deadline_step=c.deadline_step)
                      for cid, c in env.civilians.items()},
        "regions": regions, "unit_count": len(env.units),
        "region_count": len(regions), "civilian_count": len(env.civilians),
        "diverted_steps": sum(u.diverted_to_false_alarm_steps for u in env.units.values()),
        "remaining_fire_cells": sum(intensity > 0 for intensity in env.fires.values()),
        "strict_success": ev["strict_success"], "progress": ev["progress"],
        "step": env.step_num, "max_steps": env.max_steps,
    }


def _nonnegative_step(value):
    if type(value) is not int or value < 0:
        raise ValueError("Expected a nonnegative integer count or step")
    return value


def _validate_inputs(state):
    if not isinstance(state, dict) or state.get("version") != SCORE_VERSION:
        raise ValueError("Missing or incompatible triage input version")
    for field in ("step", "max_steps", "unit_count", "remaining_fire_cells", "diverted_steps"):
        _nonnegative_step(state[field])
    if (state["step"] > state["max_steps"] or not isinstance(state["strict_success"], bool)
            or not 0 <= state["progress"] <= 1):
        raise ValueError("Invalid episode totals")
    if (len(state["regions"]) != _nonnegative_step(state["region_count"]) or
            len(state["civilians"]) != _nonnegative_step(state["civilian_count"])):
        raise ValueError("Missing or extra terminal records")
    for person in state["civilians"].values():
        if person["state"] not in ("waiting", "carried", "delivered", "lost"):
            raise ValueError("Invalid civilian state")
        _nonnegative_step(person["deadline_step"])
        if person["state"] == "delivered":
            if _nonnegative_step(person["delivery_step"]) > state["step"]:
                raise ValueError("Delivery after the recorded episode")
        elif person["delivery_step"] is not None:
            raise ValueError("Unexpected civilian delivery timestamp")
    for region in state["regions"].values():
        _nonnegative_step(region["deadline_step"])
        if region["cleared_step"] is not None and _nonnegative_step(region["cleared_step"]) > state["step"]:
            raise ValueError("Clearance after the recorded episode")


def score_triage_inputs(state: Dict[str, Any]) -> Dict[str, Any]:
    """The sole scorer for live, offline, and post-hoc historical evaluation."""
    _validate_inputs(state)
    civilians = state["civilians"]
    regions = state["regions"]
    on_time, life_credit = 0, 0.0
    for c in civilians.values():
        if c["state"] == "delivered":
            timely = c["delivery_step"] is not None and c["delivery_step"] <= c["deadline_step"]
            on_time += int(timely)
            life_credit += 1.0 if timely else 0.2
    evac_frac = life_credit / len(civilians) if civilians else 1.0
    lives_on_time = on_time / len(civilians) if civilians else 1.0

    wui_tot = wui_clr = wild_tot = wild_clr = 0
    total_weight = fire_credit = 0.0
    for region in regions.values():
        w = region["weight"]
        if type(w) not in (int, float) or not math.isfinite(w) or w <= 0 or not isinstance(region["breached_deadline"], bool):
            raise ValueError("Invalid region weight or breach flag")
        cleared = region["cleared_step"] is not None
        total_weight += w
        if w >= 2:
            wui_tot += 1
            wui_clr += int(cleared)
        else:
            wild_tot += 1
            wild_clr += int(cleared)
        if cleared:
            fire_credit += w * (0.40 if region["breached_deadline"] else 1.0)
    containment = fire_credit / total_weight if total_weight else 1.0
    remaining = state["remaining_fire_cells"]
    spread = max(0.0, 1.0 - remaining / max(16, len(regions) * 6))
    discipline = max(0.0, 1.0 - state["diverted_steps"] / max(8.0, state["unit_count"] * 1.5))
    penalty = min(15.0, 15.0 * (1.0 - discipline))
    score = max(0.0, 100.0 * (0.55 * evac_frac + 0.45 * containment) - penalty)
    return {
        "triage_score": round(score, 2),
        "evac_life_safety_pct": round(100.0 * evac_frac, 1),
        "lives_on_time_pct": round(100.0 * lives_on_time, 1),
        "wui_containment_pct": round(100.0 * containment, 1),
        "wui_cleared": f"{wui_clr}/{wui_tot}",
        "wilderness_cleared": f"{wild_clr}/{wild_tot}",
        "spread_control_pct": round(100.0 * spread, 1),
        "discipline_pct": round(100.0 * discipline, 1),
        "false_alarm_penalty": round(penalty, 2),
        "remaining_fire_cells": remaining,
        "strict_all_clear": state["strict_success"],
        "progress_pct": round(100.0 * state["progress"], 1),
        "steps_used": f"{state['step']}/{state['max_steps']}",
    }


def compute_real_world_triage_score(
    env: WildfireInterruptEnv, priority_map: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    return score_triage_inputs(triage_inputs(env, priority_map))


def historical_result_fields(env: WildfireInterruptEnv, evaluation: Dict[str, Any]) -> Dict[str, Any]:
    """Capture once, inside the owning episode. No process-global evaluation hook."""
    if env.axis != "RealWorld_ICS209_V2":
        return {}
    state = triage_inputs(env, evaluation=evaluation)
    return {"triage_inputs": state, "real_world_triage": score_triage_inputs(state),
            "noise_level": state["noise_level"], "timeline": env.compiled_timeline_log}
