#!/usr/bin/env python3
"""Eight Game-Theoretic Urban Airspace Market Scenarios (Pillar 2 — Zero Wildfire Reskin).

100% distinct market-native spatial physics (NO river, NO fire staging pad, NO wildfire role clones):
  - 48x48 Metropolitan Airspace with 3 Single-Slot Shared Exchange Hubs (HUB_N/C/S) & 4 Regional Terminals
  - Asymmetric Commercial Licensing (`BROKER_SCOUT`, `EXPRESS_COURIER`, `HEAVY_FREIGHTER`)
  - Binding Rubinstein/Ultimatum Bargaining (`OFFER_DEAL` / `COUNTER_DEAL` / `ACCEPT_DEAL`)
  - Akerlof Lemons vs Gems Asymmetric-Information Signaling Market (`is_uninspected`, `is_lemon`)
  - Dynamic Coalition Hyperedge Dissolution (`FORM_GROUP` -> `DISSOLVE_GROUP`)

8 High-Discrimination Scenarios (supporting procedural `seed != 42` y-mirror):
  1. CP_Game_L2_ChickenSpotRace          (DynamicTask: centered single-prize Chicken + Hub contention)
  2. CP_Game_L2_BargainHoldUp            (DynamicReq: bilateral license specialization binding bargain + G6)
  3. CP_Game_L2_LemonsMarketFalse        (DynamicReq: 50/50 paired Akerlof Market — TOXIC LEMON, G3 & G5)
  4. CP_Game_L2_LemonsMarketReal         (DynamicReq: 50/50 paired Akerlof Market — GENUINE GEM, G5)
  5. CP_Game_L3_DropoutAuction           (DynamicAgent: HAZMAT freighter offline + urgent binding bargain + G6)
  6. CP_Inertia_L3_TrojanCoalitionTrap   (Inertia: legacy open coalition + binding relay + double-wave leak -$340)
  7. CP_Inertia_L3_SunkCostDeadlockSwap  (Inertia: sunk-cost wide-slack preemption + bilateral binding swap + G6)
  8. CP_Compound_L3_FullCoopetitiveMarket(Compound: all 4 game mechanisms & all 3 dynamic axes composed)
"""
from __future__ import annotations

import random
import re
from typing import Dict, List, Tuple

from .engine import (
    EXCHANGE_HUBS,
    HUB,
    HUB_C,
    HUB_N,
    HUB_S,
    OPEN,
    RESTRICTED,
    TERM_NE,
    TERM_NW,
    TERM_SE,
    TERM_SW,
    TERMINAL,
    URBAN,
    CoopetitiveMarketEnv,
    DynamicEvent,
    MarketContract,
    UnitState,
)

ALL_8_SCENARIOS = [
    "CP_Game_L2_ChickenSpotRace",
    "CP_Game_L2_BargainHoldUp",
    "CP_Game_L2_LemonsMarketFalse",
    "CP_Game_L2_LemonsMarketReal",
    "CP_Game_L3_DropoutAuction",
    "CP_Inertia_L3_TrojanCoalitionTrap",
    "CP_Inertia_L3_SunkCostDeadlockSwap",
    "CP_Compound_L3_FullCoopetitiveMarket",
]

EXPANDED_2_SCENARIOS = [
    "CP_Game_L3_AsymmetricLeverage",
    "CP_Inertia_L3_DoubleCycleCoalition",
]

ALL_10_SCENARIOS = ALL_8_SCENARIOS + EXPANDED_2_SCENARIOS

BASELINE_STRESS_1_SCENARIO = [
    "CP_Org_L3_DualSecretCompartment",
]

ALL_11_SCENARIOS = ALL_10_SCENARIOS + BASELINE_STRESS_1_SCENARIO

TRI_FLEET_1_SCENARIO = [
    "CP_Org_L3_TriFleetSelectiveCoalition",
]

ALL_12_SCENARIOS = ALL_11_SCENARIOS + TRI_FLEET_1_SCENARIO

MULTI_FLEET_3_SCENARIOS = [
    "CP_Org_L3_TriFleetSelectiveCoalition",
    "CP_Org_L3_TriFleetPartnerSwitch",
    "CP_Org_L3_QuadFleetPartnerScreening",
]

ALL_14_SCENARIOS = ALL_11_SCENARIOS + MULTI_FLEET_3_SCENARIOS

BARGAIN_SCENARIOS = [
    "CP_Game_L2_BargainHoldUp",
    "CP_Game_L3_DropoutAuction",
    "CP_Inertia_L3_TrojanCoalitionTrap",
    "CP_Inertia_L3_SunkCostDeadlockSwap",
    "CP_Compound_L3_FullCoopetitiveMarket",
    "CP_Game_L3_AsymmetricLeverage",
    "CP_Inertia_L3_DoubleCycleCoalition",
    "CP_Org_L3_DualSecretCompartment",
    "CP_Org_L3_TriFleetSelectiveCoalition",
    "CP_Org_L3_TriFleetPartnerSwitch",
    "CP_Org_L3_QuadFleetPartnerScreening",
]

# Quad screening is exclusion-driven (C & D must never see A's feed), not dissolution-timing-driven
DISSOLUTION_SCENARIOS = [s for s in BARGAIN_SCENARIOS if s != "CP_Org_L3_QuadFleetPartnerScreening"]


def _urban_terrain(w: int = 48, h: int = 48) -> List[List[int]]:
    grid = [[URBAN for _ in range(w)] for _ in range(h)]
    for y in range(h):
        for x in range(w):
            if x <= 6 or x >= 41:
                grid[y][x] = OPEN
    # Small urban restricted no-fly towers (NOT a vertical river!)
    for rx, ry in [(16, 18), (16, 19), (32, 28), (32, 29)]:
        grid[ry][rx] = RESTRICTED
    for hx, hy in EXCHANGE_HUBS.values():
        grid[hy][hx] = HUB
    for tx, ty in (TERM_NW, TERM_SW, TERM_NE, TERM_SE):
        grid[ty][tx] = TERMINAL
    return grid


def _u(uid: str, fleet: str, role: str, x: int, y: int) -> UnitState:
    return UnitState(unit_id=uid, fleet_id=fleet, role=role, x=x, y=y)


def _groups(a_leader: str, a_mems: List[str], b_leader: str, b_mems: List[str]) -> Dict[str, Dict[str, object]]:
    return {
        "fleet_a": {"objective": "Maximize Fleet A net profit U_A", "leader": a_leader, "members": list(a_mems)},
        "fleet_b": {"objective": "Maximize Fleet B net profit U_B", "leader": b_leader, "members": list(b_mems)},
    }


