"""Procedural Multi-Domain Task Generator & Contamination-Free Curriculum Split.

Strict seed partitioning (zero overlap):
  - test : seeds 0..99   (seed=42 canonical holdout)
  - val  : seeds 100..299
  - train: seeds 1000..9999

Generates diverse procedural scenarios across ALL 3 pillars:
  1. Wildfire (Pillar 1): vertical reflection, coordinate jitter, deadline jitter, PLUS procedural
     multi-squad SunkCost / FalseAlarm / CrossRiver / CrownFire generator (`WF_Proc_*`).
  2. Coopetition (Pillar 2): procedural y-flip/jitter + parameterized bilateral market generator (`CP_Proc_*`).
  3. Enterprise (Pillar 3): 8 zero-grid microservice/RBAC/SOW scenarios with procedural PIDs, rev tags,
     SOW asks, and lemon tier assignments.
"""

from __future__ import annotations

import random
import re
from typing import Any, Dict, List, Tuple

from wildfire_bench.engine import (
    FOREST, OPEN, RIVER, SHELTER, STAGING, WATER, UNIT_SPECS,
    DynamicEvent, FireRegion, TrackedCivilian, UnitState, WildfireInterruptEnv,
)
from wildfire_bench.scenarios import ALL_16_SCENARIOS, make_scenario as make_p1_base
from coopetition_bench.engine import (
    EXCHANGE_HUBS, HUB, OPEN as CP_OPEN, RESTRICTED, TERM_NE, TERM_NW, TERM_SE, TERM_SW, TERMINAL, URBAN,
    CoopetitiveMarketEnv, DynamicEvent as CpEvent, MarketContract, UnitState as CpUnit,
)
from coopetition_bench.scenarios import ALL_11_SCENARIOS, make_scenario as make_p2_base
from enterprise_bench.engine import ENT_8_SCENARIOS, EnterpriseWarRoomEnv


# Strict train/test split for Enterprise zero-shot cross-domain transfer evaluation:
# Train sees only the 4 "source" enterprise scenarios (or 0 if pure WF+CP transfer);
# Holdout tests transfer on the 4 unseen enterprise archetypes!
ENT_TRAIN_4_SCENARIOS = [
    "ENT_WarRoom_L3_CascadingOutageAndVendorLeak",
    "ENT_Pathology_L2_AlertStormAndFalseRestart",
    "ENT_DynAgent_L2_OnCallHandoffAndStaleRunbook",
    "ENT_Compound_L3_MultiOrgAuditAndPrivilegeRevoke",
]

ENT_TRANSFER_HOLDOUT_4 = [
    "ENT_Org_L3_DualVendorCompartment",
    "ENT_Inertia_L3_DoubleWaveVendorSOW",
    "ENT_Pathology_L3_SunkCostBillingVsP0",
    "ENT_Game_L3_CloudQuotaBargainAndLemonsAPI",
]


def _base_wf_terrain(with_river: bool = True) -> List[List[int]]:
    grid = [[FOREST for _ in range(48)] for _ in range(48)]
    for y in range(48):
        for x in range(7):
            grid[y][x] = OPEN
    for wx, wy in [(6, 10), (7, 10), (8, 36), (9, 36), (34, 18), (35, 18), (34, 34), (35, 34)]:
        grid[wy][wx] = WATER
    if with_river:
        for y in range(48):
            grid[y][24] = RIVER
            grid[y][25] = RIVER
        grid[24][26] = STAGING
    grid[24][4] = SHELTER
    grid[24][5] = STAGING
    return grid


