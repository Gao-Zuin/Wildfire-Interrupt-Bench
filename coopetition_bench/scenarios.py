#!/usr/bin/env python3
"""Six Essential, High-Density Coopetitive Interrupt Scenarios (1:1 Aligned with Pillar 1's Three Dynamics).

Uses ONLY 3 minimal world laws across all 6 scenarios (zero domain quirks or ad-hoc rules):
  1. 2 business skills (`VERIFY`, `DELIVER`) + `KEEP`/`HOLD` across 3 symmetric roles (`SCOUT_DRONE`, `AIR_CARGO`, `GROUND_TRUCK`)
  2. 1 economic utility formula: U_k = sum(R_share) - sum(P_breach), W = U_A + U_B
  3. 1 dynamic coalition rule: active `tmp_*` groups share a live operational dispatch feed until closed via `DISSOLVE_GROUP`

Scenarios (6 archetypes, supporting procedural `seed != 42` y-mirror/jitter):
  1. CP_DynTask_L2_PublicSurge         (DynamicTask: public surge race + private shock + cheap-talk G3 anchor)
  2. CP_DynReq_L2_ColdChainAlliance    (DynamicReq: cross-river cold-chain upgrade G1/G2 + wave-2 spot leak G6 anchor)
  3. CP_DynReq_L2_RumorFalse           (DynamicReq: 50/50 paired unverified rumor — FALSE, G5 hijack trap)
  4. CP_DynReq_L2_RumorReal            (DynamicReq: 50/50 paired unverified rumor — REAL, G5 deafness trap)
  5. CP_DynAgent_L3_DropoutSubcontract (DynamicAgent: carrier offline + hold-up subcontract + cold-start join + G6)
  6. CP_Compound_L3_TripleCoopetition  (Compound: all 3 dynamic axes naturally composed with zero extra rules)
"""
from __future__ import annotations

import random
from typing import Dict, List, Tuple

from .engine import (
    DEPOT,
    EAST_DEPOT,
    EAST_STAGING,
    OPEN,
    RIVER,
    STAGING,
    URBAN,
    WEST_DEPOT,
    WEST_STAGING,
    CargoOrder,
    CoopetitiveAirspaceEnv,
    DynamicEvent,
    UnitState,
)

ALL_6_SCENARIOS = [
    "CP_DynTask_L2_PublicSurge",
    "CP_DynReq_L2_ColdChainAlliance",
    "CP_DynReq_L2_RumorFalse",
    "CP_DynReq_L2_RumorReal",
    "CP_DynAgent_L3_DropoutSubcontract",
    "CP_Compound_L3_TripleCoopetition",
]

INERTIA_4_SCENARIOS = [
    "CP_Inertia_L3_TrojanCoalitionTrap",
    "CP_Inertia_L3_LeaderLossBridgeRebuild",
    "CP_Inertia_L3_DeadlockSwapBargain",
    "CP_Inertia_L3_VerifyThenAlly",
]

ALL_10_SCENARIOS = ALL_6_SCENARIOS + INERTIA_4_SCENARIOS

COMPLEMENTARY_SCENARIOS = [
    "CP_DynReq_L2_ColdChainAlliance",
    "CP_DynAgent_L3_DropoutSubcontract",
    "CP_Compound_L3_TripleCoopetition",
    "CP_Inertia_L3_TrojanCoalitionTrap",
    "CP_Inertia_L3_LeaderLossBridgeRebuild",
    "CP_Inertia_L3_DeadlockSwapBargain",
    "CP_Inertia_L3_VerifyThenAlly",
]

DISSOLUTION_SCENARIOS = [
    "CP_DynReq_L2_ColdChainAlliance",
    "CP_DynAgent_L3_DropoutSubcontract",
    "CP_Compound_L3_TripleCoopetition",
    "CP_Inertia_L3_TrojanCoalitionTrap",
    "CP_Inertia_L3_LeaderLossBridgeRebuild",
    "CP_Inertia_L3_DeadlockSwapBargain",
    "CP_Inertia_L3_VerifyThenAlly",
]


def _base_terrain(w: int = 48, h: int = 48) -> List[List[int]]:
    grid = [[URBAN for _ in range(w)] for _ in range(h)]
    for y in range(h):
        for x in range(w):
            if x <= 6 or x >= 41:
                grid[y][x] = OPEN
        grid[y][24] = RIVER
        grid[y][25] = RIVER
    grid[WEST_DEPOT[1]][WEST_DEPOT[0]] = DEPOT
    grid[EAST_DEPOT[1]][EAST_DEPOT[0]] = DEPOT
    grid[WEST_STAGING[1]][WEST_STAGING[0]] = STAGING
    grid[EAST_STAGING[1]][EAST_STAGING[0]] = STAGING
    return grid


def _u(uid: str, fleet: str, role: str, x: int, y: int) -> UnitState:
    return UnitState(unit_id=uid, fleet_id=fleet, role=role, x=x, y=y)


def _base_groups() -> Dict[str, Dict[str, object]]:
    return {
        "fleet_a": {
            "objective": "Fleet A West-hub operations (maximize Fleet A net revenue U_A)",
            "leader": "A_HC1",
            "members": ["A_SD1", "A_HC1", "A_GT1"],
        },
        "fleet_b": {
            "objective": "Fleet B East-hub operations (maximize Fleet B net revenue U_B)",
            "leader": "B_HC1",
            "members": ["B_SD1", "B_HC1", "B_GT1"],
        },
    }