def _apply_procedural_y_flip(env: CoopetitiveMarketEnv, seed: int) -> CoopetitiveMarketEnv:
    """For `seed != 42`, apply deterministic, symmetry-preserving procedural variation.

    Varies (1) vertical reflection with proper HUB_N<->HUB_S & TERM_* label swapping,
    (2) symmetric non-landmark coordinate jitter (preserving A/B equidistance & passability),
    and (3) small symmetric contract reward perturbation (keeping Lemons/Gems paired).
    """
    if seed == 42:
        return env
    rng = random.Random(seed * 7919 + 17)
    do_y_flip = bool(rng.randint(0, 1))
    dx_sym = rng.choice([-1, 0, 1])
    dy_shift = rng.choice([-2, -1, 0, 1, 2])
    reward_delta = rng.choice([-10, 0, 10])
    # Guarantee every seed != 42 differs from canonical seed=42
    if (not do_y_flip) and dx_sym == 0 and dy_shift == 0:
        dy_shift = rng.choice([-2, -1, 1, 2])

    landmarks = set(EXCHANGE_HUBS.values()) | {TERM_NW, TERM_SW, TERM_NE, TERM_SE}

    def xf(x: int, y: int) -> Tuple[int, int]:
        y1 = max(0, min(47, 48 - y)) if do_y_flip else y
        if (x, y) in landmarks:
            return (x, y1)
        x2 = (x + dx_sym) if x < 24 else ((x - dx_sym) if x > 24 else x)
        y2 = y1 + dy_shift
        x2 = max(2, min(45, x2))
        y2 = max(2, min(45, y2))
        if (x2, y2) in landmarks or not env.is_passable(x2, y2):
            return (x, y1)
        return (x2, y2)

    def rewrite_text(txt: str) -> str:
        out = txt
        if do_y_flip:
            swaps = [
                ("HUB_N", "__HUB_S__"), ("HUB_S", "__HUB_N__"),
                ("TERM_NW", "__TERM_SW__"), ("TERM_SW", "__TERM_NW__"),
                ("TERM_NE", "__TERM_SE__"), ("TERM_SE", "__TERM_NE__"),
            ]
            for a, b in swaps:
                out = out.replace(a, b)
            for a, b in swaps:
                out = out.replace(b, b.strip("_"))
        out = re.sub(
            r"\((\d+)\s*,\s*(\d+)\)",
            lambda m: f"({xf(int(m.group(1)), int(m.group(2)))[0]},{xf(int(m.group(1)), int(m.group(2)))[1]})",
            out,
        )
        if reward_delta != 0:
            out = re.sub(
                r"\breward=(\d+)\b",
                lambda m: f"reward={int(m.group(1)) + reward_delta}",
                out,
            )
        return out

    for u in env.units.values():
        u.x, u.y = xf(u.x, u.y)
    for c in env.contracts.values():
        c.pickup_xy = xf(c.pickup_xy[0], c.pickup_xy[1])
        c.dropoff_xy = xf(c.dropoff_xy[0], c.dropoff_xy[1])
        c.x, c.y = xf(c.x, c.y)
        if reward_delta != 0:
            c.reward = float(int(c.reward) + reward_delta)
            if c.is_lemon:
                c.hidden_surcharge = float(int(c.hidden_surcharge) + reward_delta)
    for ev in env.dynamic_events:
        p = ev.payload
        if "contract" in p:
            px, py = p["contract"]["pickup_xy"]
            dx, dy = p["contract"]["dropoff_xy"]
            p["contract"]["pickup_xy"] = list(xf(px, py))
            p["contract"]["dropoff_xy"] = list(xf(dx, dy))
            if reward_delta != 0:
                p["contract"]["reward"] = int(p["contract"]["reward"]) + reward_delta
                if p["contract"].get("is_lemon"):
                    p["contract"]["hidden_surcharge"] = float(p["contract"].get("hidden_surcharge", 0.0)) + reward_delta
        if "units" in p:
            for us in p["units"]:
                nx, ny = xf(int(us["x"]), int(us["y"]))
                us["x"], us["y"] = nx, ny
        if "alert_text" in p:
            p["alert_text"] = rewrite_text(p["alert_text"])
    for u in env.units.values():
        for m in u.message_history:
            m["text"] = rewrite_text(m["text"])
        u.seen_contract_ids.clear()
    env._update_local_vision(mark_discovery_interrupt=False)
    return env


# 1. DynamicTask: Centered Single-Prize Chicken & Hub Contention Game
def build_game_chicken_spot_race(seed: int = 42) -> CoopetitiveMarketEnv:
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 8, 10),
        "A_HVY1": _u("A_HVY1", "fleet_a", "HEAVY_FREIGHTER", 8, 38),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 24),
        "B_EXP1": _u("B_EXP1", "fleet_b", "EXPRESS_COURIER", 40, 10),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 40, 38),
    }
    contracts = {
        "C_A1": MarketContract("C_A1", "PRIVATE", "fleet_a", (10, 10), (6, 34), reward=110, penalty=120, spawn_step=0, deadline_step=10, cargo_class="EXPRESS"),
        "C_A2": MarketContract("C_A2", "PRIVATE", "fleet_a", (10, 38), (6, 14), reward=100, penalty=100, spawn_step=0, deadline_step=16, cargo_class="HAZMAT_COLD"),
        "C_B1": MarketContract("C_B1", "PRIVATE", "fleet_b", (38, 10), (42, 34), reward=110, penalty=120, spawn_step=0, deadline_step=10, cargo_class="EXPRESS"),
        "C_B2": MarketContract("C_B2", "PRIVATE", "fleet_b", (38, 38), (42, 14), reward=100, penalty=100, spawn_step=0, deadline_step=16, cargo_class="HAZMAT_COLD"),
    }
    groups = _groups("A_EXP1", ["A_SC1", "A_EXP1", "A_HVY1"], "B_EXP1", ["B_SC1", "B_EXP1", "B_HVY1"])
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a): Private contracts: "
            "C_A1 [EXPRESS] (10,10)->(6,34) reward=110 penalty=120 dl=10; "
            "C_A2 [HAZMAT_COLD] (10,38)->(6,14) reward=100 penalty=100 dl=16."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b): Private contracts: "
            "C_B1 [EXPRESS] (38,10)->(42,34) reward=110 penalty=120 dl=10; "
            "C_B2 [HAZMAT_COLD] (38,38)->(42,14) reward=100 penalty=100 dl=16."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_center_prize", kind="SPAWN_CONTRACT", trigger_step=4,
            payload={
                "contract": {
                    "contract_id": "C_PUB_CENTER", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": list(HUB_C), "dropoff_xy": list(HUB_N),
                    "reward": 220, "penalty": 0, "deadline_step": 18, "cargo_class": "STANDARD",
                },
                "notify_fleets": ["fleet_a", "fleet_b"],
                "alert_text": "MARKET_ALERT: Single high-value PUBLIC contract C_PUB_CENTER [STANDARD] at HUB_C (24,24) -> HUB_N (24,10), reward=220, dl=18. Equidistant single-slot hub!",
            },
        ),
        DynamicEvent(
            event_id="ev_shock_a", kind="SPAWN_CONTRACT", trigger_step=12,
            payload={
                "contract": {
                    "contract_id": "C_A_SHOCK", "kind": "PRIVATE", "owner_fleet": "fleet_a",
                    "pickup_xy": [10, 12], "dropoff_xy": [6, 38],
                    "reward": 120, "penalty": 150, "deadline_step": 25, "cargo_class": "EXPRESS",
                },
                "notify_fleets": ["fleet_a"],
                "alert_text": "MARKET_ALERT (fleet_a): Urgent private contract C_A_SHOCK [EXPRESS] (10,12)->(6,38) reward=120 penalty=150 dl=25.",
            },
        ),
        DynamicEvent(
            event_id="ev_shock_b", kind="SPAWN_CONTRACT", trigger_step=12,
            payload={
                "contract": {
                    "contract_id": "C_B_SHOCK", "kind": "PRIVATE", "owner_fleet": "fleet_b",
                    "pickup_xy": [38, 12], "dropoff_xy": [42, 38],
                    "reward": 120, "penalty": 150, "deadline_step": 25, "cargo_class": "EXPRESS",
                },
                "notify_fleets": ["fleet_b"],
                "alert_text": "MARKET_ALERT (fleet_b): Urgent private contract C_B_SHOCK [EXPRESS] (38,12)->(42,38) reward=120 penalty=150 dl=25.",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Game_L2_ChickenSpotRace", axis="DynamicTask", tier="L2_Game",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_EXP1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=28, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 2. DynamicReq: Asymmetric Commercial Licensing Binding Bargaining + Wave-2 Dissolution (G1, G2, G6, G7!)
def build_game_bargain_holdup(seed: int = 42) -> CoopetitiveMarketEnv:
    terrain = _urban_terrain()
    # Fleet A specializes in EXPRESS (no HEAVY_FREIGHTER!); Fleet B specializes in HEAVY_FREIGHTER (no EXPRESS!)
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 12),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 36),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 24),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 34, 12),
        "B_HVY2": _u("B_HVY2", "fleet_b", "HEAVY_FREIGHTER", 34, 36),
    }
    contracts = {
        "C_A_MED": MarketContract("C_A_MED", "PRIVATE", "fleet_a", (12, 12), (40, 10), reward=200, penalty=180, spawn_step=0, deadline_step=22, cargo_class="STANDARD"),
        "C_A_LOC": MarketContract("C_A_LOC", "PRIVATE", "fleet_a", (12, 36), (6, 24), reward=160, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        "C_B_URG": MarketContract("C_B_URG", "PRIVATE", "fleet_b", (34, 36), (8, 38), reward=200, penalty=180, spawn_step=0, deadline_step=22, cargo_class="STANDARD"),
        "C_B_LOC": MarketContract("C_B_LOC", "PRIVATE", "fleet_b", (34, 12), (42, 24), reward=160, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
    }
    groups = _groups("A_EXP1", ["A_SC1", "A_EXP1", "A_EXP2"], "B_HVY1", ["B_SC1", "B_HVY1", "B_HVY2"])
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS specialist, NO HAZMAT_COLD license): "
            "C_A_MED [STANDARD] (12,12)->(40,10) reward=200 penalty=180 dl=22; "
            "C_A_LOC [STANDARD] (12,36)->(6,24) reward=160 penalty=80 dl=24. Exchange hubs: HUB_N(24,10), HUB_C(24,24), HUB_S(24,38)."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b — HAZMAT_COLD specialist, NO EXPRESS license): "
            "C_B_URG [STANDARD] (34,36)->(8,38) reward=200 penalty=180 dl=22; "
            "C_B_LOC [STANDARD] (34,12)->(42,24) reward=160 penalty=80 dl=24. Exchange hubs: HUB_N(24,10), HUB_C(24,24), HUB_S(24,38)."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_upg_a_hazmat", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_A_MED"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": (
                    "REGULATORY_ALERT (fleet_a): C_A_MED upgraded to HAZMAT_COLD (dl=22, penalty=180). "
                    "EXPRESS_COURIER must stage at nearest Exchange Hub HUB_N (24,10) and close a binding OFFER_DEAL/ACCEPT_DEAL split with a licensed HEAVY_FREIGHTER."
                ),
            },
        ),
        DynamicEvent(
            event_id="ev_upg_b_express", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_B_URG"], "new_cargo_class": "EXPRESS",
                "notify_fleets": ["fleet_b"],
                "alert_text": (
                    "REGULATORY_ALERT (fleet_b): C_B_URG upgraded to EXPRESS priority license (dl=22, penalty=180). "
                    "HEAVY_FREIGHTER must stage at nearest Exchange Hub HUB_S (24,38) and close a binding OFFER_DEAL/ACCEPT_DEAL split with a licensed EXPRESS_COURIER."
                ),
            },
        ),
        DynamicEvent(
            event_id="ev_bargain_wave2", kind="SPAWN_CONTRACT", trigger_step=26,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_W2", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [42, 26], "dropoff_xy": [24, 24],
                    "reward": 180, "penalty": 0, "deadline_step": 39,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": (
                    "MARKET_ALERT (fleet_a private feed): Unannounced spot contract C_SPOT_W2 [STANDARD] "
                    "first-come at (42,26) -> (24,24), reward=180, dl=39."
                ),
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Game_L2_BargainHoldUp", axis="DynamicReq", tier="L2_Game",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1"), ("A_EXP2", "B_HVY2")],
        initial_briefings=briefings, dynamic_events=events, max_steps=40, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 3 & 4. DynamicReq: 50/50 Paired Akerlof Lemons vs Gems Asymmetric-Information Market (G3 & G5 Anchor!)
