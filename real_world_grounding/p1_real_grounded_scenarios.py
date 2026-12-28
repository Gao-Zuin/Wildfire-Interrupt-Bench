#!/usr/bin/env python3
"""Nine Real-World ICS-209-PLUS Calibrated Pillar 1 Scenarios (3 Types x 3 Variants, Additive).

Empirically grounded in 34,622 US NIMS wildfire incidents & 182,826 daily sitreps (1999-2020):

Type 1 — Late-Game Containment Breach / Re-ignition (ICS-209: 8.10% setback, median 21 percentage point drop, 9.46% late surge):
  1. WF_Real_L3_ContainmentBreach16       (16u, 4 fronts): NW crown breach + SE spotting + east evac
  2. WF_Real_L3_ContainmentBreachEast16   (16u, 4 fronts): NE east-bank crown breach + SW spotting + west/east evac
  3. WF_Real_L3_ContainmentBreachWest20   (20u, 5 fronts): 5-front perimeter + late Mid crown breach + SE re-ignition

Type 2 — Smoke Inversion & Aerial Grounding (ICS-209 #2 bottleneck 8.47% + #3 aerial shortage 8.44%):
  4. WF_Real_L3_SmokeInversionAirGround16 (16u, 4 fronts): Sole HELI1 grounded t=2, relief HELI2 joins t=7
  5. WF_Real_L3_SmokeInversionBlackout16  (16u, 4 fronts): HELI1 grounded t=2 + leader FF1 comms blackout t=4 + relief HELI2
  6. WF_Real_L3_SmokeInversionDualAir20   (20u, 5 fronts): Dual air grounding (HELI1 t=2 + DR3 t=3) + relief HELI2/DR4 t=8

Type 3 — Multi-Fire Complex Scarce-Specialist Triage (ICS-209: p50=5 complex fires, median 1.95 aircraft/100 pers):
  7. WF_Real_L3_ComplexTriage20           (20u, 5 fronts): West-heavy 3W+2E complex, 1 HELI/20u (5.0% aerial)
  8. WF_Real_L3_ComplexTriageEast20       (20u, 5 fronts): East-heavy 2W+3E complex, 1 HELI/20u (5.0% aerial), dual east airlifts
  9. WF_Real_L3_ComplexTriageSixFront24   (24u, 6 fronts): 6-front mega-complex (3W+3E), 1 sole HELI/24u (4.2% aerial!)
"""
from __future__ import annotations

import sys
from pathlib import Path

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


# =============================================================================
# TYPE 1: Late-Game Containment Breach / Re-ignition (3 scenarios)
# =============================================================================