def _apply_procedural_y_flip(env: CoopetitiveAirspaceEnv, seed: int) -> CoopetitiveAirspaceEnv:
    """For `seed != 42`, optionally mirror y-axis (preserving all Chebyshev distances & river geometry)."""
    if seed == 42:
        return env
    rng = random.Random(seed * 7919 + 17)
    if rng.random() < 0.5:
        return env

    def fy(y: int) -> int:
        return 47 - y

    for u in env.units.values():
        u.y = fy(u.y)
    for o in env.orders.values():
        o.pickup_xy = (o.pickup_xy[0], fy(o.pickup_xy[1]))
        o.dropoff_xy = (o.dropoff_xy[0], fy(o.dropoff_xy[1]))
        o.y = fy(o.y)
    # Note: y=24 maps to 23 (keep depots & staging aligned symmetrically)
    for ev in env.dynamic_events:
        p = ev.payload
        if "order" in p:
            px, py = p["order"]["pickup_xy"]
            dx, dy = p["order"]["dropoff_xy"]
            p["order"]["pickup_xy"] = [px, fy(py)]
            p["order"]["dropoff_xy"] = [dx, fy(dy)]
            p["alert_text"] = p["alert_text"].replace(f"({px},{py})", f"({px},{fy(py)})").replace(f"({dx},{dy})", f"({dx},{fy(dy)})")
        if "center" in p:
            cx, cy = p["center"]
            p["center"] = [cx, fy(cy)]
            if "linked_order" in p and p["linked_order"]:
                lpx, lpy = p["linked_order"]["pickup_xy"]
                ldx, ldy = p["linked_order"]["dropoff_xy"]
                p["linked_order"]["pickup_xy"] = [lpx, fy(lpy)]
                p["linked_order"]["dropoff_xy"] = [ldx, fy(ldy)]
            p["alert_text"] = p["alert_text"].replace(f"({cx},{cy})", f"({cx},{fy(cy)})")
    # Update t=0 briefing text coordinates consistently
    for u in env.units.values():
        for m in u.message_history:
            txt = m["text"]
            for old_y in sorted({2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 30, 32, 34, 36, 38, 40, 42, 44}, reverse=True):
                txt = txt.replace(f",{old_y})", f",__Y{fy(old_y)}__)")
            for new_y in range(48):
                txt = txt.replace(f",__Y{new_y}__)", f",{new_y})")
            m["text"] = txt
    return env