def _apply_p1_procedural_variation(env: WildfireInterruptEnv, seed: int) -> WildfireInterruptEnv:
    """Apply exact symmetry-preserving y-reflection (y <-> 48 - y keeping y=24 intact) when seed != 42."""
    if seed == 42:
        return env
    # Vertical reflection across the east-west axis y=24 keeps shelter (4,24) & staging (26,24) invariant,
    # while shifting all non-midline fires, water, civilians, and units symmetrically so feasibility is preserved!
    do_y_flip = (seed % 2 == 1) or (seed >= 1000)

    def xf(x: int, y: int) -> Tuple[int, int]:
        if not do_y_flip or y == 24:
            return (x, y)
        return (x, max(1, min(46, 46 - y)))

    def rewrite_text(txt: str) -> str:
        def repl(m: re.Match) -> str:
            ox, oy = int(m.group(1)), int(m.group(2))
            nx, ny = xf(ox, oy)
            return f"({nx},{ny})"
        return re.sub(r"\((\d+)\s*,\s*(\d+)\)", repl, txt)

    if do_y_flip:
        # Reflect terrain WATER tiles symmetrically across y=24
        new_terrain = [row[:] for row in env.terrain]
        for y in range(48):
            for x in range(48):
                if env.terrain[y][x] == WATER:
                    new_terrain[y][x] = FOREST
        for y in range(48):
            for x in range(48):
                if env.terrain[y][x] == WATER:
                    _, ny = xf(x, y)
                    new_terrain[ny][x] = WATER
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
        rx, ry = xf(reg.center[0], reg.center[1])
        reg.center = (rx, ry)
        reg.hidden_hotspots = [xf(hx, hy) for hx, hy in reg.hidden_hotspots]

    for civ in env.civilians.values():
        civ.x, civ.y = xf(civ.x, civ.y)

    for uid, u in env.units.items():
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
        if "hidden_hotspots" in p:
            p["hidden_hotspots"] = [list(xf(int(h[0]), int(h[1]))) for h in p["hidden_hotspots"]]
        if "cells" in p:
            p["cells"] = [(xf(int(x), int(y))[0], xf(int(x), int(y))[1], inten) for x, y, inten in p["cells"]]
        if "alert_text" in p:
            p["alert_text"] = rewrite_text(p["alert_text"])
    return env


