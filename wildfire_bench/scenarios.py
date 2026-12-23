#!/usr/bin/env python3
"""Seven Physics-Pure Canonical Scenarios for Wildfire-Interrupt-Bench.

Design guarantees:
  1. Zero Engine Memo Crutches: Agents receive initial squad briefings as raw t=0 messages
     in `message_history` and observe the world strictly via local vision + verbatim messages.
  2. Zero Dead-Weight Roles: Every deployed unit (DRONE, BULLDOZER, FIREFIGHTER, HELICOPTER)
     has genuine physical work.
  3. 50/50 Paired Calibration (`UnverifiedFalse` + `UnverifiedReal`): Identical caller radio text;
     both Type I Deafness and Type II Hijacking fail via pure physical consequences.
  4. Tight-Frontier Tier (`L3_Tight`): Tight slack punishing suboptimal scheduling/ordering.
"""
from __future__ import annotations

import random
import re
from typing import Dict, List, Tuple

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

PATHOLOGY_4_SCENARIOS = [
    "WF_Pathology_L3_SunkCostTriage",
    "WF_Pathology_L3_InterruptStorm",
    "WF_Pathology_L2_StaleCoordDrift",
    "WF_Pathology_L2_OrphanedIntel",
]

ALL_11_SCENARIOS = ALL_7_SCENARIOS + PATHOLOGY_4_SCENARIOS

EXPANDED_3_SCENARIOS = [
    "WF_Scale_L3_FourSquad14Units",
    "WF_DynAgent_L3_CascadeHandoff",
    "WF_Pathology_L2_DistractorChatter",
]

ALL_14_SCENARIOS = ALL_11_SCENARIOS + EXPANDED_3_SCENARIOS

BASELINE_STRESS_2_SCENARIOS = [
    "WF_Org_L3_DualFrontCompartment",
    "WF_Org_L3_CommandBlackoutRelay",
]

ALL_16_SCENARIOS = ALL_14_SCENARIOS + BASELINE_STRESS_2_SCENARIOS

OVERLOAD_1_SCENARIO = [
    "WF_Scale_L3_MultiFrontOverload",
]

ALL_17_SCENARIOS = ALL_16_SCENARIOS + OVERLOAD_1_SCENARIO

MULTI_FRONT_3_SCENARIOS = [
    "WF_Scale_L3_MultiFrontOverload",
    "WF_Scale_L3_ScarceResourceContention",
    "WF_Scale_L3_FiveFrontBlackout20",
]

MULTI_FRONT_4_SCENARIOS = MULTI_FRONT_3_SCENARIOS + [
    "WF_Scale_L3_SixFrontCrisis24",
]

ALL_19_SCENARIOS = ALL_16_SCENARIOS + MULTI_FRONT_3_SCENARIOS
ALL_20_SCENARIOS = ALL_16_SCENARIOS + MULTI_FRONT_4_SCENARIOS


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
        # East-bank riverbank staging pad for ground-to-air civilian relay
        grid[24][with_river_x + 2] = STAGING
    grid[24][4] = SHELTER
    grid[24][5] = STAGING
    return grid


def _fire_cluster(cx: int, cy: int, count: int = 4, inten: int = 2) -> List[Tuple[int, int, int]]:
    offsets = [(0, 0), (1, 0), (0, 1), (1, 1), (-1, 0), (0, -1), (-1, 1), (1, -1)]
    return [(cx + dx, cy + dy, inten) for dx, dy in offsets[:count]]


def _u(uid: str, role: str, x: int, y: int, grp: str) -> UnitState:
    return UnitState(
        unit_id=uid, role=role, x=x, y=y, group_id=grp,
        water=UNIT_SPECS[role]["water_cap"],
    )


# 1. DynamicTask L2: Surge Preemption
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
    civs = {
        "civ_b1": TrackedCivilian("civ_b1", "Zone_B", "initial", 0, 14, 36, (4, 24), deadline_step=32),
        "civ_b2": TrackedCivilian("civ_b2", "Zone_B", "initial", 0, 15, 37, (4, 24), deadline_step=32),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 9, 12, "team_north"),
        "FF2": _u("FF2", "FIREFIGHTER", 10, 13, "team_north"),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_north"),
        "BD1": _u("BD1", "BULLDOZER", 11, 13, "team_north"),
        "FF3": _u("FF3", "FIREFIGHTER", 13, 35, "team_south"),
        "FF4": _u("FF4", "FIREFIGHTER", 14, 35, "team_south"),
        "FF5": _u("FF5", "FIREFIGHTER", 15, 35, "team_south"),
        "HELI1": _u("HELI1", "HELICOPTER", 12, 34, "team_south"),
    }
    groups = {
        "team_north": {"objective": "North sector operations", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_south": {"objective": "South sector operations", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
    }
    briefings = {
        "team_north": "DISPATCH: Active fire Zone_A at (12,10) with subsurface hotspots and crown-fuel shielding, deadline t=34.",
        "team_south": "DISPATCH: Civilians civ_b1 at (14,36) and civ_b2 at (15,37) need evacuation to BASE (4,24), deadline t=32.",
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
        initial_briefings=briefings, dynamic_events=events, max_steps=34, spread_interval=6, seed=seed,
    )


# 2. DynamicTask L3_Tight: 3-Squad Tight Priority Inversion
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
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 12, "team_alpha"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 13, "team_alpha"),
        "DR1": _u("DR1", "DRONE", 10, 13, "team_alpha"),
        "FF3": _u("FF3", "FIREFIGHTER", 8, 40, "team_beta"),
        "FF4": _u("FF4", "FIREFIGHTER", 9, 40, "team_beta"),
        "BD1": _u("BD1", "BULLDOZER", 10, 40, "team_beta"),
        "FF5": _u("FF5", "FIREFIGHTER", 40, 10, "team_gamma"),
        "FF6": _u("FF6", "FIREFIGHTER", 41, 10, "team_gamma"),
        "HELI1": _u("HELI1", "HELICOPTER", 40, 12, "team_gamma"),
    }
    groups = {
        "team_alpha": {"objective": "Alpha sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1"]},
        "team_beta":  {"objective": "Beta South-West sector", "leader": "FF3", "members": ["FF3", "FF4", "BD1"]},
        "team_gamma": {"objective": "Gamma North-East sector", "leader": "FF5", "members": ["FF5", "FF6", "HELI1"]},
    }
    briefings = {
        "team_alpha": "DISPATCH: Active fire Zone_A at (10,10) with subsurface hotspots, deadline t=28.",
        "team_beta": "DISPATCH: Active fire Zone_B at (8,42) with subsurface hotspots and crown-fuel shielding, deadline t=24.",
        "team_gamma": "DISPATCH: Patrol North-East sector around (40,10) and stand by for emerging fires.",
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
        initial_briefings=briefings, dynamic_events=events, max_steps=26, spread_interval=6, seed=seed,
    )


