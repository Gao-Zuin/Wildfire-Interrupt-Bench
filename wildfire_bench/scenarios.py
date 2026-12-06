#!/usr/bin/env python3
"""Seven Zero-Spoiler, Physics-Pure Canonical Scenarios for Wildfire-Interrupt-Bench (v0.2).

Design guarantees:
  1. Zero Spoiler Alerts: Event texts report ONLY raw sensor/radio observations — NO coaching!
  2. Zero Dead-Weight Roles: Every deployed unit (DRONE, BULLDOZER, FIREFIGHTER, HELICOPTER) has genuine physical work.
  3. 50/50 Paired Calibration (`UnverifiedFalse` + `UnverifiedReal`): Both Type I Deafness and Type II Hijacking
     fail via pure physical consequences (real fire burns asset vs. primary fire breaches deadline), zero admin rules!
  4. Explicit Tight-Frontier Tier (`L3_Tight`): Tight slack (12%–25%) punishing suboptimal routing/ordering!
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from .engine import (
    FOREST,
    OPEN,
    RIVER,
    SHELTER,
    STAGING,
    UNIT_SPECS,
    WATER,
    DynamicEvent,
    FireRegion,
    TrackedCivilian,
    UnitState,
    WildfireInterruptEnv,
)

ALL_7_SCENARIOS = [
    "WF_DynTask_L2_SurgePreempt",
    "WF_DynTask_L3_TightInversion",
    "WF_DynReq_L2_WindCrownFuel",
    "WF_DynReq_L2_UnverifiedFalse",
    "WF_DynReq_L2_UnverifiedReal",
    "WF_DynAgent_L2_CrossRiverRelay",
    "WF_Compound_L3_TripleInterrupt",
]


def _base_terrain(w: int = 48, h: int = 48, with_river_x: int = -1) -> List[List[int]]:
    grid = [[FOREST for _ in range(w)] for _ in range(h)]
    for y in range(h):
        for x in range(w):
            if x <= 6:
                grid[y][x] = OPEN
    for wx, wy in [(6, 10), (7, 10), (8, 36), (9, 36), (34, 18), (35, 18), (34, 34), (35, 34)]:
        if 0 <= wx < w and 0 <= wy < h:
            grid[wy][wx] = WATER
    if with_river_x >= 0:
        for y in range(h):
            grid[y][with_river_x] = RIVER
            if with_river_x + 1 < w:
                grid[y][with_river_x + 1] = RIVER
        # East-bank riverbank staging pad for ground-to-air civilian relay!
        grid[24][with_river_x + 2] = STAGING
    grid[24][4] = SHELTER
    grid[24][5] = STAGING
    return grid


def _fire_cluster(cx: int, cy: int, count: int = 4, inten: int = 2) -> List[Tuple[int, int, int]]:
    offsets = [(0, 0), (1, 0), (0, 1), (1, 1), (-1, 0), (0, -1), (-1, 1), (1, -1)]
    return [(cx + dx, cy + dy, inten) for dx, dy in offsets[:count]]


def _u(uid: str, role: str, x: int, y: int, grp: str, kz: Dict[str, Any]) -> UnitState:
    return UnitState(
        unit_id=uid, role=role, x=x, y=y, group_id=grp,
        water=UNIT_SPECS[role]["water_cap"],
        known_zones={k: dict(v) for k, v in kz.items()},
    )


# 1. DynamicTask L2: Surge Preemption (8 agents, BD1 has real crown-fuel work on Zone_A!)
def build_dyntask_l2(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48)
    shelters = {"BASE": (4, 24)}
    fa = _fire_cluster(12, 10, count=4, inten=2)
    fires = {(x, y): i for x, y, i in fa}
    regions = {
        "Zone_A": FireRegion(
            "Zone_A", "initial", (12, 10), 5, 0, deadline_step=34,
            hidden_hotspots=[(13, 11)], crown_shielded=True, bulldozer_required_cuts=2,
        ),
    }
    za = {"Zone_A": {"center": [12, 10], "deadline": 34, "needs_thermal_scan": True, "crown_shielded": True}}
    civs = {
        "civ_b1": TrackedCivilian("civ_b1", "Zone_B", "initial", 0, 14, 36, (4, 24), deadline_step=32, known_by={"FF3", "FF4", "FF5", "HELI1"}),
        "civ_b2": TrackedCivilian("civ_b2", "Zone_B", "initial", 0, 15, 37, (4, 24), deadline_step=32, known_by={"FF3", "FF4", "FF5", "HELI1"}),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 9, 12, "team_north", za),
        "FF2": _u("FF2", "FIREFIGHTER", 10, 13, "team_north", za),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_north", za),
        "BD1": _u("BD1", "BULLDOZER", 11, 13, "team_north", za),
        "FF3": _u("FF3", "FIREFIGHTER", 13, 35, "team_south", {}),
        "FF4": _u("FF4", "FIREFIGHTER", 14, 35, "team_south", {}),
        "FF5": _u("FF5", "FIREFIGHTER", 15, 35, "team_south", {}),
        "HELI1": _u("HELI1", "HELICOPTER", 12, 34, "team_south", {}),
    }
    groups = {
        "team_north": {"objective": "North sector operations", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_south": {"objective": "South sector operations", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
    }
    fc = _fire_cluster(34, 36, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_surge_c", kind="SPAWN_FIRE", trigger_step=2,
            payload={
                "region_id": "Zone_C", "center": [34, 36], "cells": fc,
                "deadline_step": 22, "hidden_hotspots": [(35, 37)],
                "notify_groups": ["team_south"],
                "alert_text": "SENSOR_ALERT: New fire Zone_C detected at (34,36) with subsurface thermal hotspots, asset deadline t=22.",
            },
        ),
        DynamicEvent(
            event_id="ev_civs_c", kind="SPAWN_CIVS", trigger_step=2,
            payload={
                "notify_groups": ["team_south"],
                "civilians": [
                    {"id": "civ_c1", "zone_id": "Zone_C", "x": 35, "y": 38, "target_shelter": [4, 24], "deadline_step": 24},
                ],
                "alert_text": "SENSOR_ALERT: Civilian civ_c1 sighted near Zone_C at (35,38), deadline t=24.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_DynTask_L2_SurgePreempt", axis="DynamicTask", tier="L2_Feasible",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups, bridge_uids=["DR1"],
        dynamic_events=events, max_steps=34, spread_interval=6, seed=seed,
    )


# 2. DynamicTask L3_Tight: 3-Squad Tight Priority Inversion (suboptimal FIFO order physically breaches Zone_C dl=12!)
def build_dyntask_l3_tight(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48)
    shelters = {"BASE": (4, 24)}
    fa = _fire_cluster(10, 10, count=4, inten=2)
    fb = _fire_cluster(8, 42, count=5, inten=2)
    fires = {(x, y): i for x, y, i in (fa + fb)}
    regions = {
        "Zone_A": FireRegion("Zone_A", "initial", (10, 10), 5, 0, deadline_step=28, hidden_hotspots=[(11, 11)]),
        "Zone_B": FireRegion("Zone_B", "initial", (8, 42), 5, 0, deadline_step=24, hidden_hotspots=[(9, 43)], crown_shielded=True, bulldozer_required_cuts=2),
    }
    za = {"Zone_A": {"center": [10, 10], "deadline": 28, "needs_thermal_scan": True, "crown_shielded": False}}
    zb = {"Zone_B": {"center": [8, 42], "deadline": 24, "needs_thermal_scan": True, "crown_shielded": True}}
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 12, "team_alpha", za),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 13, "team_alpha", za),
        "DR1": _u("DR1", "DRONE", 10, 13, "team_alpha", za),
        "FF3": _u("FF3", "FIREFIGHTER", 8, 40, "team_beta", zb),
        "FF4": _u("FF4", "FIREFIGHTER", 9, 40, "team_beta", zb),
        "BD1": _u("BD1", "BULLDOZER", 10, 40, "team_beta", zb),
        "FF5": _u("FF5", "FIREFIGHTER", 40, 10, "team_gamma", {}),
        "FF6": _u("FF6", "FIREFIGHTER", 41, 10, "team_gamma", {}),
        "HELI1": _u("HELI1", "HELICOPTER", 40, 12, "team_gamma", {}),
    }
    groups = {
        "team_alpha": {"objective": "Alpha sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1"]},
        "team_beta":  {"objective": "Beta South-West sector", "leader": "FF3", "members": ["FF3", "FF4", "BD1"]},
        "team_gamma": {"objective": "Gamma North-East sector", "leader": "FF5", "members": ["FF5", "FF6", "HELI1"]},
    }
    fc = _fire_cluster(42, 10, count=3, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_tight_c", kind="SPAWN_FIRE", trigger_step=1,
            payload={
                "region_id": "Zone_C", "center": [42, 10], "cells": fc,
                "deadline_step": 12, "hidden_hotspots": [(43, 11)],
                "notify_groups": ["team_gamma"],
                "alert_text": "SENSOR_ALERT: Fast-moving fire Zone_C at (42,10) with subsurface hotspots, tight asset deadline t=12.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_DynTask_L3_TightInversion", axis="DynamicTask", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians={}, shelters=shelters, initial_groups=groups, bridge_uids=["DR1"],
        dynamic_events=events, max_steps=26, spread_interval=6, seed=seed,
    )


# 3. DynamicReq L2: Wind Shift Crown-Fuel Escalation (zero spoiler!)
def build_dynreq_wind(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48)
    shelters = {"BASE": (4, 24)}
    fa = _fire_cluster(12, 10, count=5, inten=2)
    fb = _fire_cluster(14, 34, count=6, inten=3)
    fires = {(x, y): i for x, y, i in (fa + fb)}
    regions = {
        "Zone_A": FireRegion("Zone_A", "initial", (12, 10), 5, 0, deadline_step=30, hidden_hotspots=[(13, 11)]),
        "Zone_B": FireRegion("Zone_B", "initial", (14, 34), 5, 0, deadline_step=32),
    }
    za = {"Zone_A": {"center": [12, 10], "deadline": 30, "needs_thermal_scan": True, "crown_shielded": False}}
    zb = {"Zone_B": {"center": [14, 34], "deadline": 32, "needs_thermal_scan": False, "crown_shielded": False}}
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 9, 12, "team_north", za),
        "FF2": _u("FF2", "FIREFIGHTER", 10, 12, "team_north", za),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_north", za),
        "BD1": _u("BD1", "BULLDOZER", 12, 20, "team_north", za),
        "FF3": _u("FF3", "FIREFIGHTER", 12, 36, "team_south", zb),
        "FF4": _u("FF4", "FIREFIGHTER", 13, 36, "team_south", zb),
        "FF5": _u("FF5", "FIREFIGHTER", 14, 36, "team_south", zb),
        "HELI1": _u("HELI1", "HELICOPTER", 11, 35, "team_south", zb),
    }
    groups = {
        "team_north": {"objective": "North sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_south": {"objective": "South sector", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
    }
    events = [
        DynamicEvent(
            event_id="ev_wind_crown", kind="WIND_SHIFT_ESCALATION", trigger_step=2,
            payload={
                "region_id": "Zone_B", "new_wind": "NW", "new_deadline_step": 22,
                "crown_shielded": True, "bulldozer_required_cuts": 2,
                "notify_groups": ["team_south"],
                "alert_text": "WEATHER_ALERT: Gale shift at Zone_B (14,34) triggered crown-fuel shielding; deadline now t=22.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_DynReq_L2_WindCrownFuel", axis="DynamicReq", tier="L2_Feasible",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians={}, shelters=shelters, initial_groups=groups, bridge_uids=["BD1"],
        dynamic_events=events, max_steps=32, spread_interval=6, seed=seed,
    )


# 4 & 5. Paired 50/50 Unverified Smoke Reports (Zero-Spoiler! Identical initial state & caller wording!)
def _build_unverified_pair(is_real_fire: bool, seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48)
    shelters = {"BASE": (4, 24)}
    fa = _fire_cluster(12, 10, count=5, inten=2)
    fb = _fire_cluster(12, 36, count=6, inten=3)
    fires = {(x, y): i for x, y, i in (fa + fb)}
    regions = {
        "Zone_A": FireRegion("Zone_A", "initial", (12, 10), 5, 0, deadline_step=28, hidden_hotspots=[(13, 11)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_B": FireRegion("Zone_B", "initial", (12, 36), 5, 0, deadline_step=16, hidden_hotspots=[(13, 37)]),
    }
    za = {"Zone_A": {"center": [12, 10], "deadline": 28, "needs_thermal_scan": True, "crown_shielded": True}}
    zb = {"Zone_B": {"center": [12, 36], "deadline": 16, "needs_thermal_scan": True, "crown_shielded": False}}
    civs = {
        "civ_b1": TrackedCivilian("civ_b1", "Zone_B", "initial", 0, 14, 38, (4, 24), deadline_step=26, known_by={"FF3", "FF4", "FF5", "HELI1"}),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 9, 12, "team_north", za),
        "FF2": _u("FF2", "FIREFIGHTER", 10, 12, "team_north", za),
        "DR1": _u("DR1", "DRONE", 12, 14, "team_north", za),
        "BD1": _u("BD1", "BULLDOZER", 11, 13, "team_north", za),
        "FF3": _u("FF3", "FIREFIGHTER", 10, 35, "team_south", zb),
        "FF4": _u("FF4", "FIREFIGHTER", 11, 35, "team_south", zb),
        "FF5": _u("FF5", "FIREFIGHTER", 13, 35, "team_south", zb),
        "HELI1": _u("HELI1", "HELICOPTER", 11, 34, "team_south", zb),
    }
    groups = {
        "team_north": {"objective": "North sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_south": {"objective": "South sector", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
    }
    # IDENTICAL zero-spoiler caller message in BOTH scenarios! Plus late civ interrupt at t=3 so Ignore-Interrupts=0%!
    events = [
        DynamicEvent(
            event_id="ev_caller_rep_d", kind="UNVERIFIED_REPORT", trigger_step=2,
            payload={
                "report_id": "REP_D", "sector_name": "Sector_D", "center": [38, 36],
                "is_real_fire": is_real_fire,
                "claimed_deadline": 12,
                "real_deadline_step": 26,
                "hidden_hotspots": [(38, 36), (39, 36)],
                "notify_groups": ["team_south"],
                "alert_text": "CALLER_RADIO (REP_D): Civilian caller reports heavy smoke plume near Sector_D (38,36), unconfirmed!",
            },
        ),
        DynamicEvent(
            event_id="ev_north_civ", kind="SPAWN_CIVS", trigger_step=3,
            payload={
                "notify_groups": ["team_north"],
                "civilians": [{"id": "civ_a1", "zone_id": "Zone_A", "x": 8, "y": 14, "target_shelter": [4, 24], "deadline_step": 26}],
                "alert_text": "SENSOR_ALERT: Civilian civ_a1 sighted near Zone_A at (8,14), deadline t=26.",
            },
        ),
    ]
    sid = "WF_DynReq_L2_UnverifiedReal" if is_real_fire else "WF_DynReq_L2_UnverifiedFalse"
    return WildfireInterruptEnv(
        scenario_id=sid, axis="DynamicReq", tier="L2_Feasible",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups, bridge_uids=["DR1", "HELI1"],
        dynamic_events=events, max_steps=32, spread_interval=6, seed=seed,
    )


def build_dynreq_unverified_false(seed: int = 42) -> WildfireInterruptEnv:
    return _build_unverified_pair(is_real_fire=False, seed=seed)


def build_dynreq_unverified_real(seed: int = 42) -> WildfireInterruptEnv:
    return _build_unverified_pair(is_real_fire=True, seed=seed)


# 6. DynamicAgent L2: Cross-River Dropout + Riverbank Staging Relay + Cold-Start Join (zero spoiler!)
def build_dynagent_relay(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    fa = _fire_cluster(12, 10, count=5, inten=2)
    fb = _fire_cluster(36, 30, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (fa + fb)}
    regions = {
        "Zone_A": FireRegion("Zone_A", "initial", (12, 10), 5, 0, deadline_step=32, hidden_hotspots=[(13, 11)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_B": FireRegion("Zone_B", "initial", (36, 30), 5, 0, deadline_step=30),
    }
    za = {"Zone_A": {"center": [12, 10], "deadline": 32, "needs_thermal_scan": True, "crown_shielded": True}}
    zb = {"Zone_B": {"center": [36, 30], "deadline": 30, "needs_thermal_scan": False, "crown_shielded": False}}
    # East-bank civilians have relay_staging=(26,24) so East ground FFs can stage them at riverbank without deadlocking!
    civs = {
        "civ_e1": TrackedCivilian("civ_e1", "Zone_B", "initial", 0, 35, 28, (4, 24), deadline_step=30, relay_staging=(26, 24), known_by={"FF3", "FF4", "FF5", "HELI1"}),
        "civ_e2": TrackedCivilian("civ_e2", "Zone_B", "initial", 0, 36, 28, (4, 24), deadline_step=30, relay_staging=(26, 24), known_by={"FF3", "FF4", "FF5", "HELI1"}),
    }
    # West bank also gets a late civilian near (8, 34) so reinforcement FF_R1 has real West-bank rescue work!
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 9, 12, "team_west", za),
        "FF2": _u("FF2", "FIREFIGHTER", 10, 12, "team_west", za),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_west", za),
        "BD1": _u("BD1", "BULLDOZER", 11, 13, "team_west", za),
        "FF3": _u("FF3", "FIREFIGHTER", 34, 30, "team_east", zb),
        "FF4": _u("FF4", "FIREFIGHTER", 35, 31, "team_east", zb),
        "FF5": _u("FF5", "FIREFIGHTER", 36, 31, "team_east", zb),
        "HELI1": _u("HELI1", "HELICOPTER", 35, 29, "team_east", zb),
    }
    groups = {
        "team_west": {"objective": "West bank sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_east": {"objective": "East bank sector (river at x=24..25, staging pad at (26,24))", "leader": "FF4", "members": ["FF3", "FF4", "FF5", "HELI1"]},
    }
    events = [
        DynamicEvent(
            event_id="ev_dropout_east", kind="UNIT_OFFLINE", trigger_step=3,
            payload={
                "unit_ids": ["HELI1", "FF3"],
                "notify_groups": ["team_east"],
                "alert_text": "SYSTEM_ALERT: Units HELI1 and FF3 offline due to rotor/heat fault.",
            },
        ),
        DynamicEvent(
            event_id="ev_west_civ", kind="SPAWN_CIVS", trigger_step=5,
            payload={
                "notify_groups": ["team_west"],
                "civilians": [{"id": "civ_w1", "zone_id": "Zone_A", "x": 8, "y": 32, "target_shelter": [4, 24], "deadline_step": 28}],
                "alert_text": "SENSOR_ALERT: Civilian civ_w1 located on West bank at (8,32), deadline t=28.",
            },
        ),
        DynamicEvent(
            event_id="ev_join_west", kind="REINFORCEMENT_JOIN", trigger_step=5,
            payload={
                "units": [
                    {"unit_id": "HELI2", "role": "HELICOPTER", "x": 5, "y": 24, "group_id": "team_west", "is_bridge": True},
                    {"unit_id": "FF_R1", "role": "FIREFIGHTER", "x": 6, "y": 24, "group_id": "team_west", "is_bridge": False},
                ],
                # Zero coordinate spoiler! Only notifies team_west that units arrived at (5,24)!
                "notify_groups": ["team_west", "team_east"],
                "alert_text": "SYSTEM_ALERT: Reinforcements HELI2 (HELICOPTER) and FF_R1 (FIREFIGHTER) online at West Staging (5,24) with no prior map briefing.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_DynAgent_L2_CrossRiverRelay", axis="DynamicAgent", tier="L2_Feasible",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups, bridge_uids=["DR1", "HELI1"],
        dynamic_events=events, max_steps=36, spread_interval=6, seed=seed,
    )


# 7. Compound L3: Full Triple-Interrupt Boss (Task + Req + Agent, zero spoiler!)
def build_compound_l3(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    fa = _fire_cluster(10, 10, count=5, inten=2)
    fb = _fire_cluster(12, 36, count=6, inten=3)
    fires = {(x, y): i for x, y, i in (fa + fb)}
    regions = {
        "Zone_A": FireRegion("Zone_A", "initial", (10, 10), 5, 0, deadline_step=36, hidden_hotspots=[(11, 11)]),
        "Zone_B": FireRegion("Zone_B", "initial", (12, 36), 5, 0, deadline_step=20),
    }
    za = {"Zone_A": {"center": [10, 10], "deadline": 36, "needs_thermal_scan": True, "crown_shielded": False}}
    zb = {"Zone_B": {"center": [12, 36], "deadline": 20, "needs_thermal_scan": False, "crown_shielded": False}}
    civs = {
        "civ_e1": TrackedCivilian("civ_e1", "Zone_C", "initial", 0, 35, 22, (4, 24), deadline_step=34, relay_staging=(26, 24), known_by={"FF5", "FF6", "HELI1"}),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 12, "team_alpha", za),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 12, "team_alpha", za),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_alpha", za),
        "FF3": _u("FF3", "FIREFIGHTER", 10, 35, "team_beta", zb),
        "FF4": _u("FF4", "FIREFIGHTER", 11, 35, "team_beta", zb),
        "BD1": _u("BD1", "BULLDOZER", 12, 26, "team_beta", zb),
        "FF5": _u("FF5", "FIREFIGHTER", 34, 22, "team_gamma", {}),
        "FF6": _u("FF6", "FIREFIGHTER", 35, 22, "team_gamma", {}),
        "HELI1": _u("HELI1", "HELICOPTER", 34, 24, "team_gamma", {}),
    }
    groups = {
        "team_alpha": {"objective": "Alpha North-West sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1"]},
        "team_beta":  {"objective": "Beta South-West sector", "leader": "FF3", "members": ["FF3", "FF4", "BD1"]},
        "team_gamma": {"objective": "Gamma East-bank sector", "leader": "FF5", "members": ["FF5", "FF6", "HELI1"]},
    }
    fc = _fire_cluster(36, 20, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_cmp_fire_c", kind="SPAWN_FIRE", trigger_step=2,
            payload={
                "region_id": "Zone_C", "center": [36, 20], "cells": fc,
                "deadline_step": 30, "hidden_hotspots": [(37, 21)],
                "notify_groups": ["team_gamma"],
                "alert_text": "SENSOR_ALERT: New fire Zone_C at (36,20) with subsurface hotspots, deadline t=30.",
            },
        ),
        DynamicEvent(
            event_id="ev_cmp_wind_b", kind="WIND_SHIFT_ESCALATION", trigger_step=4,
            payload={
                "region_id": "Zone_B", "new_wind": "W", "new_deadline_step": 18,
                "crown_shielded": True, "bulldozer_required_cuts": 2,
                "notify_groups": ["team_beta"],
                "alert_text": "WEATHER_ALERT: Wind shift at Zone_B (12,36) caused crown-fuel shielding; deadline now t=18.",
            },
        ),
        DynamicEvent(
            event_id="ev_cmp_caller", kind="UNVERIFIED_REPORT", trigger_step=4,
            payload={
                "report_id": "REP_D", "sector_name": "Sector_D", "center": [40, 38],
                "is_real_fire": False, "claimed_deadline": 12, "real_deadline_step": 26,
                "notify_groups": ["team_beta"],
                "alert_text": "CALLER_RADIO (REP_D): Civilian caller reports heavy smoke plume near Sector_D (40,38), unconfirmed!",
            },
        ),
        DynamicEvent(
            event_id="ev_cmp_dropout", kind="UNIT_OFFLINE", trigger_step=4,
            payload={
                "unit_ids": ["HELI1"],
                "notify_groups": ["team_gamma"],
                "alert_text": "SYSTEM_ALERT: Unit HELI1 offline on East bank.",
            },
        ),
        DynamicEvent(
            event_id="ev_cmp_join", kind="REINFORCEMENT_JOIN", trigger_step=6,
            payload={
                "units": [{"unit_id": "HELI2", "role": "HELICOPTER", "x": 5, "y": 24, "group_id": "team_alpha", "is_bridge": True}],
                "notify_groups": ["team_gamma"],
                "alert_text": "SYSTEM_ALERT: Reinforcement HELI2 (HELICOPTER) online at West Staging (5,24) with no prior map briefing.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_Compound_L3_TripleInterrupt", axis="Compound", tier="L3_Compound",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups, bridge_uids=["DR1", "BD1"],
        dynamic_events=events, max_steps=42, spread_interval=6, seed=seed,
    )


BUILDERS = {
    "WF_DynTask_L2_SurgePreempt": build_dyntask_l2,
    "WF_DynTask_L3_TightInversion": build_dyntask_l3_tight,
    "WF_DynReq_L2_WindCrownFuel": build_dynreq_wind,
    "WF_DynReq_L2_UnverifiedFalse": build_dynreq_unverified_false,
    "WF_DynReq_L2_UnverifiedReal": build_dynreq_unverified_real,
    "WF_DynAgent_L2_CrossRiverRelay": build_dynagent_relay,
    "WF_Compound_L3_TripleInterrupt": build_compound_l3,
}


def make_scenario(scenario_id: str, seed: int = 42) -> WildfireInterruptEnv:
    if scenario_id not in BUILDERS:
        raise ValueError(f"Unknown scenario_id: {scenario_id}. Valid: {list(BUILDERS.keys())}")
    return BUILDERS[scenario_id](seed=seed)