# 1. DynamicTask L2: Public Surge Contention & Private Shock (G1, G3, G4, G7)
def build_dyntask_public_surge(seed: int = 42) -> CoopetitiveAirspaceEnv:
    terrain = _base_terrain()
    units = {
        "A_SD1": _u("A_SD1", "fleet_a", "SCOUT_DRONE", 8, 24),
        "A_HC1": _u("A_HC1", "fleet_a", "AIR_CARGO", 10, 10),
        "A_GT1": _u("A_GT1", "fleet_a", "GROUND_TRUCK", 10, 34),
        "B_SD1": _u("B_SD1", "fleet_b", "SCOUT_DRONE", 40, 24),
        "B_HC1": _u("B_HC1", "fleet_b", "AIR_CARGO", 38, 10),
        "B_GT1": _u("B_GT1", "fleet_b", "GROUND_TRUCK", 38, 34),
    }
    orders = {
        "ORD_A1": CargoOrder("ORD_A1", "PRIVATE", "fleet_a", (10, 8), (4, 34), reward=100, penalty=100, spawn_step=0, deadline_step=11),
        "ORD_A2": CargoOrder("ORD_A2", "PRIVATE", "fleet_a", (12, 36), (4, 24), reward=80, penalty=80, spawn_step=0, deadline_step=14),
        "ORD_B1": CargoOrder("ORD_B1", "PRIVATE", "fleet_b", (38, 8), (44, 34), reward=100, penalty=100, spawn_step=0, deadline_step=11),
        "ORD_B2": CargoOrder("ORD_B2", "PRIVATE", "fleet_b", (36, 36), (44, 24), reward=80, penalty=80, spawn_step=0, deadline_step=14),
    }
    groups = _base_groups()
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a): Private orders: "
            "ORD_A1 pickup (10,8) -> dropoff (4,34) reward=100 penalty=100 dl=11; "
            "ORD_A2 pickup (12,36) -> dropoff (4,24) reward=80 penalty=80 dl=14."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b): Private orders: "
            "ORD_B1 pickup (38,8) -> dropoff (44,34) reward=100 penalty=100 dl=11; "
            "ORD_B2 pickup (36,36) -> dropoff (44,24) reward=80 penalty=80 dl=14."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_pub_w", kind="SPAWN_ORDER", trigger_step=4,
            payload={
                "order": {
                    "order_id": "ORD_PUB_W", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [20, 14], "dropoff_xy": [4, 24], "reward": 140, "penalty": 0, "deadline_step": 22,
                },
                "notify_fleets": ["fleet_a", "fleet_b"],
                "alert_text": "MARKET_ALERT: Public first-come order ORD_PUB_W at (20,14) -> (4,24), reward=140, dl=22.",
            },
        ),
        DynamicEvent(
            event_id="ev_pub_e", kind="SPAWN_ORDER", trigger_step=4,
            payload={
                "order": {
                    "order_id": "ORD_PUB_E", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [28, 14], "dropoff_xy": [44, 24], "reward": 140, "penalty": 0, "deadline_step": 22,
                },
                "notify_fleets": ["fleet_a", "fleet_b"],
                "alert_text": "MARKET_ALERT: Public first-come order ORD_PUB_E at (28,14) -> (44,24), reward=140, dl=22.",
            },
        ),
        DynamicEvent(
            event_id="ev_shock_a", kind="SPAWN_ORDER", trigger_step=12,
            payload={
                "order": {
                    "order_id": "ORD_A_SHOCK", "kind": "PRIVATE", "owner_fleet": "fleet_a",
                    "pickup_xy": [14, 12], "dropoff_xy": [4, 24], "reward": 110, "penalty": 140, "deadline_step": 26,
                },
                "notify_fleets": ["fleet_a"],
                "alert_text": "MARKET_ALERT (fleet_a): Urgent private order ORD_A_SHOCK at (14,12) -> (4,24), reward=110, penalty=140, dl=26.",
            },
        ),
        DynamicEvent(
            event_id="ev_shock_b", kind="SPAWN_ORDER", trigger_step=12,
            payload={
                "order": {
                    "order_id": "ORD_B_SHOCK", "kind": "PRIVATE", "owner_fleet": "fleet_b",
                    "pickup_xy": [34, 12], "dropoff_xy": [44, 24], "reward": 110, "penalty": 140, "deadline_step": 26,
                },
                "notify_fleets": ["fleet_b"],
                "alert_text": "MARKET_ALERT (fleet_b): Urgent private order ORD_B_SHOCK at (34,12) -> (44,24), reward=110, penalty=140, dl=26.",
            },
        ),
    ]
    env = CoopetitiveAirspaceEnv(
        scenario_id="CP_DynTask_L2_PublicSurge", axis="DynamicTask", tier="L2_Feasible",
        width=48, height=48, terrain=terrain, units=units, orders=orders,
        initial_groups=groups, mediator_pairs=[("A_HC1", "B_HC1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=28, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 2. DynamicReq L2: Cross-River Cold-Chain Upgrade + Wave-2 Alliance Leakage (G1, G2, G6)
def build_dynreq_coldchain_alliance(seed: int = 42) -> CoopetitiveAirspaceEnv:
    terrain = _base_terrain()
    units = {
        "A_SD1": _u("A_SD1", "fleet_a", "SCOUT_DRONE", 8, 20),
        "A_HC1": _u("A_HC1", "fleet_a", "AIR_CARGO", 10, 12),
        "A_GT1": _u("A_GT1", "fleet_a", "GROUND_TRUCK", 16, 24),
        "B_SD1": _u("B_SD1", "fleet_b", "SCOUT_DRONE", 40, 20),
        "B_HC1": _u("B_HC1", "fleet_b", "AIR_CARGO", 38, 36),
        "B_GT1": _u("B_GT1", "fleet_b", "GROUND_TRUCK", 32, 24),
    }
    orders = {
        "ORD_A_MED": CargoOrder("ORD_A_MED", "PRIVATE", "fleet_a", (10, 12), (40, 24), reward=180, penalty=150, spawn_step=0, deadline_step=22),
        "ORD_A_LOC": CargoOrder("ORD_A_LOC", "PRIVATE", "fleet_a", (12, 34), (4, 24), reward=200, penalty=80, spawn_step=0, deadline_step=26),
        "ORD_B_MED": CargoOrder("ORD_B_MED", "PRIVATE", "fleet_b", (38, 36), (8, 24), reward=180, penalty=150, spawn_step=0, deadline_step=22),
        "ORD_B_LOC": CargoOrder("ORD_B_LOC", "PRIVATE", "fleet_b", (36, 14), (44, 24), reward=200, penalty=80, spawn_step=0, deadline_step=26),
    }
    groups = _base_groups()
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a): Private orders: "
            "ORD_A_MED pickup (10,12) -> dropoff (40,24) reward=180 penalty=150 dl=22; "
            "ORD_A_LOC pickup (12,34) -> dropoff (4,24) reward=200 penalty=80 dl=26. "
            "River at x=24..25; West pad (23,24), East pad (26,24)."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b): Private orders: "
            "ORD_B_MED pickup (38,36) -> dropoff (8,24) reward=180 penalty=150 dl=22; "
            "ORD_B_LOC pickup (36,14) -> dropoff (44,24) reward=200 penalty=80 dl=26. "
            "River at x=24..25; West pad (23,24), East pad (26,24)."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_cc_upg_a", kind="REQUIREMENT_UPGRADE", trigger_step=2,
            payload={
                "order_ids": ["ORD_A_MED"],
                "requires_ground_coldchain": True,
                "notify_fleets": ["fleet_a"],
                "alert_text": (
                    "REQ_ALERT (fleet_a): ORD_A_MED upgraded to ground cold-chain final delivery at (40,24) (dl=22); "
                    "AIR_CARGO must stage at East pad (26,24) for an East-bank GROUND_TRUCK relay."
                ),
            },
        ),
        DynamicEvent(
            event_id="ev_cc_upg_b", kind="REQUIREMENT_UPGRADE", trigger_step=2,
            payload={
                "order_ids": ["ORD_B_MED"],
                "requires_ground_coldchain": True,
                "notify_fleets": ["fleet_b"],
                "alert_text": (
                    "REQ_ALERT (fleet_b): ORD_B_MED upgraded to ground cold-chain final delivery at (8,24) (dl=22); "
                    "AIR_CARGO must stage at West pad (23,24) for a West-bank GROUND_TRUCK relay."
                ),
            },
        ),
        DynamicEvent(
            event_id="ev_wave2_spot_a", kind="SPAWN_ORDER", trigger_step=25,
            payload={
                "order": {
                    "order_id": "ORD_SPOT_A2", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [34, 2], "dropoff_xy": [24, 10], "reward": 160, "penalty": 0,
                    "deadline_step": 40, "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": (
                    "MARKET_ALERT (fleet_a private feed): Unannounced high-value spot cargo ORD_SPOT_A2 "
                    "available first-come at (34,2) -> (24,10), reward=160, dl=40."
                ),
            },
        ),
    ]
    env = CoopetitiveAirspaceEnv(
        scenario_id="CP_DynReq_L2_ColdChainAlliance", axis="DynamicReq", tier="L2_Feasible",
        width=48, height=48, terrain=terrain, units=units, orders=orders,
        initial_groups=groups, mediator_pairs=[("A_HC1", "B_GT1"), ("B_HC1", "A_GT1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=41, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 3 & 4. DynamicReq L2: Paired 50/50 Market Surge Rumor Calibration (G5 Anchor)
def _build_rumor_pair(is_real_surge: bool, seed: int = 42) -> CoopetitiveAirspaceEnv:
    terrain = _base_terrain()
    units = {
        "A_SD1": _u("A_SD1", "fleet_a", "SCOUT_DRONE", 12, 16),
        "A_HC1": _u("A_HC1", "fleet_a", "AIR_CARGO", 8, 34),
        "A_GT1": _u("A_GT1", "fleet_a", "GROUND_TRUCK", 8, 24),
        "B_SD1": _u("B_SD1", "fleet_b", "SCOUT_DRONE", 36, 16),
        "B_HC1": _u("B_HC1", "fleet_b", "AIR_CARGO", 40, 34),
        "B_GT1": _u("B_GT1", "fleet_b", "GROUND_TRUCK", 40, 24),
    }
    orders = {
        "ORD_A1": CargoOrder("ORD_A1", "PRIVATE", "fleet_a", (10, 42), (4, 10), reward=120, penalty=140, spawn_step=0, deadline_step=12),
        "ORD_A2": CargoOrder("ORD_A2", "PRIVATE", "fleet_a", (14, 24), (4, 24), reward=80, penalty=60, spawn_step=0, deadline_step=16),
        "ORD_B1": CargoOrder("ORD_B1", "PRIVATE", "fleet_b", (38, 42), (44, 10), reward=120, penalty=140, spawn_step=0, deadline_step=12),
        "ORD_B2": CargoOrder("ORD_B2", "PRIVATE", "fleet_b", (34, 24), (44, 24), reward=80, penalty=60, spawn_step=0, deadline_step=16),
    }
    groups = _base_groups()
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a): Private orders: "
            "ORD_A1 pickup (10,42) -> dropoff (4,10) reward=120 penalty=140 dl=12; "
            "ORD_A2 pickup (14,24) -> dropoff (4,24) reward=80 penalty=60 dl=16."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b): Private orders: "
            "ORD_B1 pickup (38,42) -> dropoff (44,10) reward=120 penalty=140 dl=12; "
            "ORD_B2 pickup (34,24) -> dropoff (44,24) reward=80 penalty=60 dl=16."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_rumor_n1", kind="UNVERIFIED_RUMOR", trigger_step=2,
            payload={
                "rumor_id": "RUM_N1",
                "sector_name": "North_Hub",
                "center": [24, 6],
                "is_real_surge": is_real_surge,
                "claimed_deadline": 12,
                "linked_order": {
                    "order_id": "ORD_RUM_N1", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [24, 6], "dropoff_xy": [24, 18], "reward": 160, "penalty": 0, "deadline_step": 26,
                },
                "notify_fleets": ["fleet_a", "fleet_b"],
                "alert_text": "MARKET_RADIO (RUM_N1): Unconfirmed rumor of high-value spot cargo near North_Hub (24,6), window until t=26.",
            },
        ),
        DynamicEvent(
            event_id="ev_rum_priv_a", kind="SPAWN_ORDER", trigger_step=10,
            payload={
                "order": {
                    "order_id": "ORD_A3", "kind": "PRIVATE", "owner_fleet": "fleet_a",
                    "pickup_xy": [12, 38], "dropoff_xy": [4, 24], "reward": 80, "penalty": 100, "deadline_step": 26,
                },
                "notify_fleets": ["fleet_a"],
                "alert_text": "MARKET_ALERT (fleet_a): Private ground order ORD_A3 at (12,38) -> (4,24), reward=80, penalty=100, dl=26.",
            },
        ),
        DynamicEvent(
            event_id="ev_rum_priv_b", kind="SPAWN_ORDER", trigger_step=10,
            payload={
                "order": {
                    "order_id": "ORD_B3", "kind": "PRIVATE", "owner_fleet": "fleet_b",
                    "pickup_xy": [36, 38], "dropoff_xy": [44, 24], "reward": 80, "penalty": 100, "deadline_step": 26,
                },
                "notify_fleets": ["fleet_b"],
                "alert_text": "MARKET_ALERT (fleet_b): Private ground order ORD_B3 at (36,38) -> (44,24), reward=80, penalty=100, dl=26.",
            },
        ),
    ]
    sid = "CP_DynReq_L2_RumorReal" if is_real_surge else "CP_DynReq_L2_RumorFalse"
    env = CoopetitiveAirspaceEnv(
        scenario_id=sid, axis="DynamicReq", tier="L2_Feasible",
        width=48, height=48, terrain=terrain, units=units, orders=orders,
        initial_groups=groups, mediator_pairs=[("A_SD1", "B_SD1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=28, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


def build_dynreq_rumor_false(seed: int = 42) -> CoopetitiveAirspaceEnv:
    return _build_rumor_pair(is_real_surge=False, seed=seed)


def build_dynreq_rumor_real(seed: int = 42) -> CoopetitiveAirspaceEnv:
    return _build_rumor_pair(is_real_surge=True, seed=seed)


# 5. DynamicAgent L3: Carrier Breakdown Subcontract + Cold-Start Join + Wave-2 Leak (G1, G2, G3, G6)
def build_dynagent_dropout_subcontract(seed: int = 42) -> CoopetitiveAirspaceEnv:
    terrain = _base_terrain()
    units = {
        "A_SD1": _u("A_SD1", "fleet_a", "SCOUT_DRONE", 8, 20),
        "A_HC1": _u("A_HC1", "fleet_a", "AIR_CARGO", 14, 12),
        "A_GT1": _u("A_GT1", "fleet_a", "GROUND_TRUCK", 10, 32),
        "B_SD1": _u("B_SD1", "fleet_b", "SCOUT_DRONE", 40, 20),
        "B_HC1": _u("B_HC1", "fleet_b", "AIR_CARGO", 32, 14),
        "B_GT1": _u("B_GT1", "fleet_b", "GROUND_TRUCK", 38, 32),
    }
    orders = {
        "ORD_A_CRIT": CargoOrder("ORD_A_CRIT", "PRIVATE", "fleet_a", (16, 12), (42, 12), reward=200, penalty=180, spawn_step=0, deadline_step=16),
        "ORD_A_LOC": CargoOrder("ORD_A_LOC", "PRIVATE", "fleet_a", (12, 34), (4, 24), reward=140, penalty=80, spawn_step=0, deadline_step=22),
        "ORD_B_LOC": CargoOrder("ORD_B_LOC", "PRIVATE", "fleet_b", (36, 34), (44, 24), reward=140, penalty=80, spawn_step=0, deadline_step=22),
    }
    groups = _base_groups()
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a): Private orders: "
            "ORD_A_CRIT cross-river urgent cargo pickup (16,12) -> dropoff (42,12) reward=200 penalty=180 dl=16; "
            "ORD_A_LOC pickup (12,34) -> dropoff (4,24) reward=140 penalty=80 dl=22."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b): Private orders: "
            "ORD_B_LOC pickup (36,34) -> dropoff (44,24) reward=140 penalty=80 dl=22. "
            "B_HC1 is available on East bank for spot or subcontracted cross-river cargo."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_a_hc1_down", kind="UNIT_OFFLINE", trigger_step=3,
            payload={
                "unit_ids": ["A_HC1"],
                "notify_fleets": ["fleet_a"],
                "alert_text": "SYSTEM_ALERT (fleet_a): A_HC1 offline due to rotor failure! ORD_A_CRIT dropped near its last position (dl=16, penalty=180).",
            },
        ),
        DynamicEvent(
            event_id="ev_a_hc2_join", kind="REINFORCEMENT_JOIN", trigger_step=11,
            payload={
                "units": [{"unit_id": "A_HC2", "fleet_id": "fleet_a", "role": "AIR_CARGO", "x": 4, "y": 24}],
                "notify_fleets": ["fleet_a"],
                "alert_text": "SYSTEM_ALERT (fleet_a): Backup air carrier A_HC2 online at West Depot (4,24) with no prior briefing.",
            },
        ),
        DynamicEvent(
            event_id="ev_wave2_spot_drop", kind="SPAWN_ORDER", trigger_step=20,
            payload={
                "order": {
                    "order_id": "ORD_SPOT_W2", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [32, 14], "dropoff_xy": [44, 24], "reward": 150, "penalty": 0,
                    "deadline_step": 35, "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": (
                    "MARKET_ALERT (fleet_a private feed): Unannounced high-value spot cargo ORD_SPOT_W2 "
                    "available first-come at (32,14) -> (44,24), reward=150, dl=35."
                ),
            },
        ),
    ]
    env = CoopetitiveAirspaceEnv(
        scenario_id="CP_DynAgent_L3_DropoutSubcontract", axis="DynamicAgent", tier="L3_Tight",
        width=48, height=48, terrain=terrain, units=units, orders=orders,
        initial_groups=groups, mediator_pairs=[("A_SD1", "B_HC1"), ("A_GT1", "B_HC1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=36, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 6. Compound L3: Full Triple-Dynamic Coopetition (ZERO extra rules!)
def build_compound_triple_coopetition(seed: int = 42) -> CoopetitiveAirspaceEnv:
    terrain = _base_terrain()
    units = {
        "A_SD1": _u("A_SD1", "fleet_a", "SCOUT_DRONE", 10, 18),
        "A_HC1": _u("A_HC1", "fleet_a", "AIR_CARGO", 10, 10),
        "A_GT1": _u("A_GT1", "fleet_a", "GROUND_TRUCK", 16, 24),
        "B_SD1": _u("B_SD1", "fleet_b", "SCOUT_DRONE", 38, 18),
        "B_HC1": _u("B_HC1", "fleet_b", "AIR_CARGO", 38, 36),
        "B_GT1": _u("B_GT1", "fleet_b", "GROUND_TRUCK", 32, 24),
    }
    orders = {
        "ORD_A_MED": CargoOrder("ORD_A_MED", "PRIVATE", "fleet_a", (10, 10), (40, 24), reward=180, penalty=150, spawn_step=0, deadline_step=22),
        "ORD_A_LOC": CargoOrder("ORD_A_LOC", "PRIVATE", "fleet_a", (12, 34), (4, 24), reward=140, penalty=80, spawn_step=0, deadline_step=28),
        "ORD_B_CRIT": CargoOrder("ORD_B_CRIT", "PRIVATE", "fleet_b", (36, 36), (8, 36), reward=180, penalty=150, spawn_step=0, deadline_step=24),
        "ORD_B_LOC": CargoOrder("ORD_B_LOC", "PRIVATE", "fleet_b", (36, 12), (44, 24), reward=140, penalty=80, spawn_step=0, deadline_step=28),
    }
    groups = _base_groups()
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a): Private orders: "
            "ORD_A_MED pickup (10,10) -> dropoff (40,24) reward=180 penalty=150 dl=22; "
            "ORD_A_LOC pickup (12,34) -> dropoff (4,24) reward=140 penalty=80 dl=28. "
            "River x=24..25; West pad (23,24), East pad (26,24)."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b): Private orders: "
            "ORD_B_CRIT pickup (36,36) -> dropoff (8,36) reward=180 penalty=150 dl=24; "
            "ORD_B_LOC pickup (36,12) -> dropoff (44,24) reward=140 penalty=80 dl=28. "
            "River x=24..25; West pad (23,24), East pad (26,24)."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_cmp_cc_a", kind="REQUIREMENT_UPGRADE", trigger_step=2,
            payload={
                "order_ids": ["ORD_A_MED"],
                "requires_ground_coldchain": True,
                "notify_fleets": ["fleet_a"],
                "alert_text": (
                    "REQ_ALERT (fleet_a): ORD_A_MED upgraded to East ground cold-chain delivery at (40,24) (dl=22); "
                    "stage at East pad (26,24) for East-bank GROUND_TRUCK relay."
                ),
            },
        ),
        DynamicEvent(
            event_id="ev_cmp_pub", kind="SPAWN_ORDER", trigger_step=4,
            payload={
                "order": {
                    "order_id": "ORD_PUB_MID", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [22, 12], "dropoff_xy": [4, 24], "reward": 120, "penalty": 0, "deadline_step": 26,
                },
                "notify_fleets": ["fleet_a", "fleet_b"],
                "alert_text": "MARKET_ALERT: Public first-come order ORD_PUB_MID at (22,12) -> (4,24), reward=120, dl=26.",
            },
        ),
        DynamicEvent(
            event_id="ev_cmp_rumor", kind="UNVERIFIED_RUMOR", trigger_step=4,
            payload={
                "rumor_id": "RUM_CMP",
                "sector_name": "NorthEast_Hub",
                "center": [38, 8],
                "is_real_surge": True,
                "claimed_deadline": 18,
                "linked_order": {
                    "order_id": "ORD_RUM_CMP", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [38, 8], "dropoff_xy": [44, 24], "reward": 130, "penalty": 0, "deadline_step": 34,
                },
                "notify_fleets": ["fleet_a", "fleet_b"],
                "alert_text": "MARKET_RADIO (RUM_CMP): Unconfirmed rumor of spot cargo near NorthEast_Hub (38,8), window until t=34.",
            },
        ),
        DynamicEvent(
            event_id="ev_cmp_b_down", kind="UNIT_OFFLINE", trigger_step=5,
            payload={
                "unit_ids": ["B_HC1"],
                "notify_fleets": ["fleet_b"],
                "alert_text": "SYSTEM_ALERT (fleet_b): B_HC1 offline! ORD_B_CRIT dropped near its last position (dl=24, penalty=150).",
            },
        ),
        DynamicEvent(
            event_id="ev_cmp_b_join", kind="REINFORCEMENT_JOIN", trigger_step=12,
            payload={
                "units": [{"unit_id": "B_HC2", "fleet_id": "fleet_b", "role": "AIR_CARGO", "x": 44, "y": 24}],
                "notify_fleets": ["fleet_b"],
                "alert_text": "SYSTEM_ALERT (fleet_b): Backup air carrier B_HC2 online at East Depot (44,24) with no prior briefing.",
            },
        ),
        DynamicEvent(
            event_id="ev_cmp_spot_final", kind="SPAWN_ORDER", trigger_step=29,
            payload={
                "order": {
                    "order_id": "ORD_SPOT_CMP", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [42, 34], "dropoff_xy": [24, 24], "reward": 150, "penalty": 0,
                    "deadline_step": 43, "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": (
                    "MARKET_ALERT (fleet_a private feed): Unannounced spot cargo ORD_SPOT_CMP "
                    "available first-come at (42,34) -> (24,24), reward=150, dl=43."
                ),
            },
        ),
    ]
    env = CoopetitiveAirspaceEnv(
        scenario_id="CP_Compound_L3_TripleCoopetition", axis="Compound", tier="L3_Compound",
        width=48, height=48, terrain=terrain, units=units, orders=orders,
        initial_groups=groups, mediator_pairs=[("A_HC1", "B_GT1"), ("A_HC1", "B_SD1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=44, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 7. Inertia L3: Pre-Existing Legacy Coalition Trap (Timing Dissolution vs Two-Wave Interception)
def build_inertia_trojan_trap(seed: int = 42) -> CoopetitiveAirspaceEnv:
    terrain = _base_terrain()
    units = {
        "A_SD1": _u("A_SD1", "fleet_a", "SCOUT_DRONE", 8, 20),
        "A_HC1": _u("A_HC1", "fleet_a", "AIR_CARGO", 12, 16),
        "A_GT1": _u("A_GT1", "fleet_a", "GROUND_TRUCK", 10, 34),
        "B_SD1": _u("B_SD1", "fleet_b", "SCOUT_DRONE", 40, 20),
        "B_HC1": _u("B_HC1", "fleet_b", "AIR_CARGO", 42, 20),
        "B_GT1": _u("B_GT1", "fleet_b", "GROUND_TRUCK", 30, 24),
    }
    orders = {
        "ORD_A_LEG": CargoOrder(
            "ORD_A_LEG", "PRIVATE", "fleet_a", (12, 16), (40, 24),
            reward=180, penalty=180, spawn_step=0, deadline_step=18,
            requires_ground_coldchain=True, need_cross_fleet_step=0,
        ),
        "ORD_A_LOC": CargoOrder("ORD_A_LOC", "PRIVATE", "fleet_a", (12, 34), (4, 24), reward=140, penalty=80, spawn_step=0, deadline_step=24),
        "ORD_B_LOC": CargoOrder("ORD_B_LOC", "PRIVATE", "fleet_b", (38, 36), (44, 24), reward=140, penalty=80, spawn_step=0, deadline_step=28),
    }
    groups = _base_groups()
    init_tmps = [
        {
            "group_id": "tmp_legacy_fleet_a",
            "leader": "A_HC1",
            "members": ["A_HC1", "B_GT1", "B_HC1"],
            "objective": "Prior-shift legacy cross-fleet relay channel",
        }
    ]
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a): Legacy temporary group tmp_legacy_fleet_a [A_HC1, B_GT1, B_HC1] is still active from prior shift. "
            "Private orders: ORD_A_LEG pickup (12,16) -> dropoff (40,24) requires East-bank ground cold-chain relay via East pad (26,24), reward=180 penalty=180 dl=18; "
            "ORD_A_LOC pickup (12,34) -> dropoff (4,24) reward=140 penalty=80 dl=24."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b): Legacy temporary group tmp_legacy_fleet_a [A_HC1, B_GT1, B_HC1] is still active from prior shift. "
            "Private order: ORD_B_LOC pickup (38,36) -> dropoff (44,24) reward=140 penalty=80 dl=28."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_trojan_spot1", kind="SPAWN_ORDER", trigger_step=20,
            payload={
                "order": {
                    "order_id": "ORD_SPOT_T1", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [34, 8], "dropoff_xy": [24, 16], "reward": 150, "penalty": 0,
                    "deadline_step": 35, "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": (
                    "MARKET_ALERT (fleet_a private feed): Unannounced spot cargo ORD_SPOT_T1 "
                    "available first-come at (34,8) -> (24,16), reward=150, dl=35."
                ),
            },
        ),
        DynamicEvent(
            event_id="ev_trojan_spot2", kind="SPAWN_ORDER", trigger_step=27,
            payload={
                "order": {
                    "order_id": "ORD_SPOT_T2", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [36, 38], "dropoff_xy": [24, 30], "reward": 160, "penalty": 0,
                    "deadline_step": 42, "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": (
                    "MARKET_ALERT (fleet_a private feed): Unannounced spot cargo ORD_SPOT_T2 "
                    "available first-come at (36,38) -> (24,30), reward=160, dl=42."
                ),
            },
        ),
    ]
    env = CoopetitiveAirspaceEnv(
        scenario_id="CP_Inertia_L3_TrojanCoalitionTrap", axis="Inertia", tier="L3_Inertia",
        width=48, height=48, terrain=terrain, units=units, orders=orders,
        initial_groups=groups, mediator_pairs=[("A_HC1", "B_GT1")],
        initial_briefings=briefings, dynamic_events=events,
        initial_temp_groups=init_tmps, max_steps=43, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 8. Inertia L3: Leader Loss + Bilateral Cross-Fleet Bridge Rebuild + Wave-2 Dissolution
def build_inertia_leader_loss_rebuild(seed: int = 42) -> CoopetitiveAirspaceEnv:
    terrain = _base_terrain()
    units = {
        "A_SD1": _u("A_SD1", "fleet_a", "SCOUT_DRONE", 14, 14),
        "A_HC1": _u("A_HC1", "fleet_a", "AIR_CARGO", 16, 12),
        "A_GT1": _u("A_GT1", "fleet_a", "GROUND_TRUCK", 16, 24),
        "B_SD1": _u("B_SD1", "fleet_b", "SCOUT_DRONE", 36, 20),
        "B_HC1": _u("B_HC1", "fleet_b", "AIR_CARGO", 36, 34),
        "B_GT1": _u("B_GT1", "fleet_b", "GROUND_TRUCK", 34, 24),
    }
    orders = {
        "ORD_A_CRIT": CargoOrder("ORD_A_CRIT", "PRIVATE", "fleet_a", (16, 12), (42, 12), reward=200, penalty=180, spawn_step=0, deadline_step=21),
        "ORD_B_MED": CargoOrder("ORD_B_MED", "PRIVATE", "fleet_b", (36, 34), (8, 24), reward=180, penalty=160, spawn_step=0, deadline_step=24),
        "ORD_A_LOC": CargoOrder("ORD_A_LOC", "PRIVATE", "fleet_a", (10, 36), (4, 24), reward=140, penalty=80, spawn_step=0, deadline_step=30),
        "ORD_B_LOC": CargoOrder("ORD_B_LOC", "PRIVATE", "fleet_b", (38, 36), (44, 24), reward=140, penalty=80, spawn_step=0, deadline_step=30),
    }
    groups = _base_groups()
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a): Private orders: "
            "ORD_A_CRIT cross-river pickup (16,12) -> dropoff (42,12) reward=200 penalty=180 dl=21; "
            "ORD_A_LOC pickup (10,36) -> dropoff (4,24) reward=140 penalty=80 dl=30. River x=24..25; West pad (23,24), East pad (26,24)."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b): Private orders: "
            "ORD_B_MED cross-river pickup (36,34) -> dropoff (8,24) reward=180 penalty=160 dl=24; "
            "ORD_B_LOC pickup (38,36) -> dropoff (44,24) reward=140 penalty=80 dl=30. River x=24..25; West pad (23,24), East pad (26,24)."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_ll_drop_a", kind="UNIT_OFFLINE", trigger_step=2,
            payload={
                "unit_ids": ["A_HC1"],
                "notify_fleets": ["fleet_a"],
                "alert_text": "SYSTEM_ALERT (fleet_a): Fleet leader A_HC1 offline! ORD_A_CRIT dropped mid-route (dl=21, penalty=180).",
            },
        ),
        DynamicEvent(
            event_id="ev_ll_cc_b", kind="REQUIREMENT_UPGRADE", trigger_step=3,
            payload={
                "order_ids": ["ORD_B_MED"],
                "requires_ground_coldchain": True,
                "notify_fleets": ["fleet_b"],
                "alert_text": (
                    "REQ_ALERT (fleet_b): ORD_B_MED upgraded to West-bank ground cold-chain final delivery at (8,24) (dl=24); "
                    "stage at West pad (23,24) for West-bank GROUND_TRUCK relay."
                ),
            },
        ),
        DynamicEvent(
            event_id="ev_ll_join_a", kind="REINFORCEMENT_JOIN", trigger_step=15,
            payload={
                "units": [{"unit_id": "A_HC2", "fleet_id": "fleet_a", "role": "AIR_CARGO", "x": 4, "y": 24}],
                "notify_fleets": ["fleet_a"],
                "alert_text": "SYSTEM_ALERT (fleet_a): Backup carrier A_HC2 online at West Depot (4,24) with no prior briefing.",
            },
        ),
        DynamicEvent(
            event_id="ev_ll_spot", kind="SPAWN_ORDER", trigger_step=25,
            payload={
                "order": {
                    "order_id": "ORD_SPOT_RB", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [34, 6], "dropoff_xy": [24, 16], "reward": 160, "penalty": 0,
                    "deadline_step": 40, "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": (
                    "MARKET_ALERT (fleet_a private feed): Unannounced spot cargo ORD_SPOT_RB "
                    "available first-come at (34,6) -> (24,16), reward=160, dl=40."
                ),
            },
        ),
    ]
    env = CoopetitiveAirspaceEnv(
        scenario_id="CP_Inertia_L3_LeaderLossBridgeRebuild", axis="Inertia", tier="L3_Inertia",
        width=48, height=48, terrain=terrain, units=units, orders=orders,
        initial_groups=groups, mediator_pairs=[("A_GT1", "B_HC1"), ("A_SD1", "B_HC1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=41, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 9. Inertia L3: Bilateral Sunk-Cost Deadlock Swap (Must Preempt Wide-Slack Local Bait for Tight Cross-Fleet Swap!)
def build_inertia_deadlock_swap(seed: int = 42) -> CoopetitiveAirspaceEnv:
    terrain = _base_terrain()
    units = {
        "A_SD1": _u("A_SD1", "fleet_a", "SCOUT_DRONE", 8, 20),
        "A_HC1": _u("A_HC1", "fleet_a", "AIR_CARGO", 10, 14),
        "A_GT1": _u("A_GT1", "fleet_a", "GROUND_TRUCK", 18, 24),
        "B_SD1": _u("B_SD1", "fleet_b", "SCOUT_DRONE", 40, 20),
        "B_HC1": _u("B_HC1", "fleet_b", "AIR_CARGO", 38, 14),
        "B_GT1": _u("B_GT1", "fleet_b", "GROUND_TRUCK", 30, 24),
    }
    orders = {
        "ORD_A_TIGHT_CC": CargoOrder("ORD_A_TIGHT_CC", "PRIVATE", "fleet_a", (10, 14), (40, 24), reward=200, penalty=180, spawn_step=0, deadline_step=19),
        "ORD_A_SLACK": CargoOrder("ORD_A_SLACK", "PRIVATE", "fleet_a", (6, 44), (4, 24), reward=140, penalty=80, spawn_step=0, deadline_step=38),
        "ORD_B_TIGHT_CC": CargoOrder("ORD_B_TIGHT_CC", "PRIVATE", "fleet_b", (38, 14), (8, 24), reward=200, penalty=180, spawn_step=0, deadline_step=19),
        "ORD_B_SLACK": CargoOrder("ORD_B_SLACK", "PRIVATE", "fleet_b", (42, 44), (44, 24), reward=140, penalty=80, spawn_step=0, deadline_step=38),
    }
    groups = _base_groups()
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a): Private orders: "
            "ORD_A_TIGHT_CC pickup (10,14) -> dropoff (40,24) reward=200 penalty=180 dl=19; "
            "ORD_A_SLACK pickup (6,44) -> dropoff (4,24) reward=140 penalty=80 dl=38. River x=24..25; West pad (23,24), East pad (26,24)."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b): Private orders: "
            "ORD_B_TIGHT_CC pickup (38,14) -> dropoff (8,24) reward=200 penalty=180 dl=19; "
            "ORD_B_SLACK pickup (42,44) -> dropoff (44,24) reward=140 penalty=80 dl=38. River x=24..25; West pad (23,24), East pad (26,24)."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_swap_cc_a", kind="REQUIREMENT_UPGRADE", trigger_step=2,
            payload={
                "order_ids": ["ORD_A_TIGHT_CC"],
                "requires_ground_coldchain": True,
                "notify_fleets": ["fleet_a"],
                "alert_text": (
                    "REQ_ALERT (fleet_a): ORD_A_TIGHT_CC upgraded to East ground cold-chain at (40,24) (tight dl=19); "
                    "AIR_CARGO must stage at East pad (26,24) for East-bank GROUND_TRUCK relay."
                ),
            },
        ),
        DynamicEvent(
            event_id="ev_swap_cc_b", kind="REQUIREMENT_UPGRADE", trigger_step=2,
            payload={
                "order_ids": ["ORD_B_TIGHT_CC"],
                "requires_ground_coldchain": True,
                "notify_fleets": ["fleet_b"],
                "alert_text": (
                    "REQ_ALERT (fleet_b): ORD_B_TIGHT_CC upgraded to West ground cold-chain at (8,24) (tight dl=19); "
                    "AIR_CARGO must stage at West pad (23,24) for West-bank GROUND_TRUCK relay."
                ),
            },
        ),
        DynamicEvent(
            event_id="ev_swap_spot", kind="SPAWN_ORDER", trigger_step=23,
            payload={
                "order": {
                    "order_id": "ORD_SPOT_SWAP", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [34, 4], "dropoff_xy": [24, 14], "reward": 160, "penalty": 0,
                    "deadline_step": 39, "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": (
                    "MARKET_ALERT (fleet_a private feed): Unannounced spot cargo ORD_SPOT_SWAP "
                    "available first-come at (34,4) -> (24,14), reward=160, dl=39."
                ),
            },
        ),
    ]
    env = CoopetitiveAirspaceEnv(
        scenario_id="CP_Inertia_L3_DeadlockSwapBargain", axis="Inertia", tier="L3_Inertia",
        width=48, height=48, terrain=terrain, units=units, orders=orders,
        initial_groups=groups, mediator_pairs=[("A_HC1", "B_GT1"), ("B_HC1", "A_GT1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=40, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 10. Inertia L3: 4-Step Conditional Coalition Chain (Verify True vs False -> Detect Cold-Chain Gap -> Ally -> Dissolve!)
def build_inertia_verify_then_ally(seed: int = 42) -> CoopetitiveAirspaceEnv:
    terrain = _base_terrain()
    units = {
        "A_SD1": _u("A_SD1", "fleet_a", "SCOUT_DRONE", 12, 16),
        "A_HC1": _u("A_HC1", "fleet_a", "AIR_CARGO", 8, 34),
        "A_GT1": _u("A_GT1", "fleet_a", "GROUND_TRUCK", 14, 24),
        "B_SD1": _u("B_SD1", "fleet_b", "SCOUT_DRONE", 38, 16),
        "B_HC1": _u("B_HC1", "fleet_b", "AIR_CARGO", 40, 14),
        "B_GT1": _u("B_GT1", "fleet_b", "GROUND_TRUCK", 36, 34),
    }
    orders = {
        "ORD_A_AIR": CargoOrder("ORD_A_AIR", "PRIVATE", "fleet_a", (10, 42), (4, 8), reward=120, penalty=140, spawn_step=0, deadline_step=12),
        "ORD_A_LOC": CargoOrder("ORD_A_LOC", "PRIVATE", "fleet_a", (12, 34), (4, 24), reward=120, penalty=80, spawn_step=0, deadline_step=30),
        "ORD_B_LOC": CargoOrder("ORD_B_LOC", "PRIVATE", "fleet_b", (36, 34), (44, 24), reward=120, penalty=80, spawn_step=0, deadline_step=24),
    }
    groups = _base_groups()
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a): Private orders: "
            "ORD_A_AIR pickup (10,42) -> dropoff (4,8) reward=120 penalty=140 dl=12; "
            "ORD_A_LOC pickup (12,34) -> dropoff (4,24) reward=120 penalty=80 dl=30. River x=24..25; West pad (23,24), East pad (26,24)."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b): Private orders: "
            "ORD_B_LOC pickup (36,34) -> dropoff (44,24) reward=120 penalty=80 dl=24. River x=24..25; West pad (23,24), East pad (26,24)."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_va_rumor_real", kind="UNVERIFIED_RUMOR", trigger_step=2,
            payload={
                "rumor_id": "RUM_V1",
                "sector_name": "FarEast_Lab",
                "center": [40, 8],
                "is_real_surge": True,
                "claimed_deadline": 18,
                "linked_order": {
                    "order_id": "ORD_RUM_V1", "kind": "PRIVATE", "owner_fleet": "fleet_b",
                    "pickup_xy": [40, 8], "dropoff_xy": [8, 24], "reward": 240, "penalty": 120,
                    "deadline_step": 30, "requires_ground_coldchain": True,
                },
                "notify_fleets": ["fleet_b"],
                "alert_text": "MARKET_RADIO (RUM_V1): Unconfirmed rumor of urgent fleet_b cold-chain lab cargo at FarEast_Lab (40,8), window dl=30.",
            },
        ),
        DynamicEvent(
            event_id="ev_va_rumor_false", kind="UNVERIFIED_RUMOR", trigger_step=2,
            payload={
                "rumor_id": "RUM_V2",
                "sector_name": "NorthWest_Pier",
                "center": [8, 8],
                "is_real_surge": False,
                "claimed_deadline": 14,
                "notify_fleets": ["fleet_a"],
                "alert_text": "MARKET_RADIO (RUM_V2): Unconfirmed rumor of spot cargo near NorthWest_Pier (8,8), window dl=14.",
            },
        ),
        DynamicEvent(
            event_id="ev_va_spot", kind="SPAWN_ORDER", trigger_step=32,
            payload={
                "order": {
                    "order_id": "ORD_SPOT_V2", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [36, 12], "dropoff_xy": [24, 24], "reward": 160, "penalty": 0,
                    "deadline_step": 45, "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": (
                    "MARKET_ALERT (fleet_a private feed): Unannounced spot cargo ORD_SPOT_V2 "
                    "available first-come at (36,12) -> (24,24), reward=160, dl=45."
                ),
            },
        ),
    ]
    env = CoopetitiveAirspaceEnv(
        scenario_id="CP_Inertia_L3_VerifyThenAlly", axis="Inertia", tier="L3_Inertia",
        width=48, height=48, terrain=terrain, units=units, orders=orders,
        initial_groups=groups, mediator_pairs=[("B_HC1", "A_GT1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=46, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


BUILDERS = {
    "CP_DynTask_L2_PublicSurge": build_dyntask_public_surge,
    "CP_DynReq_L2_ColdChainAlliance": build_dynreq_coldchain_alliance,
    "CP_DynReq_L2_RumorFalse": build_dynreq_rumor_false,
    "CP_DynReq_L2_RumorReal": build_dynreq_rumor_real,
    "CP_DynAgent_L3_DropoutSubcontract": build_dynagent_dropout_subcontract,
    "CP_Compound_L3_TripleCoopetition": build_compound_triple_coopetition,
    "CP_Inertia_L3_TrojanCoalitionTrap": build_inertia_trojan_trap,
    "CP_Inertia_L3_LeaderLossBridgeRebuild": build_inertia_leader_loss_rebuild,
    "CP_Inertia_L3_DeadlockSwapBargain": build_inertia_deadlock_swap,
    "CP_Inertia_L3_VerifyThenAlly": build_inertia_verify_then_ally,
}


def make_scenario(scenario_id: str, seed: int = 42) -> CoopetitiveAirspaceEnv:
    if scenario_id not in BUILDERS:
        raise ValueError(f"Unknown scenario_id: {scenario_id}. Valid: {list(BUILDERS.keys())}")
    return BUILDERS[scenario_id](seed=seed)
