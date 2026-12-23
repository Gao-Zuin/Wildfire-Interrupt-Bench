#!/usr/bin/env python3
"""Quantitatively Audit All 34 Existing Benchmark Scenarios (P1 20 + P2 14) Against Distilled Real-World Priors.

Outputs:
  real_world_grounding/existing_scenarios_audit.json
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wildfire_bench.scenarios import ALL_20_SCENARIOS, make_scenario as make_p1
from coopetition_bench.scenarios import ALL_14_SCENARIOS, make_scenario as make_p2

OUT_PATH = Path(__file__).resolve().parent / "existing_scenarios_audit.json"


def audit_p1() -> Dict[str, Any]:
    rows = []
    ev_kinds = Counter()
    rel_ev_times: List[float] = []
    crown_scens = 0
    hotspot_scens = 0
    evac_scens = 0
    river_scens = 0
    blackout_scens = 0
    decoy_scens = 0
    heli_ratios: List[float] = []
    dozer_ratios: List[float] = []
    squad_counts: List[int] = []
    unit_counts: List[int] = []
    containment_setback_scens = 0

    for sid in ALL_20_SCENARIOS:
        env = make_p1(sid, seed=42)
        roles = Counter(u.role for u in env.units.values())
        n_u = len(env.units)
        unit_counts.append(n_u)
        squad_counts.append(len(env.initial_groups))
        heli_ratios.append(roles["HELICOPTER"] / max(1, n_u))
        dozer_ratios.append(roles["BULLDOZER"] / max(1, n_u))

        has_crown = any(r.crown_shielded for r in env.regions.values()) or any(
            ev.kind == "WIND_SHIFT_ESCALATION" or ev.payload.get("crown_shielded") for ev in env.dynamic_events
        )
        has_hs = any(r.hidden_hotspots for r in env.regions.values()) or any(
            ev.payload.get("hidden_hotspots") for ev in env.dynamic_events
        )
        has_evac = bool(env.civilians) or any(ev.kind == "SPAWN_CIVS" for ev in env.dynamic_events)
        has_river = any(any(cell == 2 for cell in row) for row in env.terrain)  # RIVER=2? Check dynamically below
        has_river = any(u.x > 25 for u in env.units.values()) or any(r.center[0] > 25 for r in env.regions.values())
        has_blackout = any(ev.kind == "UNIT_OFFLINE" for ev in env.dynamic_events)
        has_decoy = any(ev.kind == "UNVERIFIED_REPORT" for ev in env.dynamic_events)
        has_setback = any(ev.kind in ("CONTAINMENT_BREACH", "REIGNITION", "AIRSPACE_TFR") for ev in env.dynamic_events)

        crown_scens += int(has_crown)
        hotspot_scens += int(has_hs)
        evac_scens += int(has_evac)
        river_scens += int(has_river)
        blackout_scens += int(has_blackout)
        decoy_scens += int(has_decoy)
        containment_setback_scens += int(has_setback)

        ev_list = []
        for ev in env.dynamic_events:
            ev_kinds[ev.kind] += 1
            rel_t = ev.trigger_step / max(1, env.max_steps)
            rel_ev_times.append(rel_t)
            ev_list.append({"kind": ev.kind, "step": ev.trigger_step, "rel_t": round(rel_t, 3)})

        rows.append({
            "scenario_id": sid,
            "units": n_u,
            "squads": len(env.initial_groups),
            "roles": dict(roles),
            "max_steps": env.max_steps,
            "n_events": len(env.dynamic_events),
            "events": ev_list,
            "has_crown": has_crown,
            "has_hotspots": has_hs,
            "has_evac": has_evac,
            "has_river": has_river,
            "has_blackout": has_blackout,
            "has_decoy": has_decoy,
        })

    return {
        "n_scenarios": len(ALL_20_SCENARIOS),
        "unit_count_range": [min(unit_counts), max(unit_counts)],
        "squad_count_range": [min(squad_counts), max(squad_counts)],
        "mean_heli_share_pct": round(100.0 * sum(heli_ratios) / len(heli_ratios), 1),
        "mean_dozer_share_pct": round(100.0 * sum(dozer_ratios) / len(dozer_ratios), 1),
        "feature_coverage_pct": {
            "crown_shielded_or_wind": round(100.0 * crown_scens / len(ALL_20_SCENARIOS), 1),
            "subsurface_hotspots": round(100.0 * hotspot_scens / len(ALL_20_SCENARIOS), 1),
            "civilian_evacuation": round(100.0 * evac_scens / len(ALL_20_SCENARIOS), 1),
            "river_access_barrier": round(100.0 * river_scens / len(ALL_20_SCENARIOS), 1),
            "comm_or_unit_blackout": round(100.0 * blackout_scens / len(ALL_20_SCENARIOS), 1),
            "unverified_decoy_report": round(100.0 * decoy_scens / len(ALL_20_SCENARIOS), 1),
            "containment_breach_or_airspace_tfr": round(100.0 * containment_setback_scens / len(ALL_20_SCENARIOS), 1),
        },
        "event_kind_counts": dict(ev_kinds.most_common()),
        "normalized_event_trigger_time": {
            "mean": round(sum(rel_ev_times) / max(1, len(rel_ev_times)), 3),
            "min": round(min(rel_ev_times), 3),
            "max": round(max(rel_ev_times), 3),
            "pct_after_midgame_0_40": round(100.0 * sum(1 for x in rel_ev_times if x >= 0.40) / max(1, len(rel_ev_times)), 1),
        },
        "scenarios": rows,
    }


def audit_p2() -> Dict[str, Any]:
    rows = []
    fleet_counts = Counter()
    n_secret_scens = 0
    n_lemon_scens = 0
    n_bargain_scens = 0
    n_multi_wave_secret = 0
    contract_kinds = Counter()
    cargo_types = Counter()
    max_steps_list = []

    for sid in ALL_14_SCENARIOS:
        env = make_p2(sid, seed=42)
        fleets = sorted({u.fleet_id for u in env.units.values()})
        fleet_counts[f"{len(fleets)}_fleets"] += 1
        max_steps_list.append(env.max_steps)

        all_c = list(env.contracts.values())
        sec_ev = [e for e in env.dynamic_events if e.kind == "SPAWN_CONTRACT"]
        n_sec = sum(1 for c in all_c if c.is_private_intel_spot) + sum(
            1 for e in sec_ev if (e.payload.get("contract") or {}).get("is_private_intel_spot")
        )
        n_lem = sum(1 for c in all_c if c.is_lemon) + sum(
            1 for e in sec_ev if (e.payload.get("contract") or {}).get("is_lemon")
        )
        has_cross = (
            any(c.cargo_class != "STANDARD" for c in all_c)
            or any(e.kind == "LICENSE_UPGRADE" for e in env.dynamic_events)
        )
        for c in all_c:
            contract_kinds[c.kind] += 1
            cargo_types[c.cargo_class] += 1

        n_secret_scens += int(n_sec > 0)
        n_lemon_scens += int(n_lem > 0)
        n_bargain_scens += int(has_cross)
        n_multi_wave_secret += int(n_sec >= 2)

        rows.append({
            "scenario_id": sid,
            "n_fleets": len(fleets),
            "n_units": len(env.units),
            "max_steps": env.max_steps,
            "initial_contracts": len(all_c),
            "dynamic_events": len(env.dynamic_events),
            "secret_spots": n_sec,
            "toxic_lemons": n_lem,
            "has_cross_license_bargain": has_cross,
        })

    return {
        "n_scenarios": len(ALL_14_SCENARIOS),
        "fleet_count_distribution": dict(fleet_counts),
        "max_steps_range": [min(max_steps_list), max(max_steps_list)],
        "feature_coverage_pct": {
            "has_secret_spot_leak_risk": round(100.0 * n_secret_scens / len(ALL_14_SCENARIOS), 1),
            "has_multi_wave_secrets_2plus": round(100.0 * n_multi_wave_secret / len(ALL_14_SCENARIOS), 1),
            "has_toxic_lemon_deception": round(100.0 * n_lemon_scens / len(ALL_14_SCENARIOS), 1),
            "has_cross_license_bargain": round(100.0 * n_bargain_scens / len(ALL_14_SCENARIOS), 1),
        },
        "initial_contract_kinds": dict(contract_kinds),
        "initial_cargo_types": dict(cargo_types),
        "scenarios": rows,
    }


def main() -> None:
    out = {"pillar1": audit_p1(), "pillar2": audit_p2()}
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved audit -> {OUT_PATH}")
    print("\n--- P1 Summary ---")
    p1 = {k: v for k, v in out["pillar1"].items() if k != "scenarios"}
    print(json.dumps(p1, indent=2))
    print("\n--- P2 Summary ---")
    p2 = {k: v for k, v in out["pillar2"].items() if k != "scenarios"}
    print(json.dumps(p2, indent=2))


if __name__ == "__main__":
    main()