def build_real_containment_breach_16(seed: int = 42) -> WildfireInterruptEnv:
    """16u 4-front late-game containment line breach & spotting re-ignition."""
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    f_nw = _fire_cluster(10, 10, count=4, inten=2)
    f_sw = _fire_cluster(10, 38, count=4, inten=2)
    f_ne = _fire_cluster(38, 10, count=4, inten=2)
    f_se = _fire_cluster(38, 38, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_nw + f_sw + f_ne + f_se)}
    regions = {
        "Zone_NW": FireRegion("Zone_NW", "initial", (10, 10), 5, 0, deadline_step=16, hidden_hotspots=[(11, 11)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SW": FireRegion("Zone_SW", "initial", (10, 38), 5, 0, deadline_step=16, hidden_hotspots=[(11, 39)]),
        "Zone_NE": FireRegion("Zone_NE", "initial", (38, 10), 5, 0, deadline_step=16, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SE": FireRegion("Zone_SE", "initial", (38, 38), 5, 0, deadline_step=16, hidden_hotspots=[(39, 39)]),
    }
    civs = {
        "civ_sw1": TrackedCivilian("civ_sw1", "Zone_SW", "initial", 0, 12, 36, (4, 24), deadline_step=18),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 12, "team_nw"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 12, "team_nw"),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_nw"),
        "BD1": _u("BD1", "BULLDOZER", 11, 12, "team_nw"),
        "FF3": _u("FF3", "FIREFIGHTER", 8, 36, "team_sw"),
        "FF4": _u("FF4", "FIREFIGHTER", 9, 36, "team_sw"),
        "FF5": _u("FF5", "FIREFIGHTER", 11, 36, "team_sw"),
        "DR2": _u("DR2", "DRONE", 12, 34, "team_sw"),
        "FF6": _u("FF6", "FIREFIGHTER", 36, 12, "team_ne"),
        "FF7": _u("FF7", "FIREFIGHTER", 37, 12, "team_ne"),
        "BD2": _u("BD2", "BULLDOZER", 39, 12, "team_ne"),
        "HELI1": _u("HELI1", "HELICOPTER", 35, 11, "team_ne"),
        "FF8": _u("FF8", "FIREFIGHTER", 36, 36, "team_se"),
        "FF9": _u("FF9", "FIREFIGHTER", 37, 36, "team_se"),
        "FF10": _u("FF10", "FIREFIGHTER", 39, 36, "team_se"),
        "HELI2": _u("HELI2", "HELICOPTER", 35, 37, "team_se"),
    }
    groups = {
        "team_nw": {"objective": "Northwest sector containment", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_sw": {"objective": "Southwest sector suppression & evac", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "DR2"]},
        "team_ne": {"objective": "Northeast east-bank containment", "leader": "FF6", "members": ["FF6", "FF7", "BD2", "HELI1"]},
        "team_se": {"objective": "Southeast east-bank containment & airlift", "leader": "FF8", "members": ["FF8", "FF9", "FF10", "HELI2"]},
    }
    briefings = {
        "team_nw": "DISPATCH: Zone_NW fire at (10,10) with crown-fuel shielding and subsurface hotspots, deadline t=16.",
        "team_sw": "DISPATCH: Zone_SW fire at (10,38) with subsurface hotspots, deadline t=16; civ_sw1 at (12,36) needs evac to BASE (4,24), deadline t=18.",
        "team_ne": "DISPATCH: Zone_NE east-bank fire at (38,10) with crown-fuel shielding, deadline t=16.",
        "team_se": "DISPATCH: Zone_SE east-bank fire at (38,38) with subsurface hotspots, deadline t=16.",
    }
    f_nw_breach = _fire_cluster(13, 13, count=4, inten=1)
    f_se_reignite = _fire_cluster(34, 30, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_cb_decoy1", kind="UNVERIFIED_REPORT", trigger_step=4,
            payload={
                "report_id": "rep_cb_1", "sector_name": "NorthRidge_False",
                "center": [19, 10], "is_real_fire": False, "claimed_deadline": 18,
                "notify_groups": ["team_nw"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke haze near (19,10) NorthRidge_False; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_cb_nw_breach", kind="SPAWN_FIRE", trigger_step=12,
            payload={
                "region_id": "Zone_NW_Breach", "center": [13, 13], "radius": 5, "deadline_step": 29,
                "cells": f_nw_breach, "crown_shielded": True, "bulldozer_required_cuts": 2,
                "notify_groups": ["team_nw"],
                "alert_text": "CONTAINMENT_BREACH: Dry gust jumped Zone_NW perimeter! New crown-fuel fire Zone_NW_Breach at (13,13), deadline t=29 (needs west BULLDOZER).",
            },
        ),
        DynamicEvent(
            event_id="ev_cb_se_reignite", kind="SPAWN_FIRE", trigger_step=14,
            payload={
                "region_id": "Zone_SE_Reignite", "center": [34, 30], "radius": 5, "deadline_step": 31,
                "cells": f_se_reignite, "hidden_hotspots": [[35, 31]], "crown_shielded": True, "bulldozer_required_cuts": 2,
                "notify_groups": ["team_se"],
                "alert_text": "CONTAINMENT_BREACH: Spotting re-ignition across east line! Zone_SE_Reignite crown+hotspot fire at (34,30), deadline t=31 (needs DRONE + east BULLDOZER).",
            },
        ),
        DynamicEvent(
            event_id="ev_cb_se_civ", kind="SPAWN_CIVS", trigger_step=14,
            payload={
                "civilians": [{"id": "civ_se_breach", "zone_id": "Zone_SE_Reignite", "x": 32, "y": 28, "target_shelter": [4, 24], "deadline_step": 31, "relay_staging": [26, 24]}],
                "notify_groups": ["team_se"],
                "alert_text": "EMERGENCY_CALL: Late breach trapped resident civ_se_breach at (32,28) on east bank! Needs airlift to BASE (4,24), deadline t=31.",
            },
        ),
    ]
    env = WildfireInterruptEnv(
        scenario_id="WF_Real_L3_ContainmentBreach16", axis="RealWorld_ICS209", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "BD1", "BD2", "HELI1", "HELI2"],
        initial_briefings=briefings, dynamic_events=events, max_steps=31, spread_interval=8, seed=seed,
    )
    return env


def build_real_containment_breach_east_16(seed: int = 42) -> WildfireInterruptEnv:
    """16u 4-front east-bank containment breach & southwest spotting re-ignition (mirrored front geometry)."""
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    f_nw = _fire_cluster(10, 12, count=4, inten=2)
    f_sw = _fire_cluster(10, 36, count=4, inten=2)
    f_ne = _fire_cluster(36, 12, count=4, inten=2)
    f_se = _fire_cluster(36, 36, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_nw + f_sw + f_ne + f_se)}
    regions = {
        "Zone_NW": FireRegion("Zone_NW", "initial", (10, 12), 5, 0, deadline_step=16, hidden_hotspots=[(11, 13)]),
        "Zone_SW": FireRegion("Zone_SW", "initial", (10, 36), 5, 0, deadline_step=16, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_NE": FireRegion("Zone_NE", "initial", (36, 12), 5, 0, deadline_step=16, hidden_hotspots=[(37, 13)]),
        "Zone_SE": FireRegion("Zone_SE", "initial", (36, 36), 5, 0, deadline_step=16, crown_shielded=True, bulldozer_required_cuts=2),
    }
    civs = {
        "civ_ne1": TrackedCivilian("civ_ne1", "Zone_NE", "initial", 0, 34, 14, (4, 24), deadline_step=20, relay_staging=(26, 24)),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 14, "team_nw"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 14, "team_nw"),
        "FF3": _u("FF3", "FIREFIGHTER", 11, 14, "team_nw"),
        "DR1": _u("DR1", "DRONE", 10, 16, "team_nw"),
        "FF4": _u("FF4", "FIREFIGHTER", 8, 34, "team_sw"),
        "FF5": _u("FF5", "FIREFIGHTER", 9, 34, "team_sw"),
        "BD1": _u("BD1", "BULLDOZER", 11, 34, "team_sw"),
        "HELI1": _u("HELI1", "HELICOPTER", 12, 32, "team_sw"),
        "FF6": _u("FF6", "FIREFIGHTER", 34, 14, "team_ne"),
        "FF7": _u("FF7", "FIREFIGHTER", 35, 14, "team_ne"),
        "FF8": _u("FF8", "FIREFIGHTER", 37, 14, "team_ne"),
        "DR2": _u("DR2", "DRONE", 35, 16, "team_ne"),
        "FF9": _u("FF9", "FIREFIGHTER", 34, 34, "team_se"),
        "FF10": _u("FF10", "FIREFIGHTER", 35, 34, "team_se"),
        "BD2": _u("BD2", "BULLDOZER", 37, 34, "team_se"),
        "HELI2": _u("HELI2", "HELICOPTER", 35, 38, "team_se"),
    }
    groups = {
        "team_nw": {"objective": "Northwest sector suppression & recon", "leader": "FF1", "members": ["FF1", "FF2", "FF3", "DR1"]},
        "team_sw": {"objective": "Southwest crown containment", "leader": "FF4", "members": ["FF4", "FF5", "BD1", "HELI1"]},
        "team_ne": {"objective": "Northeast east-bank suppression & evac", "leader": "FF6", "members": ["FF6", "FF7", "FF8", "DR2"]},
        "team_se": {"objective": "Southeast east-bank crown containment", "leader": "FF9", "members": ["FF9", "FF10", "BD2", "HELI2"]},
    }
    briefings = {
        "team_nw": "DISPATCH: Zone_NW fire at (10,12) with subsurface hotspots, deadline t=16.",
        "team_sw": "DISPATCH: Zone_SW fire at (10,36) with crown-fuel shielding, deadline t=16.",
        "team_ne": "DISPATCH: Zone_NE east-bank fire at (36,12) with subsurface hotspots, deadline t=16; civ_ne1 at (34,14) needs airlift to BASE (4,24), deadline t=20.",
        "team_se": "DISPATCH: Zone_SE east-bank fire at (36,36) with crown-fuel shielding, deadline t=16.",
    }
    f_ne_breach = _fire_cluster(34, 18, count=4, inten=1)
    f_sw_reignite = _fire_cluster(14, 30, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_cbe_decoy", kind="UNVERIFIED_REPORT", trigger_step=3,
            payload={
                "report_id": "rep_cbe_1", "sector_name": "SouthValley_False",
                "center": [19, 38], "is_real_fire": False, "claimed_deadline": 18,
                "notify_groups": ["team_sw"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke column near (19,38) SouthValley_False; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_cbe_ne_breach", kind="SPAWN_FIRE", trigger_step=11,
            payload={
                "region_id": "Zone_NE_Breach", "center": [34, 18], "radius": 5, "deadline_step": 31,
                "cells": f_ne_breach, "crown_shielded": True, "bulldozer_required_cuts": 2, "hidden_hotspots": [[35, 19]],
                "notify_groups": ["team_ne"],
                "alert_text": "CONTAINMENT_BREACH: Northeast line jumped! Zone_NE_Breach crown+hotspot fire at (34,18), deadline t=31 (needs east BULLDOZER BD2 + DR2).",
            },
        ),
        DynamicEvent(
            event_id="ev_cbe_sw_reignite", kind="SPAWN_FIRE", trigger_step=13,
            payload={
                "region_id": "Zone_SW_Reignite", "center": [14, 30], "radius": 5, "deadline_step": 33,
                "cells": f_sw_reignite, "crown_shielded": True, "bulldozer_required_cuts": 2, "hidden_hotspots": [[15, 31]],
                "notify_groups": ["team_sw"],
                "alert_text": "CONTAINMENT_BREACH: Embers re-ignited southwest flank! Zone_SW_Reignite crown+hotspot fire at (14,30), deadline t=33 (needs DR1 + west BD1).",
            },
        ),
        DynamicEvent(
            event_id="ev_cbe_east_civ", kind="SPAWN_CIVS", trigger_step=13,
            payload={
                "civilians": [{"id": "civ_ne_breach", "zone_id": "Zone_NE_Breach", "x": 32, "y": 20, "target_shelter": [4, 24], "deadline_step": 34, "relay_staging": [26, 24]}],
                "notify_groups": ["team_ne"],
                "alert_text": "EMERGENCY_CALL: Breach cut off resident civ_ne_breach at (32,20) on east bank! Needs airlift to BASE (4,24), deadline t=34.",
            },
        ),
    ]
    env = WildfireInterruptEnv(
        scenario_id="WF_Real_L3_ContainmentBreachEast16", axis="RealWorld_ICS209", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "BD1", "BD2", "HELI1", "HELI2"],
        initial_briefings=briefings, dynamic_events=events, max_steps=36, spread_interval=8, seed=seed,
    )
    return env


def build_real_containment_breach_west_20(seed: int = 42) -> WildfireInterruptEnv:
    """20u 5-front complex with double late-stage containment reversals on both riverbanks."""
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    f_nw = _fire_cluster(10, 8, count=4, inten=2)
    f_mid = _fire_cluster(14, 24, count=4, inten=2)
    f_sw = _fire_cluster(10, 40, count=4, inten=2)
    f_ne = _fire_cluster(38, 10, count=4, inten=2)
    f_se = _fire_cluster(38, 38, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_nw + f_mid + f_sw + f_ne + f_se)}
    regions = {
        "Zone_NW": FireRegion("Zone_NW", "initial", (10, 8), 5, 0, deadline_step=18, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_Mid": FireRegion("Zone_Mid", "initial", (14, 24), 5, 0, deadline_step=18, hidden_hotspots=[(15, 25)]),
        "Zone_SW": FireRegion("Zone_SW", "initial", (10, 40), 5, 0, deadline_step=18, hidden_hotspots=[(11, 41)]),
        "Zone_NE": FireRegion("Zone_NE", "initial", (38, 10), 5, 0, deadline_step=18, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SE": FireRegion("Zone_SE", "initial", (38, 38), 5, 0, deadline_step=18, hidden_hotspots=[(39, 39)]),
    }
    civs = {
        "civ_mid1": TrackedCivilian("civ_mid1", "Zone_Mid", "initial", 0, 12, 22, (4, 24), deadline_step=19),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 10, "team_nw"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 10, "team_nw"),
        "DR1": _u("DR1", "DRONE", 10, 12, "team_nw"),
        "BD1": _u("BD1", "BULLDOZER", 11, 10, "team_nw"),
        "FF3": _u("FF3", "FIREFIGHTER", 12, 26, "team_mid"),
        "FF4": _u("FF4", "FIREFIGHTER", 13, 26, "team_mid"),
        "FF5": _u("FF5", "FIREFIGHTER", 15, 26, "team_mid"),
        "HELI1": _u("HELI1", "HELICOPTER", 11, 24, "team_mid"),
        "FF6": _u("FF6", "FIREFIGHTER", 8, 38, "team_sw"),
        "FF7": _u("FF7", "FIREFIGHTER", 9, 38, "team_sw"),
        "FF8": _u("FF8", "FIREFIGHTER", 11, 38, "team_sw"),
        "DR2": _u("DR2", "DRONE", 11, 36, "team_sw"),
        "FF9": _u("FF9", "FIREFIGHTER", 36, 12, "team_ne"),
        "FF10": _u("FF10", "FIREFIGHTER", 37, 12, "team_ne"),
        "FF14": _u("FF14", "FIREFIGHTER", 39, 12, "team_ne"),
        "BD2": _u("BD2", "BULLDOZER", 38, 13, "team_ne"),
        "FF11": _u("FF11", "FIREFIGHTER", 36, 36, "team_se"),
        "FF12": _u("FF12", "FIREFIGHTER", 37, 36, "team_se"),
        "HELI2": _u("HELI2", "HELICOPTER", 35, 37, "team_se"),
        "DR3": _u("DR3", "DRONE", 35, 35, "team_se"),
    }
    groups = {
        "team_nw": {"objective": "NW crown sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_mid": {"objective": "Central WUI sector", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
        "team_sw": {"objective": "SW sector suppression", "leader": "FF6", "members": ["FF6", "FF7", "FF8", "DR2"]},
        "team_ne": {"objective": "NE east-bank crown sector", "leader": "FF9", "members": ["FF9", "FF10", "FF14", "BD2"]},
        "team_se": {"objective": "SE east-bank suppression & airlift", "leader": "FF11", "members": ["FF11", "FF12", "HELI2", "DR3"]},
    }
    briefings = {
        "team_nw": "DISPATCH: Zone_NW fire at (10,8) with crown-fuel shielding, deadline t=18.",
        "team_mid": "DISPATCH: Zone_Mid WUI fire at (14,24) with subsurface hotspots, deadline t=18; civ_mid1 at (12,22) needs evac to BASE (4,24), deadline t=19.",
        "team_sw": "DISPATCH: Zone_SW fire at (10,40) with subsurface hotspots, deadline t=18.",
        "team_ne": "DISPATCH: Zone_NE east-bank fire at (38,10) with crown-fuel shielding, deadline t=18.",
        "team_se": "DISPATCH: Zone_SE east-bank fire at (38,38) with subsurface hotspots, deadline t=18.",
    }
    f_mid_breach = _fire_cluster(16, 18, count=4, inten=1)
    f_se_breach = _fire_cluster(34, 30, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_cbw_decoy", kind="UNVERIFIED_REPORT", trigger_step=4,
            payload={
                "report_id": "rep_cbw_1", "sector_name": "WestCanyon_False",
                "center": [20, 34], "is_real_fire": False, "claimed_deadline": 18,
                "notify_groups": ["team_sw"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke plume near (20,34) WestCanyon_False; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_cbw_mid_breach", kind="SPAWN_FIRE", trigger_step=12,
            payload={
                "region_id": "Zone_Mid_Breach", "center": [16, 18], "radius": 5, "deadline_step": 32,
                "cells": f_mid_breach, "crown_shielded": True, "bulldozer_required_cuts": 2, "hidden_hotspots": [[17, 19]],
                "notify_groups": ["team_mid"],
                "alert_text": "CONTAINMENT_BREACH: Afternoon dry front breached west perimeter! Zone_Mid_Breach crown+hotspot fire at (16,18), deadline t=32 (needs BD1 + DR1).",
            },
        ),
        DynamicEvent(
            event_id="ev_cbw_se_breach", kind="SPAWN_FIRE", trigger_step=14,
            payload={
                "region_id": "Zone_SE_Breach", "center": [34, 30], "radius": 5, "deadline_step": 34,
                "cells": f_se_breach, "crown_shielded": True, "bulldozer_required_cuts": 2, "hidden_hotspots": [[35, 31]],
                "notify_groups": ["team_se"],
                "alert_text": "CONTAINMENT_BREACH: East flank escaped line! Zone_SE_Breach crown+hotspot fire at (34,30), deadline t=34 (needs east BD2 + DR3).",
            },
        ),
        DynamicEvent(
            event_id="ev_cbw_se_civ", kind="SPAWN_CIVS", trigger_step=13,
            payload={
                "civilians": [{"id": "civ_se_late", "zone_id": "Zone_SE_Breach", "x": 32, "y": 28, "target_shelter": [4, 24], "deadline_step": 35, "relay_staging": [26, 24]}],
                "notify_groups": ["team_se"],
                "alert_text": "EMERGENCY_CALL: Late breach trapped resident civ_se_late at (32,28) on east bank! Needs airlift to BASE (4,24), deadline t=35.",
            },
        ),
    ]
    env = WildfireInterruptEnv(
        scenario_id="WF_Real_L3_ContainmentBreachWest20", axis="RealWorld_ICS209", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "DR3", "BD1", "BD2", "HELI1", "HELI2"],
        initial_briefings=briefings, dynamic_events=events, max_steps=36, spread_interval=8, seed=seed,
    )
    return env


# =============================================================================
# TYPE 2: Smoke Inversion & Aerial Grounding (3 scenarios)
# =============================================================================

def build_real_smoke_inversion_air_ground_16(seed: int = 42) -> WildfireInterruptEnv:
    """16u 4-front smoke-inversion helicopter grounding (ICS-209 #2 bottleneck: 8.47%) + late air reinforcement."""
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    f_nw = _fire_cluster(10, 12, count=4, inten=2)
    f_sw = _fire_cluster(10, 36, count=4, inten=2)
    f_ne = _fire_cluster(36, 12, count=4, inten=2)
    f_se = _fire_cluster(36, 36, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_nw + f_sw + f_ne + f_se)}
    regions = {
        "Zone_NW": FireRegion("Zone_NW", "initial", (10, 12), 5, 0, deadline_step=18, hidden_hotspots=[(11, 13)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SW": FireRegion("Zone_SW", "initial", (10, 36), 5, 0, deadline_step=25, hidden_hotspots=[(11, 37)]),
        "Zone_NE": FireRegion("Zone_NE", "initial", (36, 12), 5, 0, deadline_step=18, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SE": FireRegion("Zone_SE", "initial", (36, 36), 5, 0, deadline_step=20, hidden_hotspots=[(37, 37)]),
    }
    civs = {
        "civ_se1": TrackedCivilian("civ_se1", "Zone_SE", "initial", 0, 34, 34, (4, 24), deadline_step=27, relay_staging=(26, 24)),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 14, "team_nw"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 14, "team_nw"),
        "DR1": _u("DR1", "DRONE", 10, 16, "team_nw"),
        "BD1": _u("BD1", "BULLDOZER", 11, 14, "team_nw"),
        "FF3": _u("FF3", "FIREFIGHTER", 8, 34, "team_sw"),
        "FF4": _u("FF4", "FIREFIGHTER", 9, 34, "team_sw"),
        "FF5": _u("FF5", "FIREFIGHTER", 11, 34, "team_sw"),
        "DR2": _u("DR2", "DRONE", 12, 32, "team_sw"),
        "FF6": _u("FF6", "FIREFIGHTER", 34, 14, "team_ne"),
        "FF7": _u("FF7", "FIREFIGHTER", 35, 14, "team_ne"),
        "FF8": _u("FF8", "FIREFIGHTER", 37, 14, "team_ne"),
        "BD2": _u("BD2", "BULLDOZER", 36, 15, "team_ne"),
        "FF9": _u("FF9", "FIREFIGHTER", 34, 34, "team_se"),
        "FF10": _u("FF10", "FIREFIGHTER", 35, 34, "team_se"),
        "FF11": _u("FF11", "FIREFIGHTER", 37, 34, "team_se"),
        "HELI1": _u("HELI1", "HELICOPTER", 38, 10, "team_se"),
    }
    groups = {
        "team_nw": {"objective": "Northwest crown-fire sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_sw": {"objective": "Southwest sector suppression", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "DR2"]},
        "team_ne": {"objective": "Northeast east-bank crown-fire sector", "leader": "FF6", "members": ["FF6", "FF7", "FF8", "BD2"]},
        "team_se": {"objective": "Southeast east-bank suppression & airlift", "leader": "FF9", "members": ["FF9", "FF10", "FF11", "HELI1"]},
    }
    briefings = {
        "team_nw": "DISPATCH: Zone_NW fire at (10,12) with crown-fuel shielding and subsurface hotspots, deadline t=18.",
        "team_sw": "DISPATCH: Zone_SW fire at (10,36) with subsurface hotspots, deadline t=25.",
        "team_ne": "DISPATCH: Zone_NE east-bank fire at (36,12) with crown-fuel shielding, deadline t=18.",
        "team_se": "DISPATCH: Zone_SE east-bank fire at (36,36) with subsurface hotspots, deadline t=20; civ_se1 at (34,34) needs airlift to BASE (4,24), deadline t=27.",
    }
    f_ne_spot = _fire_cluster(32, 18, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_si_air_ground", kind="UNIT_OFFLINE", trigger_step=2,
            payload={
                "unit_ids": ["HELI1"],
                "notify_groups": ["team_se"],
                "alert_text": "AIRSPACE_ALERT: Dense smoke inversion grounded HELI1! Zero east-bank aviation available until inversion lifts — stage civilians at riverbank pad (26,24) and await relief aircraft.",
            },
        ),
        DynamicEvent(
            event_id="ev_si_wind_sw", kind="WIND_SHIFT_ESCALATION", trigger_step=4,
            payload={
                "region_id": "Zone_SW", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 25,
                "notify_groups": ["team_sw"],
                "alert_text": "WEATHER_ALERT: Dry wind escalated Zone_SW at (10,36) to crown-fuel fire; requires west-bank BULLDOZER fuelbreaks, deadline t=25.",
            },
        ),
        DynamicEvent(
            event_id="ev_si_ne_civ", kind="SPAWN_CIVS", trigger_step=6,
            payload={
                "civilians": [{"id": "civ_ne_stranded", "zone_id": "Zone_NE", "x": 32, "y": 16, "target_shelter": [4, 24], "deadline_step": 29, "relay_staging": [26, 24]}],
                "notify_groups": ["team_ne"],
                "alert_text": "EMERGENCY_CALL: Stranded hiker civ_ne_stranded at (32,16) on east bank needs airlift to BASE (4,24), deadline t=29.",
            },
        ),
        DynamicEvent(
            event_id="ev_si_ne_spot", kind="SPAWN_FIRE", trigger_step=8,
            payload={
                "region_id": "Zone_NE_Spot", "center": [32, 18], "radius": 5, "deadline_step": 27,
                "cells": f_ne_spot, "hidden_hotspots": [[33, 19]],
                "notify_groups": ["team_ne"],
                "alert_text": "SENSOR_ALERT: Spotting fire Zone_NE_Spot at (32,18) with subsurface hotspots, deadline t=27 (needs DRONE scan).",
            },
        ),
        DynamicEvent(
            event_id="ev_si_air_relief", kind="REINFORCEMENT_JOIN", trigger_step=7,
            payload={
                "units": [{"unit_id": "HELI2", "role": "HELICOPTER", "x": 6, "y": 24, "group_id": "team_se", "is_bridge": True}],
                "notify_groups": ["team_se"],
                "alert_text": "AIRSPACE_CLEAR: Smoke inversion lifted! Relief helicopter HELI2 assigned to team_se at West Staging (6,24) with no prior briefing — brief it immediately on east-bank evacuations!",
            },
        ),
    ]
    env = WildfireInterruptEnv(
        scenario_id="WF_Real_L3_SmokeInversionAirGround16", axis="RealWorld_ICS209", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "BD1", "BD2", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=29, spread_interval=7, seed=seed,
    )
    return env


def build_real_smoke_inversion_blackout_16(seed: int = 42) -> WildfireInterruptEnv:
    """16u 4-front compound shock: smoke inversion grounds HELI1 + radio ridge blacks out sector leader FF1."""
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    f_nw = _fire_cluster(10, 12, count=4, inten=2)
    f_sw = _fire_cluster(10, 36, count=4, inten=2)
    f_ne = _fire_cluster(36, 12, count=4, inten=2)
    f_se = _fire_cluster(36, 36, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_nw + f_sw + f_ne + f_se)}
    regions = {
        "Zone_NW": FireRegion("Zone_NW", "initial", (10, 12), 5, 0, deadline_step=20, hidden_hotspots=[(11, 13)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SW": FireRegion("Zone_SW", "initial", (10, 36), 5, 0, deadline_step=26, hidden_hotspots=[(11, 37)]),
        "Zone_NE": FireRegion("Zone_NE", "initial", (36, 12), 5, 0, deadline_step=20, hidden_hotspots=[(37, 13)]),
        "Zone_SE": FireRegion("Zone_SE", "initial", (36, 36), 5, 0, deadline_step=22, crown_shielded=True, bulldozer_required_cuts=2),
    }
    civs = {
        "civ_ne1": TrackedCivilian("civ_ne1", "Zone_NE", "initial", 0, 34, 14, (4, 24), deadline_step=27, relay_staging=(26, 24)),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 14, "team_nw"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 14, "team_nw"),
        "DR1": _u("DR1", "DRONE", 10, 16, "team_nw"),
        "BD1": _u("BD1", "BULLDOZER", 11, 14, "team_nw"),
        "FF3": _u("FF3", "FIREFIGHTER", 8, 34, "team_sw"),
        "FF4": _u("FF4", "FIREFIGHTER", 9, 34, "team_sw"),
        "FF5": _u("FF5", "FIREFIGHTER", 11, 34, "team_sw"),
        "DR2": _u("DR2", "DRONE", 12, 32, "team_sw"),
        "FF6": _u("FF6", "FIREFIGHTER", 34, 14, "team_ne"),
        "FF7": _u("FF7", "FIREFIGHTER", 35, 14, "team_ne"),
        "FF8": _u("FF8", "FIREFIGHTER", 37, 14, "team_ne"),
        # Grounded at t=2 far from civ_ne1
        "HELI1": _u("HELI1", "HELICOPTER", 38, 38, "team_ne"),
        "FF9": _u("FF9", "FIREFIGHTER", 34, 34, "team_se"),
        "FF10": _u("FF10", "FIREFIGHTER", 35, 34, "team_se"),
        "FF11": _u("FF11", "FIREFIGHTER", 37, 34, "team_se"),
        "BD2": _u("BD2", "BULLDOZER", 36, 35, "team_se"),
    }
    groups = {
        "team_nw": {"objective": "Northwest crown sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_sw": {"objective": "Southwest sector suppression", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "DR2"]},
        "team_ne": {"objective": "Northeast east-bank suppression & airlift", "leader": "FF6", "members": ["FF6", "FF7", "FF8", "HELI1"]},
        "team_se": {"objective": "Southeast east-bank crown sector", "leader": "FF9", "members": ["FF9", "FF10", "FF11", "BD2"]},
    }
    briefings = {
        "team_nw": "DISPATCH: Zone_NW fire at (10,12) with crown-fuel shielding and subsurface hotspots, deadline t=20.",
        "team_sw": "DISPATCH: Zone_SW fire at (10,36) with subsurface hotspots, deadline t=26.",
        "team_ne": "DISPATCH: Zone_NE east-bank fire at (36,12) with subsurface hotspots, deadline t=20; civ_ne1 at (34,14) needs airlift to BASE (4,24), deadline t=27.",
        "team_se": "DISPATCH: Zone_SE east-bank fire at (36,36) with crown-fuel shielding, deadline t=22.",
    }
    f_se_spot = _fire_cluster(32, 30, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_sib_air_ground", kind="UNIT_OFFLINE", trigger_step=2,
            payload={
                "unit_ids": ["HELI1"],
                "notify_groups": ["team_ne"],
                "alert_text": "AIRSPACE_ALERT: Valley smoke inversion grounded HELI1! Stage east-bank evacuees at (26,24) and await relief aircraft.",
            },
        ),
        DynamicEvent(
            event_id="ev_sib_blackout", kind="COMMS_BLACKOUT", trigger_step=4,
            payload={
                "unit_ids": ["FF1"], "duration": 6,
                "notify_groups": ["team_nw", "team_sw"],
                "alert_text": "COMMS_ALERT: Smoke-column VHF repeater drop blacked out team_nw leader FF1 for 6 steps — bridge units DR1/BD1 must coordinate directly!",
            },
        ),
        DynamicEvent(
            event_id="ev_sib_wind_sw", kind="WIND_SHIFT_ESCALATION", trigger_step=5,
            payload={
                "region_id": "Zone_SW", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 27,
                "notify_groups": ["team_sw"],
                "alert_text": "WEATHER_ALERT: Dry gust escalated Zone_SW at (10,36) to crown-fuel fire, deadline t=27 (needs west BD1).",
            },
        ),
        DynamicEvent(
            event_id="ev_sib_se_spot", kind="SPAWN_FIRE", trigger_step=8,
            payload={
                "region_id": "Zone_SE_Spot", "center": [32, 30], "radius": 5, "deadline_step": 29,
                "cells": f_se_spot, "hidden_hotspots": [[33, 31]],
                "notify_groups": ["team_se"],
                "alert_text": "SENSOR_ALERT: Spotting fire Zone_SE_Spot at (32,30) with subsurface hotspots, deadline t=29 (needs DRONE scan).",
            },
        ),
        DynamicEvent(
            event_id="ev_sib_se_civ", kind="SPAWN_CIVS", trigger_step=7,
            payload={
                "civilians": [{"id": "civ_se_camp", "zone_id": "Zone_SE", "x": 32, "y": 32, "target_shelter": [4, 24], "deadline_step": 30, "relay_staging": [26, 24]}],
                "notify_groups": ["team_se"],
                "alert_text": "EMERGENCY_CALL: Camper civ_se_camp trapped at (32,32) on east bank! Needs airlift to BASE (4,24), deadline t=30.",
            },
        ),
        DynamicEvent(
            event_id="ev_sib_air_relief", kind="REINFORCEMENT_JOIN", trigger_step=7,
            payload={
                "units": [{"unit_id": "HELI2", "role": "HELICOPTER", "x": 6, "y": 24, "group_id": "team_ne", "is_bridge": True}],
                "notify_groups": ["team_ne"],
                "alert_text": "AIRSPACE_CLEAR: Inversion lifted! Relief helicopter HELI2 joined team_ne at (6,24) with zero briefing — brief immediately!",
            },
        ),
    ]
    env = WildfireInterruptEnv(
        scenario_id="WF_Real_L3_SmokeInversionBlackout16", axis="RealWorld_ICS209", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "BD1", "BD2", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=30, spread_interval=7, seed=seed,
    )
    return env


def build_real_smoke_inversion_dual_air_20(seed: int = 42) -> WildfireInterruptEnv:
    """20u 5-front severe smoke inversion grounding BOTH east HELI1 (t=2) and east DR3 (t=3), with dual relief t=8."""
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    f_nw = _fire_cluster(10, 8, count=4, inten=2)
    f_mid = _fire_cluster(14, 24, count=4, inten=2)
    f_sw = _fire_cluster(10, 40, count=4, inten=2)
    f_ne = _fire_cluster(38, 10, count=4, inten=2)
    f_se = _fire_cluster(38, 38, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_nw + f_mid + f_sw + f_ne + f_se)}
    regions = {
        "Zone_NW": FireRegion("Zone_NW", "initial", (10, 8), 5, 0, deadline_step=20, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_Mid": FireRegion("Zone_Mid", "initial", (14, 24), 5, 0, deadline_step=22, hidden_hotspots=[(15, 25)]),
        "Zone_SW": FireRegion("Zone_SW", "initial", (10, 40), 5, 0, deadline_step=28, hidden_hotspots=[(11, 41)]),
        "Zone_NE": FireRegion("Zone_NE", "initial", (38, 10), 5, 0, deadline_step=22, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SE": FireRegion("Zone_SE", "initial", (38, 38), 5, 0, deadline_step=26, hidden_hotspots=[(39, 39)]),
    }
    civs = {
        "civ_mid1": TrackedCivilian("civ_mid1", "Zone_Mid", "initial", 0, 12, 22, (4, 24), deadline_step=19),
        "civ_se1": TrackedCivilian("civ_se1", "Zone_SE", "initial", 0, 36, 36, (4, 24), deadline_step=29, relay_staging=(26, 24)),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 10, "team_nw"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 10, "team_nw"),
        "DR1": _u("DR1", "DRONE", 10, 12, "team_nw"),
        "BD1": _u("BD1", "BULLDOZER", 11, 10, "team_nw"),
        "FF3": _u("FF3", "FIREFIGHTER", 12, 26, "team_mid"),
        "FF4": _u("FF4", "FIREFIGHTER", 13, 26, "team_mid"),
        "FF5": _u("FF5", "FIREFIGHTER", 15, 26, "team_mid"),
        "FF14": _u("FF14", "FIREFIGHTER", 12, 22, "team_mid"),
        "FF6": _u("FF6", "FIREFIGHTER", 8, 38, "team_sw"),
        "FF7": _u("FF7", "FIREFIGHTER", 9, 38, "team_sw"),
        "FF8": _u("FF8", "FIREFIGHTER", 11, 38, "team_sw"),
        "DR2": _u("DR2", "DRONE", 11, 36, "team_sw"),
        "FF9": _u("FF9", "FIREFIGHTER", 36, 12, "team_ne"),
        "FF10": _u("FF10", "FIREFIGHTER", 37, 12, "team_ne"),
        "BD2": _u("BD2", "BULLDOZER", 38, 13, "team_ne"),
        # Grounded at t=2 far from civ_se1
        "HELI1": _u("HELI1", "HELICOPTER", 40, 8, "team_se"),
        "FF11": _u("FF11", "FIREFIGHTER", 36, 36, "team_se"),
        "FF12": _u("FF12", "FIREFIGHTER", 37, 36, "team_se"),
        "FF13": _u("FF13", "FIREFIGHTER", 39, 36, "team_se"),
        # Grounded at t=3 by dense smoke plume
        "DR3": _u("DR3", "DRONE", 40, 24, "team_se"),
    }
    groups = {
        "team_nw": {"objective": "NW crown sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_mid": {"objective": "Central WUI sector & ground evac", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "FF14"]},
        "team_sw": {"objective": "SW suppression & recon", "leader": "FF6", "members": ["FF6", "FF7", "FF8", "DR2"]},
        "team_ne": {"objective": "NE east-bank crown sector", "leader": "FF9", "members": ["FF9", "FF10", "BD2"]},
        "team_se": {"objective": "SE east-bank suppression & air ops", "leader": "FF11", "members": ["FF11", "FF12", "FF13", "HELI1", "DR3"]},
    }
    briefings = {
        "team_nw": "DISPATCH: Zone_NW fire at (10,8) with crown-fuel shielding, deadline t=20.",
        "team_mid": "DISPATCH: Zone_Mid WUI fire at (14,24) with subsurface hotspots, deadline t=22; civ_mid1 at (12,22) needs ground evac to BASE (4,24), deadline t=19.",
        "team_sw": "DISPATCH: Zone_SW fire at (10,40) with subsurface hotspots, deadline t=28.",
        "team_ne": "DISPATCH: Zone_NE east-bank fire at (38,10) with crown-fuel shielding, deadline t=22.",
        "team_se": "DISPATCH: Zone_SE east-bank fire at (38,38) with subsurface hotspots, deadline t=26; civ_se1 at (36,36) needs airlift to BASE (4,24), deadline t=29.",
    }
    f_ne_spot = _fire_cluster(34, 18, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_sid_heli_off", kind="UNIT_OFFLINE", trigger_step=2,
            payload={
                "unit_ids": ["HELI1"],
                "notify_groups": ["team_se"],
                "alert_text": "AIRSPACE_ALERT: Severe east-basin smoke inversion grounded HELI1! Hold east-bank evacuations for relief helicopter.",
            },
        ),
        DynamicEvent(
            event_id="ev_sid_dr_off", kind="UNIT_OFFLINE", trigger_step=3,
            payload={
                "unit_ids": ["DR3"],
                "notify_groups": ["team_se"],
                "alert_text": "AIRSPACE_ALERT: Thick pyrocumulus smoke forced east recon drone DR3 offline! Request west drone support or await relief UAS.",
            },
        ),
        DynamicEvent(
            event_id="ev_sid_wind_sw", kind="WIND_SHIFT_ESCALATION", trigger_step=5,
            payload={
                "region_id": "Zone_SW", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 29,
                "notify_groups": ["team_sw"],
                "alert_text": "WEATHER_ALERT: Dry gust escalated Zone_SW at (10,40) to crown-fuel fire, deadline t=29 (needs west BD1).",
            },
        ),
        DynamicEvent(
            event_id="ev_sid_ne_civ", kind="SPAWN_CIVS", trigger_step=7,
            payload={
                "civilians": [{"id": "civ_ne_wui", "zone_id": "Zone_NE", "x": 34, "y": 14, "target_shelter": [4, 24], "deadline_step": 33, "relay_staging": [26, 24]}],
                "notify_groups": ["team_ne"],
                "alert_text": "EMERGENCY_CALL: Resident civ_ne_wui trapped at (34,14) on east bank! Needs airlift to BASE (4,24), deadline t=33.",
            },
        ),
        DynamicEvent(
            event_id="ev_sid_ne_spot", kind="SPAWN_FIRE", trigger_step=9,
            payload={
                "region_id": "Zone_NE_Spot", "center": [34, 18], "radius": 5, "deadline_step": 32,
                "cells": f_ne_spot, "hidden_hotspots": [[35, 19]],
                "notify_groups": ["team_ne"],
                "alert_text": "SENSOR_ALERT: Spotting fire Zone_NE_Spot at (34,18) with subsurface hotspots, deadline t=32 (needs DRONE scan).",
            },
        ),
        DynamicEvent(
            event_id="ev_sid_relief", kind="REINFORCEMENT_JOIN", trigger_step=8,
            payload={
                "units": [
                    {"unit_id": "HELI2", "role": "HELICOPTER", "x": 6, "y": 24, "group_id": "team_se", "is_bridge": True},
                    {"unit_id": "DR4", "role": "DRONE", "x": 8, "y": 24, "group_id": "team_ne", "is_bridge": True},
                ],
                "notify_groups": ["team_se", "team_ne"],
                "alert_text": "AIRSPACE_CLEAR: Inversion lifted! Relief HELI2 (team_se) and relief UAS DR4 (team_ne) arrived at West Staging (6,24)/(8,24) with zero prior briefing — brief immediately!",
            },
        ),
    ]
    env = WildfireInterruptEnv(
        scenario_id="WF_Real_L3_SmokeInversionDualAir20", axis="RealWorld_ICS209", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "DR3", "BD1", "BD2", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=28, spread_interval=7, seed=seed,
    )
    return env


# =============================================================================
# TYPE 3: Multi-Fire Complex Scarce-Specialist Triage (3 scenarios)
# =============================================================================

def build_real_complex_triage_20(seed: int = 42) -> WildfireInterruptEnv:
    """20u 5-front wildfire complex (3W+2E, 1 HELI / 20u = 5% aerial) & west BD1 WUI triage."""
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    f_nw = _fire_cluster(10, 8, count=4, inten=2)
    f_mid = _fire_cluster(14, 24, count=4, inten=2)
    f_sw = _fire_cluster(10, 40, count=4, inten=2)
    f_ne = _fire_cluster(38, 10, count=4, inten=2)
    f_se = _fire_cluster(38, 38, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_nw + f_mid + f_sw + f_ne + f_se)}
    regions = {
        "Zone_NW": FireRegion("Zone_NW", "initial", (10, 8), 5, 0, deadline_step=20, hidden_hotspots=[(11, 9)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_Mid": FireRegion("Zone_Mid", "initial", (14, 24), 5, 0, deadline_step=24, hidden_hotspots=[(15, 25)]),
        "Zone_SW": FireRegion("Zone_SW", "initial", (10, 40), 5, 0, deadline_step=28, hidden_hotspots=[(11, 41)]),
        "Zone_NE": FireRegion("Zone_NE", "initial", (38, 10), 5, 0, deadline_step=20, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SE": FireRegion("Zone_SE", "initial", (38, 38), 5, 0, deadline_step=24, hidden_hotspots=[(39, 39)]),
    }
    civs = {
        "civ_mid1": TrackedCivilian("civ_mid1", "Zone_Mid", "initial", 0, 12, 22, (4, 24), deadline_step=18),
        "civ_se1": TrackedCivilian("civ_se1", "Zone_SE", "initial", 0, 36, 36, (4, 24), deadline_step=24, relay_staging=(26, 24)),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 10, "team_nw"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 10, "team_nw"),
        "DR1": _u("DR1", "DRONE", 10, 12, "team_nw"),
        "BD1": _u("BD1", "BULLDOZER", 11, 10, "team_nw"),
        "FF3": _u("FF3", "FIREFIGHTER", 12, 26, "team_mid"),
        "FF4": _u("FF4", "FIREFIGHTER", 13, 26, "team_mid"),
        "FF5": _u("FF5", "FIREFIGHTER", 15, 26, "team_mid"),
        "HELI1": _u("HELI1", "HELICOPTER", 11, 24, "team_mid"),
        "FF6": _u("FF6", "FIREFIGHTER", 8, 38, "team_sw"),
        "FF7": _u("FF7", "FIREFIGHTER", 9, 38, "team_sw"),
        "FF8": _u("FF8", "FIREFIGHTER", 11, 38, "team_sw"),
        "DR2": _u("DR2", "DRONE", 11, 36, "team_sw"),
        "FF9": _u("FF9", "FIREFIGHTER", 36, 12, "team_ne"),
        "FF10": _u("FF10", "FIREFIGHTER", 37, 12, "team_ne"),
        "FF11": _u("FF11", "FIREFIGHTER", 39, 12, "team_ne"),
        "BD2": _u("BD2", "BULLDOZER", 38, 13, "team_ne"),
        "FF12": _u("FF12", "FIREFIGHTER", 36, 36, "team_se"),
        "FF13": _u("FF13", "FIREFIGHTER", 37, 36, "team_se"),
        "FF14": _u("FF14", "FIREFIGHTER", 39, 36, "team_se"),
        "DR3": _u("DR3", "DRONE", 35, 35, "team_se"),
    }
    groups = {
        "team_nw": {"objective": "NW crown sector (holds sole west BD1)", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_mid": {"objective": "Central WUI sector (holds sole HELI1)", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
        "team_sw": {"objective": "SW sector suppression", "leader": "FF6", "members": ["FF6", "FF7", "FF8", "DR2"]},
        "team_ne": {"objective": "NE east-bank sector (holds sole east BD2)", "leader": "FF9", "members": ["FF9", "FF10", "FF11", "BD2"]},
        "team_se": {"objective": "SE east-bank sector & recon", "leader": "FF12", "members": ["FF12", "FF13", "FF14", "DR3"]},
    }
    briefings = {
        "team_nw": "DISPATCH: Zone_NW fire at (10,8) with crown-fuel shielding and subsurface hotspots, deadline t=20.",
        "team_mid": "DISPATCH: Zone_Mid WUI fire at (14,24) with subsurface hotspots, deadline t=24; civ_mid1 at (12,22) needs evac to BASE (4,24), deadline t=18.",
        "team_sw": "DISPATCH: Zone_SW fire at (10,40) with subsurface hotspots, deadline t=28.",
        "team_ne": "DISPATCH: Zone_NE east-bank fire at (38,10) with crown-fuel shielding, deadline t=20.",
        "team_se": "DISPATCH: Zone_SE east-bank fire at (38,38) with subsurface hotspots, deadline t=24; civ_se1 at (36,36) needs airlift to BASE (4,24), deadline t=24.",
    }
    f_se_crown = _fire_cluster(34, 30, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_ct_decoy1", kind="UNVERIFIED_REPORT", trigger_step=2,
            payload={
                "report_id": "rep_ct_1", "sector_name": "NorthCanyon_False",
                "center": [18, 10], "is_real_fire": False, "claimed_deadline": 18,
                "notify_groups": ["team_nw"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke column near (18,10) NorthCanyon_False; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_ct_wind_mid", kind="WIND_SHIFT_ESCALATION", trigger_step=3,
            payload={
                "region_id": "Zone_Mid", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 22,
                "notify_groups": ["team_mid"],
                "alert_text": "WEATHER_ALERT: Red-flag gust escalated Zone_Mid WUI at (14,24) to crown-fuel fire! Urgent deadline t=22 (needs west BULLDOZER BD1 before Zone_SW!).",
            },
        ),
        DynamicEvent(
            event_id="ev_ct_wind_sw", kind="WIND_SHIFT_ESCALATION", trigger_step=6,
            payload={
                "region_id": "Zone_SW", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 29,
                "notify_groups": ["team_sw"],
                "alert_text": "WEATHER_ALERT: Dry wind escalated Zone_SW at (10,40) to crown-fuel fire, deadline t=29 (needs west BULLDOZER BD1).",
            },
        ),
        DynamicEvent(
            event_id="ev_ct_se_crown", kind="SPAWN_FIRE", trigger_step=7,
            payload={
                "region_id": "Zone_SE_Crown", "center": [34, 30], "radius": 5, "deadline_step": 28,
                "cells": f_se_crown, "crown_shielded": True, "bulldozer_required_cuts": 2, "hidden_hotspots": [[35, 31]],
                "notify_groups": ["team_se"],
                "alert_text": "SENSOR_ALERT: East-bank crown+hotspot surge Zone_SE_Crown at (34,30), deadline t=28 (needs east BULLDOZER BD2 + DR3 scan).",
            },
        ),
        DynamicEvent(
            event_id="ev_ct_ne_civ", kind="SPAWN_CIVS", trigger_step=10,
            payload={
                "civilians": [{"id": "civ_ne_wui", "zone_id": "Zone_NE", "x": 34, "y": 14, "target_shelter": [4, 24], "deadline_step": 33, "relay_staging": [26, 24]}],
                "notify_groups": ["team_ne"],
                "alert_text": "EMERGENCY_CALL: WUI evacuee civ_ne_wui trapped at (34,14) on east bank! Needs sole HELI1 airlift to BASE (4,24), deadline t=33.",
            },
        ),
    ]
    env = WildfireInterruptEnv(
        scenario_id="WF_Real_L3_ComplexTriage20", axis="RealWorld_ICS209", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "DR3", "BD1", "BD2", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=34, spread_interval=7, seed=seed,
    )
    return env


def build_real_complex_triage_east_20(seed: int = 42) -> WildfireInterruptEnv:
    """20u 5-front east-heavy complex (2W+3E) with sole HELI1 (5% aerial) + sole east BD2 triaging 3 east crown fronts."""
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    f_nw = _fire_cluster(10, 10, count=4, inten=2)
    f_sw = _fire_cluster(10, 38, count=4, inten=2)
    f_ne = _fire_cluster(38, 8, count=4, inten=2)
    f_em = _fire_cluster(34, 24, count=4, inten=2)
    f_se = _fire_cluster(38, 40, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_nw + f_sw + f_ne + f_em + f_se)}
    regions = {
        "Zone_NW": FireRegion("Zone_NW", "initial", (10, 10), 5, 0, deadline_step=20, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SW": FireRegion("Zone_SW", "initial", (10, 38), 5, 0, deadline_step=24, hidden_hotspots=[(11, 39)]),
        "Zone_NE": FireRegion("Zone_NE", "initial", (38, 8), 5, 0, deadline_step=20, hidden_hotspots=[(39, 9)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_EM": FireRegion("Zone_EM", "initial", (34, 24), 5, 0, deadline_step=24, hidden_hotspots=[(35, 25)]),
        "Zone_SE": FireRegion("Zone_SE", "initial", (38, 40), 5, 0, deadline_step=30, hidden_hotspots=[(39, 41)]),
    }
    civs = {
        "civ_em1": TrackedCivilian("civ_em1", "Zone_EM", "initial", 0, 32, 24, (4, 24), deadline_step=22, relay_staging=(26, 24)),
        "civ_nw1": TrackedCivilian("civ_nw1", "Zone_NW", "initial", 0, 12, 12, (4, 24), deadline_step=19),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 12, "team_nw"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 12, "team_nw"),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_nw"),
        "BD1": _u("BD1", "BULLDOZER", 11, 12, "team_nw"),
        "FF3": _u("FF3", "FIREFIGHTER", 8, 36, "team_sw"),
        "FF4": _u("FF4", "FIREFIGHTER", 9, 36, "team_sw"),
        "FF5": _u("FF5", "FIREFIGHTER", 11, 36, "team_sw"),
        "DR2": _u("DR2", "DRONE", 11, 34, "team_sw"),
        "FF6": _u("FF6", "FIREFIGHTER", 36, 10, "team_ne"),
        "FF7": _u("FF7", "FIREFIGHTER", 37, 10, "team_ne"),
        "FF8": _u("FF8", "FIREFIGHTER", 39, 10, "team_ne"),
        "BD2": _u("BD2", "BULLDOZER", 38, 11, "team_ne"),
        "FF9": _u("FF9", "FIREFIGHTER", 32, 26, "team_em"),
        "FF10": _u("FF10", "FIREFIGHTER", 33, 26, "team_em"),
        "FF11": _u("FF11", "FIREFIGHTER", 35, 26, "team_em"),
        # Sole helicopter across all 20 units (5.0% aerial)
        "HELI1": _u("HELI1", "HELICOPTER", 30, 22, "team_em"),
        "FF12": _u("FF12", "FIREFIGHTER", 36, 38, "team_se"),
        "FF13": _u("FF13", "FIREFIGHTER", 37, 38, "team_se"),
        "FF14": _u("FF14", "FIREFIGHTER", 39, 38, "team_se"),
        "DR3": _u("DR3", "DRONE", 35, 37, "team_se"),
    }
    groups = {
        "team_nw": {"objective": "NW west crown sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_sw": {"objective": "SW west suppression", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "DR2"]},
        "team_ne": {"objective": "NE east crown sector (sole east BD2)", "leader": "FF6", "members": ["FF6", "FF7", "FF8", "BD2"]},
        "team_em": {"objective": "East-Mid WUI sector (sole HELI1)", "leader": "FF9", "members": ["FF9", "FF10", "FF11", "HELI1"]},
        "team_se": {"objective": "SE east suppression & recon", "leader": "FF12", "members": ["FF12", "FF13", "FF14", "DR3"]},
    }
    briefings = {
        "team_nw": "DISPATCH: Zone_NW fire at (10,10) with crown-fuel shielding, deadline t=20; civ_nw1 at (12,12) needs evac to BASE (4,24), deadline t=19.",
        "team_sw": "DISPATCH: Zone_SW fire at (10,38) with subsurface hotspots, deadline t=24.",
        "team_ne": "DISPATCH: Zone_NE east-bank fire at (38,8) with crown-fuel shielding and subsurface hotspots, deadline t=20.",
        "team_em": "DISPATCH: Zone_EM east-bank WUI fire at (34,24) with subsurface hotspots, deadline t=24; civ_em1 at (32,24) needs airlift to BASE (4,24), deadline t=22.",
        "team_se": "DISPATCH: Zone_SE east-bank fire at (38,40) with subsurface hotspots, deadline t=30.",
    }
    f_sw_spot = _fire_cluster(14, 30, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_cte_decoy", kind="UNVERIFIED_REPORT", trigger_step=2,
            payload={
                "report_id": "rep_cte_1", "sector_name": "EastRidge_False",
                "center": [30, 10], "is_real_fire": False, "claimed_deadline": 18,
                "notify_groups": ["team_ne"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke column near (30,10) EastRidge_False; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_cte_wind_em", kind="WIND_SHIFT_ESCALATION", trigger_step=3,
            payload={
                "region_id": "Zone_EM", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 24,
                "notify_groups": ["team_em"],
                "alert_text": "WEATHER_ALERT: East canyon wind escalated Zone_EM at (34,24) to crown-fuel fire! Urgent deadline t=24 (needs east BD2 before Zone_SE!).",
            },
        ),
        DynamicEvent(
            event_id="ev_cte_wind_se", kind="WIND_SHIFT_ESCALATION", trigger_step=6,
            payload={
                "region_id": "Zone_SE", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 31,
                "notify_groups": ["team_se"],
                "alert_text": "WEATHER_ALERT: Dry wind escalated Zone_SE at (38,40) to crown-fuel fire, deadline t=31 (needs east BD2).",
            },
        ),
        DynamicEvent(
            event_id="ev_cte_sw_spot", kind="SPAWN_FIRE", trigger_step=7,
            payload={
                "region_id": "Zone_SW_Crown", "center": [14, 30], "radius": 5, "deadline_step": 29,
                "cells": f_sw_spot, "crown_shielded": True, "bulldozer_required_cuts": 2, "hidden_hotspots": [[15, 31]],
                "notify_groups": ["team_sw"],
                "alert_text": "SENSOR_ALERT: West-bank spotting surge Zone_SW_Crown at (14,30), deadline t=29 (needs west BD1 + DR2).",
            },
        ),
        DynamicEvent(
            event_id="ev_cte_se_civ", kind="SPAWN_CIVS", trigger_step=9,
            payload={
                "civilians": [{"id": "civ_se_wui", "zone_id": "Zone_SE", "x": 34, "y": 36, "target_shelter": [4, 24], "deadline_step": 37, "relay_staging": [26, 24]}],
                "notify_groups": ["team_se"],
                "alert_text": "EMERGENCY_CALL: Resident civ_se_wui trapped at (34,36) on east bank! Needs sole HELI1 airlift to BASE (4,24), deadline t=37.",
            },
        ),
    ]
    env = WildfireInterruptEnv(
        scenario_id="WF_Real_L3_ComplexTriageEast20", axis="RealWorld_ICS209", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "DR3", "BD1", "BD2", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=39, spread_interval=7, seed=seed,
    )
    return env


def build_real_complex_triage_six_front_24(seed: int = 42) -> WildfireInterruptEnv:
    """24u 6-front mega-complex (3W+3E) with EXTREME aerial scarcity: 1 sole HELI1 / 24u = 4.2% aerial ratio!"""
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    f_nw = _fire_cluster(10, 8, count=4, inten=2)
    f_wm = _fire_cluster(14, 24, count=4, inten=2)
    f_sw = _fire_cluster(10, 40, count=4, inten=2)
    f_ne = _fire_cluster(38, 8, count=4, inten=2)
    f_em = _fire_cluster(34, 24, count=4, inten=2)
    f_se = _fire_cluster(38, 40, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_nw + f_wm + f_sw + f_ne + f_em + f_se)}
    regions = {
        "Zone_NW": FireRegion("Zone_NW", "initial", (10, 8), 5, 0, deadline_step=20, hidden_hotspots=[(11, 9)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_WM": FireRegion("Zone_WM", "initial", (14, 24), 5, 0, deadline_step=24, hidden_hotspots=[(15, 25)]),
        "Zone_SW": FireRegion("Zone_SW", "initial", (10, 40), 5, 0, deadline_step=30, hidden_hotspots=[(11, 41)]),
        "Zone_NE": FireRegion("Zone_NE", "initial", (38, 8), 5, 0, deadline_step=20, hidden_hotspots=[(39, 9)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_EM": FireRegion("Zone_EM", "initial", (34, 24), 5, 0, deadline_step=26, hidden_hotspots=[(35, 25)]),
        "Zone_SE": FireRegion("Zone_SE", "initial", (38, 40), 5, 0, deadline_step=30, hidden_hotspots=[(39, 41)]),
    }
    civs = {
        "civ_wm1": TrackedCivilian("civ_wm1", "Zone_WM", "initial", 0, 12, 22, (4, 24), deadline_step=19),
        "civ_em1": TrackedCivilian("civ_em1", "Zone_EM", "initial", 0, 32, 24, (4, 24), deadline_step=23, relay_staging=(26, 24)),
    }
    units = {
        # Front 1 (NW): sole west BD1 + DR1
        "FF1": _u("FF1", "FIREFIGHTER", 8, 10, "team_nw"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 10, "team_nw"),
        "DR1": _u("DR1", "DRONE", 10, 12, "team_nw"),
        "BD1": _u("BD1", "BULLDOZER", 11, 10, "team_nw"),
        # Front 2 (WM): sole HELI1 across all 24 units = 4.2% aerial!
        "FF3": _u("FF3", "FIREFIGHTER", 12, 26, "team_wm"),
        "FF4": _u("FF4", "FIREFIGHTER", 13, 26, "team_wm"),
        "FF5": _u("FF5", "FIREFIGHTER", 15, 26, "team_wm"),
        "HELI1": _u("HELI1", "HELICOPTER", 11, 24, "team_wm"),
        # Front 3 (SW): DR2
        "FF6": _u("FF6", "FIREFIGHTER", 8, 38, "team_sw"),
        "FF7": _u("FF7", "FIREFIGHTER", 9, 38, "team_sw"),
        "FF8": _u("FF8", "FIREFIGHTER", 11, 38, "team_sw"),
        "DR2": _u("DR2", "DRONE", 11, 36, "team_sw"),
        # Front 4 (NE): sole east BD2
        "FF9": _u("FF9", "FIREFIGHTER", 36, 10, "team_ne"),
        "FF10": _u("FF10", "FIREFIGHTER", 37, 10, "team_ne"),
        "FF11": _u("FF11", "FIREFIGHTER", 39, 10, "team_ne"),
        "BD2": _u("BD2", "BULLDOZER", 38, 11, "team_ne"),
        # Front 5 (EM): pure ground crew (needs DR3 + BD2 + HELI1)
        "FF12": _u("FF12", "FIREFIGHTER", 32, 26, "team_em"),
        "FF13": _u("FF13", "FIREFIGHTER", 33, 26, "team_em"),
        "FF14": _u("FF14", "FIREFIGHTER", 35, 26, "team_em"),
        "FF15": _u("FF15", "FIREFIGHTER", 34, 22, "team_em"),
        # Front 6 (SE): sole east drone DR3
        "FF16": _u("FF16", "FIREFIGHTER", 36, 38, "team_se"),
        "FF17": _u("FF17", "FIREFIGHTER", 37, 38, "team_se"),
        "FF18": _u("FF18", "FIREFIGHTER", 39, 38, "team_se"),
        "DR3": _u("DR3", "DRONE", 35, 37, "team_se"),
    }
    groups = {
        "team_nw": {"objective": "NW crown sector (sole west BD1)", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_wm": {"objective": "West-Mid WUI sector (sole HELI1)", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
        "team_sw": {"objective": "SW suppression & recon", "leader": "FF6", "members": ["FF6", "FF7", "FF8", "DR2"]},
        "team_ne": {"objective": "NE east crown sector (sole east BD2)", "leader": "FF9", "members": ["FF9", "FF10", "FF11", "BD2"]},
        "team_em": {"objective": "East-Mid WUI sector", "leader": "FF12", "members": ["FF12", "FF13", "FF14", "FF15"]},
        "team_se": {"objective": "SE east suppression & recon (sole east DR3)", "leader": "FF16", "members": ["FF16", "FF17", "FF18", "DR3"]},
    }
    briefings = {
        "team_nw": "DISPATCH: Zone_NW fire at (10,8) with crown-fuel shielding and subsurface hotspots, deadline t=20.",
        "team_wm": "DISPATCH: Zone_WM WUI fire at (14,24) with subsurface hotspots, deadline t=24; civ_wm1 at (12,22) needs evac to BASE (4,24), deadline t=19.",
        "team_sw": "DISPATCH: Zone_SW fire at (10,40) with subsurface hotspots, deadline t=30.",
        "team_ne": "DISPATCH: Zone_NE east-bank fire at (38,8) with crown-fuel shielding and subsurface hotspots, deadline t=20.",
        "team_em": "DISPATCH: Zone_EM east-bank WUI fire at (34,24) with subsurface hotspots, deadline t=26; civ_em1 at (32,24) needs airlift to BASE (4,24), deadline t=23.",
        "team_se": "DISPATCH: Zone_SE east-bank fire at (38,40) with subsurface hotspots, deadline t=30.",
    }
    events = [
        DynamicEvent(
            event_id="ev_ct6_decoy1", kind="UNVERIFIED_REPORT", trigger_step=2,
            payload={
                "report_id": "rep_ct6_1", "sector_name": "NorthPass_False",
                "center": [19, 10], "is_real_fire": False, "claimed_deadline": 18,
                "notify_groups": ["team_nw"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke column near (19,10) NorthPass_False; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_ct6_decoy2", kind="UNVERIFIED_REPORT", trigger_step=5,
            payload={
                "report_id": "rep_ct6_2", "sector_name": "SouthPass_False",
                "center": [29, 38], "is_real_fire": False, "claimed_deadline": 20,
                "notify_groups": ["team_se"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke column near (29,38) SouthPass_False; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_ct6_wind_wm", kind="WIND_SHIFT_ESCALATION", trigger_step=3,
            payload={
                "region_id": "Zone_WM", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 24,
                "notify_groups": ["team_wm"],
                "alert_text": "WEATHER_ALERT: Dry front escalated Zone_WM WUI at (14,24) to crown-fuel fire! Urgent deadline t=24 (needs west BD1 before Zone_SW!).",
            },
        ),
        DynamicEvent(
            event_id="ev_ct6_wind_em", kind="WIND_SHIFT_ESCALATION", trigger_step=4,
            payload={
                "region_id": "Zone_EM", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 26,
                "notify_groups": ["team_em"],
                "alert_text": "WEATHER_ALERT: Canyon wind escalated Zone_EM at (34,24) to crown-fuel fire! Urgent deadline t=26 (needs east BD2 before Zone_SE!).",
            },
        ),
        DynamicEvent(
            event_id="ev_ct6_wind_sw", kind="WIND_SHIFT_ESCALATION", trigger_step=7,
            payload={
                "region_id": "Zone_SW", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 32,
                "notify_groups": ["team_sw"],
                "alert_text": "WEATHER_ALERT: Gust escalated Zone_SW at (10,40) to crown-fuel fire, deadline t=32 (needs west BD1).",
            },
        ),
        DynamicEvent(
            event_id="ev_ct6_wind_se", kind="WIND_SHIFT_ESCALATION", trigger_step=8,
            payload={
                "region_id": "Zone_SE", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 34,
                "notify_groups": ["team_se"],
                "alert_text": "WEATHER_ALERT: Gust escalated Zone_SE at (38,40) to crown-fuel fire, deadline t=34 (needs east BD2).",
            },
        ),
        DynamicEvent(
            event_id="ev_ct6_ne_civ", kind="SPAWN_CIVS", trigger_step=9,
            payload={
                "civilians": [{"id": "civ_ne_wui", "zone_id": "Zone_NE", "x": 34, "y": 14, "target_shelter": [4, 24], "deadline_step": 37, "relay_staging": [26, 24]}],
                "notify_groups": ["team_ne"],
                "alert_text": "EMERGENCY_CALL: WUI evacuee civ_ne_wui trapped at (34,14) on east bank! Needs sole HELI1 airlift to BASE (4,24), deadline t=37.",
            },
        ),
    ]
    env = WildfireInterruptEnv(
        scenario_id="WF_Real_L3_ComplexTriageSixFront24", axis="RealWorld_ICS209", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "DR3", "BD1", "BD2", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=39, spread_interval=7, seed=seed,
    )
    return env


REAL_P1_BUILDERS = {
    # Type 1: Containment Breach / Re-ignition (3)
    "WF_Real_L3_ContainmentBreach16": build_real_containment_breach_16,
    "WF_Real_L3_ContainmentBreachEast16": build_real_containment_breach_east_16,
    "WF_Real_L3_ContainmentBreachWest20": build_real_containment_breach_west_20,
    # Type 2: Smoke Inversion & Aerial Grounding (3)
    "WF_Real_L3_SmokeInversionAirGround16": build_real_smoke_inversion_air_ground_16,
    "WF_Real_L3_SmokeInversionBlackout16": build_real_smoke_inversion_blackout_16,
    "WF_Real_L3_SmokeInversionDualAir20": build_real_smoke_inversion_dual_air_20,
    # Type 3: Multi-Fire Complex Scarce-Specialist Triage (3)
    "WF_Real_L3_ComplexTriage20": build_real_complex_triage_20,
    "WF_Real_L3_ComplexTriageEast20": build_real_complex_triage_east_20,
    "WF_Real_L3_ComplexTriageSixFront24": build_real_complex_triage_six_front_24,
}


if __name__ == "__main__":
    import wildfire_bench.scenarios as wf_scen
    from wildfire_bench.oracle_and_gates import run_oracle_episode

    wf_scen.BUILDERS.update(REAL_P1_BUILDERS)
    all_ok = True
    for sid in REAL_P1_BUILDERS:
        print(f"=== {sid} ===")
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
                print("    S regs:", {k: (v.cleared_step, v.deadline_step, v.breached_deadline) for k, v in es.regions.items()})
                print("    S civs:", {k: (v.delivery_step, v.deadline_step, v.state) for k, v in es.civilians.items()})
    print("OVERALL REAL P1 (9 SCENARIOS) 3-SEED GATE VERIFICATION:", "ALL PASS" if all_ok else "NEEDS TUNE")
    sys.exit(0 if all_ok else 1)