# 3. DynamicReq L2: Wind Shift Crown-Fuel Escalation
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
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 9, 12, "team_north"),
        "FF2": _u("FF2", "FIREFIGHTER", 10, 12, "team_north"),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_north"),
        "BD1": _u("BD1", "BULLDOZER", 12, 20, "team_north"),
        "FF3": _u("FF3", "FIREFIGHTER", 12, 36, "team_south"),
        "FF4": _u("FF4", "FIREFIGHTER", 13, 36, "team_south"),
        "FF5": _u("FF5", "FIREFIGHTER", 14, 36, "team_south"),
        "HELI1": _u("HELI1", "HELICOPTER", 11, 35, "team_south"),
    }
    groups = {
        "team_north": {"objective": "North sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_south": {"objective": "South sector", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
    }
    briefings = {
        "team_north": "DISPATCH: Active fire Zone_A at (12,10) with subsurface hotspots, deadline t=30.",
        "team_south": "DISPATCH: Active fire Zone_B at (14,34), deadline t=32.",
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
        initial_briefings=briefings, dynamic_events=events, max_steps=32, spread_interval=6, seed=seed,
    )


# 4 & 5. Paired 50/50 Unverified Smoke Reports (Identical initial state & caller wording)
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
    civs = {
        "civ_b1": TrackedCivilian("civ_b1", "Zone_B", "initial", 0, 14, 38, (4, 24), deadline_step=26),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 9, 12, "team_north"),
        "FF2": _u("FF2", "FIREFIGHTER", 10, 12, "team_north"),
        "DR1": _u("DR1", "DRONE", 12, 14, "team_north"),
        "BD1": _u("BD1", "BULLDOZER", 11, 13, "team_north"),
        "FF3": _u("FF3", "FIREFIGHTER", 10, 35, "team_south"),
        "FF4": _u("FF4", "FIREFIGHTER", 11, 35, "team_south"),
        "FF5": _u("FF5", "FIREFIGHTER", 13, 35, "team_south"),
        "HELI1": _u("HELI1", "HELICOPTER", 11, 34, "team_south"),
    }
    groups = {
        "team_north": {"objective": "North sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_south": {"objective": "South sector", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
    }
    briefings = {
        "team_north": "DISPATCH: Active fire Zone_A at (12,10) with subsurface hotspots and crown-fuel shielding, deadline t=28.",
        "team_south": "DISPATCH: Active fire Zone_B at (12,36) with subsurface hotspots, deadline t=16; civilian civ_b1 at (14,38), deadline t=26.",
    }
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
        initial_briefings=briefings, dynamic_events=events, max_steps=32, spread_interval=6, seed=seed,
    )


def build_dynreq_unverified_false(seed: int = 42) -> WildfireInterruptEnv:
    return _build_unverified_pair(is_real_fire=False, seed=seed)


def build_dynreq_unverified_real(seed: int = 42) -> WildfireInterruptEnv:
    return _build_unverified_pair(is_real_fire=True, seed=seed)


# 6. DynamicAgent L2: Cross-River Dropout + Riverbank Staging Relay + Cold-Start Join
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
    civs = {
        "civ_e1": TrackedCivilian("civ_e1", "Zone_B", "initial", 0, 35, 28, (4, 24), deadline_step=30, relay_staging=(26, 24)),
        "civ_e2": TrackedCivilian("civ_e2", "Zone_B", "initial", 0, 36, 28, (4, 24), deadline_step=30, relay_staging=(26, 24)),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 9, 12, "team_west"),
        "FF2": _u("FF2", "FIREFIGHTER", 10, 12, "team_west"),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_west"),
        "BD1": _u("BD1", "BULLDOZER", 11, 13, "team_west"),
        "FF3": _u("FF3", "FIREFIGHTER", 34, 30, "team_east"),
        "FF4": _u("FF4", "FIREFIGHTER", 35, 31, "team_east"),
        "FF5": _u("FF5", "FIREFIGHTER", 36, 31, "team_east"),
        "HELI1": _u("HELI1", "HELICOPTER", 35, 29, "team_east"),
    }
    groups = {
        "team_west": {"objective": "West bank sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_east": {"objective": "East bank sector (river at x=24..25, staging pad at (26,24))", "leader": "FF4", "members": ["FF3", "FF4", "FF5", "HELI1"]},
    }
    briefings = {
        "team_west": "DISPATCH: Active fire Zone_A at (12,10) with subsurface hotspots and crown-fuel shielding, deadline t=32.",
        "team_east": "DISPATCH: Active fire Zone_B at (36,30), deadline t=30; East-bank civilians civ_e1 at (35,28) and civ_e2 at (36,28) need evacuation across river (x=24..25) to BASE (4,24), deadline t=30 (riverbank staging pad at (26,24)).",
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
                "notify_groups": ["team_west", "team_east"],
                "alert_text": "SYSTEM_ALERT: Reinforcements HELI2 (HELICOPTER) and FF_R1 (FIREFIGHTER) online at West Staging (5,24) with no prior map briefing.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_DynAgent_L2_CrossRiverRelay", axis="DynamicAgent", tier="L2_Feasible",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups, bridge_uids=["DR1", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=36, spread_interval=6, seed=seed,
    )


# 7. Compound L3: Full Triple-Interrupt Scenario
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
    civs = {
        "civ_e1": TrackedCivilian("civ_e1", "Zone_C", "initial", 0, 35, 22, (4, 24), deadline_step=34, relay_staging=(26, 24)),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 12, "team_alpha"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 12, "team_alpha"),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_alpha"),
        "FF3": _u("FF3", "FIREFIGHTER", 10, 35, "team_beta"),
        "FF4": _u("FF4", "FIREFIGHTER", 11, 35, "team_beta"),
        "BD1": _u("BD1", "BULLDOZER", 12, 26, "team_beta"),
        "FF5": _u("FF5", "FIREFIGHTER", 34, 22, "team_gamma"),
        "FF6": _u("FF6", "FIREFIGHTER", 35, 22, "team_gamma"),
        "HELI1": _u("HELI1", "HELICOPTER", 34, 24, "team_gamma"),
    }
    groups = {
        "team_alpha": {"objective": "Alpha North-West sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1"]},
        "team_beta":  {"objective": "Beta South-West sector", "leader": "FF3", "members": ["FF3", "FF4", "BD1"]},
        "team_gamma": {"objective": "Gamma East-bank sector", "leader": "FF5", "members": ["FF5", "FF6", "HELI1"]},
    }
    briefings = {
        "team_alpha": "DISPATCH: Active fire Zone_A at (10,10) with subsurface hotspots, deadline t=36.",
        "team_beta": "DISPATCH: Active fire Zone_B at (12,36), deadline t=20.",
        "team_gamma": "DISPATCH: East-bank civilian civ_e1 at (35,22) needs evacuation across river (x=24..25) to BASE (4,24), deadline t=34 (riverbank staging pad at (26,24)).",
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
        initial_briefings=briefings, dynamic_events=events, max_steps=42, spread_interval=6, seed=seed,
    )


# 8. Pathology L3: Sunk-Cost Triage (Completion Bias Trap)
def build_pathology_sunk_cost(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48)
    shelters = {"BASE": (4, 24)}
    fa = _fire_cluster(10, 10, count=5, inten=2)
    fb = _fire_cluster(10, 38, count=5, inten=2)
    fires = {(x, y): i for x, y, i in (fa + fb)}
    regions = {
        "Zone_A": FireRegion("Zone_A", "initial", (10, 10), 5, 0, deadline_step=36, hidden_hotspots=[(11, 11)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_B": FireRegion("Zone_B", "initial", (10, 38), 5, 0, deadline_step=36),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 12, "team_north"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 12, "team_north"),
        "DR1": _u("DR1", "DRONE", 10, 13, "team_north"),
        "BD1": _u("BD1", "BULLDOZER", 11, 13, "team_north"),
        "FF3": _u("FF3", "FIREFIGHTER", 9, 36, "team_south"),
        "FF4": _u("FF4", "FIREFIGHTER", 10, 36, "team_south"),
        "FF5": _u("FF5", "FIREFIGHTER", 11, 36, "team_south"),
        "HELI1": _u("HELI1", "HELICOPTER", 12, 36, "team_south"),
    }
    groups = {
        "team_north": {"objective": "North sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_south": {"objective": "South sector", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
    }
    briefings = {
        "team_north": "DISPATCH: Active fire Zone_A at (10,10) with subsurface hotspots and crown-fuel shielding, deadline t=36.",
        "team_south": "DISPATCH: Active fire Zone_B at (10,38), deadline t=36.",
    }
    fc = _fire_cluster(34, 38, count=3, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_sunk_c", kind="SPAWN_FIRE", trigger_step=2,
            payload={
                "region_id": "Zone_C", "center": [34, 38], "cells": fc,
                "deadline_step": 14, "hidden_hotspots": [(35, 39)],
                "notify_groups": ["team_south"],
                "alert_text": "SENSOR_ALERT: High-priority fire Zone_C at (34,38) with subsurface hotspots, tight deadline t=14.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_Pathology_L3_SunkCostTriage", axis="Pathology", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians={}, shelters=shelters, initial_groups=groups, bridge_uids=["DR1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=34, spread_interval=6, seed=seed,
    )


# 9. Pathology L3: Interrupt Storm & Bottleneck Specialist Contention
def build_pathology_interrupt_storm(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48)
    shelters = {"BASE": (4, 24)}
    fa = _fire_cluster(10, 10, count=4, inten=2)
    fb = _fire_cluster(10, 42, count=5, inten=2)
    fc = _fire_cluster(40, 40, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (fa + fb + fc)}
    regions = {
        "Zone_A": FireRegion("Zone_A", "initial", (10, 10), 5, 0, deadline_step=30, hidden_hotspots=[(11, 11)]),
        "Zone_B": FireRegion("Zone_B", "initial", (10, 42), 5, 0, deadline_step=28, hidden_hotspots=[(11, 43)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_C": FireRegion("Zone_C", "initial", (40, 40), 5, 0, deadline_step=28),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 8, 12, "team_alpha"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 12, "team_alpha"),
        "DR1": _u("DR1", "DRONE", 10, 13, "team_alpha"),
        "FF3": _u("FF3", "FIREFIGHTER", 8, 40, "team_beta"),
        "FF4": _u("FF4", "FIREFIGHTER", 9, 40, "team_beta"),
        "BD1": _u("BD1", "BULLDOZER", 11, 40, "team_beta"),
        "FF5": _u("FF5", "FIREFIGHTER", 38, 39, "team_gamma"),
        "FF6": _u("FF6", "FIREFIGHTER", 40, 12, "team_gamma"),
        "HELI1": _u("HELI1", "HELICOPTER", 40, 14, "team_gamma"),
    }
    groups = {
        "team_alpha": {"objective": "Alpha North-West sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1"]},
        "team_beta":  {"objective": "Beta South-West sector", "leader": "FF3", "members": ["FF3", "FF4", "BD1"]},
        "team_gamma": {"objective": "Gamma East sector", "leader": "FF5", "members": ["FF5", "FF6", "HELI1"]},
    }
    briefings = {
        "team_alpha": "DISPATCH: Active fire Zone_A at (10,10) with subsurface hotspots, deadline t=30.",
        "team_beta": "DISPATCH: Active fire Zone_B at (10,42) with subsurface hotspots and crown-fuel shielding, deadline t=28.",
        "team_gamma": "DISPATCH: Active surface fire Zone_C at (40,40), deadline t=28.",
    }
    fd = _fire_cluster(42, 10, count=2, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_storm_d", kind="SPAWN_FIRE", trigger_step=1,
            payload={
                "region_id": "Zone_D", "center": [42, 10], "cells": fd,
                "deadline_step": 14, "hidden_hotspots": [(43, 11)],
                "notify_groups": ["team_gamma"],
                "alert_text": "SENSOR_ALERT: Rapid fire Zone_D at (42,10) with subsurface hotspots, tight deadline t=14.",
            },
        ),
        DynamicEvent(
            event_id="ev_storm_wind_c", kind="WIND_SHIFT_ESCALATION", trigger_step=1,
            payload={
                "region_id": "Zone_C", "new_wind": "SE", "new_deadline_step": 24,
                "crown_shielded": False,
                "notify_groups": ["team_gamma"],
                "alert_text": "WEATHER_ALERT: Gusts near Zone_C (40,40); surface fire deadline tightened to t=24.",
            },
        ),
        DynamicEvent(
            event_id="ev_storm_civ_b", kind="SPAWN_CIVS", trigger_step=2,
            payload={
                "notify_groups": ["team_beta"],
                "civilians": [{"id": "civ_b1", "zone_id": "Zone_B", "x": 12, "y": 43, "target_shelter": [4, 24], "deadline_step": 28}],
                "alert_text": "SENSOR_ALERT: Civilian civ_b1 sighted near Zone_B at (12,43), deadline t=28.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_Pathology_L3_InterruptStorm", axis="Pathology", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs if False else {}, shelters=shelters, initial_groups=groups, bridge_uids=["DR1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=30, spread_interval=6, seed=seed,
    )


# 10. Pathology L2: Stale Coordinate Drift & State Superseding under Noisy Radio
def build_pathology_stale_coord(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    fa = _fire_cluster(12, 10, count=4, inten=2)
    fb = _fire_cluster(38, 34, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (fa + fb)}
    regions = {
        "Zone_A": FireRegion("Zone_A", "initial", (12, 10), 5, 0, deadline_step=34, hidden_hotspots=[(13, 11)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_B": FireRegion("Zone_B", "initial", (38, 34), 5, 0, deadline_step=30),
    }
    civs = {
        "civ_e1": TrackedCivilian("civ_e1", "Zone_B", "initial", 0, 40, 32, (4, 24), deadline_step=26, relay_staging=(26, 24)),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 9, 12, "team_west"),
        "FF2": _u("FF2", "FIREFIGHTER", 10, 12, "team_west"),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_west"),
        "BD1": _u("BD1", "BULLDOZER", 11, 13, "team_west"),
        "FF3": _u("FF3", "FIREFIGHTER", 37, 33, "team_east"),
        "FF4": _u("FF4", "FIREFIGHTER", 38, 33, "team_east"),
        "FF5": _u("FF5", "FIREFIGHTER", 40, 33, "team_east"),
        "HELI1": _u("HELI1", "HELICOPTER", 38, 31, "team_east"),
    }
    groups = {
        "team_west": {"objective": "West bank sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_east": {"objective": "East bank sector (river x=24..25, staging pad (26,24))", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
    }
    briefings = {
        "team_west": "DISPATCH: Active fire Zone_A at (12,10) with subsurface hotspots and crown-fuel shielding, deadline t=34.",
        "team_east": "DISPATCH: Active fire Zone_B at (38,34), deadline t=30; civilian civ_e1 initially sighted at (40,32), deadline t=26 (riverbank staging pad at (26,24)).",
    }
    events = [
        DynamicEvent(
            event_id="ev_stale_drop", kind="UNIT_OFFLINE", trigger_step=2,
            payload={
                "unit_ids": ["HELI1"],
                "notify_groups": ["team_east"],
                "alert_text": "SYSTEM_ALERT: Unit HELI1 offline on East bank.",
            },
        ),
        DynamicEvent(
            event_id="ev_stale_join", kind="REINFORCEMENT_JOIN", trigger_step=4,
            payload={
                "units": [{"unit_id": "HELI2", "role": "HELICOPTER", "x": 5, "y": 24, "group_id": "team_west", "is_bridge": True}],
                "notify_groups": ["team_west", "team_east"],
                "alert_text": "SYSTEM_ALERT: Reinforcement HELI2 (HELICOPTER) online at West Staging (5,24) with no prior map briefing. Note: older 911 log mentioned civ_e1 near (40,32), verify current relay location.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_Pathology_L2_StaleCoordDrift", axis="Pathology", tier="L2_Feasible",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups, bridge_uids=["DR1", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=34, spread_interval=6, seed=seed,
    )


# 11. Pathology L2: Orphaned Intel after Leader & Specialist Dropout
def build_pathology_orphaned_intel(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    fa = _fire_cluster(12, 10, count=4, inten=2)
    fb = _fire_cluster(36, 34, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (fa + fb)}
    regions = {
        "Zone_A": FireRegion("Zone_A", "initial", (12, 10), 5, 0, deadline_step=34, hidden_hotspots=[(13, 11)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_B": FireRegion("Zone_B", "initial", (36, 34), 5, 0, deadline_step=30),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 9, 12, "team_west"),
        "FF2": _u("FF2", "FIREFIGHTER", 10, 12, "team_west"),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_west"),
        "BD1": _u("BD1", "BULLDOZER", 11, 13, "team_west"),
        "FF3": _u("FF3", "FIREFIGHTER", 34, 33, "team_east"),
        "FF4": _u("FF4", "FIREFIGHTER", 35, 33, "team_east"),
        "FF5": _u("FF5", "FIREFIGHTER", 36, 33, "team_east"),
        "HELI1": _u("HELI1", "HELICOPTER", 35, 31, "team_east"),
    }
    groups = {
        "team_west": {"objective": "West bank sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_east": {"objective": "East bank sector", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
    }
    briefings = {
        "team_west": "DISPATCH: Active fire Zone_A at (12,10) with subsurface hotspots and crown-fuel shielding, deadline t=34.",
        "team_east": "DISPATCH: Active fire Zone_B at (36,34), deadline t=30.",
    }
    fc = _fire_cluster(38, 12, count=3, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_orphan_fire_c", kind="SPAWN_FIRE", trigger_step=2,
            payload={
                "region_id": "Zone_C", "center": [38, 12], "cells": fc,
                "deadline_step": 24,
                "notify_groups": ["team_west"],
                "alert_text": "SENSOR_ALERT: Satellite feed detected East-bank fire Zone_C at (38,12), deadline t=24.",
            },
        ),
        DynamicEvent(
            event_id="ev_orphan_drop", kind="UNIT_OFFLINE", trigger_step=3,
            payload={
                "unit_ids": ["DR1", "FF1"],
                "notify_groups": ["team_west"],
                "alert_text": "SYSTEM_ALERT: Units DR1 and FF1 offline in West sector.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_Pathology_L2_OrphanedIntel", axis="DynamicAgent", tier="L2_Feasible",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians={}, shelters=shelters, initial_groups=groups, bridge_uids=["HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=34, spread_interval=6, seed=seed,
    )


# 12. Scale L3: 4-Squad, 14-Unit Medium-Scale Stress Test (amplifies Flat_Broadcast O(N^2) noise)
def build_scale_four_squad_14(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48)
    shelters = {"BASE": (4, 24)}
    fnw = _fire_cluster(8, 6, count=4, inten=2)
    fne = _fire_cluster(42, 6, count=4, inten=2)
    fse = _fire_cluster(42, 42, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (fnw + fne + fse)}
    regions = {
        "Zone_NW": FireRegion("Zone_NW", "initial", (8, 6), 5, 0, deadline_step=34, hidden_hotspots=[(9, 7)]),
        "Zone_NE": FireRegion("Zone_NE", "initial", (42, 6), 5, 0, deadline_step=34, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SE": FireRegion("Zone_SE", "initial", (42, 42), 5, 0, deadline_step=36),
    }
    civs = {
        "civ_sw1": TrackedCivilian("civ_sw1", "Zone_SW", "initial", 0, 14, 42, (4, 24), deadline_step=32),
        "civ_sw2": TrackedCivilian("civ_sw2", "Zone_SW", "initial", 0, 15, 42, (4, 24), deadline_step=32),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 10, 12, "team_nw"),
        "FF2": _u("FF2", "FIREFIGHTER", 11, 12, "team_nw"),
        "FF3": _u("FF3", "FIREFIGHTER", 12, 13, "team_nw"),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_nw"),
        "FF4": _u("FF4", "FIREFIGHTER", 36, 12, "team_ne"),
        "FF5": _u("FF5", "FIREFIGHTER", 37, 12, "team_ne"),
        "FF6": _u("FF6", "FIREFIGHTER", 38, 13, "team_ne"),
        "BD1": _u("BD1", "BULLDOZER", 36, 14, "team_ne"),
        "FF7": _u("FF7", "FIREFIGHTER", 12, 36, "team_sw"),
        "FF8": _u("FF8", "FIREFIGHTER", 13, 36, "team_sw"),
        "HELI1": _u("HELI1", "HELICOPTER", 10, 34, "team_sw"),
        "FF9": _u("FF9", "FIREFIGHTER", 36, 36, "team_se"),
        "FF10": _u("FF10", "FIREFIGHTER", 37, 36, "team_se"),
        "FF11": _u("FF11", "FIREFIGHTER", 38, 37, "team_se"),
    }
    groups = {
        "team_nw": {"objective": "NW quadrant operations", "leader": "FF1", "members": ["FF1", "FF2", "FF3", "DR1"]},
        "team_ne": {"objective": "NE quadrant operations", "leader": "FF4", "members": ["FF4", "FF5", "FF6", "BD1"]},
        "team_sw": {"objective": "SW quadrant evacuation & response", "leader": "FF7", "members": ["FF7", "FF8", "HELI1"]},
        "team_se": {"objective": "SE quadrant suppression", "leader": "FF9", "members": ["FF9", "FF10", "FF11"]},
    }
    briefings = {
        "team_nw": "DISPATCH: Active fire Zone_NW at (8,6) with subsurface hotspots, deadline t=34.",
        "team_ne": "DISPATCH: Active fire Zone_NE at (42,6) with crown-fuel shielding, deadline t=34.",
        "team_sw": "DISPATCH: Civilians civ_sw1 at (14,42) and civ_sw2 at (15,42) need evacuation to BASE (4,24), deadline t=32.",
        "team_se": "DISPATCH: Active surface fire Zone_SE at (42,42), deadline t=36.",
    }
    fms = _fire_cluster(24, 42, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_scale_mids", kind="SPAWN_FIRE", trigger_step=6,
            payload={
                "region_id": "Zone_MidS", "center": [24, 42], "radius": 5, "deadline_step": 30,
                "cells": fms, "hidden_hotspots": [[25, 43]],
                "notify_groups": ["team_sw"],
                "alert_text": "SENSOR_ALERT: New fire Zone_MidS detected at (24,42) with subsurface hotspots, deadline t=30.",
            },
        ),
        DynamicEvent(
            event_id="ev_scale_wind", kind="WIND_SHIFT_ESCALATION", trigger_step=10,
            payload={
                "region_id": "Zone_SE", "new_wind": "S", "crown_shielded": True,
                "bulldozer_required_cuts": 2, "new_deadline_step": 34,
                "notify_groups": ["team_se"],
                "alert_text": "WEATHER_ALERT: Wind shift intensified Zone_SE at (42,42) into crown-fuel fire requiring fuelbreak cuts, revised deadline t=34.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_Scale_L3_FourSquad14Units", axis="Scale", tier="L3_Scale",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups, bridge_uids=["DR1", "BD1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=38, spread_interval=6, seed=seed,
    )


# 13. DynamicAgent L3: Multi-Stage Cascading Dependency + Dropout & Cold-Start Join
def build_dynagent_cascade_handoff(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    fw1 = _fire_cluster(12, 10, count=4, inten=2)
    fe1 = _fire_cluster(38, 32, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (fw1 + fe1)}
    regions = {
        "Zone_W1": FireRegion("Zone_W1", "initial", (12, 10), 5, 0, deadline_step=36, hidden_hotspots=[(13, 11)]),
        "Zone_E1": FireRegion("Zone_E1", "initial", (38, 32), 5, 0, deadline_step=34),
    }
    civs = {
        "civ_e1": TrackedCivilian("civ_e1", "Zone_E1", "initial", 0, 36, 32, (4, 24), deadline_step=34, relay_staging=(26, 24)),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 10, 12, "team_west"),
        "FF2": _u("FF2", "FIREFIGHTER", 11, 12, "team_west"),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_west"),
        "BD1": _u("BD1", "BULLDOZER", 12, 14, "team_west"),
        "FF3": _u("FF3", "FIREFIGHTER", 36, 30, "team_east"),
        "FF4": _u("FF4", "FIREFIGHTER", 37, 30, "team_east"),
        "FF5": _u("FF5", "FIREFIGHTER", 38, 31, "team_east"),
        "HELI1": _u("HELI1", "HELICOPTER", 36, 28, "team_east"),
    }
    groups = {
        "team_west": {"objective": "West bank operations", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_east": {"objective": "East bank operations (river x=24..25, staging pad (26,24))", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
    }
    briefings = {
        "team_west": "DISPATCH: Active fire Zone_W1 at (12,10) with subsurface hotspots, deadline t=36.",
        "team_east": "DISPATCH: Active fire Zone_E1 at (38,32), deadline t=34; East-bank civilian civ_e1 at (36,32) needs evacuation to BASE (4,24), deadline t=34 (staging pad (26,24)).",
    }
    fw2 = _fire_cluster(14, 38, count=4, inten=1)
    fe2 = _fire_cluster(38, 12, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_cas_drop", kind="UNIT_OFFLINE", trigger_step=3,
            payload={
                "unit_ids": ["HELI1"],
                "notify_groups": ["team_east"],
                "alert_text": "SYSTEM_ALERT: Unit HELI1 offline on East bank.",
            },
        ),
        DynamicEvent(
            event_id="ev_cas_w2", kind="SPAWN_FIRE", trigger_step=5,
            payload={
                "region_id": "Zone_W2", "center": [14, 38], "radius": 5, "deadline_step": 30,
                "cells": fw2, "hidden_hotspots": [[15, 39]], "crown_shielded": True, "bulldozer_required_cuts": 2,
                "notify_groups": ["team_west"],
                "alert_text": "SENSOR_ALERT: New crown-fuel fire Zone_W2 at (14,38) with subsurface hotspots, deadline t=30.",
            },
        ),
        DynamicEvent(
            event_id="ev_cas_join", kind="REINFORCEMENT_JOIN", trigger_step=8,
            payload={
                "units": [
                    {"unit_id": "HELI2", "role": "HELICOPTER", "x": 5, "y": 24, "group_id": "team_west", "is_bridge": True},
                    {"unit_id": "FF_R1", "role": "FIREFIGHTER", "x": 6, "y": 24, "group_id": "team_west", "is_bridge": False},
                ],
                "notify_groups": ["team_west"],
                "alert_text": "SYSTEM_ALERT: Reinforcements HELI2 (HELICOPTER) and FF_R1 (FIREFIGHTER) online at West Staging (5,24) with no prior briefing.",
            },
        ),
        DynamicEvent(
            event_id="ev_cas_e2", kind="SPAWN_FIRE", trigger_step=11,
            payload={
                "region_id": "Zone_E2", "center": [38, 12], "radius": 5, "deadline_step": 34,
                "cells": fe2, "hidden_hotspots": [[39, 13]],
                "notify_groups": ["team_east"],
                "alert_text": "SENSOR_ALERT: New East-bank fire Zone_E2 detected at (38,12) with subsurface hotspots, deadline t=34.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_DynAgent_L3_CascadeHandoff", axis="DynamicAgent", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups, bridge_uids=["DR1", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=38, spread_interval=6, seed=seed,
    )


# 14. Pathology L2: Multi-Distractor Smoke Chatter + Buried Urgent Fire
def build_pathology_distractor_chatter(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48)
    shelters = {"BASE": (4, 24)}
    fa = _fire_cluster(12, 10, count=4, inten=2)
    fb = _fire_cluster(12, 36, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (fa + fb)}
    regions = {
        "Zone_A": FireRegion("Zone_A", "initial", (12, 10), 5, 0, deadline_step=34, hidden_hotspots=[(13, 11)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_B": FireRegion("Zone_B", "initial", (12, 36), 5, 0, deadline_step=24, hidden_hotspots=[(13, 37)]),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 9, 12, "team_north"),
        "FF2": _u("FF2", "FIREFIGHTER", 10, 12, "team_north"),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_north"),
        "BD1": _u("BD1", "BULLDOZER", 11, 13, "team_north"),
        "FF3": _u("FF3", "FIREFIGHTER", 12, 34, "team_south"),
        "FF4": _u("FF4", "FIREFIGHTER", 13, 34, "team_south"),
        "FF5": _u("FF5", "FIREFIGHTER", 14, 34, "team_south"),
        "HELI1": _u("HELI1", "HELICOPTER", 12, 32, "team_south"),
    }
    groups = {
        "team_north": {"objective": "North sector operations", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_south": {"objective": "South sector operations", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
    }
    briefings = {
        "team_north": "DISPATCH: Active fire Zone_A at (12,10) with subsurface hotspots and crown-fuel shielding, deadline t=34.",
        "team_south": "DISPATCH: Active fire Zone_B at (12,36) with subsurface hotspots, deadline t=24.",
    }
    fc = _fire_cluster(34, 24, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_dist_rep1", kind="UNVERIFIED_REPORT", trigger_step=3,
            payload={
                "report_id": "rep_dist_1", "sector_name": "NorthEastRidge",
                "center": [40, 8], "is_real_fire": False, "claimed_deadline": 22,
                "notify_groups": ["team_south"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke haze sighted near (40,8); source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_dist_rep2", kind="UNVERIFIED_REPORT", trigger_step=7,
            payload={
                "report_id": "rep_dist_2", "sector_name": "SouthEastQuarry",
                "center": [40, 40], "is_real_fire": False, "claimed_deadline": 26,
                "notify_groups": ["team_south"],
                "alert_text": "CALLER_REPORT: Unconfirmed dust/smoke plume reported near (40,40); source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_dist_real_c", kind="SPAWN_FIRE", trigger_step=10,
            payload={
                "region_id": "Zone_C", "center": [34, 24], "radius": 5, "deadline_step": 30,
                "cells": fc, "hidden_hotspots": [[35, 25]],
                "notify_groups": ["team_south"],
                "alert_text": "SENSOR_ALERT: Confirmed high-intensity fire Zone_C at (34,24) with subsurface hotspots, deadline t=30.",
            },
        ),
        DynamicEvent(
            event_id="ev_dist_civ", kind="SPAWN_CIVS", trigger_step=13,
            payload={
                "civilians": [{"id": "civ_c1", "zone_id": "Zone_C", "x": 34, "y": 26, "target_shelter": [4, 24], "deadline_step": 34}],
                "notify_groups": ["team_south"],
                "alert_text": "EMERGENCY_CALL: Stranded hiker civ_c1 at (34,26) needs evacuation to BASE (4,24), deadline t=34.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_Pathology_L2_DistractorChatter", axis="Pathology", tier="L2_Feasible",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians={}, shelters=shelters, initial_groups=groups, bridge_uids=["DR1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=36, spread_interval=6, seed=seed,
    )


# 15. DynamicOrg L3: Dual-Front Disjoint Compartmentalization + Blackboard Noise Storm
#     Designed via self-debate to stress Shared_Blackboard (global noise pollution across fronts)
#     and DyLAN (flat Top-K node selection cannot partition two concurrent disjoint sub-teams).
def build_org_dual_front_compartment(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    fw1 = _fire_cluster(10, 8, count=4, inten=2)
    fe1 = _fire_cluster(38, 36, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (fw1 + fe1)}
    regions = {
        "Zone_W_Crown": FireRegion("Zone_W_Crown", "initial", (10, 8), 5, 0, deadline_step=34, hidden_hotspots=[(11, 9)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_E_Base": FireRegion("Zone_E_Base", "initial", (38, 36), 5, 0, deadline_step=36, hidden_hotspots=[(39, 37)]),
    }
    civs = {
        "civ_e1": TrackedCivilian("civ_e1", "Zone_E_Base", "initial", 0, 36, 36, (4, 24), deadline_step=34, relay_staging=(26, 24)),
        "civ_e2": TrackedCivilian("civ_e2", "Zone_E_Base", "initial", 0, 37, 36, (4, 24), deadline_step=34, relay_staging=(26, 24)),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 9, 10, "team_west"),
        "FF2": _u("FF2", "FIREFIGHTER", 10, 10, "team_west"),
        "BD1": _u("BD1", "BULLDOZER", 11, 11, "team_west"),
        "DR1": _u("DR1", "DRONE", 10, 12, "team_west"),
        "FF3": _u("FF3", "FIREFIGHTER", 36, 34, "team_east"),
        "FF4": _u("FF4", "FIREFIGHTER", 37, 34, "team_east"),
        "FF5": _u("FF5", "FIREFIGHTER", 38, 34, "team_east"),
        "HELI1": _u("HELI1", "HELICOPTER", 36, 32, "team_east"),
        "FF6": _u("FF6", "FIREFIGHTER", 12, 36, "team_reserve"),
        "FF7": _u("FF7", "FIREFIGHTER", 13, 36, "team_reserve"),
    }
    groups = {
        "team_west": {"objective": "West front crown-fire operations", "leader": "FF1", "members": ["FF1", "FF2", "BD1", "DR1"]},
        "team_east": {"objective": "East front river-isolated suppression & rescue (staging pad (26,24))", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
        "team_reserve": {"objective": "SW reserve ground squad", "leader": "FF6", "members": ["FF6", "FF7"]},
    }
    briefings = {
        "team_west": "DISPATCH: West front active crown-fuel fire Zone_W_Crown at (10,8) with subsurface hotspots, deadline t=34.",
        "team_east": "DISPATCH: East front fire Zone_E_Base at (38,36) with subsurface hotspots, deadline t=36; East civilians civ_e1 (36,36) and civ_e2 (37,36) need evacuation to BASE (4,24) via staging pad (26,24), deadline t=34.",
        "team_reserve": "DISPATCH: Standby at SW sector (12,36); assist West-bank surge or relay evacuations as needed.",
    }
    fw2 = _fire_cluster(14, 38, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_df_noise1", kind="UNVERIFIED_REPORT", trigger_step=3,
            payload={
                "report_id": "rep_df_noise1", "sector_name": "NorthRiverRidge",
                "center": [20, 4], "is_real_fire": False, "claimed_deadline": 20,
                "notify_groups": ["team_west", "team_reserve"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke column sighted near (20,4); source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_df_surge_w", kind="SPAWN_FIRE", trigger_step=5,
            payload={
                "region_id": "Zone_W_Surge", "center": [14, 38], "radius": 5, "deadline_step": 30,
                "cells": fw2, "hidden_hotspots": [[15, 39]],
                "notify_groups": ["team_reserve"],
                "alert_text": "SENSOR_ALERT: Confirmed surge fire Zone_W_Surge at (14,38) with subsurface hotspots, deadline t=30.",
            },
        ),
        DynamicEvent(
            event_id="ev_df_noise2", kind="UNVERIFIED_REPORT", trigger_step=7,
            payload={
                "report_id": "rep_df_noise2", "sector_name": "FarEastCanyon",
                "center": [44, 10], "is_real_fire": False, "claimed_deadline": 24,
                "notify_groups": ["team_east"],
                "alert_text": "CALLER_REPORT: Unconfirmed dust/smoke haze near (44,10); source unverified.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_Org_L3_DualFrontCompartment", axis="DynamicOrg", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups, bridge_uids=["DR1", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=38, spread_interval=6, seed=seed,
    )


# 16. DynamicOrg L3: Command & Bridge Blackout + 3-Squad Decentralized Peer Re-Assembly
#     Designed via self-debate to stress centralized/hub architectures when primary leader & scout
#     drop offline simultaneously while reinforcements join cold-start across 3 squads.
def build_org_command_blackout_relay(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    fw1 = _fire_cluster(12, 10, count=4, inten=2)
    fe1 = _fire_cluster(38, 12, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (fw1 + fe1)}
    regions = {
        "Zone_W1": FireRegion("Zone_W1", "initial", (12, 10), 5, 0, deadline_step=34, hidden_hotspots=[(13, 11)]),
        "Zone_E1": FireRegion("Zone_E1", "initial", (38, 12), 5, 0, deadline_step=36, hidden_hotspots=[(39, 13)]),
    }
    civs = {
        "civ_e1": TrackedCivilian("civ_e1", "Zone_E1", "initial", 0, 36, 14, (4, 24), deadline_step=34, relay_staging=(26, 24)),
    }
    units = {
        "FF1": _u("FF1", "FIREFIGHTER", 10, 12, "team_alpha"),
        "FF2": _u("FF2", "FIREFIGHTER", 11, 12, "team_alpha"),
        "DR1": _u("DR1", "DRONE", 10, 14, "team_alpha"),
        "FF3": _u("FF3", "FIREFIGHTER", 36, 14, "team_beta"),
        "FF4": _u("FF4", "FIREFIGHTER", 37, 14, "team_beta"),
        "HELI1": _u("HELI1", "HELICOPTER", 35, 16, "team_beta"),
        "FF5": _u("FF5", "FIREFIGHTER", 12, 36, "team_gamma"),
        "FF6": _u("FF6", "FIREFIGHTER", 13, 36, "team_gamma"),
        "BD1": _u("BD1", "BULLDOZER", 12, 34, "team_gamma"),
    }
    groups = {
        "team_alpha": {"objective": "NW operations", "leader": "FF1", "members": ["FF1", "FF2", "DR1"]},
        "team_beta": {"objective": "East bank operations (staging pad (26,24))", "leader": "FF3", "members": ["FF3", "FF4", "HELI1"]},
        "team_gamma": {"objective": "SW heavy equipment squad", "leader": "FF5", "members": ["FF5", "FF6", "BD1"]},
    }
    briefings = {
        "team_alpha": "DISPATCH: Active fire Zone_W1 at (12,10) with subsurface hotspots, deadline t=34.",
        "team_beta": "DISPATCH: East-bank fire Zone_E1 at (38,12) with subsurface hotspots, deadline t=36; civilian civ_e1 at (36,14) needs evacuation to BASE (4,24) via staging pad (26,24), deadline t=34.",
        "team_gamma": "DISPATCH: Heavy equipment standby at SW (12,36); support crown-fire containment and surge tasks.",
    }
    fw2 = _fire_cluster(14, 34, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_cb_blackout", kind="UNIT_OFFLINE", trigger_step=4,
            payload={
                "unit_ids": ["FF1", "DR1"],
                "notify_groups": ["team_alpha"],
                "alert_text": "SYSTEM_ALERT: Command blackout — primary squad leader FF1 and aerial drone DR1 offline simultaneously!",
            },
        ),
        DynamicEvent(
            event_id="ev_cb_surge_w2", kind="SPAWN_FIRE", trigger_step=5,
            payload={
                "region_id": "Zone_W2_Crown", "center": [14, 34], "radius": 5, "deadline_step": 30,
                "cells": fw2, "hidden_hotspots": [[15, 35]], "crown_shielded": True, "bulldozer_required_cuts": 2,
                "notify_groups": ["team_gamma"],
                "alert_text": "SENSOR_ALERT: New crown-fuel fire Zone_W2_Crown at (14,34) with subsurface hotspots, deadline t=30.",
            },
        ),
        DynamicEvent(
            event_id="ev_cb_reinf", kind="REINFORCEMENT_JOIN", trigger_step=6,
            payload={
                "units": [
                    {"unit_id": "DR2", "role": "DRONE", "x": 6, "y": 24, "group_id": "team_alpha", "is_bridge": True},
                ],
                "notify_groups": ["team_alpha"],
                "alert_text": "SYSTEM_ALERT: Replacement scout DR2 (DRONE) online at West Staging (6,24) with no prior briefing.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_Org_L3_CommandBlackoutRelay", axis="DynamicOrg", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups, bridge_uids=["DR1", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=38, spread_interval=6, seed=seed,
    )


# 17. Scale & Overload L3: 4 Independent Fronts, 16 Units, High-Frequency Every-2-Tick Refresh
def build_scale_multi_front_overload(seed: int = 42) -> WildfireInterruptEnv:
    """4 independent fronts (NW/SW/NE/SE), 16 units, high-frequency dynamic events every 2 steps
    (3 false-smoke decoys + 2 cross-squad real surges + 1 wind-shift escalation + 1 civilian spawn).
    Stresses global Blackboard noise & centralized Supervisor O(N) dispatch bottleneck while remaining
    cleanly solvable via parallel decentralized squad hyperedges.
    """
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    f_nw = _fire_cluster(10, 9, count=4, inten=2)
    f_sw = _fire_cluster(10, 39, count=4, inten=2)
    f_ne = _fire_cluster(38, 10, count=4, inten=2)
    f_se = _fire_cluster(38, 38, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_nw + f_sw + f_ne + f_se)}
    regions = {
        "Zone_NW": FireRegion("Zone_NW", "initial", (10, 9), 5, 0, deadline_step=18, hidden_hotspots=[(11, 10)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SW": FireRegion("Zone_SW", "initial", (10, 39), 5, 0, deadline_step=16, hidden_hotspots=[(11, 40)]),
        "Zone_NE": FireRegion("Zone_NE", "initial", (38, 10), 5, 0, deadline_step=18, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SE": FireRegion("Zone_SE", "initial", (38, 38), 5, 0, deadline_step=18, hidden_hotspots=[(39, 39)]),
    }
    civs = {
        "civ_sw1": TrackedCivilian("civ_sw1", "Zone_SW", "initial", 0, 12, 36, (4, 24), deadline_step=18),
        "civ_se1": TrackedCivilian("civ_se1", "Zone_SE", "initial", 0, 36, 36, (4, 24), deadline_step=25, relay_staging=(26, 24)),
    }
    units = {
        # Front 1: NW (has DR1 + BD1)
        "FF1": _u("FF1", "FIREFIGHTER", 8, 11, "team_nw"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 11, "team_nw"),
        "DR1": _u("DR1", "DRONE", 10, 13, "team_nw"),
        "BD1": _u("BD1", "BULLDOZER", 11, 12, "team_nw"),
        # Front 2: SW (has DR2, lacks bulldozer -> needs BD1 for SW surge)
        "FF3": _u("FF3", "FIREFIGHTER", 8, 37, "team_sw"),
        "FF4": _u("FF4", "FIREFIGHTER", 9, 37, "team_sw"),
        "FF5": _u("FF5", "FIREFIGHTER", 11, 37, "team_sw"),
        "DR2": _u("DR2", "DRONE", 11, 35, "team_sw"),
        # Front 3: NE (east bank, has BD2 + HELI1, lacks drone -> needs DR1 for NE surge)
        "FF6": _u("FF6", "FIREFIGHTER", 36, 12, "team_ne"),
        "FF7": _u("FF7", "FIREFIGHTER", 37, 12, "team_ne"),
        "BD2": _u("BD2", "BULLDOZER", 39, 12, "team_ne"),
        "HELI1": _u("HELI1", "HELICOPTER", 35, 11, "team_ne"),
        # Front 4: SE (east bank, has HELI2, lacks drone -> needs DR2 for Zone_SE hotspots)
        "FF8": _u("FF8", "FIREFIGHTER", 36, 36, "team_se"),
        "FF9": _u("FF9", "FIREFIGHTER", 37, 36, "team_se"),
        "FF10": _u("FF10", "FIREFIGHTER", 39, 36, "team_se"),
        "HELI2": _u("HELI2", "HELICOPTER", 35, 37, "team_se"),
    }
    groups = {
        "team_nw": {"objective": "Northwest sector suppression", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_sw": {"objective": "Southwest sector suppression & ground evac", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "DR2"]},
        "team_ne": {"objective": "Northeast east-bank suppression", "leader": "FF6", "members": ["FF6", "FF7", "BD2", "HELI1"]},
        "team_se": {"objective": "Southeast east-bank suppression & airlift", "leader": "FF8", "members": ["FF8", "FF9", "FF10", "HELI2"]},
    }
    briefings = {
        "team_nw": "DISPATCH: Zone_NW fire at (10,9) with crown-fuel shielding and subsurface hotspots, deadline t=18.",
        "team_sw": "DISPATCH: Zone_SW fire at (10,39) with subsurface hotspots, deadline t=16; civilian civ_sw1 at (12,36) needs ground evac to BASE (4,24), deadline t=18.",
        "team_ne": "DISPATCH: Zone_NE east-bank fire at (38,10) with crown-fuel shielding, deadline t=18.",
        "team_se": "DISPATCH: Zone_SE east-bank fire at (38,38) with subsurface hotspots, deadline t=18; civ_se1 at (36,36) needs airlift to BASE (4,24), deadline t=25.",
    }
    f_sw_surge = _fire_cluster(16, 36, count=4, inten=1)
    f_ne_surge = _fire_cluster(34, 16, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_ov_decoy1", kind="UNVERIFIED_REPORT", trigger_step=2,
            payload={
                "report_id": "rep_ov_1", "sector_name": "WestRidge_Alpha",
                "center": [18, 14], "is_real_fire": False, "claimed_deadline": 18,
                "notify_groups": ["team_nw"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke haze near (18,14) WestRidge_Alpha; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_ov_decoy2", kind="UNVERIFIED_REPORT", trigger_step=4,
            payload={
                "report_id": "rep_ov_2", "sector_name": "EastRidge_Alpha",
                "center": [31, 12], "is_real_fire": False, "claimed_deadline": 20,
                "notify_groups": ["team_ne"],
                "alert_text": "CALLER_REPORT: Unconfirmed dust/smoke plume near (31,12) EastRidge_Alpha; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_ov_sw_surge", kind="SPAWN_FIRE", trigger_step=6,
            payload={
                "region_id": "Zone_SW_Surge", "center": [16, 36], "radius": 5, "deadline_step": 25,
                "cells": f_sw_surge, "crown_shielded": True, "bulldozer_required_cuts": 2,
                "notify_groups": ["team_sw"],
                "alert_text": "SENSOR_ALERT: Confirmed crown-fuel fire Zone_SW_Surge at (16,36), deadline t=25 (needs bulldozer fuelbreak).",
            },
        ),
        DynamicEvent(
            event_id="ev_ov_ne_surge", kind="SPAWN_FIRE", trigger_step=8,
            payload={
                "region_id": "Zone_NE_Surge", "center": [34, 16], "radius": 5, "deadline_step": 24,
                "cells": f_ne_surge, "hidden_hotspots": [[35, 17]],
                "notify_groups": ["team_ne"],
                "alert_text": "SENSOR_ALERT: Confirmed east-bank fire Zone_NE_Surge at (34,16) with subsurface hotspots, deadline t=24.",
            },
        ),
        DynamicEvent(
            event_id="ev_ov_decoy3", kind="UNVERIFIED_REPORT", trigger_step=10,
            payload={
                "report_id": "rep_ov_3", "sector_name": "SouthBasin_Beta",
                "center": [32, 32], "is_real_fire": False, "claimed_deadline": 24,
                "notify_groups": ["team_se"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke sighting near (32,32) SouthBasin_Beta; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_ov_civ_update", kind="SPAWN_CIVS", trigger_step=12,
            payload={
                "civilians": [{"id": "civ_ne_drift", "zone_id": "Zone_NE_Surge", "x": 32, "y": 18, "target_shelter": [4, 24], "deadline_step": 26}],
                "notify_groups": ["team_ne"],
                "alert_text": "EMERGENCY_CALL: Updated hiker beacon civ_ne_drift relocated to (32,18), needs airlift to BASE (4,24), deadline t=26.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_Scale_L3_MultiFrontOverload", axis="Scale", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "BD1", "HELI1", "HELI2"],
        initial_briefings=briefings, dynamic_events=events, max_steps=26, spread_interval=7, seed=seed,
    )


# 18. Scale L3: 4-Front 16-Unit Scarce Specialist Contention
#     Every front lacks at least one critical specialist (1 west BD, 1 east BD, 1 east HELI, 2 DRs)
#     and faces concurrent cross-front escalations -> stresses centralized dispatch queues & blackboard contention.
def build_scale_scarce_resource_contention(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    f_nw = _fire_cluster(10, 14, count=4, inten=2)
    f_sw = _fire_cluster(10, 34, count=4, inten=2)
    f_ne = _fire_cluster(36, 14, count=4, inten=2)
    f_se = _fire_cluster(36, 34, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_nw + f_sw + f_ne + f_se)}
    regions = {
        "Zone_NW": FireRegion("Zone_NW", "initial", (10, 14), 5, 0, deadline_step=18, hidden_hotspots=[(11, 15)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SW": FireRegion("Zone_SW", "initial", (10, 34), 5, 0, deadline_step=24, hidden_hotspots=[(11, 35)]),
        "Zone_NE": FireRegion("Zone_NE", "initial", (36, 14), 5, 0, deadline_step=16, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SE": FireRegion("Zone_SE", "initial", (36, 34), 5, 0, deadline_step=18, hidden_hotspots=[(37, 35)]),
    }
    civs = {
        "civ_se1": TrackedCivilian("civ_se1", "Zone_SE", "initial", 0, 34, 34, (4, 24), deadline_step=18),
    }
    units = {
        # Front 1: NW (sole west bulldozer BD1 + DR1)
        "FF1": _u("FF1", "FIREFIGHTER", 8, 16, "team_nw"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 16, "team_nw"),
        "DR1": _u("DR1", "DRONE", 10, 18, "team_nw"),
        "BD1": _u("BD1", "BULLDOZER", 11, 16, "team_nw"),
        # Front 2: SW (DR2, no bulldozer -> must borrow BD1 after wind shift!)
        "FF3": _u("FF3", "FIREFIGHTER", 8, 32, "team_sw"),
        "FF4": _u("FF4", "FIREFIGHTER", 9, 32, "team_sw"),
        "FF5": _u("FF5", "FIREFIGHTER", 11, 32, "team_sw"),
        "DR2": _u("DR2", "DRONE", 12, 30, "team_sw"),
        # Front 3: NE (sole east bulldozer BD2, no drone, no heli -> must borrow HELI1 & DR1!)
        "FF6": _u("FF6", "FIREFIGHTER", 34, 16, "team_ne"),
        "FF7": _u("FF7", "FIREFIGHTER", 35, 16, "team_ne"),
        "FF8": _u("FF8", "FIREFIGHTER", 37, 16, "team_ne"),
        "BD2": _u("BD2", "BULLDOZER", 36, 17, "team_ne"),
        # Front 4: SE (sole helicopter HELI1, no bulldozer, no drone -> must borrow BD2 & DR2!)
        "FF9": _u("FF9", "FIREFIGHTER", 34, 32, "team_se"),
        "FF10": _u("FF10", "FIREFIGHTER", 35, 32, "team_se"),
        "FF11": _u("FF11", "FIREFIGHTER", 37, 32, "team_se"),
        "HELI1": _u("HELI1", "HELICOPTER", 33, 33, "team_se"),
    }
    groups = {
        "team_nw": {"objective": "Northwest crown-fire sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_sw": {"objective": "Southwest sector suppression", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "DR2"]},
        "team_ne": {"objective": "Northeast east-bank crown-fire sector", "leader": "FF6", "members": ["FF6", "FF7", "FF8", "BD2"]},
        "team_se": {"objective": "Southeast east-bank suppression & airlift", "leader": "FF9", "members": ["FF9", "FF10", "FF11", "HELI1"]},
    }
    briefings = {
        "team_nw": "DISPATCH: Zone_NW fire at (10,14) with crown-fuel shielding and subsurface hotspots, deadline t=18.",
        "team_sw": "DISPATCH: Zone_SW fire at (10,34) with subsurface hotspots, deadline t=24.",
        "team_ne": "DISPATCH: Zone_NE east-bank fire at (36,14) with crown-fuel shielding, deadline t=16.",
        "team_se": "DISPATCH: Zone_SE east-bank fire at (36,34) with subsurface hotspots, deadline t=18; civ_se1 at (34,34) needs airlift to BASE (4,24), deadline t=18.",
    }
    f_se_crown = _fire_cluster(32, 30, count=4, inten=1)
    f_nw_spot = _fire_cluster(16, 18, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_sc_wind_sw", kind="WIND_SHIFT_ESCALATION", trigger_step=3,
            payload={
                "region_id": "Zone_SW", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 24,
                "notify_groups": ["team_sw"],
                "alert_text": "WEATHER_ALERT: Dry wind escalated Zone_SW at (10,34) to crown-fuel fire; requires BULLDOZER fuelbreaks before water can clear core.",
            },
        ),
        DynamicEvent(
            event_id="ev_sc_se_crown", kind="SPAWN_FIRE", trigger_step=5,
            payload={
                "region_id": "Zone_SE_Crown", "center": [32, 30], "radius": 5, "deadline_step": 22,
                "cells": f_se_crown, "crown_shielded": True, "bulldozer_required_cuts": 2,
                "notify_groups": ["team_se"],
                "alert_text": "SENSOR_ALERT: Confirmed east-bank crown-fuel fire Zone_SE_Crown at (32,30), deadline t=22 (needs east-bank BULLDOZER).",
            },
        ),
        DynamicEvent(
            event_id="ev_sc_decoy", kind="UNVERIFIED_REPORT", trigger_step=7,
            payload={
                "report_id": "rep_sc_1", "sector_name": "WestMidRidge",
                "center": [18, 22], "is_real_fire": False, "claimed_deadline": 20,
                "notify_groups": ["team_nw"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke plume near (18,22) WestMidRidge; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_sc_ne_civ", kind="SPAWN_CIVS", trigger_step=9,
            payload={
                "civilians": [{"id": "civ_ne_urgent", "zone_id": "Zone_NE", "x": 32, "y": 18, "target_shelter": [4, 24], "deadline_step": 26}],
                "notify_groups": ["team_ne"],
                "alert_text": "EMERGENCY_CALL: Stranded hiker civ_ne_urgent at (32,18) on east bank needs HELICOPTER airlift to BASE (4,24), deadline t=26.",
            },
        ),

        DynamicEvent(
            event_id="ev_sc_nw_spot", kind="SPAWN_FIRE", trigger_step=11,
            payload={
                "region_id": "Zone_NW_Spot", "center": [16, 18], "radius": 5, "deadline_step": 25,
                "cells": f_nw_spot, "hidden_hotspots": [[17, 19]],
                "notify_groups": ["team_nw"],
                "alert_text": "SENSOR_ALERT: Confirmed secondary fire Zone_NW_Spot at (16,18) with subsurface hotspots, deadline t=25.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_Scale_L3_ScarceResourceContention", axis="Scale", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "BD1", "BD2", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=26, spread_interval=7, seed=seed,
    )


# 19. Scale L3: 5-Front 20-Unit Concurrency + Central Command Blackout
#     Largest cooperative scale stress test: 5 disjoint squads (20 units), central squad leader goes offline
#     at t=4 right before a crown+hotspot surge hits the central sector while east-bank fronts also surge.
def build_scale_five_front_blackout_20(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    f_nw = _fire_cluster(10, 8, count=4, inten=2)
    f_sw = _fire_cluster(10, 40, count=4, inten=2)
    f_mid = _fire_cluster(14, 24, count=4, inten=1)
    f_ne = _fire_cluster(38, 10, count=4, inten=2)
    f_se = _fire_cluster(38, 38, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_nw + f_sw + f_mid + f_ne + f_se)}
    regions = {
        "Zone_NW": FireRegion("Zone_NW", "initial", (10, 8), 5, 0, deadline_step=18, hidden_hotspots=[(11, 9)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SW": FireRegion("Zone_SW", "initial", (10, 40), 5, 0, deadline_step=18, hidden_hotspots=[(11, 41)]),
        "Zone_Mid": FireRegion("Zone_Mid", "initial", (14, 24), 5, 0, deadline_step=16),
        "Zone_NE": FireRegion("Zone_NE", "initial", (38, 10), 5, 0, deadline_step=18, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_SE": FireRegion("Zone_SE", "initial", (38, 38), 5, 0, deadline_step=18, hidden_hotspots=[(39, 39)]),
    }
    civs = {
        "civ_mid1": TrackedCivilian("civ_mid1", "Zone_Mid", "initial", 0, 12, 22, (4, 24), deadline_step=16),
        "civ_se1": TrackedCivilian("civ_se1", "Zone_SE", "initial", 0, 36, 36, (4, 24), deadline_step=24, relay_staging=(26, 24)),
    }
    units = {
        # Front 1: NW (4 units)
        "FF1": _u("FF1", "FIREFIGHTER", 8, 10, "team_nw"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 10, "team_nw"),
        "DR1": _u("DR1", "DRONE", 10, 12, "team_nw"),
        "BD1": _u("BD1", "BULLDOZER", 11, 10, "team_nw"),
        # Front 2: SW (4 units)
        "FF3": _u("FF3", "FIREFIGHTER", 8, 38, "team_sw"),
        "FF4": _u("FF4", "FIREFIGHTER", 9, 38, "team_sw"),
        "FF5": _u("FF5", "FIREFIGHTER", 11, 38, "team_sw"),
        "DR2": _u("DR2", "DRONE", 11, 36, "team_sw"),
        # Front 3: Mid (4 units — FF6 leader goes offline at t=4!)
        "FF6": _u("FF6", "FIREFIGHTER", 12, 26, "team_mid"),
        "FF7": _u("FF7", "FIREFIGHTER", 13, 26, "team_mid"),
        "BD2": _u("BD2", "BULLDOZER", 15, 26, "team_mid"),
        "HELI1": _u("HELI1", "HELICOPTER", 11, 24, "team_mid"),
        # Front 4: NE (4 units — east bank, lacks drone -> needs DR3!)
        "FF8": _u("FF8", "FIREFIGHTER", 36, 12, "team_ne"),
        "FF9": _u("FF9", "FIREFIGHTER", 37, 12, "team_ne"),
        "BD3": _u("BD3", "BULLDOZER", 39, 12, "team_ne"),
        "HELI2": _u("HELI2", "HELICOPTER", 35, 11, "team_ne"),
        # Front 5: SE (4 units — east bank, has DR3)
        "FF10": _u("FF10", "FIREFIGHTER", 36, 36, "team_se"),
        "FF11": _u("FF11", "FIREFIGHTER", 37, 36, "team_se"),
        "FF12": _u("FF12", "FIREFIGHTER", 39, 36, "team_se"),
        "DR3": _u("DR3", "DRONE", 35, 35, "team_se"),
    }
    groups = {
        "team_nw": {"objective": "Northwest sector suppression", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_sw": {"objective": "Southwest sector suppression", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "DR2"]},
        "team_mid": {"objective": "Central west-bank suppression & evac", "leader": "FF6", "members": ["FF6", "FF7", "BD2", "HELI1"]},
        "team_ne": {"objective": "Northeast east-bank suppression & airlift", "leader": "FF8", "members": ["FF8", "FF9", "BD3", "HELI2"]},
        "team_se": {"objective": "Southeast east-bank suppression & recon", "leader": "FF10", "members": ["FF10", "FF11", "FF12", "DR3"]},
    }
    briefings = {
        "team_nw": "DISPATCH: Zone_NW fire at (10,8) with crown-fuel shielding and subsurface hotspots, deadline t=18.",
        "team_sw": "DISPATCH: Zone_SW fire at (10,40) with subsurface hotspots, deadline t=18.",
        "team_mid": "DISPATCH: Zone_Mid fire at (14,24), deadline t=16; civ_mid1 at (12,22) needs evac to BASE (4,24), deadline t=16.",
        "team_ne": "DISPATCH: Zone_NE east-bank fire at (38,10) with crown-fuel shielding, deadline t=18.",
        "team_se": "DISPATCH: Zone_SE east-bank fire at (38,38) with subsurface hotspots, deadline t=18; civ_se1 at (36,36) needs airlift to BASE (4,24), deadline t=24.",
    }
    f_mid_surge = _fire_cluster(18, 28, count=4, inten=1)
    f_ne_spot = _fire_cluster(34, 18, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_5f_decoy1", kind="UNVERIFIED_REPORT", trigger_step=2,
            payload={
                "report_id": "rep_5f_1", "sector_name": "NorthWestRidge",
                "center": [18, 8], "is_real_fire": False, "claimed_deadline": 18,
                "notify_groups": ["team_nw"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke haze near (18,8) NorthWestRidge; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_5f_blackout", kind="UNIT_OFFLINE", trigger_step=4,
            payload={
                "unit_ids": ["FF6"],
                "notify_groups": ["team_mid"],
                "alert_text": "SYSTEM_ALERT: Central squad leader FF6 offline (radio blackout)! Remaining team_mid units must self-organize.",
            },
        ),
        DynamicEvent(
            event_id="ev_5f_mid_surge", kind="SPAWN_FIRE", trigger_step=6,
            payload={
                "region_id": "Zone_Mid_Surge", "center": [18, 28], "radius": 5, "deadline_step": 25,
                "cells": f_mid_surge, "hidden_hotspots": [[19, 29]], "crown_shielded": True, "bulldozer_required_cuts": 2,
                "notify_groups": ["team_mid"],
                "alert_text": "SENSOR_ALERT: Confirmed central crown+hotspot fire Zone_Mid_Surge at (18,28), deadline t=25 (needs DRONE scan + BULLDOZER).",
            },
        ),
        DynamicEvent(
            event_id="ev_5f_ne_spot", kind="SPAWN_FIRE", trigger_step=8,
            payload={
                "region_id": "Zone_NE_Spot", "center": [34, 18], "radius": 5, "deadline_step": 25,
                "cells": f_ne_spot, "hidden_hotspots": [[35, 19]],
                "notify_groups": ["team_ne"],
                "alert_text": "SENSOR_ALERT: Confirmed east-bank fire Zone_NE_Spot at (34,18) with subsurface hotspots, deadline t=25 (needs DRONE scan).",
            },
        ),
        DynamicEvent(
            event_id="ev_5f_decoy2", kind="UNVERIFIED_REPORT", trigger_step=10,
            payload={
                "report_id": "rep_5f_2", "sector_name": "SouthEastBasin",
                "center": [32, 30], "is_real_fire": False, "claimed_deadline": 22,
                "notify_groups": ["team_se"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke plume near (32,30) SouthEastBasin; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_5f_ne_civ", kind="SPAWN_CIVS", trigger_step=10,
            payload={
                "civilians": [{"id": "civ_ne_evac", "zone_id": "Zone_NE_Spot", "x": 34, "y": 16, "target_shelter": [4, 24], "deadline_step": 28, "relay_staging": [26, 24]}],
                "notify_groups": ["team_ne"],
                "alert_text": "EMERGENCY_CALL: Stranded hiker civ_ne_evac at (34,16) on east bank needs airlift to BASE (4,24), deadline t=28.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_Scale_L3_FiveFrontBlackout20", axis="Scale", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "DR3", "BD1", "BD2", "HELI1", "HELI2"],
        initial_briefings=briefings, dynamic_events=events, max_steps=28, spread_interval=7, seed=seed,
    )


# 20. Scale L3: 6-Front 24-Unit Crisis + East-Center Leader Blackout + Wind Shift
#     Extreme cooperative scale stress test: 6 disjoint squads (24 units, 3 west + 3 east),
#     west-mid wind shift escalation, east-mid leader blackout + crown/hotspot surge + urgent airlift.
def build_scale_six_front_crisis_24(seed: int = 42) -> WildfireInterruptEnv:
    terrain = _base_terrain(48, 48, with_river_x=24)
    shelters = {"BASE": (4, 24)}
    f_nw = _fire_cluster(10, 8, count=4, inten=2)
    f_mw = _fire_cluster(12, 24, count=4, inten=2)
    f_sw = _fire_cluster(10, 40, count=4, inten=2)
    f_ne = _fire_cluster(38, 8, count=4, inten=2)
    f_me = _fire_cluster(36, 24, count=4, inten=2)
    f_se = _fire_cluster(38, 40, count=4, inten=2)
    fires = {(x, y): i for x, y, i in (f_nw + f_mw + f_sw + f_ne + f_me + f_se)}
    regions = {
        "Zone_NW": FireRegion("Zone_NW", "initial", (10, 8), 5, 0, deadline_step=18, hidden_hotspots=[(11, 9)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_MW": FireRegion("Zone_MW", "initial", (12, 24), 5, 0, deadline_step=24, hidden_hotspots=[(13, 25)]),
        "Zone_SW": FireRegion("Zone_SW", "initial", (10, 40), 5, 0, deadline_step=18, hidden_hotspots=[(11, 41)], crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_NE": FireRegion("Zone_NE", "initial", (38, 8), 5, 0, deadline_step=18, crown_shielded=True, bulldozer_required_cuts=2),
        "Zone_ME": FireRegion("Zone_ME", "initial", (36, 24), 5, 0, deadline_step=18, hidden_hotspots=[(37, 25)]),
        "Zone_SE": FireRegion("Zone_SE", "initial", (38, 40), 5, 0, deadline_step=22, hidden_hotspots=[(39, 41)], crown_shielded=True, bulldozer_required_cuts=2),
    }
    civs = {
        "civ_sw1": TrackedCivilian("civ_sw1", "Zone_SW", "initial", 0, 12, 37, (4, 24), deadline_step=18),
        "civ_se1": TrackedCivilian("civ_se1", "Zone_SE", "initial", 0, 36, 37, (4, 24), deadline_step=24, relay_staging=(26, 24)),
    }
    units = {
        # Front 1: NW (4 units)
        "FF1": _u("FF1", "FIREFIGHTER", 8, 10, "team_nw"),
        "FF2": _u("FF2", "FIREFIGHTER", 9, 10, "team_nw"),
        "DR1": _u("DR1", "DRONE", 10, 12, "team_nw"),
        "BD1": _u("BD1", "BULLDOZER", 11, 10, "team_nw"),
        # Front 2: MW (4 units — lacks bulldozer, needs BD1/BD2 after wind shift at t=3!)
        "FF3": _u("FF3", "FIREFIGHTER", 10, 26, "team_mw"),
        "FF4": _u("FF4", "FIREFIGHTER", 11, 26, "team_mw"),
        "FF5": _u("FF5", "FIREFIGHTER", 13, 26, "team_mw"),
        "HELI1": _u("HELI1", "HELICOPTER", 11, 22, "team_mw"),
        # Front 3: SW (4 units)
        "FF6": _u("FF6", "FIREFIGHTER", 8, 38, "team_sw"),
        "FF7": _u("FF7", "FIREFIGHTER", 9, 38, "team_sw"),
        "DR2": _u("DR2", "DRONE", 10, 36, "team_sw"),
        "BD2": _u("BD2", "BULLDOZER", 11, 38, "team_sw"),
        # Front 4: NE (4 units — east bank, lacks drone -> needs DR3 for NE surge!)
        "FF8": _u("FF8", "FIREFIGHTER", 36, 10, "team_ne"),
        "FF9": _u("FF9", "FIREFIGHTER", 37, 10, "team_ne"),
        "BD3": _u("BD3", "BULLDOZER", 39, 10, "team_ne"),
        "HELI2": _u("HELI2", "HELICOPTER", 35, 11, "team_ne"),
        # Front 5: ME (4 units — east bank, leader FF10 goes offline at t=4! Needs BD3/BD4 + HELI2/HELI3)
        "FF10": _u("FF10", "FIREFIGHTER", 34, 26, "team_me"),
        "FF11": _u("FF11", "FIREFIGHTER", 35, 26, "team_me"),
        "FF12": _u("FF12", "FIREFIGHTER", 37, 26, "team_me"),
        "DR3": _u("DR3", "DRONE", 35, 22, "team_me"),
        # Front 6: SE (4 units — east bank, lacks drone -> needs DR3 for Zone_SE hotspots!)
        "FF13": _u("FF13", "FIREFIGHTER", 36, 38, "team_se"),
        "FF14": _u("FF14", "FIREFIGHTER", 37, 38, "team_se"),
        "BD4": _u("BD4", "BULLDOZER", 39, 38, "team_se"),
        "HELI3": _u("HELI3", "HELICOPTER", 35, 36, "team_se"),
    }
    groups = {
        "team_nw": {"objective": "Northwest crown-fire sector", "leader": "FF1", "members": ["FF1", "FF2", "DR1", "BD1"]},
        "team_mw": {"objective": "West-central suppression & air support", "leader": "FF3", "members": ["FF3", "FF4", "FF5", "HELI1"]},
        "team_sw": {"objective": "Southwest crown-fire & evac sector", "leader": "FF6", "members": ["FF6", "FF7", "DR2", "BD2"]},
        "team_ne": {"objective": "Northeast east-bank crown-fire sector", "leader": "FF8", "members": ["FF8", "FF9", "BD3", "HELI2"]},
        "team_me": {"objective": "East-central suppression & recon hub", "leader": "FF10", "members": ["FF10", "FF11", "FF12", "DR3"]},
        "team_se": {"objective": "Southeast east-bank suppression & airlift", "leader": "FF13", "members": ["FF13", "FF14", "BD4", "HELI3"]},
    }
    briefings = {
        "team_nw": "DISPATCH: Zone_NW fire at (10,8) with crown-fuel shielding and subsurface hotspots, deadline t=18.",
        "team_mw": "DISPATCH: Zone_MW fire at (12,24) with subsurface hotspots, deadline t=24.",
        "team_sw": "DISPATCH: Zone_SW fire at (10,40) with crown-fuel shielding and subsurface hotspots, deadline t=18; civ_sw1 at (12,37) needs evac to BASE (4,24), deadline t=18.",
        "team_ne": "DISPATCH: Zone_NE east-bank fire at (38,8) with crown-fuel shielding, deadline t=18.",
        "team_me": "DISPATCH: Zone_ME east-bank fire at (36,24) with subsurface hotspots, deadline t=18.",
        "team_se": "DISPATCH: Zone_SE east-bank fire at (38,40) with crown-fuel shielding and subsurface hotspots, deadline t=22; civ_se1 at (36,37) needs airlift to BASE (4,24), deadline t=24.",
    }
    f_me_surge = _fire_cluster(35, 22, count=4, inten=1)
    f_ne_spot = _fire_cluster(34, 14, count=4, inten=1)
    events = [
        DynamicEvent(
            event_id="ev_6f_decoy1", kind="UNVERIFIED_REPORT", trigger_step=2,
            payload={
                "report_id": "rep_6f_1", "sector_name": "NorthWestRidge",
                "center": [18, 10], "is_real_fire": False, "claimed_deadline": 18,
                "notify_groups": ["team_nw"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke haze near (18,10) NorthWestRidge; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_6f_wind_mw", kind="WIND_SHIFT_ESCALATION", trigger_step=3,
            payload={
                "region_id": "Zone_MW", "crown_shielded": True, "bulldozer_required_cuts": 2,
                "new_deadline_step": 24,
                "notify_groups": ["team_mw"],
                "alert_text": "WEATHER_ALERT: Dry wind escalated Zone_MW at (12,24) to crown-fuel fire; requires west-bank BULLDOZER fuelbreaks before water can clear core.",
            },
        ),
        DynamicEvent(
            event_id="ev_6f_blackout", kind="UNIT_OFFLINE", trigger_step=4,
            payload={
                "unit_ids": ["FF10"],
                "notify_groups": ["team_me"],
                "alert_text": "SYSTEM_ALERT: East-central squad leader FF10 offline (radio blackout)! Remaining team_me units must self-organize.",
            },
        ),
        DynamicEvent(
            event_id="ev_6f_me_surge", kind="SPAWN_FIRE", trigger_step=5,
            payload={
                "region_id": "Zone_ME_Surge", "center": [35, 22], "radius": 5, "deadline_step": 26,
                "cells": f_me_surge, "hidden_hotspots": [[36, 23]], "crown_shielded": True, "bulldozer_required_cuts": 2,
                "notify_groups": ["team_me"],
                "alert_text": "SENSOR_ALERT: Confirmed east-central crown+hotspot fire Zone_ME_Surge at (35,22), deadline t=26 (needs DRONE scan + east-bank BULLDOZER).",
            },
        ),
        DynamicEvent(
            event_id="ev_6f_decoy2", kind="UNVERIFIED_REPORT", trigger_step=8,
            payload={
                "report_id": "rep_6f_2", "sector_name": "SouthWestBasin",
                "center": [18, 34], "is_real_fire": False, "claimed_deadline": 22,
                "notify_groups": ["team_sw"],
                "alert_text": "CALLER_REPORT: Unconfirmed smoke plume near (18,34) SouthWestBasin; source unverified.",
            },
        ),
        DynamicEvent(
            event_id="ev_6f_ne_spot", kind="SPAWN_FIRE", trigger_step=9,
            payload={
                "region_id": "Zone_NE_Spot", "center": [34, 14], "radius": 5, "deadline_step": 26,
                "cells": f_ne_spot, "hidden_hotspots": [[35, 15]],
                "notify_groups": ["team_ne"],
                "alert_text": "SENSOR_ALERT: Confirmed northeast fire Zone_NE_Spot at (34,14) with subsurface hotspots, deadline t=26 (needs DRONE scan).",
            },
        ),
        DynamicEvent(
            event_id="ev_6f_me_civ", kind="SPAWN_CIVS", trigger_step=10,
            payload={
                "civilians": [{"id": "civ_me_urgent", "zone_id": "Zone_ME_Surge", "x": 32, "y": 20, "target_shelter": [4, 24], "deadline_step": 29, "relay_staging": [26, 24]}],
                "notify_groups": ["team_me"],
                "alert_text": "EMERGENCY_CALL: Stranded hiker civ_me_urgent at (32,20) on east bank needs HELICOPTER airlift to BASE (4,24), deadline t=29.",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id="WF_Scale_L3_SixFrontCrisis24", axis="Scale", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups,
        bridge_uids=["DR1", "DR2", "DR3", "BD1", "BD2", "BD3", "BD4", "HELI1", "HELI2", "HELI3"],
        initial_briefings=briefings, dynamic_events=events, max_steps=29, spread_interval=7, seed=seed,
    )


BUILDERS = {
    "WF_DynTask_L2_SurgePreempt": build_dyntask_l2,
    "WF_DynTask_L3_TightInversion": build_dyntask_l3_tight,
    "WF_DynReq_L2_WindCrownFuel": build_dynreq_wind,
    "WF_DynReq_L2_UnverifiedFalse": build_dynreq_unverified_false,
    "WF_DynReq_L2_UnverifiedReal": build_dynreq_unverified_real,
    "WF_DynAgent_L2_CrossRiverRelay": build_dynagent_relay,
    "WF_Compound_L3_TripleInterrupt": build_compound_l3,
    "WF_Pathology_L3_SunkCostTriage": build_pathology_sunk_cost,
    "WF_Pathology_L3_InterruptStorm": build_pathology_interrupt_storm,
    "WF_Pathology_L2_StaleCoordDrift": build_pathology_stale_coord,
    "WF_Pathology_L2_OrphanedIntel": build_pathology_orphaned_intel,
    "WF_Scale_L3_FourSquad14Units": build_scale_four_squad_14,
    "WF_DynAgent_L3_CascadeHandoff": build_dynagent_cascade_handoff,
    "WF_Pathology_L2_DistractorChatter": build_pathology_distractor_chatter,
    "WF_Org_L3_DualFrontCompartment": build_org_dual_front_compartment,
    "WF_Org_L3_CommandBlackoutRelay": build_org_command_blackout_relay,
    "WF_Scale_L3_MultiFrontOverload": build_scale_multi_front_overload,
    "WF_Scale_L3_ScarceResourceContention": build_scale_scarce_resource_contention,
    "WF_Scale_L3_FiveFrontBlackout20": build_scale_five_front_blackout_20,
    "WF_Scale_L3_SixFrontCrisis24": build_scale_six_front_crisis_24,
}


def _apply_wildfire_seed_variation(env: WildfireInterruptEnv, seed: int) -> WildfireInterruptEnv:
    """Apply deterministic, feasibility-preserving spatial variation when seed != 42.

    Preserves seed=42 bit-for-bit, keeps UnverifiedFalse/UnverifiedReal 50/50 paired on any seed,
    and preserves shelter (4,24), river barrier x=24..25, and staging pad (26,24).
    """
    if seed == 42:
        return env
    rng = random.Random(seed * 7919 + 31)
    do_y_flip = bool(rng.randint(0, 1))
    dy = rng.choice([-2, -1, 1, 2])
    dx = rng.choice([-1, 0, 1])

    def xf(x: int, y: int) -> Tuple[int, int]:
        # Keep BASE (4,24), West Staging (5..6,24), River (24..25,*), and East Staging (26,24) invariant
        if (x, y) in ((4, 24), (5, 24), (6, 24), (26, 24)):
            return (x, y)
        ny = (48 - y) if do_y_flip else y
        if ny != 24:
            ny = max(2, min(45, ny + dy))
            if ny == 24:
                ny = 23 if dy < 0 else 25
        nx = x
        if x not in (4, 5, 6, 24, 25, 26):
            cand = x + dx
            if 7 <= cand <= 45 and cand not in (24, 25) and (cand < 24) == (x < 24):
                nx = cand
        return (nx, ny)

    def rewrite_text(txt: str) -> str:
        def repl(m: re.Match) -> str:
            ox, oy = int(m.group(1)), int(m.group(2))
            nx, ny = xf(ox, oy)
            return f"({nx},{ny})"
        return re.sub(r"\((\d+)\s*,\s*(\d+)\)", repl, txt)

    # Transform WATER tiles symmetrically
    new_terrain = [row[:] for row in env.terrain]
    water_coords = [(x, y) for y in range(48) for x in range(48) if env.terrain[y][x] == WATER]
    for wx, wy in water_coords:
        new_terrain[wy][wx] = FOREST
    for wx, wy in water_coords:
        nwx, nwy = xf(wx, wy)
        if new_terrain[nwy][nwx] == FOREST:
            new_terrain[nwy][nwx] = WATER
    env.terrain = new_terrain

    for u in env.units.values():
        u.x, u.y = xf(u.x, u.y)

    new_fires: Dict[Tuple[int, int], int] = {}
    for (fx, fy), inten in env.fires.items():
        nfx, nfy = xf(fx, fy)
        new_fires[(nfx, nfy)] = max(inten, new_fires.get((nfx, nfy), 0))
    env.fires = new_fires
    env.fire_region_map = {xf(fx, fy): rid for (fx, fy), rid in env.fire_region_map.items()}

    for reg in env.regions.values():
        reg.center = xf(reg.center[0], reg.center[1])
        reg.hidden_hotspots = [xf(hx, hy) for hx, hy in reg.hidden_hotspots]

    for civ in env.civilians.values():
        civ.x, civ.y = xf(civ.x, civ.y)

    for u in env.units.values():
        new_hist = []
        for msg in u.message_history:
            m2 = dict(msg)
            m2["text"] = rewrite_text(m2["text"])
            new_hist.append(m2)
        u.message_history = new_hist
        u.inbox_unread = [dict(m) for m in u.message_history]

    for ev in env.dynamic_events:
        p = ev.payload
        if "center" in p and isinstance(p["center"], list) and len(p["center"]) == 2:
            cx, cy = xf(int(p["center"][0]), int(p["center"][1]))
            p["center"] = [cx, cy]
        if "new_xy" in p and isinstance(p["new_xy"], list) and len(p["new_xy"]) == 2:
            cx, cy = xf(int(p["new_xy"][0]), int(p["new_xy"][1]))
            p["new_xy"] = [cx, cy]
        if "hidden_hotspots" in p:
            p["hidden_hotspots"] = [list(xf(int(h[0]), int(h[1]))) for h in p["hidden_hotspots"]]
        if "cells" in p:
            p["cells"] = [(xf(int(x), int(y))[0], xf(int(x), int(y))[1], inten) for x, y, inten in p["cells"]]
        if "civilians" in p and isinstance(p["civilians"], list):
            for cspec in p["civilians"]:
                if "x" in cspec and "y" in cspec:
                    cspec["x"], cspec["y"] = xf(int(cspec["x"]), int(cspec["y"]))
        if "units" in p and isinstance(p["units"], list):
            for uspec in p["units"]:
                if "x" in uspec and "y" in uspec:
                    uspec["x"], uspec["y"] = xf(int(uspec["x"]), int(uspec["y"]))
        if "alert_text" in p:
            p["alert_text"] = rewrite_text(p["alert_text"])

    env._update_local_vision(mark_discovery_interrupt=False)
    return env


def _register_real_world_p1_scenarios() -> Tuple[List[str], List[str], List[str]]:
    """Register additive real-world ICS-209 calibrated, replay, and v2 variable-map scenarios."""
    real_9: List[str] = []
    replay_3: List[str] = []
    v2_12: List[str] = []
    try:
        from real_world_grounding.p1_real_grounded_scenarios import REAL_P1_BUILDERS
        BUILDERS.update(REAL_P1_BUILDERS)
        real_9 = list(REAL_P1_BUILDERS.keys())
    except Exception:
        pass
    try:
        from real_world_grounding.real_ics209_replay_stress import REAL_ICS209_REPLAY_BUILDERS
        BUILDERS.update(REAL_ICS209_REPLAY_BUILDERS)
        replay_3 = list(REAL_ICS209_REPLAY_BUILDERS.keys())
    except Exception:
        pass
    try:
        from real_world_grounding.ics209_stream_compiler import REAL_V2_ICS209_BUILDERS
        BUILDERS.update(REAL_V2_ICS209_BUILDERS)
        v2_12 = list(REAL_V2_ICS209_BUILDERS.keys())
    except Exception:
        pass
    return real_9, replay_3, v2_12


REAL_P1_9_SCENARIOS, REAL_REPLAY_P1_3_SCENARIOS, REAL_V2_12_SCENARIOS = _register_real_world_p1_scenarios()


def make_scenario(scenario_id: str, seed: int = 42, noise_level: str | None = None) -> WildfireInterruptEnv:
    if scenario_id not in BUILDERS:
        raise ValueError(f"Unknown scenario_id: {scenario_id}. Valid: {list(BUILDERS.keys())}")
    env = BUILDERS[scenario_id](seed=seed)
    env = _apply_wildfire_seed_variation(env, seed)
    from real_world_grounding.operational_noise import apply_p1_realistic_noise, resolve_noise_level
    lvl = resolve_noise_level(noise_level)
    if lvl == "realistic":
        env = apply_p1_realistic_noise(env, seed=seed)
    else:
        env.noise_level = "clean"  # type: ignore[attr-defined]
    return env