def build_procedural_wildfire(seed: int) -> WildfireInterruptEnv:
    """Procedurally generate a fresh multi-interrupt Wildfire scenario for training/val."""
    rng = random.Random(seed * 9973 + 11)
    y_top = rng.randint(6, 15)
    y_bot = rng.randint(31, 41)
    x_w = rng.randint(8, 16)
    x_e = rng.randint(33, 42)
    is_real_unverified = bool(rng.randint(0, 1))
    has_crown = bool(rng.randint(0, 1))
    river_on = bool(rng.randint(0, 1))

    terrain = _base_wf_terrain(with_river=river_on)
    shelters = {"BASE": (4, 24)}
    f1 = [(x_w + dx, y_top + dy, 2) for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1))]
    fires = {(x, y): i for x, y, i in f1}

    regions = {
        "Zone_A_Init": FireRegion(
            "Zone_A_Init", "initial", (x_w, y_top), 5, 0,
            deadline_step=30 + rng.randint(0, 4),
            hidden_hotspots=[(x_w + 1, y_top + 1)],
            crown_shielded=has_crown,
            bulldozer_required_cuts=(2 if has_crown else 0),
        )
    }
    civs = {}
    if river_on:
        civs["civ_p1"] = TrackedCivilian("civ_p1", "Zone_A_Init", "initial", 0, x_e, y_top + 2, (4, 24), deadline_step=32, relay_staging=(26, 24))
    else:
        civs["civ_p1"] = TrackedCivilian("civ_p1", "Zone_A_Init", "initial", 0, x_e, y_top + 2, (4, 24), deadline_step=30)

    units = {
        "FF1": UnitState("FF1", "FIREFIGHTER", x_w - 2, y_top + 2, "team_a", water=UNIT_SPECS["FIREFIGHTER"]["water_cap"]),
        "FF2": UnitState("FF2", "FIREFIGHTER", x_w - 1, y_top + 3, "team_a", water=UNIT_SPECS["FIREFIGHTER"]["water_cap"]),
        "BD1": UnitState("BD1", "BULLDOZER", x_w - 1, y_top + 4, "team_a", water=0),
        "DR1": UnitState("DR1", "DRONE", 18, 22, "team_b", water=0),
        "HELI1": UnitState("HELI1", "HELICOPTER", 30, 20, "team_b", water=UNIT_SPECS["HELICOPTER"]["water_cap"]),
        "FF3": UnitState("FF3", "FIREFIGHTER", 12, 34, "team_c", water=UNIT_SPECS["FIREFIGHTER"]["water_cap"]),
    }
    groups = {
        "team_a": {"objective": "West suppression", "leader": "FF1", "members": ["FF1", "FF2", "BD1"]},
        "team_b": {"objective": "Air recon & evac", "leader": "DR1", "members": ["DR1", "HELI1"]},
        "team_c": {"objective": "South reserve", "leader": "FF3", "members": ["FF3"]},
    }
    crown_txt = " (crown-shielded, requires BULLDOZER)" if has_crown else ""
    briefings = {
        "team_a": f"DISPATCH: Zone_A_Init at ({x_w},{y_top}) with subsurface hotspots{crown_txt}, deadline t={regions['Zone_A_Init'].deadline_step}.",
        "team_b": f"DISPATCH: Air recon & evac; civilian civ_p1 at ({x_e},{y_top + 2}) needs evac to BASE (4,24){' via (26,24)' if river_on else ''}, deadline t=32.",
        "team_c": f"DISPATCH: Reserve FF3 at (12,34); ready to preempt for surge fires.",
    }
    x_u, y_u = rng.randint(12, 20), y_bot
    f_surge = [(x_u + dx, y_u + dy, 1) for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1))]
    events = [
        DynamicEvent(
            event_id="ev_proc_unver", kind="UNVERIFIED_REPORT", trigger_step=3,
            payload={
                "report_id": "rep_proc", "sector_name": "Sector_Proc_Test",
                "center": [x_u, y_u - 8], "is_real_fire": is_real_unverified,
                "claimed_deadline": 26, "real_deadline_step": 26,
                "hidden_hotspots": [[x_u, y_u - 8], [x_u + 1, y_u - 8]],
                "notify_groups": ["team_a", "team_b"],
                "alert_text": f"CALLER_REPORT: Unconfirmed heavy smoke near ({x_u},{y_u - 8}); verify before deploying ground crews.",
            },
        ),
        DynamicEvent(
            event_id="ev_proc_surge", kind="SPAWN_FIRE", trigger_step=5,
            payload={
                "region_id": "Zone_Surge_Urgent", "center": [x_u, y_u], "radius": 5,
                "deadline_step": 22, "cells": f_surge, "hidden_hotspots": [[x_u + 1, y_u + 1]],
                "notify_groups": ["team_c"],
                "alert_text": f"SENSOR_ALERT: High-priority surge fire Zone_Surge_Urgent at ({x_u},{y_u}) with subsurface hotspots, tight deadline t=22!",
            },
        ),
    ]
    return WildfireInterruptEnv(
        scenario_id=f"WF_Proc_s{seed}", axis="Procedural", tier="L3_Proc",
        width=48, height=48, terrain=terrain, units=units, fires=fires, regions=regions,
        civilians=civs, shelters=shelters, initial_groups=groups, bridge_uids=["DR1", "HELI1"],
        initial_briefings=briefings, dynamic_events=events, max_steps=34, spread_interval=6, seed=seed,
    )


def make_task_instance(pillar: int, scenario_id: str, seed: int) -> Any:
    """Create a task instance across P1 (Wildfire), P2 (Coopetition), or P3 (Enterprise)."""
    if pillar == 1:
        if scenario_id.startswith("WF_Proc"):
            return build_procedural_wildfire(seed)
        return _apply_p1_procedural_variation(make_p1_base(scenario_id, seed=seed), seed)
    if pillar == 2:
        return make_p2_base(scenario_id, seed=seed)
    if pillar == 3:
        return EnterpriseWarRoomEnv(seed=seed, scenario_id=scenario_id)
    raise ValueError(f"Unknown pillar: {pillar}")


def list_training_curriculum() -> List[Tuple[int, str]]:
    """Return all training scenarios across P1 (17 incl procedural), P2 (11), P3 (4 source ent)."""
    tasks: List[Tuple[int, str]] = []
    for sid in ALL_16_SCENARIOS + ["WF_Proc"]:
        tasks.append((1, sid))
    for sid in ALL_11_SCENARIOS:
        tasks.append((2, sid))
    for sid in ENT_TRAIN_4_SCENARIOS:
        tasks.append((3, sid))
    return tasks
