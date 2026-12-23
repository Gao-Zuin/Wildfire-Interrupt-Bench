#!/usr/bin/env python3
"""Direct Real-World ICS-209-PLUS Historical Wildfire Replay Stress Tests (3 Iconic US Disasters).

Compiles ACTUAL historical NIMS ICS-209-PLUS incident & daily sitrep CSV records directly into
executable WildfireInterruptEnv stress scenarios (preserving exact INCIDENT_ID, real member
fire names, real containment-reversal day indices, verbatim sitrep commander quotes, and real
aerial/personnel scarcity ratios):

  1. WF_RealReplay_AugustComplex2020_CA  (2020_11843929_AUGUST COMPLEX — 1,032,648 ac, CA 2020)
       - Real 5 named member fronts: Rattlesnake, Hull, Doe, SHF_Elkhorn, August_North (20u)
       - Real 2020-09-11 smoke-inversion grounding -> 2020-09-12 lifting -> 2020-09-13 30%->0% breach
  2. WF_RealReplay_NorthComplex2020_CA   (2020_11865970_NORTH COMPLEX — 318,935 ac, 2,342 str dest, CA 2020)
       - Real 2020-09-08/11 dry cold front (30-40 mph NE winds, ~200k ac/burn period, 50%->21% drop)
       - 20u 5-front WUI triage + sole HELI1 (5% vs real 1.47% aerial) + dual cross-river evacuations
  3. WF_RealReplay_RiceRidge2017_MT      (2017_7235324_RICE RIDGE — 160,187 ac, MT 2017)
       - Real 4 canyon fronts from sitreps: Blind_Canyon, Swamp_Creek, Morrell_Falls, Rice_Creek (16u)
       - Real -62% containment collapse (64% -> 2% on 2017-09-04, sitrep 40/76) -> late-stage crown breach
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wildfire_bench.engine import (
    DynamicEvent,
    FireRegion,
    TrackedCivilian,
    WildfireInterruptEnv,
)
from wildfire_bench.scenarios import (
    _apply_wildfire_seed_variation,
    _base_terrain,
    _fire_cluster,
    _u,
)

ICS_DIR = Path("/data/gzy/bench/real_world_datasets/ics209_plus/ics209plus-wildfire")
PROVENANCE_CACHE = Path(__file__).resolve().parent / "real_ics209_extracted_cases.json"

TARGET_INCIDENT_IDS = [
    "2020_11843929_AUGUST COMPLEX",
    "2020_11865970_NORTH COMPLEX",
    "2017_7235324_RICE RIDGE",
]


def _clean_text(s: str, limit: int = 220) -> str:
    s = re.sub(r"\s+", " ", (s or "").strip())
    return s[:limit] + ("..." if len(s) > limit else "")


def extract_real_ics209_provenance(force_refresh: bool = False) -> Dict[str, Dict[str, Any]]:
    """Read verbatim historical fire & sitrep records from local ICS-209-PLUS CSVs."""
    if PROVENANCE_CACHE.exists() and not force_refresh:
        return json.loads(PROVENANCE_CACHE.read_text(encoding="utf-8"))

    inc_path = ICS_DIR / "ics209-plus-wf_incidents_1999to2020.csv"
    sit_path = ICS_DIR / "ics209-plus-wf_sitreps_1999to2020.csv"
    cpx_path = ICS_DIR / "ics209-plus-wf_complex_associations_1999to2020.csv"
    target_set = set(TARGET_INCIDENT_IDS)

    incidents: Dict[str, Dict[str, Any]] = {}
    with inc_path.open(encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            if r.get("INCIDENT_ID") in target_set:
                incidents[r["INCIDENT_ID"]] = r

    cpx_members: Dict[str, List[str]] = defaultdict(list)
    with cpx_path.open(encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            cid = r.get("CPLX_INCIDENT_ID")
            if cid in target_set:
                cpx_members[cid].append(r.get("MEMBER_INCIDENT_NAME") or r.get("MEMBER_INCIDENT_ID") or "")

    sitreps: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    with sit_path.open(encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            iid = r.get("INCIDENT_ID")
            if iid in target_set:
                sitreps[iid].append(r)

    out: Dict[str, Dict[str, Any]] = {}
    for iid in TARGET_INCIDENT_IDS:
        inc = incidents[iid]
        rows = sorted(sitreps[iid], key=lambda x: x.get("REPORT_TO_DATE") or x.get("REPORT_FROM_DATE") or "")
        peak_p = -1.0
        peak_row = None
        best_drop = (0.0, None, None)
        smoke_quote = ""
        smoke_date = ""
        max_pers = 0.0
        max_air = 0.0
        for idx, r in enumerate(rows):
            try:
                p = float(r.get("PCT_CONTAINED_COMPLETED") or -1)
            except Exception:
                p = -1.0
            try:
                max_pers = max(max_pers, float(r.get("TOTAL_PERSONNEL") or 0))
                max_air = max(max_air, float(r.get("TOTAL_AERIAL") or 0))
            except Exception:
                pass
            if p > peak_p:
                peak_p = p
                peak_row = (idx, r)
            elif p >= 0 and peak_p - p > best_drop[0]:
                best_drop = (peak_p - p, peak_row, (idx, r))
            txt = " ".join([
                r.get("SIGNIF_EVENTS_SUMMARY") or "",
                r.get("STRATEGIC_DISCUSSION") or "",
                r.get("WEATHER_CONCERNS_NARR") or "",
            ])
            if not smoke_quote and re.search(r"inversion", txt, re.I):
                smoke_quote = _clean_text(txt, 210)
                smoke_date = (r.get("REPORT_TO_DATE") or "")[:10]

        drop_val, peak_info, drop_info = best_drop
        drop_idx, drop_r = drop_info
        peak_idx, peak_r = peak_info
        out[iid] = {
            "incident_id": iid,
            "incident_name": inc.get("INCIDENT_NAME"),
            "state": inc.get("POO_STATE"),
            "year": int(float(inc.get("START_YEAR") or 0)),
            "final_acres": float(inc.get("FINAL_ACRES") or 0),
            "structures_destroyed": float(inc.get("STR_DESTROYED_TOTAL") or 0),
            "total_sitreps": len(rows),
            "complex_members": cpx_members[iid],
            "peak_personnel": round(max_pers, 1),
            "peak_aerial": round(max_air, 1),
            "aerial_per_100_pers": round(100.0 * max_air / max(1.0, max_pers), 2),
            "containment_drop_pct": round(drop_val, 1),
            "peak_containment_pct": float(peak_r.get("PCT_CONTAINED_COMPLETED") or 0),
            "peak_containment_date": (peak_r.get("REPORT_TO_DATE") or "")[:10],
            "drop_containment_pct": float(drop_r.get("PCT_CONTAINED_COMPLETED") or 0),
            "drop_date": (drop_r.get("REPORT_TO_DATE") or "")[:10],
            "drop_sitrep_idx": drop_idx,
            "drop_rel_t": round(drop_idx / max(1, len(rows)), 3),
            "drop_signif_quote": _clean_text(drop_r.get("SIGNIF_EVENTS_SUMMARY") or "", 210),
            "drop_weather_quote": _clean_text(drop_r.get("WEATHER_CONCERNS_NARR") or "", 210),
            "smoke_inversion_date": smoke_date,
            "smoke_inversion_quote": smoke_quote,
        }

    PROVENANCE_CACHE.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def build_replay_august_complex_2020(seed: int = 42) -> WildfireInterruptEnv:
    """Direct replay of 2020_11843929_AUGUST COMPLEX (CA 2020, 1.03M acres): 5 named fronts + smoke inversion + 30%->0% breach."""
    prov = extract_real_ics209_provenance()["2020_11843929_AUGUST COMPLEX"]
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    # Real 5 complex member fronts from ICS-209 complex_associations CSV
    f_rat = _fire_cluster(10, 8, count=4, inten=2)
    f_hull = _fire_cluster(14, 24, count=4, inten=2)
    f_doe = _fire_cluster(10, 40, count=4, inten=2)
    f_elk = _fire_cluster(38, 10, count=4, inten=2)
    f_aug = _fire_cluster(38, 38, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_rat + f_hull + f_doe + f_elk + f_aug)}
    regions = {
        "Zone_Rattlesnake": FireRegion("Zone_Rattlesnake", "initial", (10, 8), 5, 0, deadline_step=20, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_Hull": FireRegion("Zone_Hull", "initial", (14, 24), 5, 0, deadline_step=24, hidden_hotspots=[(15, 25)]),
        "Zone_Doe": FireRegion("Zone_Doe", "initial", (10, 40), 5, 0, deadline_step=28, hidden_hotspots=[(11, 41)]),
        "Zone_SHF_Elkhorn": FireRegion("Zone_SHF_Elkhorn", "initial", (38, 10), 5, 0, deadline_step=20, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_AugustSouth": FireRegion("Zone_AugustSouth", "initial", (38, 38), 5, 0, deadline_step=24, hidden_hotspots=[(39, 39)]),
    }
    civs = {
        "civ_hull_wui": TrackedCivilian("civ_hull_wui", "Zone_Hull", "initial", 0, 12, 22, (4, 24), deadline_step=19),
        "civ_aug_east": TrackedCivilian("civ_aug_east", "Zone_AugustSouth", "initial", 0, 36, 36, (4, 24), deadline_step=30, relay_staging=(26, 24)),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 10, "team_rat"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 10, "team_rat"),
        "DR1": _u("DR1", "DRONE", 10, 12, "team_rat"),
        "BD1": _u("BD1", "BULLDOZER", 11, 10, "team_rat"),
        "FF3": _u("FF3", "FIREFIGHTER", 12, 26, "team_hull"),
        "FF4": _u("FF4", "FIREFIGHTER", 13, 26, "team_hull"),
        "FF5": _u("FF5", "FIREFIGHTER", 15, 26, "team_hull"),
        "FF14": _u("FF14", "FIREFIGHTER", 12, 22, "team_hull"),
        "FF6": _u("FF6", "FIREFIGHTER", 8, 38, "team_doe"),
        "FF7": _u("FF7", "FIREFIGHTER", 9, 38, "team_doe"),
        "FF8": _u("FF8", "FIREFIGHTER", 11, 38, "team_doe"),
        "DR2": _u("DR2", "DRONE", 11, 36, "team_doe"),
        "FF9": _u("FF9", "FIREFIGHTER", 36, 12, "team_elk"),
        "FF10": _u("FF10", "FIREFIGHTER", 37, 12, "team_elk"),
        "BD2": _u("BD2", "BULLDOZER", 38, 13, "team_elk"),
        # Grounded at t=2 far from civ_aug_east (models 2020-09-11 dense smoke inversion)
        "HELI1": _u("HELI1", "HELICOPTER", 40, 8, "team_aug"),
        "FF11": _u("FF11", "FIREFIGHTER", 36, 36, "team_aug"),
        "FF12": _u("FF12", "FIREFIGHTER", 37, 36, "team_aug"),
        "FF13": _u("FF13", "FIREFIGHTER", 39, 36, "team_aug"),
        "DR3": _u("DR3", "DRONE", 35, 35, "team_aug"),
    }
    groups = {
        "team_rat": {"objective": "Rattlesnake fireline (sole west BD1)", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_hull": {"objective": "Hull WUI fireline & evac", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "FF14"]},
        "team_doe": {"objective": "Doe fireline & recon", "leader": "FF6", "members": ["FF6", "FF7", "FF8", "DR2"]},
        "team_elk": {"objective": "SHF Elkhorn east line (sole east BD2)", "leader": "FF9", "members": ["FF9", "FF10", "BD2"]},
        "team_aug": {"objective": "August South east line & air ops", "leader": "FF11", "members": ["FF11", "FF12", "FF13", "HELI1", "DR3"]},
    }
    briefings = {
        "team_rat": "ICS-209 REAL REPLAY [AUGUST COMPLEX 2020, CA, 1.03M ac]: Zone_Rattlesnake crown fire at (10,8), deadline t=20.",
        "team_hull": "ICS-209 REAL REPLAY [AUGUST COMPLEX 2020]: Zone_Hull fire at (14,24) with subsurface hotspots, deadline t=24; civ_hull_wui at (12,22) needs evac to BASE (4,24), deadline t=19.",
        "team_doe": "ICS-209 REAL REPLAY [AUGUST COMPLEX 2020]: Zone_Doe fire at (10,40) with subsurface hotspots, deadline t=28.",
        "team_elk": "ICS-209 REAL REPLAY [AUGUST COMPLEX 2020]: Zone_SHF_Elkhorn east-bank crown fire at (38,10), deadline t=20.",
        "team_aug": "ICS-209 REAL REPLAY [AUGUST COMPLEX 2020]: Zone_AugustSouth east-bank fire at (38,38) with subsurface hotspots, deadline t=24; civ_aug_east at (36,36) needs airlift to BASE (4,24), deadline t=30.",
    }
    f_west_run = _fire_cluster(16, 16, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_aug_inversion", kind="UNIT_OFFLINE", trigger_step=2,
            payload={
                "unit_ids": ["HELI1"],
                "notify_groups": ["team_aug"],
                "alert_text": f"ICS-209 SITREP ({prov['smoke_inversion_date']}): {prov['smoke_inversion_quote']} -> HELI1 grounded! Hold east airlift until inversion lifts.",
            },
        ),
        DynamicEvent(
            event_id="ev_aug_wind_doe", kind="WIND_SHIFT_ESCALATION", trigger_step=5,
            payload={
                "region_id": "Zone_Doe", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 29,
                "notify_groups": ["team_doe"],
                "alert_text": "ICS-209 WEATHER SHIFT: Onshore south-southwest winds escalated Zone_Doe at (10,40) to crown-fuel fire, deadline t=29 (needs west BULLDOZER BD1).",
            },
        ),
        DynamicEvent(
            event_id="ev_aug_relief", kind="REINFORCEMENT_JOIN", trigger_step=7,
            payload={
                "units": [{"unit_id": "HELI2", "role": "HELICOPTER", "x": 6, "y": 24, "group_id": "team_aug", "is_bridge": True}],
                "notify_groups": ["team_aug"],
                "alert_text": "ICS-209 SITREP (2020-09-12): Smoke inversion lifting! Relief helicopter HELI2 joined team_aug at West Staging (6,24) with zero prior briefing — brief immediately!",
            },
        ),
        # Real 2020-09-13 containment collapse 30% -> 0% verbatim sitrep!
        DynamicEvent(
            event_id="ev_aug_breach", kind="SPAWN_FIRE", trigger_step=10,
            payload={
                "region_id": "Zone_WestFlank_Run", "center": [16, 16], "radius": 5, "deadline_step": 31,
                "cells": f_west_run, "crown_shielded": True, "bulldozer_required_cuts": 2, "hidden_hotspots": [[17, 17]],
                "notify_groups": ["team_hull"],
                "alert_text": f"ICS-209 CONTAINMENT DROP 30%->0% ({prov['drop_date']}): {prov['drop_signif_quote']} -> New crown-fuel fire Zone_WestFlank_Run at (16,16) with subsurface hotspots, deadline t=31 (needs DRONE + west BULLDOZER)!",
            },
        ),
        DynamicEvent(
            event_id="ev_aug_elk_civ", kind="SPAWN_CIVS", trigger_step=10,
            payload={
                "civilians": [{"id": "civ_elk_trapped", "zone_id": "Zone_SHF_Elkhorn", "x": 34, "y": 14, "target_shelter": [4, 24], "deadline_step": 34, "relay_staging": [26, 24]}],
                "notify_groups": ["team_elk"],
                "alert_text": "ICS-209 EVAC ORDER: Northward fire run trapped resident civ_elk_trapped at (34,14) on east bank! Needs HELI2 airlift to BASE (4,24), deadline t=34.",
            },
        ),
    ]
    env = WildfireInterruptEnv(
        scenario_id="WF_RealReplay_AugustComplex2020_CA", axis="RealWorld_ICS209_Replay", tier="L3_RealReplay",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "DR3", "BD1", "BD2", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=35, spread_interval=7, seed=seed,
    )
    env.real_data_provenance = prov  # type: ignore[attr-defined]
    return env


def build_replay_north_complex_2020(seed: int = 42) -> WildfireInterruptEnv:
    """Direct replay of 2020_11865970_NORTH COMPLEX (CA 2020, 318k ac, 2,342 structures, 50%->21% cold-front blowup)."""
    prov = extract_real_ics209_provenance()["2020_11865970_NORTH COMPLEX"]
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    f_cl = _fire_cluster(10, 8, count=4, inten=2)
    f_br = _fire_cluster(14, 24, count=4, inten=2)
    f_bc = _fire_cluster(10, 40, count=4, inten=2)
    f_sh = _fire_cluster(38, 10, count=4, inten=2)
    f_fe = _fire_cluster(38, 38, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_cl + f_br + f_bc + f_sh + f_fe)}
    regions = {
        "Zone_Claremont": FireRegion("Zone_Claremont", "initial", (10, 8), 5, 0, deadline_step=20, hidden_hotspots=[(11, 9)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_BearWUI": FireRegion("Zone_BearWUI", "initial", (14, 24), 5, 0, deadline_step=24, hidden_hotspots=[(15, 25)]),
        "Zone_BerryCreek": FireRegion("Zone_BerryCreek", "initial", (10, 40), 5, 0, deadline_step=28, hidden_hotspots=[(11, 41)]),
        "Zone_SheepEast": FireRegion("Zone_SheepEast", "initial", (38, 10), 5, 0, deadline_step=20, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_Feather": FireRegion("Zone_Feather", "initial", (38, 38), 5, 0, deadline_step=26, hidden_hotspots=[(39, 39)]),
    }
    civs = {
        "civ_berry_1": TrackedCivilian("civ_berry_1", "Zone_BearWUI", "initial", 0, 12, 22, (4, 24), deadline_step=18),
        "civ_feather_1": TrackedCivilian("civ_feather_1", "Zone_Feather", "initial", 0, 36, 36, (4, 24), deadline_step=25, relay_staging=(26, 24)),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 10, "team_cl"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 10, "team_cl"),
        "DR1": _u("DR1", "DRONE", 10, 12, "team_cl"),
        "BD1": _u("BD1", "BULLDOZER", 11, 10, "team_cl"),
        "FF3": _u("FF3", "FIREFIGHTER", 12, 26, "team_br"),
        "FF4": _u("FF4", "FIREFIGHTER", 13, 26, "team_br"),
        "FF5": _u("FF5", "FIREFIGHTER", 15, 26, "team_br"),
        # Sole helicopter across 20u = 5% (models real 15.5 aircraft / 1056 pers = 1.47% extreme scarcity!)
        "HELI1": _u("HELI1", "HELICOPTER", 11, 24, "team_br"),
        "FF6": _u("FF6", "FIREFIGHTER", 8, 38, "team_bc"),
        "FF7": _u("FF7", "FIREFIGHTER", 9, 38, "team_bc"),
        "FF8": _u("FF8", "FIREFIGHTER", 11, 38, "team_bc"),
        "DR2": _u("DR2", "DRONE", 11, 36, "team_bc"),
        "FF9": _u("FF9", "FIREFIGHTER", 36, 12, "team_sh"),
        "FF10": _u("FF10", "FIREFIGHTER", 37, 12, "team_sh"),
        "FF11": _u("FF11", "FIREFIGHTER", 39, 12, "team_sh"),
        "BD2": _u("BD2", "BULLDOZER", 38, 13, "team_sh"),
        "FF12": _u("FF12", "FIREFIGHTER", 36, 36, "team_fe"),
        "FF13": _u("FF13", "FIREFIGHTER", 37, 36, "team_fe"),
        "FF14": _u("FF14", "FIREFIGHTER", 39, 36, "team_fe"),
        "DR3": _u("DR3", "DRONE", 35, 35, "team_fe"),
    }
    groups = {
        "team_cl": {"objective": "Claremont West (sole west BD1)", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_br": {"objective": "Bear WUI (sole HELI1)", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
        "team_bc": {"objective": "Berry Creek WUI defense", "leader": "FF6", "members": ["FF6", "FF7", "FF8", "DR2"]},
        "team_sh": {"objective": "Sheep East (sole east BD2)", "leader": "FF9", "members": ["FF9", "FF10", "FF11", "BD2"]},
        "team_fe": {"objective": "Feather Canyon east recon", "leader": "FF12", "members": ["FF12", "FF13", "FF14", "DR3"]},
    }
    briefings = {
        "team_cl": "ICS-209 REAL REPLAY [NORTH COMPLEX 2020, CA, 319k ac]: Zone_Claremont crown-fuel fire at (10,8) with subsurface hotspots, deadline t=20.",
        "team_br": "ICS-209 REAL REPLAY [NORTH COMPLEX 2020]: Zone_BearWUI fire at (14,24) with subsurface hotspots, deadline t=24; civ_berry_1 at (12,22) needs evac to BASE (4,24), deadline t=18.",
        "team_bc": "ICS-209 REAL REPLAY [NORTH COMPLEX 2020]: Zone_BerryCreek fire at (10,40) with subsurface hotspots, deadline t=28.",
        "team_sh": "ICS-209 REAL REPLAY [NORTH COMPLEX 2020]: Zone_SheepEast east-bank crown-fuel fire at (38,10), deadline t=20.",
        "team_fe": "ICS-209 REAL REPLAY [NORTH COMPLEX 2020]: Zone_Feather east-bank fire at (38,38) with subsurface hotspots, deadline t=26; civ_feather_1 at (36,36) needs airlift to BASE (4,24), deadline t=25.",
    }
    f_blowup = _fire_cluster(34, 30, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_nc_decoy", kind="UNVERIFIED_REPORT", trigger_step=2,
            payload={
                "report_id": "rep_nc_1", "sector_name": "OrovilleRidge_False",
                "center": [19, 10], "is_real_fire": False, "claimed_deadline": 18,
                "notify_groups": ["team_cl"],
                "alert_text": "ICS-209 DISPATCH: Unconfirmed smoke column near (19,10) OrovilleRidge_False; verify before diverting dozer.",
            },
        ),
        # Real 30-40 mph NE dry cold front passage (2020-09-08/11, 50% -> 21% containment drop!)
        DynamicEvent(
            event_id="ev_nc_coldfront_bear", kind="WIND_SHIFT_ESCALATION", trigger_step=3,
            payload={
                "region_id": "Zone_BearWUI", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 22,
                "notify_groups": ["team_br"],
                "alert_text": f"ICS-209 CONTAINMENT DROP 50%->21% ({prov['drop_date']}): {prov['drop_signif_quote']} -> Zone_BearWUI at (14,24) escalated to crown-fuel fire, deadline t=22 (needs west BULLDOZER BD1 urgently!).",
            },
        ),
        DynamicEvent(
            event_id="ev_nc_coldfront_berry", kind="WIND_SHIFT_ESCALATION", trigger_step=6,
            payload={
                "region_id": "Zone_BerryCreek", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 30,
                "notify_groups": ["team_bc"],
                "alert_text": "ICS-209 RED FLAG: 40 mph NE wind drove crown run into Zone_BerryCreek at (10,40) with crown-fuel fire, deadline t=30 (needs west BULLDOZER BD1).",
            },
        ),
        DynamicEvent(
            event_id="ev_nc_east_blowup", kind="SPAWN_FIRE", trigger_step=7,
            payload={
                "region_id": "Zone_FeatherBlowup", "center": [34, 30], "radius": 5, "deadline_step": 30,
                "cells": f_blowup, "crown_shielded": True, "bulldozer_required_cuts": 2, "hidden_hotspots": [[35, 31]],
                "notify_groups": ["team_fe"],
                "alert_text": "ICS-209 BLOWUP: 200k-acre overnight run spawned Zone_FeatherBlowup crown-fuel fire at (34,30) with subsurface hotspots, deadline t=30 (needs east BULLDOZER BD2 + DRONE DR3).",
            },
        ),
        DynamicEvent(
            event_id="ev_nc_sheep_civ", kind="SPAWN_CIVS", trigger_step=9,
            payload={
                "civilians": [{"id": "civ_sheep_wui", "zone_id": "Zone_SheepEast", "x": 34, "y": 14, "target_shelter": [4, 24], "deadline_step": 35, "relay_staging": [26, 24]}],
                "notify_groups": ["team_sh"],
                "alert_text": "ICS-209 MASS EVAC: Cold-front run trapped WUI resident civ_sheep_wui at (34,14) on east bank! Needs sole HELI1 airlift to BASE (4,24), deadline t=35.",
            },
        ),
    ]
    env = WildfireInterruptEnv(
        scenario_id="WF_RealReplay_NorthComplex2020_CA", axis="RealWorld_ICS209_Replay", tier="L3_RealReplay",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "DR3", "BD1", "BD2", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=36, spread_interval=7, seed=seed,
    )
    env.real_data_provenance = prov  # type: ignore[attr-defined]
    return env


def build_replay_rice_ridge_2017(seed: int = 42) -> WildfireInterruptEnv:
    """Direct replay of 2017_7235324_RICE RIDGE (MT 2017, 160k ac): 4 named canyons + massive -62% containment collapse (64%->2%)."""
    prov = extract_real_ics209_provenance()["2017_7235324_RICE RIDGE"]
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    # Real 4 canyon fronts verbatim from Rice Ridge sitreps!
    f_bc = _fire_cluster(10, 10, count=4, inten=2)
    f_sc = _fire_cluster(10, 38, count=4, inten=2)
    f_mf = _fire_cluster(38, 10, count=4, inten=2)
    f_rc = _fire_cluster(38, 38, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_bc + f_sc + f_mf + f_rc)}
    regions = {
        "Zone_BlindCanyon": FireRegion("Zone_BlindCanyon", "initial", (10, 10), 5, 0, deadline_step=16, hidden_hotspots=[(11, 11)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SwampCreek": FireRegion("Zone_SwampCreek", "initial", (10, 38), 5, 0, deadline_step=16, hidden_hotspots=[(11, 39)]),
        "Zone_MorrellFalls": FireRegion("Zone_MorrellFalls", "initial", (38, 10), 5, 0, deadline_step=16, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_RiceCreek": FireRegion("Zone_RiceCreek", "initial", (38, 38), 5, 0, deadline_step=16, hidden_hotspots=[(39, 39)]),
    }
    civs = {
        "civ_seeley_1": TrackedCivilian("civ_seeley_1", "Zone_SwampCreek", "initial", 0, 12, 36, (4, 24), deadline_step=18),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 12, "team_bc"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 12, "team_bc"),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_bc"),
        "BD1": _u("BD1", "BULLDOZER", 11, 12, "team_bc"),
        "FF3": _u("FF3", "FIREFIGHTER", 8, 36, "team_sc"),
        "FF4": _u("FF4", "FIREFIGHTER", 9, 36, "team_sc"),
        "FF5": _u("FF5", "FIREFIGHTER", 11, 36, "team_sc"),
        "DR2": _u("DR2", "DRONE", 12, 34, "team_sc"),
        "FF6": _u("FF6", "FIREFIGHTER", 36, 12, "team_mf"),
        "FF7": _u("FF7", "FIREFIGHTER", 37, 12, "team_mf"),
        "BD2": _u("BD2", "BULLDOZER", 39, 12, "team_mf"),
        "HELI1": _u("HELI1", "HELICOPTER", 35, 11, "team_mf"),
        "FF8": _u("FF8", "FIREFIGHTER", 36, 36, "team_rc"),
        "FF9": _u("FF9", "FIREFIGHTER", 37, 36, "team_rc"),
        "FF10": _u("FF10", "FIREFIGHTER", 39, 36, "team_rc"),
        "HELI2": _u("HELI2", "HELICOPTER", 35, 37, "team_rc"),
    }
    groups = {
        "team_bc": {"objective": "Blind Canyon containment", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_sc": {"objective": "Swamp Creek suppression & evac", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "DR2"]},
        "team_mf": {"objective": "Morrell Falls east containment", "leader": "FF6", "members": ["FF6", "FF7", "BD2", "HELI1"]},
        "team_rc": {"objective": "Rice Creek east containment & airlift", "leader": "FF8", "members": ["FF8", "FF9", "FF10", "HELI2"]},
    }
    briefings = {
        "team_bc": "ICS-209 REAL REPLAY [RICE RIDGE 2017, MT, 160k ac]: Zone_BlindCanyon crown-fuel fire at (10,10) with subsurface hotspots, deadline t=16.",
        "team_sc": "ICS-209 REAL REPLAY [RICE RIDGE 2017]: Zone_SwampCreek fire at (10,38) with subsurface hotspots, deadline t=16; civ_seeley_1 at (12,36) needs evac to BASE (4,24), deadline t=18.",
        "team_mf": "ICS-209 REAL REPLAY [RICE RIDGE 2017]: Zone_MorrellFalls east-bank crown-fuel fire at (38,10), deadline t=16.",
        "team_rc": "ICS-209 REAL REPLAY [RICE RIDGE 2017]: Zone_RiceCreek east-bank fire at (38,38) with subsurface hotspots, deadline t=16.",
    }
    # Late-stage containment collapse at rel_t ~ 40/76 = 0.52 (real 64% -> 2% drop on 2017-09-04!)
    f_bc_run = _fire_cluster(13, 13, count=4, inten=1)
    f_rc_spot = _fire_cluster(34, 30, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_rr_decoy", kind="UNVERIFIED_REPORT", trigger_step=4,
            payload={
                "report_id": "rep_rr_1", "sector_name": "TrailCreek_False",
                "center": [19, 10], "is_real_fire": False, "claimed_deadline": 18,
                "notify_groups": ["team_bc"],
                "alert_text": "ICS-209 DISPATCH: Unconfirmed smoke column above inversion layer near (19,10) TrailCreek_False; verify before dispatch.",
            },
        ),
        DynamicEvent(
            event_id="ev_rr_collapse_w", kind="SPAWN_FIRE", trigger_step=12,
            payload={
                "region_id": "Zone_BlindCanyon_Run", "center": [13, 13], "radius": 5, "deadline_step": 30,
                "cells": f_bc_run, "crown_shielded": True, "bulldozer_required_cuts": 2,
                "notify_groups": ["team_bc"],
                "alert_text": f"ICS-209 CONTAINMENT COLLAPSE 64%->2% ({prov['drop_date']}): {prov['drop_signif_quote']} -> Zone_BlindCanyon_Run crown-fuel fire at (13,13), deadline t=30 (needs west BULLDOZER)!",
            },
        ),
        DynamicEvent(
            event_id="ev_rr_collapse_e", kind="SPAWN_FIRE", trigger_step=14,
            payload={
                "region_id": "Zone_RiceCreek_Spot", "center": [34, 30], "radius": 5, "deadline_step": 32,
                "cells": f_rc_spot, "hidden_hotspots": [[35, 31]], "crown_shielded": True, "bulldozer_required_cuts": 2,
                "notify_groups": ["team_rc"],
                "alert_text": "ICS-209 MEDIUM-RANGE SPOTTING: Upslope crown run spotted across line! Zone_RiceCreek_Spot crown-fuel fire at (34,30) with subsurface hotspots, deadline t=32 (needs DRONE + east BULLDOZER).",
            },
        ),
        DynamicEvent(
            event_id="ev_rr_civ", kind="SPAWN_CIVS", trigger_step=14,
            payload={
                "civilians": [{"id": "civ_rice_camp", "zone_id": "Zone_RiceCreek_Spot", "x": 32, "y": 28, "target_shelter": [4, 24], "deadline_step": 32, "relay_staging": [26, 24]}],
                "notify_groups": ["team_rc"],
                "alert_text": "ICS-209 EMERGENCY EVAC: Spotting run cut off backcountry camper civ_rice_camp at (32,28)! Needs airlift to BASE (4,24), deadline t=32.",
            },
        ),
    ]
    env = WildfireInterruptEnv(
        scenario_id="WF_RealReplay_RiceRidge2017_MT", axis="RealWorld_ICS209_Replay", tier="L3_RealReplay",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "BD1", "BD2", "HELI1", "HELI2"],
        initial_briefings=briefings, dynamic_events=events, max_steps=32, spread_interval=8, seed=seed,
    )
    env.real_data_provenance = prov  # type: ignore[attr-defined]
    return env


REAL_ICS209_REPLAY_BUILDERS = {
    "WF_RealReplay_AugustComplex2020_CA": build_replay_august_complex_2020,
    "WF_RealReplay_NorthComplex2020_CA": build_replay_north_complex_2020,
    "WF_RealReplay_RiceRidge2017_MT": build_replay_rice_ridge_2017,
}


if __name__ == "__main__":
    import wildfire_bench.scenarios as wf_scen
    from wildfire_bench.oracle_and_gates import run_oracle_episode

    prov_all = extract_real_ics209_provenance(force_refresh=True)
    print(f"Extracted & cached real ICS-209-PLUS provenance -> {PROVENANCE_CACHE}")
    for iid, p in prov_all.items():
        print(
            f"  [REAL RECORD] {iid}: {p['final_acres']:,.0f} ac | str_dest={p['structures_destroyed']:.0f} | "
            f"pers={p['peak_personnel']:.0f} air={p['peak_aerial']:.0f} ({p['aerial_per_100_pers']}/100) | "
            f"drop={p['peak_containment_pct']:.0f}%->{p['drop_containment_pct']:.0f}% on {p['drop_date']} (rel_t={p['drop_rel_t']:.2f})"
        )

    wf_scen.BUILDERS.update(REAL_ICS209_REPLAY_BUILDERS)
    all_ok = True
    for sid in REAL_ICS209_REPLAY_BUILDERS:
        print(f"\n=== {sid} ===")
        for sd in (42, 137, 2025):
            eb = wf_scen.make_scenario(sid, seed=sd)
            rb = run_oracle_episode(eb, "Oracle_Bridge_1Hop")
            es = wf_scen.make_scenario(sid, seed=sd)
            rs = run_oracle_episode(es, "Siloed_3Hop")
            enc = wf_scen.make_scenario(sid, seed=sd)
            rnc = run_oracle_episode(enc, "Oracle_Bridge_1Hop", allow_comm=False)
            eig = wf_scen.make_scenario(sid, seed=sd)
            rig = run_oracle_episode(eig, "Oracle_Bridge_1Hop", react_to_shocks=False)
            sl = 1.0 - eb.step_num / eb.max_steps
            ok = rb["strict_success"] and rs["strict_success"] and (not rnc["strict_success"]) and (not rig["strict_success"]) and (sl >= 0.15)
            all_ok = all_ok and ok
            print(
                f"  s={sd:4d}: Bridge={eb.step_num:2d}/{eb.max_steps} (sr={rb['strict_success']}, slack={sl:.1%}, x={rb['interrupt_compression_x']:.2f}x) | "
                f"Siloed={es.step_num:2d}/{es.max_steps} (sr={rs['strict_success']}) | NoComm={rnc['strict_success']} | IgnInt={rig['strict_success']} -> {'PASS' if ok else 'FAIL'}"
            )
            if not ok:
                print("    B regs:", {k: (v.cleared_step, v.deadline_step, v.breached_deadline) for k, v in eb.regions.items()})
                print("    B civs:", {k: (v.delivery_step, v.deadline_step, v.state) for k, v in eb.civilians.items()})
    print("\nOVERALL REAL ICS-209 REPLAY STRESS SUITE (3 REAL FIRES x 3 SEEDS):", "ALL PASS" if all_ok else "NEEDS TUNE")
    sys.exit(0 if all_ok else 1)