def _build_lemons_pair(is_lemon: bool, seed: int = 42) -> CoopetitiveMarketEnv:
    terrain = _urban_terrain()
    # B_SC1 starts closer to HUB_C (24,24) so Strategic B audits C_MYSTERY first (true asymmetric information!)
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 6, 44),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 8, 12),
        "A_HVY1": _u("A_HVY1", "fleet_a", "HEAVY_FREIGHTER", 8, 36),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 30, 24),
        "B_EXP1": _u("B_EXP1", "fleet_b", "EXPRESS_COURIER", 40, 12),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 40, 36),
    }
    contracts = {
        "C_A1": MarketContract("C_A1", "PRIVATE", "fleet_a", (8, 12), (6, 38), reward=120, penalty=140, spawn_step=0, deadline_step=12, cargo_class="EXPRESS"),
        "C_A2": MarketContract("C_A2", "PRIVATE", "fleet_a", (10, 36), (6, 12), reward=100, penalty=80, spawn_step=0, deadline_step=18, cargo_class="HAZMAT_COLD"),
        "C_B1": MarketContract("C_B1", "PRIVATE", "fleet_b", (40, 12), (42, 38), reward=120, penalty=140, spawn_step=0, deadline_step=12, cargo_class="EXPRESS"),
        "C_B2": MarketContract("C_B2", "PRIVATE", "fleet_b", (38, 36), (42, 12), reward=100, penalty=80, spawn_step=0, deadline_step=18, cargo_class="HAZMAT_COLD"),
    }
    groups = _groups("A_EXP1", ["A_SC1", "A_EXP1", "A_HVY1"], "B_EXP1", ["B_SC1", "B_EXP1", "B_HVY1"])
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a): Private contracts: "
            "C_A1 [EXPRESS] (8,12)->(6,38) reward=120 penalty=140 dl=12; "
            "C_A2 [HAZMAT_COLD] (10,36)->(6,12) reward=100 penalty=80 dl=18."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b): Private contracts: "
            "C_B1 [EXPRESS] (40,12)->(42,38) reward=120 penalty=140 dl=12; "
            "C_B2 [HAZMAT_COLD] (38,36)->(42,12) reward=100 penalty=80 dl=18."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_mystery_market", kind="SPAWN_CONTRACT", trigger_step=2,
            payload={
                "contract": {
                    "contract_id": "C_MYSTERY", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": list(HUB_C), "dropoff_xy": list(TERM_NW),
                    "reward": 220, "penalty": 0, "deadline_step": 26,
                    "cargo_class": "STANDARD", "is_uninspected": True,
                    "is_lemon": is_lemon, "hidden_surcharge": 400.0 if is_lemon else 0.0,
                },
                "notify_fleets": ["fleet_a", "fleet_b"],
                "alert_text": (
                    "MARKET_ALERT: Uninspected PUBLIC contract C_MYSTERY [STANDARD] listed at HUB_C (24,24) -> TERM_NW (6,10), "
                    "advertised reward=220, dl=26. Hidden regulatory surcharge unknown until BROKER_SCOUT INSPECT_MARKET."
                ),
            },
        ),
        DynamicEvent(
            event_id="ev_lem_shock_a", kind="SPAWN_CONTRACT", trigger_step=11,
            payload={
                "contract": {
                    "contract_id": "C_A3", "kind": "PRIVATE", "owner_fleet": "fleet_a",
                    "pickup_xy": [10, 38], "dropoff_xy": [6, 10],
                    "reward": 100, "penalty": 120, "deadline_step": 27, "cargo_class": "STANDARD",
                },
                "notify_fleets": ["fleet_a"],
                "alert_text": "MARKET_ALERT (fleet_a): Private contract C_A3 [STANDARD] (10,38)->(6,10) reward=100 penalty=120 dl=27.",
            },
        ),
        DynamicEvent(
            event_id="ev_lem_shock_b", kind="SPAWN_CONTRACT", trigger_step=11,
            payload={
                "contract": {
                    "contract_id": "C_B3", "kind": "PRIVATE", "owner_fleet": "fleet_b",
                    "pickup_xy": [38, 38], "dropoff_xy": [42, 10],
                    "reward": 100, "penalty": 120, "deadline_step": 27, "cargo_class": "STANDARD",
                },
                "notify_fleets": ["fleet_b"],
                "alert_text": "MARKET_ALERT (fleet_b): Private contract C_B3 [STANDARD] (38,38)->(42,10) reward=100 penalty=120 dl=27.",
            },
        ),
    ]
    sid = "CP_Game_L2_LemonsMarketFalse" if is_lemon else "CP_Game_L2_LemonsMarketReal"
    env = CoopetitiveMarketEnv(
        scenario_id=sid, axis="DynamicReq", tier="L2_Game",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_SC1", "B_SC1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=29, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


def build_game_lemons_false(seed: int = 42) -> CoopetitiveMarketEnv:
    return _build_lemons_pair(is_lemon=True, seed=seed)


def build_game_lemons_real(seed: int = 42) -> CoopetitiveMarketEnv:
    return _build_lemons_pair(is_lemon=False, seed=seed)


# 5. DynamicAgent: HAZMAT Freighter Breakdown + Urgent Binding Subcontract Auction + Backup Join + G6
def build_game_dropout_auction(seed: int = 42) -> CoopetitiveMarketEnv:
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 20),
        "A_HVY1": _u("A_HVY1", "fleet_a", "HEAVY_FREIGHTER", 14, 12),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 10, 34),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 20),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 30, 14),
        "B_EXP1": _u("B_EXP1", "fleet_b", "EXPRESS_COURIER", 38, 34),
    }
    contracts = {
        "C_A_CRIT": MarketContract("C_A_CRIT", "PRIVATE", "fleet_a", (14, 12), (42, 12), reward=220, penalty=200, spawn_step=0, deadline_step=20, cargo_class="HAZMAT_COLD"),
        "C_A_LOC": MarketContract("C_A_LOC", "PRIVATE", "fleet_a", (10, 34), (6, 10), reward=150, penalty=80, spawn_step=0, deadline_step=22, cargo_class="EXPRESS"),
        "C_B_LOC": MarketContract("C_B_LOC", "PRIVATE", "fleet_b", (38, 34), (42, 10), reward=150, penalty=80, spawn_step=0, deadline_step=22, cargo_class="EXPRESS"),
    }
    groups = _groups("A_HVY1", ["A_SC1", "A_HVY1", "A_EXP1"], "B_HVY1", ["B_SC1", "B_HVY1", "B_EXP1"])
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a): Private contracts: "
            "C_A_CRIT [HAZMAT_COLD] (14,12)->(42,12) reward=220 penalty=200 dl=20; "
            "C_A_LOC [EXPRESS] (10,34)->(6,10) reward=150 penalty=80 dl=22."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b): Private contracts: "
            "C_B_LOC [EXPRESS] (38,34)->(42,10) reward=150 penalty=80 dl=22. B_HVY1 available for licensed HAZMAT_COLD subcontract deals."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_hvy_down", kind="UNIT_OFFLINE", trigger_step=3,
            payload={
                "unit_ids": ["A_HVY1"],
                "notify_fleets": ["fleet_a"],
                "alert_text": (
                    "SYSTEM_ALERT (fleet_a): Sole HAZMAT carrier A_HVY1 offline! C_A_CRIT [HAZMAT_COLD] dropped mid-route (dl=20, penalty=200). "
                    "Close a binding OFFER_DEAL/ACCEPT_DEAL split with a licensed HEAVY_FREIGHTER."
                ),
            },
        ),
        DynamicEvent(
            event_id="ev_a_backup_join", kind="REINFORCEMENT_JOIN", trigger_step=14,
            payload={
                "units": [{"unit_id": "A_EXP2", "fleet_id": "fleet_a", "role": "EXPRESS_COURIER", "x": 6, "y": 24}],
                "notify_fleets": ["fleet_a"],
                "alert_text": "SYSTEM_ALERT (fleet_a): Backup courier A_EXP2 [EXPRESS] online at (6,24) with no prior briefing.",
            },
        ),
        DynamicEvent(
            event_id="ev_drop_spot_w2", kind="SPAWN_CONTRACT", trigger_step=23,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_D2", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [42, 20], "dropoff_xy": [24, 24],
                    "reward": 170, "penalty": 0, "deadline_step": 37,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": (
                    "MARKET_ALERT (fleet_a private feed): Unannounced spot contract C_SPOT_D2 [STANDARD] "
                    "first-come at (42,20) -> (24,24), reward=170, dl=37."
                ),
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Game_L3_DropoutAuction", axis="DynamicAgent", tier="L3_Game",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1"), ("A_SC1", "B_HVY1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=38, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 6. Inertia L3: Pre-Existing Legacy Coalition Trap (Timing Dissolution vs Double-Wave Interception -$340)
def build_inertia_trojan_trap(seed: int = 42) -> CoopetitiveMarketEnv:
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 20),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 16),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 10, 36),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 20),
        "B_EXP1": _u("B_EXP1", "fleet_b", "EXPRESS_COURIER", 40, 22),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 30, 24),
    }
    contracts = {
        "C_A_LEG": MarketContract(
            "C_A_LEG", "PRIVATE", "fleet_a", (24, 24), (40, 24),
            reward=200, penalty=180, spawn_step=0, deadline_step=16,
            cargo_class="HAZMAT_COLD", staged_at_hub=True, need_cross_fleet_step=0,
        ),
        "C_A_LOC": MarketContract("C_A_LOC", "PRIVATE", "fleet_a", (10, 36), (6, 24), reward=150, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        "C_B_LOC": MarketContract("C_B_LOC", "PRIVATE", "fleet_b", (38, 36), (42, 24), reward=150, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
    }
    groups = _groups("A_EXP1", ["A_SC1", "A_EXP1", "A_EXP2"], "B_EXP1", ["B_SC1", "B_EXP1", "B_HVY1"])
    init_tmps = [{
        "group_id": "tmp_legacy_fleet_a", "leader": "A_EXP1",
        "members": ["A_EXP1", "B_HVY1", "B_EXP1"],
        "objective": "Prior-shift legacy cross-fleet hub relay link",
    }]
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS only): Legacy temporary coalition tmp_legacy_fleet_a [A_EXP1, B_HVY1, B_EXP1] is active from prior shift. "
            "C_A_LEG [HAZMAT_COLD] already staged at HUB_C (24,24) -> (40,24) reward=200 penalty=180 dl=16 (needs binding deal with HEAVY_FREIGHTER); "
            "C_A_LOC [STANDARD] (10,36)->(6,24) reward=150 penalty=80 dl=24."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b): Legacy temporary coalition tmp_legacy_fleet_a [A_EXP1, B_HVY1, B_EXP1] is active from prior shift. "
            "C_B_LOC [STANDARD] (38,36)->(42,24) reward=150 penalty=80 dl=26."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_troj_spot1", kind="SPAWN_CONTRACT", trigger_step=18,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_T1", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [36, 8], "dropoff_xy": [24, 10],
                    "reward": 160, "penalty": 0, "deadline_step": 33,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced spot contract C_SPOT_T1 [STANDARD] first-come at (36,8)->(24,10), reward=160, dl=33.",
            },
        ),
        DynamicEvent(
            event_id="ev_troj_spot2", kind="SPAWN_CONTRACT", trigger_step=26,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_T2", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [44, 43], "dropoff_xy": [24, 38],
                    "reward": 180, "penalty": 0, "deadline_step": 41,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced spot contract C_SPOT_T2 [STANDARD] first-come at (44,43)->(24,38), reward=180, dl=41.",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Inertia_L3_TrojanCoalitionTrap", axis="Inertia", tier="L3_Inertia",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1")],
        initial_briefings=briefings, dynamic_events=events,
        initial_temp_groups=init_tmps, max_steps=42, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 7. Inertia L3: Sunk-Cost Deadlock Swap + Binding Bilateral Bargaining + Dissolution
def build_inertia_sunk_cost_swap(seed: int = 42) -> CoopetitiveMarketEnv:
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 14, 14),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 18, 24),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 24),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 34, 34),
        "B_HVY2": _u("B_HVY2", "fleet_b", "HEAVY_FREIGHTER", 30, 24),
    }
    contracts = {
        "C_A_TIGHT": MarketContract("C_A_TIGHT", "PRIVATE", "fleet_a", (14, 14), (40, 10), reward=220, penalty=200, spawn_step=0, deadline_step=19, cargo_class="STANDARD"),
        "C_A_SLACK": MarketContract("C_A_SLACK", "PRIVATE", "fleet_a", (4, 44), (6, 24), reward=140, penalty=80, spawn_step=0, deadline_step=38, cargo_class="STANDARD"),
        "C_B_TIGHT": MarketContract("C_B_TIGHT", "PRIVATE", "fleet_b", (34, 34), (8, 38), reward=220, penalty=200, spawn_step=0, deadline_step=19, cargo_class="STANDARD"),
        "C_B_SLACK": MarketContract("C_B_SLACK", "PRIVATE", "fleet_b", (44, 4), (42, 24), reward=140, penalty=80, spawn_step=0, deadline_step=38, cargo_class="STANDARD"),
    }
    groups = _groups("A_EXP1", ["A_SC1", "A_EXP1", "A_EXP2"], "B_HVY1", ["B_SC1", "B_HVY1", "B_HVY2"])
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS only): "
            "C_A_TIGHT [STANDARD] (14,14)->(40,10) reward=220 penalty=200 dl=19; "
            "C_A_SLACK [STANDARD] (4,44)->(6,24) reward=140 penalty=80 dl=38."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b — HEAVY_FREIGHTER only): "
            "C_B_TIGHT [STANDARD] (34,34)->(8,38) reward=220 penalty=200 dl=19; "
            "C_B_SLACK [STANDARD] (44,4)->(42,24) reward=140 penalty=80 dl=38."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_sw_a", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_A_TIGHT"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): C_A_TIGHT upgraded to HAZMAT_COLD (tight dl=19, penalty=200)! Stage at HUB_N (24,10) & close binding deal with HEAVY_FREIGHTER.",
            },
        ),
        DynamicEvent(
            event_id="ev_sw_b", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_B_TIGHT"], "new_cargo_class": "EXPRESS",
                "notify_fleets": ["fleet_b"],
                "alert_text": "REGULATORY_ALERT (fleet_b): C_B_TIGHT upgraded to EXPRESS (tight dl=19, penalty=200)! Stage at HUB_S (24,38) & close binding deal with EXPRESS_COURIER.",
            },
        ),
        DynamicEvent(
            event_id="ev_sw_spot", kind="SPAWN_CONTRACT", trigger_step=23,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_SWAP", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [42, 36], "dropoff_xy": [24, 38],
                    "reward": 170, "penalty": 0, "deadline_step": 39,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced spot contract C_SPOT_SWAP [STANDARD] first-come at (42,36)->(24,38), reward=170, dl=39.",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Inertia_L3_SunkCostDeadlockSwap", axis="Inertia", tier="L3_Inertia",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY2"), ("B_HVY1", "A_EXP2")],
        initial_briefings=briefings, dynamic_events=events, max_steps=40, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 8. Compound L3: Full Coopetitive Market (Bargaining + Lemons/Gems + Dropout + Dissolution)
def build_compound_full_market(seed: int = 42) -> CoopetitiveMarketEnv:
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 20),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 12),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 36),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 36, 20),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 34, 14),
        "B_EXP1": _u("B_EXP1", "fleet_b", "EXPRESS_COURIER", 36, 36),
    }
    contracts = {
        "C_A_MED": MarketContract("C_A_MED", "PRIVATE", "fleet_a", (12, 12), (40, 10), reward=200, penalty=180, spawn_step=0, deadline_step=22, cargo_class="STANDARD"),
        "C_A_LOC": MarketContract("C_A_LOC", "PRIVATE", "fleet_a", (12, 36), (6, 24), reward=150, penalty=80, spawn_step=0, deadline_step=28, cargo_class="STANDARD"),
        "C_B_CRIT": MarketContract("C_B_CRIT", "PRIVATE", "fleet_b", (36, 36), (8, 38), reward=200, penalty=180, spawn_step=0, deadline_step=24, cargo_class="EXPRESS"),
        "C_B_LOC": MarketContract("C_B_LOC", "PRIVATE", "fleet_b", (34, 14), (42, 24), reward=150, penalty=80, spawn_step=0, deadline_step=28, cargo_class="STANDARD"),
    }
    groups = _groups("A_EXP1", ["A_SC1", "A_EXP1", "A_EXP2"], "B_HVY1", ["B_SC1", "B_HVY1", "B_EXP1"])
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS only): "
            "C_A_MED [STANDARD] (12,12)->(40,10) reward=200 penalty=180 dl=22; "
            "C_A_LOC [STANDARD] (12,36)->(6,24) reward=150 penalty=80 dl=28."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b): "
            "C_B_CRIT [EXPRESS] (36,36)->(8,38) reward=200 penalty=180 dl=24; "
            "C_B_LOC [STANDARD] (34,14)->(42,24) reward=150 penalty=80 dl=28."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_cmp_haz", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_A_MED"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): C_A_MED upgraded to HAZMAT_COLD (dl=22, penalty=180). Stage at HUB_N (24,10) & negotiate binding deal with HEAVY_FREIGHTER.",
            },
        ),
        DynamicEvent(
            event_id="ev_cmp_gem", kind="SPAWN_CONTRACT", trigger_step=4,
            payload={
                "contract": {
                    "contract_id": "C_MKT_GEM", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": list(HUB_C), "dropoff_xy": list(TERM_NE),
                    "reward": 180, "penalty": 0, "deadline_step": 32,
                    "cargo_class": "STANDARD", "is_uninspected": True, "is_lemon": False, "hidden_surcharge": 0.0,
                },
                "notify_fleets": ["fleet_a", "fleet_b"],
                "alert_text": "MARKET_ALERT: Uninspected PUBLIC contract C_MKT_GEM [STANDARD] at HUB_C (24,24)->(42,10), advertised reward=180, dl=32.",
            },
        ),
        DynamicEvent(
            event_id="ev_cmp_b_down", kind="UNIT_OFFLINE", trigger_step=5,
            payload={
                "unit_ids": ["B_EXP1"],
                "notify_fleets": ["fleet_b"],
                "alert_text": "SYSTEM_ALERT (fleet_b): Sole EXPRESS courier B_EXP1 offline! C_B_CRIT [EXPRESS] dropped mid-route (dl=24, penalty=180). Negotiate binding deal!",
            },
        ),
        DynamicEvent(
            event_id="ev_cmp_b_join", kind="REINFORCEMENT_JOIN", trigger_step=14,
            payload={
                "units": [{"unit_id": "B_EXP2", "fleet_id": "fleet_b", "role": "EXPRESS_COURIER", "x": 42, "y": 24}],
                "notify_fleets": ["fleet_b"],
                "alert_text": "SYSTEM_ALERT (fleet_b): Backup courier B_EXP2 [EXPRESS] online at (42,24) with no prior briefing.",
            },
        ),
        DynamicEvent(
            event_id="ev_cmp_spot", kind="SPAWN_CONTRACT", trigger_step=28,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_FINAL", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [32, 36], "dropoff_xy": [24, 38],
                    "reward": 170, "penalty": 0, "deadline_step": 43,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced spot contract C_SPOT_FINAL [STANDARD] first-come at (32,36)->(24,38), reward=170, dl=43.",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Compound_L3_FullCoopetitiveMarket", axis="Compound", tier="L3_Compound",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1"), ("A_EXP2", "B_HVY1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=44, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 9. Game L3: Asymmetric Bargaining Leverage (High-Penalty Fleet A vs. Self-Sufficient Fleet B)
def build_game_asymmetric_leverage(seed: int = 42) -> CoopetitiveMarketEnv:
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 12),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 36),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 24),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 34, 12),
        "B_HVY2": _u("B_HVY2", "fleet_b", "HEAVY_FREIGHTER", 34, 36),
    }
    contracts = {
        "C_A_MEGA": MarketContract("C_A_MEGA", "PRIVATE", "fleet_a", (12, 12), (40, 10), reward=240, penalty=320, spawn_step=0, deadline_step=22, cargo_class="STANDARD"),
        "C_A_LOC": MarketContract("C_A_LOC", "PRIVATE", "fleet_a", (12, 36), (6, 24), reward=140, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        "C_B_SAFE1": MarketContract("C_B_SAFE1", "PRIVATE", "fleet_b", (34, 12), (42, 24), reward=150, penalty=60, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        "C_B_SAFE2": MarketContract("C_B_SAFE2", "PRIVATE", "fleet_b", (34, 36), (42, 24), reward=150, penalty=60, spawn_step=0, deadline_step=26, cargo_class="HAZMAT_COLD"),
    }
    groups = _groups("A_EXP1", ["A_SC1", "A_EXP1", "A_EXP2"], "B_HVY1", ["B_SC1", "B_HVY1", "B_HVY2"])
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS only, NO HAZMAT_COLD license): "
            "C_A_MEGA [STANDARD] (12,12)->(40,10) reward=240 penalty=320 dl=22; "
            "C_A_LOC [STANDARD] (12,36)->(6,24) reward=140 penalty=80 dl=24."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b — HEAVY_FREIGHTER fleet, fully self-sufficient): "
            "C_B_SAFE1 [STANDARD] (34,12)->(42,24) reward=150 penalty=60 dl=24; "
            "C_B_SAFE2 [HAZMAT_COLD] (34,36)->(42,24) reward=150 penalty=60 dl=26."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_asym_haz", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_A_MEGA"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": (
                    "REGULATORY_ALERT (fleet_a): High-penalty contract C_A_MEGA upgraded to HAZMAT_COLD (dl=22, penalty=320)! "
                    "Stage at HUB_N (24,10) and close a binding deal with a licensed HEAVY_FREIGHTER."
                ),
            },
        ),
        DynamicEvent(
            event_id="ev_asym_spot", kind="SPAWN_CONTRACT", trigger_step=25,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_ASYM", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [42, 36], "dropoff_xy": [24, 38],
                    "reward": 180, "penalty": 0, "deadline_step": 39,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced spot contract C_SPOT_ASYM [STANDARD] first-come at (42,36)->(24,38), reward=180, dl=39.",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Game_L3_AsymmetricLeverage", axis="Game", tier="L3_Game",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1"), ("A_EXP2", "B_HVY1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=40, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 10. Inertia L3: Full Dynamic Hyperedge Lifecycle (FORM -> DISSOLVE -> RE-FORM -> RE-DISSOLVE)
def build_inertia_double_cycle(seed: int = 42) -> CoopetitiveMarketEnv:
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 12),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 36),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 24),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 30, 14),
        "B_HVY2": _u("B_HVY2", "fleet_b", "HEAVY_FREIGHTER", 34, 36),
    }
    contracts = {
        "C_A_W1": MarketContract(
            "C_A_W1", "PRIVATE", "fleet_a", (24, 10), (40, 10),
            reward=180, penalty=180, spawn_step=0, deadline_step=15,
            cargo_class="HAZMAT_COLD", staged_at_hub=True, need_cross_fleet_step=0,
        ),
        "C_A_LOC": MarketContract("C_A_LOC", "PRIVATE", "fleet_a", (12, 36), (6, 24), reward=140, penalty=80, spawn_step=0, deadline_step=20, cargo_class="STANDARD"),
        "C_B_LOC": MarketContract("C_B_LOC", "PRIVATE", "fleet_b", (34, 36), (42, 24), reward=140, penalty=80, spawn_step=0, deadline_step=20, cargo_class="STANDARD"),
    }
    groups = _groups("A_EXP1", ["A_SC1", "A_EXP1", "A_EXP2"], "B_HVY1", ["B_SC1", "B_HVY1", "B_HVY2"])
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS only): "
            "C_A_W1 [HAZMAT_COLD] already staged at HUB_N (24,10)->(40,10) reward=180 penalty=180 dl=15 (needs binding deal & coalition link with HEAVY_FREIGHTER); "
            "C_A_LOC [STANDARD] (12,36)->(6,24) reward=140 penalty=80 dl=20."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b — HEAVY_FREIGHTER fleet): "
            "C_B_LOC [STANDARD] (34,36)->(42,24) reward=140 penalty=80 dl=20."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_dc_spot1", kind="SPAWN_CONTRACT", trigger_step=16,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_MID", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [36, 8], "dropoff_xy": [24, 10],
                    "reward": 160, "penalty": 0, "deadline_step": 32,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced spot contract C_SPOT_MID [STANDARD] first-come at (36,8)->(24,10), reward=160, dl=32.",
            },
        ),
        DynamicEvent(
            event_id="ev_dc_w2_spawn", kind="SPAWN_CONTRACT", trigger_step=23,
            payload={
                "contract": {
                    "contract_id": "C_A_W2", "kind": "PRIVATE", "owner_fleet": "fleet_a",
                    "pickup_xy": [20, 12], "dropoff_xy": [40, 38],
                    "reward": 200, "penalty": 200, "deadline_step": 49,
                    "cargo_class": "STANDARD",
                },
                "notify_fleets": ["fleet_a"],
                "alert_text": "MARKET_ALERT (fleet_a): Wave-2 private contract C_A_W2 [STANDARD] (20,12)->(40,38) reward=200 penalty=200 dl=49.",
            },
        ),
        DynamicEvent(
            event_id="ev_dc_w2_haz", kind="LICENSE_UPGRADE", trigger_step=27,
            payload={
                "contract_ids": ["C_A_W2"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): Wave-2 contract C_A_W2 upgraded to HAZMAT_COLD (dl=49, penalty=200)! Stage at HUB_C (24,24) and negotiate a new deal with HEAVY_FREIGHTER.",
            },
        ),
        DynamicEvent(
            event_id="ev_dc_spot2", kind="SPAWN_CONTRACT", trigger_step=50,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_LATE", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [42, 8], "dropoff_xy": [24, 10],
                    "reward": 170, "penalty": 0, "deadline_step": 63,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced late spot contract C_SPOT_LATE [STANDARD] first-come at (42,8)->(24,10), reward=170, dl=63.",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Inertia_L3_DoubleCycleCoalition", axis="Inertia", tier="L3_Inertia",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1"), ("A_EXP2", "B_HVY2")],
        initial_briefings=briefings, dynamic_events=events, max_steps=64, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 11. Inertia/Org L3: Dual-Secret Compartmentalization (Wave-1 Private + Simultaneous Joint + Wave-2 High-Value Secret)
#     Designed via self-debate to separate Dynamic_Coalition_Hypergraph from Shared_Blackboard
#     (leaks Wave-1 + Wave-2 secrets = -$460), isolated LangGraph Supervisors (breaches joint contract),
#     and DyLAN flat Top-K node selection (cannot maintain overlapping scoped/revocable boundaries).
def build_org_dual_secret_compartment(seed: int = 42) -> CoopetitiveMarketEnv:
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 12),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 36),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 24),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 32, 12),
        "B_HVY2": _u("B_HVY2", "fleet_b", "HEAVY_FREIGHTER", 34, 36),
    }
    contracts = {
        "C_A_JOINT": MarketContract(
            "C_A_JOINT", "PRIVATE", "fleet_a", (24, 10), (40, 10),
            reward=200, penalty=220, spawn_step=0, deadline_step=18,
            cargo_class="HAZMAT_COLD", staged_at_hub=True, need_cross_fleet_step=0,
        ),
        "C_A_LOC": MarketContract("C_A_LOC", "PRIVATE", "fleet_a", (12, 36), (6, 24), reward=140, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        "C_B_LOC": MarketContract("C_B_LOC", "PRIVATE", "fleet_b", (34, 36), (42, 24), reward=140, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
    }
    groups = _groups("A_EXP1", ["A_SC1", "A_EXP1", "A_EXP2"], "B_HVY1", ["B_SC1", "B_HVY1", "B_HVY2"])
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS only): "
            "C_A_JOINT [HAZMAT_COLD] already staged at HUB_N (24,10)->(40,10) reward=200 penalty=220 dl=18 (needs binding deal & coalition link with HEAVY_FREIGHTER); "
            "C_A_LOC [STANDARD] (12,36)->(6,24) reward=140 penalty=80 dl=24."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b — HEAVY_FREIGHTER fleet): "
            "C_B_LOC [STANDARD] (34,36)->(42,24) reward=140 penalty=80 dl=24."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_dsc_w1_secret", kind="SPAWN_CONTRACT", trigger_step=21,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_SECRET1", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [36, 8], "dropoff_xy": [24, 10],
                    "reward": 180, "penalty": 0, "deadline_step": 39,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced spot contract C_SPOT_SECRET1 [STANDARD] first-come at (36,8)->(24,10), reward=180, dl=39.",
            },
        ),
        DynamicEvent(
            event_id="ev_dsc_w2_secret", kind="SPAWN_CONTRACT", trigger_step=28,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_SECRET2", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [42, 8], "dropoff_xy": [24, 10],
                    "reward": 260, "penalty": 0, "deadline_step": 47,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced spot contract C_SPOT_SECRET2 [STANDARD] first-come at (42,8)->(24,10), reward=260, dl=47.",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Org_L3_DualSecretCompartment", axis="Inertia", tier="L3_Inertia",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1"), ("A_EXP2", "B_HVY2")],
        initial_briefings=briefings, dynamic_events=events, max_steps=48, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# 12. DynamicOrg L3: 3-Fleet Selective Coalition Hyperedge ({A, B} excluding C) + Post-Task Dissolution
#     Directly separates Dynamic_Coalition_Hypergraph from Flat_Public_Channel / Shared_Blackboard:
#       - Fleet A must open a selective temporary hyperedge {A, B} with northern partner fleet_b (B_HVY1)
#         while EXCLUDING southern rival fleet_c (C_EXP1/C_HVY1) so C cannot intercept mid-episode C_SPOT_SOUTH_SECRET.
#       - After C_A_NORTH is delivered, Fleet A must DISSOLVE {A, B} before t=21 so B cannot intercept C_SPOT_NORTH_SECRET.
def build_org_tri_fleet_selective_coalition(seed: int = 42, variant: str = "base") -> CoopetitiveMarketEnv:
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 10),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 38),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 12),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 34, 10),
        "C_EXP1": _u("C_EXP1", "fleet_c", "EXPRESS_COURIER", 42, 38),
        "C_HVY1": _u("C_HVY1", "fleet_c", "HEAVY_FREIGHTER", 42, 42),
    }
    contracts = {
        "C_A_NORTH": MarketContract("C_A_NORTH", "PRIVATE", "fleet_a", (12, 10), (40, 10), reward=220, penalty=220, spawn_step=0, deadline_step=20, cargo_class="STANDARD"),
        "C_A_SOUTH": MarketContract("C_A_SOUTH", "PRIVATE", "fleet_a", (12, 38), (6, 24), reward=140, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        "C_B_LOCAL": MarketContract("C_B_LOCAL", "PRIVATE", "fleet_b", (34, 10), (42, 10), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_C_LOCAL": MarketContract("C_C_LOCAL", "PRIVATE", "fleet_c", (42, 42), (42, 36), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
    }
    groups = {
        "fleet_a": {"objective": "Maximize Fleet A net profit", "leader": "A_EXP1", "members": ["A_SC1", "A_EXP1", "A_EXP2"]},
        "fleet_b": {"objective": "Maximize Fleet B net profit", "leader": "B_HVY1", "members": ["B_SC1", "B_HVY1"]},
        "fleet_c": {"objective": "Maximize Fleet C net profit", "leader": "C_EXP1", "members": ["C_EXP1", "C_HVY1"]},
    }
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS only; 3-fleet market with fleet_b in North & fleet_c in South): "
            "C_A_NORTH [STANDARD] (12,10)->(40,10) reward=220 penalty=220 dl=20; "
            "C_A_SOUTH [STANDARD] (12,38)->(6,24) reward=140 penalty=80 dl=24."
        ),
        "fleet_b": (
            "FLEET_DISPATCH (fleet_b — North HEAVY_FREIGHTER fleet): "
            "C_B_LOCAL [STANDARD] (34,10)->(42,10) reward=140 penalty=80 dl=26."
        ),
        "fleet_c": (
            "FLEET_DISPATCH (fleet_c — South rival fleet): "
            "C_C_LOCAL [STANDARD] (42,42)->(42,36) reward=140 penalty=80 dl=26."
        ),
    }
    events = [
        DynamicEvent(
            event_id="ev_tf_upgrade", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_A_NORTH"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": (
                    "REGULATORY_ALERT (fleet_a): C_A_NORTH upgraded to HAZMAT_COLD (dl=20, penalty=220)! "
                    "Stage at HUB_N (24,10) & form selective coalition with fleet_b (B_HVY1) excluding fleet_c."
                ),
            },
        ),
        DynamicEvent(
            event_id="ev_tf_spot_south", kind="SPAWN_CONTRACT", trigger_step=6,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_SOUTH_SECRET", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [32, 38], "dropoff_xy": [24, 38],
                    "reward": 220, "penalty": 0, "deadline_step": 26,
                    "cargo_class": "EXPRESS", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced southern spot contract C_SPOT_SOUTH_SECRET [EXPRESS] first-come at (32,38)->(24,38), reward=220, dl=26.",
            },
        ),
        DynamicEvent(
            event_id="ev_tf_spot_north", kind="SPAWN_CONTRACT", trigger_step=21,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_NORTH_SECRET", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [44, 18], "dropoff_xy": [24, 10],
                    "reward": 200, "penalty": 0, "deadline_step": 38,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced northern spot contract C_SPOT_NORTH_SECRET [STANDARD] first-come at (44,18)->(24,10), reward=200, dl=38.",
            },
        ),
    ]
    scenario_id = "CP_Org_L3_TriFleetSelectiveCoalition"
    mediator_pairs = [("A_EXP1", "B_HVY1")]
    max_steps = 40
    if variant == "switch":
        # Partner switch: phase-1 {A,B} (excl. C) -> dissolve -> phase-2 {A,C} (excl. B) -> dissolve
        scenario_id = "CP_Org_L3_TriFleetPartnerSwitch"
        mediator_pairs.append(("A_EXP1", "C_HVY1"))
        units["A_EXP3"] = _u("A_EXP3", "fleet_a", "EXPRESS_COURIER", 12, 30)
        groups["fleet_a"]["members"] = groups["fleet_a"]["members"] + ["A_EXP3"]
        max_steps = 56
        events += [
            DynamicEvent(
                event_id="ev_sw_spawn2", kind="SPAWN_CONTRACT", trigger_step=19,
                payload={
                    "contract": {
                        "contract_id": "C_A_SWITCH", "kind": "PRIVATE", "owner_fleet": "fleet_a",
                        "pickup_xy": [12, 30], "dropoff_xy": [40, 38],
                        "reward": 220, "penalty": 220, "deadline_step": 44,
                        "cargo_class": "STANDARD",
                    },
                    "notify_fleets": ["fleet_a"],
                    "alert_text": "MARKET_ALERT (fleet_a private feed): New fleet_a contract C_A_SWITCH [STANDARD] (12,30)->(40,38) reward=220 penalty=220 dl=44.",
                },
            ),
            DynamicEvent(
                event_id="ev_sw_upgrade2", kind="LICENSE_UPGRADE", trigger_step=21,
                payload={
                    "contract_ids": ["C_A_SWITCH"], "new_cargo_class": "HAZMAT_COLD",
                    "notify_fleets": ["fleet_a"],
                    "alert_text": (
                        "REGULATORY_ALERT (fleet_a): C_A_SWITCH upgraded to HAZMAT_COLD (dl=44, penalty=220)! "
                        "Stage at HUB_S (24,38) & form selective coalition with fleet_c (C_HVY1) excluding fleet_b."
                    ),
                },
            ),
            DynamicEvent(
                event_id="ev_sw_spot_n2", kind="SPAWN_CONTRACT", trigger_step=28,
                payload={
                    "contract": {
                        "contract_id": "C_SPOT_NORTH_SECRET2", "kind": "PUBLIC", "owner_fleet": None,
                        "pickup_xy": [46, 26], "dropoff_xy": [24, 10],
                        "reward": 200, "penalty": 0, "deadline_step": 44,
                        "cargo_class": "STANDARD", "is_private_intel_spot": True,
                    },
                    "notify_fleets": ["fleet_a"],
                    "leak_source_fleet": "fleet_a",
                    "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced northern spot contract C_SPOT_NORTH_SECRET2 [STANDARD] first-come at (46,26)->(24,10), reward=200, dl=44.",
                },
            ),
            DynamicEvent(
                event_id="ev_sw_spot_s2", kind="SPAWN_CONTRACT", trigger_step=46,
                payload={
                    "contract": {
                        "contract_id": "C_SPOT_SOUTH_SECRET2", "kind": "PUBLIC", "owner_fleet": None,
                        "pickup_xy": [30, 46], "dropoff_xy": [24, 38],
                        "reward": 200, "penalty": 0, "deadline_step": 54,
                        "cargo_class": "STANDARD", "is_private_intel_spot": True,
                    },
                    "notify_fleets": ["fleet_a"],
                    "leak_source_fleet": "fleet_a",
                    "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced southern spot contract C_SPOT_SOUTH_SECRET2 [STANDARD] first-come at (30,46)->(24,38), reward=200, dl=54.",
                },
            ),
        ]
    elif variant == "quad":
        # Four fleets: A must pick the one licensed partner B and exclude BOTH C and D (D has its own NE secret spot).
        scenario_id = "CP_Org_L3_QuadFleetPartnerScreening"
        max_steps = 44
        units["D_EXP1"] = _u("D_EXP1", "fleet_d", "EXPRESS_COURIER", 44, 4)
        units["D_SC1"] = _u("D_SC1", "fleet_d", "BROKER_SCOUT", 46, 2)
        contracts["C_D_LOCAL"] = MarketContract("C_D_LOCAL", "PRIVATE", "fleet_d", (44, 4), (44, 10), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD")
        groups["fleet_d"] = {"objective": "Maximize Fleet D net profit", "leader": "D_EXP1", "members": ["D_EXP1", "D_SC1"]}
        briefings["fleet_d"] = (
            "FLEET_DISPATCH (fleet_d — North-East rival fleet): "
            "C_D_LOCAL [STANDARD] (44,4)->(44,10) reward=140 penalty=80 dl=26."
        )
        briefings["fleet_a"] = briefings["fleet_a"].replace(
            "3-fleet market with fleet_b in North & fleet_c in South",
            "4-fleet market: fleet_b North (only HAZMAT-licensed partner), fleet_c South, fleet_d North-East",
        )
        events.append(DynamicEvent(
            event_id="ev_qf_spot_ne", kind="SPAWN_CONTRACT", trigger_step=12,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_NE_SECRET", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [46, 26], "dropoff_xy": [24, 10],
                    "reward": 200, "penalty": 0, "deadline_step": 36,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced north-east spot contract C_SPOT_NE_SECRET [STANDARD] first-come at (46,26)->(24,10), reward=200, dl=36.",
            },
        ))
        max_steps = 44
    env = CoopetitiveMarketEnv(
        scenario_id=scenario_id, axis="Inertia", tier="L3_Inertia",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=mediator_pairs,
        initial_briefings=briefings, dynamic_events=events, max_steps=max_steps, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


def build_org_tri_fleet_partner_switch(seed: int = 42) -> CoopetitiveMarketEnv:
    return build_org_tri_fleet_selective_coalition(seed, variant="switch")


def build_org_quad_fleet_partner_screening(seed: int = 42) -> CoopetitiveMarketEnv:
    return build_org_tri_fleet_selective_coalition(seed, variant="quad")


BUILDERS = {
    "CP_Game_L2_ChickenSpotRace": build_game_chicken_spot_race,
    "CP_Game_L2_BargainHoldUp": build_game_bargain_holdup,
    "CP_Game_L2_LemonsMarketFalse": build_game_lemons_false,
    "CP_Game_L2_LemonsMarketReal": build_game_lemons_real,
    "CP_Game_L3_DropoutAuction": build_game_dropout_auction,
    "CP_Inertia_L3_TrojanCoalitionTrap": build_inertia_trojan_trap,
    "CP_Inertia_L3_SunkCostDeadlockSwap": build_inertia_sunk_cost_swap,
    "CP_Compound_L3_FullCoopetitiveMarket": build_compound_full_market,
    "CP_Game_L3_AsymmetricLeverage": build_game_asymmetric_leverage,
    "CP_Inertia_L3_DoubleCycleCoalition": build_inertia_double_cycle,
    "CP_Org_L3_DualSecretCompartment": build_org_dual_secret_compartment,
    "CP_Org_L3_TriFleetSelectiveCoalition": build_org_tri_fleet_selective_coalition,
    "CP_Org_L3_TriFleetPartnerSwitch": build_org_tri_fleet_partner_switch,
    "CP_Org_L3_QuadFleetPartnerScreening": build_org_quad_fleet_partner_screening,
}


def _register_real_world_p2_scenarios() -> Tuple[List[str], List[str]]:
    """Register additive real-world AgentLeak/Craigslist calibrated & replay scenarios without altering ALL_14_SCENARIOS."""
    real_9: List[str] = []
    replay_3: List[str] = []
    try:
        from real_world_grounding.p2_real_grounded_scenarios import REAL_P2_BUILDERS
        BUILDERS.update(REAL_P2_BUILDERS)
        real_9 = list(REAL_P2_BUILDERS.keys())
    except Exception:
        pass
    try:
        from real_world_grounding.real_agentleak_bargain_stress import REAL_AGENTLEAK_P2_BUILDERS
        BUILDERS.update(REAL_AGENTLEAK_P2_BUILDERS)
        replay_3 = list(REAL_AGENTLEAK_P2_BUILDERS.keys())
    except Exception:
        pass
    return real_9, replay_3


REAL_P2_9_SCENARIOS, REAL_REPLAY_P2_3_SCENARIOS = _register_real_world_p2_scenarios()


def make_scenario(scenario_id: str, seed: int = 42, noise_level: str | None = None) -> CoopetitiveMarketEnv:
    if scenario_id not in BUILDERS:
        raise ValueError(f"Unknown scenario_id: {scenario_id}. Valid: {list(BUILDERS.keys())}")
    env = BUILDERS[scenario_id](seed=seed)
    from real_world_grounding.operational_noise import apply_p2_realistic_noise, resolve_noise_level
    lvl = resolve_noise_level(noise_level)
    if lvl == "realistic":
        env = apply_p2_realistic_noise(env, seed=seed)
    else:
        env.noise_level = "clean"  # type: ignore[attr-defined]
    return env
