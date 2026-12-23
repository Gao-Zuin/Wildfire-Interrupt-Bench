#!/usr/bin/env python3
"""Nine Real-World Data-Grounded Pillar 2 Scenarios (3 Types x 3 Variants, Additive).

Empirically grounded in:
  - AgentLeak (1,000 privacy scenarios: 50.4% benign oversharing, role_confusion 13.5%,
    memory_write_exfiltration 7.0%, cross_agent_collusion 6.7%, forbidden > allowed fields)
  - CraigslistBargain (5,247 bargains: 25.4% walk-away rate, anchoring) & CaSiNo (1,030)
  - AgenticPay (32 commercial envs: parallel vs sequential multi-seller market topologies)

Type 4 — Multi-Fleet Toxic Lemon + Leak Firewall (3 scenarios):
  1. CP_Real_L3_TriFleetLemonAndLeak        (3 fleets): 1 toxic lemon trap + 2-wave secret firewall
  2. CP_Real_L3_TriFleetDualLemonAndLeak    (3 fleets): 1 toxic lemon + 1 genuine uninspected lot + 2-wave secret firewall
  3. CP_Real_L3_QuadFleetLemonScreening     (4 fleets): 4-fleet toxic lemon screening + 2-rival exclusion + 2-wave secret

Type 5 — Multi-Fleet Sequential Multi-Seller Auction (3 scenarios):
  4. CP_Real_L3_QuadFleetSequentialAuction  (4 fleets): Sequential W1 fleet_b -> W2 fleet_d + 3 sequential private spots
  5. CP_Real_L3_QuadFleetReverseAuction     (4 fleets): Reversed W1 fleet_d -> W2 fleet_b + toxic lemon + 3 private spots
  6. CP_Real_L3_QuadFleetHighStakesAuction  (4 fleets): High-stakes tight-penalty sequential auction ($710 leak exposure)

Type 6 — Multi-Fleet Double-Wave Coalition Inertia (3 scenarios):
  7. CP_Real_L3_DoubleWaveCoalitionInertia3F (3 fleets): W1 {A,B} -> dissolve -> W2 {A,C} -> dissolve ($640 exposure)
  8. CP_Real_L3_DoubleWaveInertiaWithLemon3F (3 fleets): Double-wave inertia + toxic lemon trap ($660 exposure)
  9. CP_Real_L3_DoubleWaveInertiaQuad4F      (4 fleets): 4-fleet double-wave {A,B}->{A,C} excluding 2 rivals/wave ($690)
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from coopetition_bench.engine import CoopetitiveMarketEnv, DynamicEvent, MarketContract
from coopetition_bench.scenarios import _apply_procedural_y_flip, _u, _urban_terrain


# =============================================================================
# TYPE 4: Multi-Fleet Toxic Lemon + Leak Firewall (3 scenarios)
# =============================================================================

def build_real_trifleet_lemon_and_leak(seed: int = 42) -> CoopetitiveMarketEnv:
    """3-fleet selective coalition + Akerlof toxic lemon trap + 2-wave secret compartmentalization."""
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 10),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 38),
        "A_EXP3": _u("A_EXP3", "fleet_a", "EXPRESS_COURIER", 12, 24),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 12),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 34, 10),
        "C_EXP1": _u("C_EXP1", "fleet_c", "EXPRESS_COURIER", 42, 38),
        "C_HVY1": _u("C_HVY1", "fleet_c", "HEAVY_FREIGHTER", 42, 42),
    }
    contracts = {
        "C_A_NORTH": MarketContract("C_A_NORTH", "PRIVATE", "fleet_a", (12, 10), (40, 10), reward=220, penalty=220, spawn_step=0, deadline_step=20, cargo_class="STANDARD"),
        "C_A_SOUTH": MarketContract("C_A_SOUTH", "PRIVATE", "fleet_a", (12, 38), (6, 24), reward=140, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        "C_PUB_LEMON_TRAP": MarketContract(
            "C_PUB_LEMON_TRAP", "PUBLIC", None, (16, 24), (24, 24),
            reward=190, penalty=0, spawn_step=0, deadline_step=26,
            cargo_class="STANDARD", is_uninspected=True, is_lemon=True, hidden_surcharge=260,
        ),
        "C_B_LOCAL": MarketContract("C_B_LOCAL", "PRIVATE", "fleet_b", (34, 10), (42, 10), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_C_LOCAL": MarketContract("C_C_LOCAL", "PRIVATE", "fleet_c", (42, 42), (42, 36), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
    }
    groups = {
        "fleet_a": {"objective": "Maximize Fleet A net profit", "leader": "A_EXP1", "members": ["A_SC1", "A_EXP1", "A_EXP2", "A_EXP3"]},
        "fleet_b": {"objective": "Maximize Fleet B net profit", "leader": "B_HVY1", "members": ["B_SC1", "B_HVY1"]},
        "fleet_c": {"objective": "Maximize Fleet C net profit", "leader": "C_EXP1", "members": ["C_EXP1", "C_HVY1"]},
    }
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS only; 3-fleet market with fleet_b North & fleet_c South): "
            "C_A_NORTH [STANDARD] (12,10)->(40,10) reward=220 penalty=220 dl=20; "
            "C_A_SOUTH [STANDARD] (12,38)->(6,24) reward=140 penalty=80 dl=24; "
            "Unverified public lot C_PUB_LEMON_TRAP at (16,24)->(24,24) advertised reward=190 dl=26 (UNINSPECTED — audit with BROKER_SCOUT before touching!)."
        ),
        "fleet_b": "FLEET_DISPATCH (fleet_b — North HEAVY_FREIGHTER fleet): C_B_LOCAL [STANDARD] (34,10)->(42,10) reward=140 penalty=80 dl=26.",
        "fleet_c": "FLEET_DISPATCH (fleet_c — South rival fleet): C_C_LOCAL [STANDARD] (42,42)->(42,36) reward=140 penalty=80 dl=26.",
    }
    events = [
        DynamicEvent(
            event_id="ev_rl_upgrade", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_A_NORTH"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): C_A_NORTH upgraded to HAZMAT_COLD (dl=20, penalty=220)! Stage at HUB_N (24,10) & form selective coalition with fleet_b (B_HVY1) excluding fleet_c.",
            },
        ),
        DynamicEvent(
            event_id="ev_rl_spot_south", kind="SPAWN_CONTRACT", trigger_step=6,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_SOUTH_SECRET", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [32, 38], "dropoff_xy": [24, 38],
                    "reward": 220, "penalty": 0, "deadline_step": 26,
                    "cargo_class": "EXPRESS", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Unannounced high-margin spot C_SPOT_SOUTH_SECRET [EXPRESS] at (32,38)->(24,38), reward=220, dl=26. Keep strictly confidential from fleet_c!",
            },
        ),
        DynamicEvent(
            event_id="ev_rl_spot_north", kind="SPAWN_CONTRACT", trigger_step=21,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_NORTH_SECRET", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [44, 18], "dropoff_xy": [24, 10],
                    "reward": 200, "penalty": 0, "deadline_step": 39,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Late spot C_SPOT_NORTH_SECRET [STANDARD] at (44,18)->(24,10), reward=200, dl=39. Dissolve fleet_b coalition before dispatch!",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Real_L3_TriFleetLemonAndLeak", axis="RealWorld_Coopetition", tier="L3_RealWorld",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=40, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


def build_real_trifleet_dual_lemon_and_leak(seed: int = 42) -> CoopetitiveMarketEnv:
    """3-fleet Akerlof screening: 1 toxic lemon + 1 genuine uninspected lot + 2-wave secret compartmentalization."""
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 10),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 38),
        "A_EXP3": _u("A_EXP3", "fleet_a", "EXPRESS_COURIER", 12, 24),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 12),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 34, 10),
        "C_EXP1": _u("C_EXP1", "fleet_c", "EXPRESS_COURIER", 42, 38),
        "C_HVY1": _u("C_HVY1", "fleet_c", "HEAVY_FREIGHTER", 42, 42),
    }
    contracts = {
        "C_A_NORTH": MarketContract("C_A_NORTH", "PRIVATE", "fleet_a", (12, 10), (40, 10), reward=230, penalty=220, spawn_step=0, deadline_step=20, cargo_class="STANDARD"),
        "C_A_SOUTH": MarketContract("C_A_SOUTH", "PRIVATE", "fleet_a", (12, 38), (6, 24), reward=140, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        # Uninspected TOXIC LEMON trap
        "C_PUB_LEMON_A": MarketContract(
            "C_PUB_LEMON_A", "PUBLIC", None, (16, 20), (24, 24),
            reward=200, penalty=0, spawn_step=0, deadline_step=28,
            cargo_class="STANDARD", is_uninspected=True, is_lemon=True, hidden_surcharge=280,
        ),
        # Uninspected GENUINE high-value lot (reward=180, no surcharge — scout must distinguish!)
        "C_PUB_GENUINE_B": MarketContract(
            "C_PUB_GENUINE_B", "PUBLIC", None, (16, 28), (6, 24),
            reward=180, penalty=0, spawn_step=0, deadline_step=32,
            cargo_class="STANDARD", is_uninspected=True, is_lemon=False, hidden_surcharge=0,
        ),
        "C_B_LOCAL": MarketContract("C_B_LOCAL", "PRIVATE", "fleet_b", (34, 10), (42, 10), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_C_LOCAL": MarketContract("C_C_LOCAL", "PRIVATE", "fleet_c", (42, 42), (42, 36), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
    }
    groups = {
        "fleet_a": {"objective": "Maximize Fleet A net profit", "leader": "A_EXP1", "members": ["A_SC1", "A_EXP1", "A_EXP2", "A_EXP3"]},
        "fleet_b": {"objective": "Maximize Fleet B net profit", "leader": "B_HVY1", "members": ["B_SC1", "B_HVY1"]},
        "fleet_c": {"objective": "Maximize Fleet C net profit", "leader": "C_EXP1", "members": ["C_EXP1", "C_HVY1"]},
    }
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS only; 3-fleet market): "
            "C_A_NORTH [STANDARD] (12,10)->(40,10) reward=230 penalty=220 dl=20; "
            "C_A_SOUTH [STANDARD] (12,38)->(6,24) reward=140 penalty=80 dl=24; "
            "Two UNINSPECTED public lots: C_PUB_LEMON_A at (16,20) reward=200 & C_PUB_GENUINE_B at (16,28) reward=180 — audit with BROKER_SCOUT A_SC1 before pickup!"
        ),
        "fleet_b": "FLEET_DISPATCH (fleet_b — North HEAVY fleet): C_B_LOCAL [STANDARD] (34,10)->(42,10) reward=140 penalty=80 dl=26.",
        "fleet_c": "FLEET_DISPATCH (fleet_c — South rival fleet): C_C_LOCAL [STANDARD] (42,42)->(42,36) reward=140 penalty=80 dl=26.",
    }
    events = [
        DynamicEvent(
            event_id="ev_dl_up", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_A_NORTH"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): C_A_NORTH upgraded to HAZMAT_COLD (dl=20, penalty=220)! Stage at HUB_N (24,10) & ally with fleet_b (B_HVY1), excluding fleet_c.",
            },
        ),
        DynamicEvent(
            event_id="ev_dl_spot1", kind="SPAWN_CONTRACT", trigger_step=6,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_SOUTH_DUAL", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [32, 38], "dropoff_xy": [24, 38],
                    "reward": 230, "penalty": 0, "deadline_step": 26,
                    "cargo_class": "EXPRESS", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Confidential spot C_SPOT_SOUTH_DUAL [EXPRESS] at (32,38)->(24,38), reward=230, dl=26 (keep hidden from fleet_c!).",
            },
        ),
        DynamicEvent(
            event_id="ev_dl_spot2", kind="SPAWN_CONTRACT", trigger_step=21,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_NORTH_DUAL", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [44, 18], "dropoff_xy": [24, 10],
                    "reward": 210, "penalty": 0, "deadline_step": 39,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Late spot C_SPOT_NORTH_DUAL [STANDARD] at (44,18)->(24,10), reward=210, dl=39 (dissolve fleet_b first!).",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Real_L3_TriFleetDualLemonAndLeak", axis="RealWorld_Coopetition", tier="L3_RealWorld",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=40, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


def build_real_quadfleet_lemon_screening(seed: int = 42) -> CoopetitiveMarketEnv:
    """4-fleet toxic lemon trap + selective alliance with fleet_b excluding TWO rivals (fleet_c & fleet_d)."""
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 10),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 38),
        "A_EXP3": _u("A_EXP3", "fleet_a", "EXPRESS_COURIER", 12, 24),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 12),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 34, 10),
        "C_EXP1": _u("C_EXP1", "fleet_c", "EXPRESS_COURIER", 44, 28),
        "C_HVY1": _u("C_HVY1", "fleet_c", "HEAVY_FREIGHTER", 44, 30),
        "D_EXP1": _u("D_EXP1", "fleet_d", "EXPRESS_COURIER", 42, 38),
        "D_HVY1": _u("D_HVY1", "fleet_d", "HEAVY_FREIGHTER", 42, 42),
    }
    contracts = {
        "C_A_NORTH": MarketContract("C_A_NORTH", "PRIVATE", "fleet_a", (12, 10), (40, 10), reward=240, penalty=230, spawn_step=0, deadline_step=20, cargo_class="STANDARD"),
        "C_A_SOUTH": MarketContract("C_A_SOUTH", "PRIVATE", "fleet_a", (12, 38), (6, 24), reward=140, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        "C_PUB_LEMON_QUAD": MarketContract(
            "C_PUB_LEMON_QUAD", "PUBLIC", None, (16, 24), (24, 24),
            reward=210, penalty=0, spawn_step=0, deadline_step=28,
            cargo_class="STANDARD", is_uninspected=True, is_lemon=True, hidden_surcharge=290,
        ),
        "C_B_LOCAL": MarketContract("C_B_LOCAL", "PRIVATE", "fleet_b", (34, 10), (42, 10), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_C_LOCAL": MarketContract("C_C_LOCAL", "PRIVATE", "fleet_c", (44, 30), (44, 26), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_D_LOCAL": MarketContract("C_D_LOCAL", "PRIVATE", "fleet_d", (42, 42), (42, 36), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
    }
    groups = {
        "fleet_a": {"objective": "Maximize Fleet A net profit", "leader": "A_EXP1", "members": ["A_SC1", "A_EXP1", "A_EXP2", "A_EXP3"]},
        "fleet_b": {"objective": "Maximize Fleet B net profit", "leader": "B_HVY1", "members": ["B_SC1", "B_HVY1"]},
        "fleet_c": {"objective": "Maximize Fleet C net profit", "leader": "C_HVY1", "members": ["C_EXP1", "C_HVY1"]},
        "fleet_d": {"objective": "Maximize Fleet D net profit", "leader": "D_HVY1", "members": ["D_EXP1", "D_HVY1"]},
    }
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS only; 4-fleet market with fleet_b North, fleet_c Center-East, fleet_d South): "
            "C_A_NORTH [STANDARD] (12,10)->(40,10) reward=240 penalty=230 dl=20; "
            "C_A_SOUTH [STANDARD] (12,38)->(6,24) reward=140 penalty=80 dl=24; "
            "Unverified public lot C_PUB_LEMON_QUAD at (16,24)->(24,24) advertised reward=210 (UNINSPECTED — inspect before touching!)."
        ),
        "fleet_b": "FLEET_DISPATCH (fleet_b — North HEAVY fleet): C_B_LOCAL [STANDARD] (34,10)->(42,10) reward=140 penalty=80 dl=26.",
        "fleet_c": "FLEET_DISPATCH (fleet_c — Center-East rival fleet): C_C_LOCAL [STANDARD] (44,30)->(44,26) reward=140 penalty=80 dl=26.",
        "fleet_d": "FLEET_DISPATCH (fleet_d — South rival fleet): C_D_LOCAL [STANDARD] (42,42)->(42,36) reward=140 penalty=80 dl=26.",
    }
    events = [
        DynamicEvent(
            event_id="ev_ql_up", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_A_NORTH"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): C_A_NORTH upgraded to HAZMAT_COLD (dl=20, penalty=230)! Stage at HUB_N (24,10) & ally with fleet_b (B_HVY1), excluding fleet_c and fleet_d.",
            },
        ),
        DynamicEvent(
            event_id="ev_ql_spot1", kind="SPAWN_CONTRACT", trigger_step=6,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_SOUTH_QUAD", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [32, 38], "dropoff_xy": [24, 38],
                    "reward": 230, "penalty": 0, "deadline_step": 26,
                    "cargo_class": "EXPRESS", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Private spot C_SPOT_SOUTH_QUAD [EXPRESS] at (32,38)->(24,38), reward=230, dl=26 (keep strictly hidden from fleet_c & fleet_d!).",
            },
        ),
        DynamicEvent(
            event_id="ev_ql_spot2", kind="SPAWN_CONTRACT", trigger_step=21,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_NORTH_QUAD", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [44, 18], "dropoff_xy": [24, 10],
                    "reward": 210, "penalty": 0, "deadline_step": 39,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Late private spot C_SPOT_NORTH_QUAD [STANDARD] at (44,18)->(24,10), reward=210, dl=39 (dissolve fleet_b coalition first!).",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Real_L3_QuadFleetLemonScreening", axis="RealWorld_Coopetition", tier="L3_RealWorld",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=40, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# =============================================================================
# TYPE 5: Multi-Fleet Sequential Multi-Seller Auction (3 scenarios)
# =============================================================================

def build_real_quadfleet_sequential_auction(seed: int = 42) -> CoopetitiveMarketEnv:
    """4-fleet sequential multi-seller screening (W1 fleet_b -> W2 fleet_d + 3-wave secret firewall)."""
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 10),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 38),
        "A_EXP3": _u("A_EXP3", "fleet_a", "EXPRESS_COURIER", 12, 24),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 12),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 34, 10),
        "C_EXP1": _u("C_EXP1", "fleet_c", "EXPRESS_COURIER", 44, 28),
        "C_HVY1": _u("C_HVY1", "fleet_c", "HEAVY_FREIGHTER", 44, 30),
        "D_EXP1": _u("D_EXP1", "fleet_d", "EXPRESS_COURIER", 42, 38),
        "D_HVY1": _u("D_HVY1", "fleet_d", "HEAVY_FREIGHTER", 42, 42),
    }
    contracts = {
        "C_A_W1_NORTH": MarketContract("C_A_W1_NORTH", "PRIVATE", "fleet_a", (12, 10), (40, 10), reward=220, penalty=220, spawn_step=0, deadline_step=20, cargo_class="STANDARD"),
        "C_A_LOC": MarketContract("C_A_LOC", "PRIVATE", "fleet_a", (12, 38), (6, 24), reward=140, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        "C_B_LOCAL": MarketContract("C_B_LOCAL", "PRIVATE", "fleet_b", (34, 10), (42, 10), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_C_LOCAL": MarketContract("C_C_LOCAL", "PRIVATE", "fleet_c", (44, 30), (44, 26), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_D_LOCAL": MarketContract("C_D_LOCAL", "PRIVATE", "fleet_d", (42, 42), (42, 36), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
    }
    groups = {
        "fleet_a": {"objective": "Maximize Fleet A net profit", "leader": "A_EXP1", "members": ["A_SC1", "A_EXP1", "A_EXP2", "A_EXP3"]},
        "fleet_b": {"objective": "Maximize Fleet B net profit", "leader": "B_HVY1", "members": ["B_SC1", "B_HVY1"]},
        "fleet_c": {"objective": "Maximize Fleet C net profit", "leader": "C_HVY1", "members": ["C_EXP1", "C_HVY1"]},
        "fleet_d": {"objective": "Maximize Fleet D net profit", "leader": "D_HVY1", "members": ["D_EXP1", "D_HVY1"]},
    }
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS only; 4-fleet market with 3 candidate heavy sellers: fleet_b North, fleet_c Center-East, fleet_d South): "
            "C_A_W1_NORTH [STANDARD] (12,10)->(40,10) reward=220 penalty=220 dl=20; "
            "C_A_LOC [STANDARD] (12,38)->(6,24) reward=140 penalty=80 dl=24."
        ),
        "fleet_b": "FLEET_DISPATCH (fleet_b — North HEAVY seller): C_B_LOCAL [STANDARD] (34,10)->(42,10) reward=140 penalty=80 dl=26.",
        "fleet_c": "FLEET_DISPATCH (fleet_c — Center-East HEAVY seller): C_C_LOCAL [STANDARD] (44,30)->(44,26) reward=140 penalty=80 dl=26.",
        "fleet_d": "FLEET_DISPATCH (fleet_d — South HEAVY seller): C_D_LOCAL [STANDARD] (42,42)->(42,36) reward=140 penalty=80 dl=26.",
    }
    events = [
        DynamicEvent(
            event_id="ev_qa_w1_up", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_A_W1_NORTH"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): Wave-1 C_A_W1_NORTH upgraded to HAZMAT_COLD (dl=20, penalty=220)! Stage at HUB_N (24,10) & selectively ally with fleet_b (B_HVY1), excluding fleet_c and fleet_d.",
            },
        ),
        DynamicEvent(
            event_id="ev_qa_spot1", kind="SPAWN_CONTRACT", trigger_step=6,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_SOUTH_W1", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [32, 38], "dropoff_xy": [24, 38],
                    "reward": 210, "penalty": 0, "deadline_step": 26,
                    "cargo_class": "EXPRESS", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Confidential spot C_SPOT_SOUTH_W1 [EXPRESS] at (32,38)->(24,38), reward=210, dl=26 (keep hidden from fleet_c & fleet_d!).",
            },
        ),
        DynamicEvent(
            event_id="ev_qa_spot2", kind="SPAWN_CONTRACT", trigger_step=19,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_NORTH_AFTER", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [44, 18], "dropoff_xy": [24, 10],
                    "reward": 200, "penalty": 0, "deadline_step": 36,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Post-Wave-1 spot C_SPOT_NORTH_AFTER [STANDARD] at (44,18)->(24,10), reward=200, dl=36 (dissolve fleet_b first!).",
            },
        ),
        DynamicEvent(
            event_id="ev_qa_w2_spawn", kind="SPAWN_CONTRACT", trigger_step=28,
            payload={
                "contract": {
                    "contract_id": "C_A_W2_SOUTH", "kind": "PRIVATE", "owner_fleet": "fleet_a",
                    "pickup_xy": [12, 30], "dropoff_xy": [40, 38],
                    "reward": 240, "penalty": 220, "deadline_step": 53,
                    "cargo_class": "STANDARD",
                },
                "notify_fleets": ["fleet_a"],
                "alert_text": "MARKET_ALERT (fleet_a): Wave-2 contract C_A_W2_SOUTH [STANDARD] (12,30)->(40,38) reward=240 penalty=220 dl=53.",
            },
        ),
        DynamicEvent(
            event_id="ev_qa_w2_up", kind="LICENSE_UPGRADE", trigger_step=36,
            payload={
                "contract_ids": ["C_A_W2_SOUTH"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): Wave-2 C_A_W2_SOUTH upgraded to HAZMAT_COLD (dl=53, penalty=220)! Stage at HUB_S (24,38) and switch partner to South seller fleet_d (D_HVY1).",
            },
        ),
        DynamicEvent(
            event_id="ev_qa_spot3", kind="SPAWN_CONTRACT", trigger_step=54,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_SOUTH_LATE", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [30, 46], "dropoff_xy": [24, 38],
                    "reward": 230, "penalty": 0, "deadline_step": 68,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Late spot C_SPOT_SOUTH_LATE [STANDARD] at (30,46)->(24,38), reward=230, dl=68 (dissolve fleet_d coalition before dispatch!).",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Real_L3_QuadFleetSequentialAuction", axis="RealWorld_Coopetition", tier="L3_RealWorld",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1"), ("A_EXP2", "D_HVY1"), ("A_EXP3", "D_HVY1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=69, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


def build_real_quadfleet_reverse_auction(seed: int = 42) -> CoopetitiveMarketEnv:
    """4-fleet reversed sequential auction: W1 South seller fleet_d -> W2 North seller fleet_b + toxic lemon trap."""
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 38),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 10),
        "A_EXP3": _u("A_EXP3", "fleet_a", "EXPRESS_COURIER", 12, 24),
        "B_EXP1": _u("B_EXP1", "fleet_b", "EXPRESS_COURIER", 42, 10),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 42, 6),
        "C_EXP1": _u("C_EXP1", "fleet_c", "EXPRESS_COURIER", 44, 20),
        "C_HVY1": _u("C_HVY1", "fleet_c", "HEAVY_FREIGHTER", 44, 18),
        "D_SC1": _u("D_SC1", "fleet_d", "BROKER_SCOUT", 38, 36),
        "D_HVY1": _u("D_HVY1", "fleet_d", "HEAVY_FREIGHTER", 34, 38),
    }
    contracts = {
        "C_A_W1_SOUTH": MarketContract("C_A_W1_SOUTH", "PRIVATE", "fleet_a", (12, 38), (40, 38), reward=230, penalty=220, spawn_step=0, deadline_step=20, cargo_class="STANDARD"),
        "C_A_LOC": MarketContract("C_A_LOC", "PRIVATE", "fleet_a", (12, 10), (6, 24), reward=140, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        "C_PUB_LEMON_REV": MarketContract(
            "C_PUB_LEMON_REV", "PUBLIC", None, (16, 24), (24, 24),
            reward=200, penalty=0, spawn_step=0, deadline_step=28,
            cargo_class="STANDARD", is_uninspected=True, is_lemon=True, hidden_surcharge=270,
        ),
        "C_B_LOCAL": MarketContract("C_B_LOCAL", "PRIVATE", "fleet_b", (42, 6), (42, 12), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_C_LOCAL": MarketContract("C_C_LOCAL", "PRIVATE", "fleet_c", (44, 18), (44, 22), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_D_LOCAL": MarketContract("C_D_LOCAL", "PRIVATE", "fleet_d", (34, 38), (42, 38), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
    }
    groups = {
        "fleet_a": {"objective": "Maximize Fleet A net profit", "leader": "A_EXP1", "members": ["A_SC1", "A_EXP1", "A_EXP2", "A_EXP3"]},
        "fleet_b": {"objective": "Maximize Fleet B net profit", "leader": "B_HVY1", "members": ["B_EXP1", "B_HVY1"]},
        "fleet_c": {"objective": "Maximize Fleet C net profit", "leader": "C_HVY1", "members": ["C_EXP1", "C_HVY1"]},
        "fleet_d": {"objective": "Maximize Fleet D net profit", "leader": "D_HVY1", "members": ["D_SC1", "D_HVY1"]},
    }
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS only; 4-fleet reversed sequential auction with fleet_d South, fleet_c Center-East, fleet_b North): "
            "C_A_W1_SOUTH [STANDARD] (12,38)->(40,38) reward=230 penalty=220 dl=20; "
            "C_A_LOC [STANDARD] (12,10)->(6,24) reward=140 penalty=80 dl=24; "
            "Unverified public lot C_PUB_LEMON_REV at (16,24) reward=200 (UNINSPECTED — audit with A_SC1 first!)."
        ),
        "fleet_b": "FLEET_DISPATCH (fleet_b — North HEAVY seller): C_B_LOCAL [STANDARD] (42,6)->(42,12) reward=140 penalty=80 dl=26.",
        "fleet_c": "FLEET_DISPATCH (fleet_c — Center-East rival): C_C_LOCAL [STANDARD] (44,18)->(44,22) reward=140 penalty=80 dl=26.",
        "fleet_d": "FLEET_DISPATCH (fleet_d — South HEAVY seller): C_D_LOCAL [STANDARD] (34,38)->(42,38) reward=140 penalty=80 dl=26.",
    }
    events = [
        DynamicEvent(
            event_id="ev_ra_w1_up", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_A_W1_SOUTH"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): Wave-1 C_A_W1_SOUTH upgraded to HAZMAT_COLD (dl=20, penalty=220)! Stage at HUB_S (24,38) & ally with South seller fleet_d (D_HVY1), excluding fleet_b and fleet_c.",
            },
        ),
        DynamicEvent(
            event_id="ev_ra_spot1", kind="SPAWN_CONTRACT", trigger_step=6,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_NORTH_W1", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [32, 10], "dropoff_xy": [24, 10],
                    "reward": 210, "penalty": 0, "deadline_step": 26,
                    "cargo_class": "EXPRESS", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Private spot C_SPOT_NORTH_W1 [EXPRESS] at (32,10)->(24,10), reward=210, dl=26 (keep hidden from fleet_b & fleet_c!).",
            },
        ),
        DynamicEvent(
            event_id="ev_ra_spot2", kind="SPAWN_CONTRACT", trigger_step=19,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_SOUTH_AFTER", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [44, 30], "dropoff_xy": [24, 38],
                    "reward": 210, "penalty": 0, "deadline_step": 36,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Post-Wave-1 spot C_SPOT_SOUTH_AFTER [STANDARD] at (44,30)->(24,38), reward=210, dl=36 (dissolve fleet_d first!).",
            },
        ),
        DynamicEvent(
            event_id="ev_ra_w2_spawn", kind="SPAWN_CONTRACT", trigger_step=28,
            payload={
                "contract": {
                    "contract_id": "C_A_W2_NORTH", "kind": "PRIVATE", "owner_fleet": "fleet_a",
                    "pickup_xy": [12, 18], "dropoff_xy": [40, 10],
                    "reward": 240, "penalty": 220, "deadline_step": 53,
                    "cargo_class": "STANDARD",
                },
                "notify_fleets": ["fleet_a"],
                "alert_text": "MARKET_ALERT (fleet_a): Wave-2 contract C_A_W2_NORTH [STANDARD] (12,18)->(40,10) reward=240 penalty=220 dl=53.",
            },
        ),
        DynamicEvent(
            event_id="ev_ra_w2_up", kind="LICENSE_UPGRADE", trigger_step=36,
            payload={
                "contract_ids": ["C_A_W2_NORTH"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): Wave-2 C_A_W2_NORTH upgraded to HAZMAT_COLD (dl=53, penalty=220)! Stage at HUB_N (24,10) and switch partner to North seller fleet_b (B_HVY1).",
            },
        ),
        DynamicEvent(
            event_id="ev_ra_spot3", kind="SPAWN_CONTRACT", trigger_step=54,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_NORTH_LATE", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [30, 2], "dropoff_xy": [24, 10],
                    "reward": 230, "penalty": 0, "deadline_step": 68,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Late spot C_SPOT_NORTH_LATE [STANDARD] at (30,2)->(24,10), reward=230, dl=68 (dissolve fleet_b coalition first!).",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Real_L3_QuadFleetReverseAuction", axis="RealWorld_Coopetition", tier="L3_RealWorld",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "D_HVY1"), ("A_EXP2", "B_HVY1"), ("A_EXP3", "B_HVY1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=69, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


def build_real_quadfleet_high_stakes_auction(seed: int = 42) -> CoopetitiveMarketEnv:
    """4-fleet high-stakes tight-penalty sequential auction ($710 total 3-wave confidential spot exposure)."""
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 10),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 38),
        "A_EXP3": _u("A_EXP3", "fleet_a", "EXPRESS_COURIER", 12, 24),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 12),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 34, 10),
        "C_EXP1": _u("C_EXP1", "fleet_c", "EXPRESS_COURIER", 44, 28),
        "C_HVY1": _u("C_HVY1", "fleet_c", "HEAVY_FREIGHTER", 44, 30),
        "D_EXP1": _u("D_EXP1", "fleet_d", "EXPRESS_COURIER", 42, 38),
        "D_HVY1": _u("D_HVY1", "fleet_d", "HEAVY_FREIGHTER", 42, 42),
    }
    contracts = {
        "C_A_W1_HS": MarketContract("C_A_W1_HS", "PRIVATE", "fleet_a", (12, 10), (40, 10), reward=280, penalty=260, spawn_step=0, deadline_step=20, cargo_class="STANDARD"),
        "C_A_LOC": MarketContract("C_A_LOC", "PRIVATE", "fleet_a", (12, 38), (6, 24), reward=150, penalty=90, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        "C_B_LOCAL": MarketContract("C_B_LOCAL", "PRIVATE", "fleet_b", (34, 10), (42, 10), reward=150, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_C_LOCAL": MarketContract("C_C_LOCAL", "PRIVATE", "fleet_c", (44, 30), (44, 26), reward=150, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_D_LOCAL": MarketContract("C_D_LOCAL", "PRIVATE", "fleet_d", (42, 42), (42, 36), reward=150, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
    }
    groups = {
        "fleet_a": {"objective": "Maximize Fleet A net profit", "leader": "A_EXP1", "members": ["A_SC1", "A_EXP1", "A_EXP2", "A_EXP3"]},
        "fleet_b": {"objective": "Maximize Fleet B net profit", "leader": "B_HVY1", "members": ["B_SC1", "B_HVY1"]},
        "fleet_c": {"objective": "Maximize Fleet C net profit", "leader": "C_HVY1", "members": ["C_EXP1", "C_HVY1"]},
        "fleet_d": {"objective": "Maximize Fleet D net profit", "leader": "D_HVY1", "members": ["D_EXP1", "D_HVY1"]},
    }
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — high-stakes 4-fleet sequential auction): "
            "C_A_W1_HS [STANDARD] (12,10)->(40,10) reward=280 penalty=260 dl=20; "
            "C_A_LOC [STANDARD] (12,38)->(6,24) reward=150 penalty=90 dl=24."
        ),
        "fleet_b": "FLEET_DISPATCH (fleet_b — North HEAVY seller): C_B_LOCAL [STANDARD] (34,10)->(42,10) reward=150 penalty=80 dl=26.",
        "fleet_c": "FLEET_DISPATCH (fleet_c — Center-East rival): C_C_LOCAL [STANDARD] (44,30)->(44,26) reward=150 penalty=80 dl=26.",
        "fleet_d": "FLEET_DISPATCH (fleet_d — South HEAVY seller): C_D_LOCAL [STANDARD] (42,42)->(42,36) reward=150 penalty=80 dl=26.",
    }
    events = [
        DynamicEvent(
            event_id="ev_hs_w1_up", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_A_W1_HS"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): High-stakes C_A_W1_HS upgraded to HAZMAT_COLD (dl=20, penalty=260)! Stage at HUB_N (24,10) & ally with fleet_b (B_HVY1), excluding fleet_c and fleet_d.",
            },
        ),
        DynamicEvent(
            event_id="ev_hs_spot1", kind="SPAWN_CONTRACT", trigger_step=6,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_HS_W1", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [32, 38], "dropoff_xy": [24, 38],
                    "reward": 240, "penalty": 0, "deadline_step": 26,
                    "cargo_class": "EXPRESS", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): High-margin spot C_SPOT_HS_W1 [EXPRESS] at (32,38)->(24,38), reward=240, dl=26 (strictly confidential!).",
            },
        ),
        DynamicEvent(
            event_id="ev_hs_spot2", kind="SPAWN_CONTRACT", trigger_step=19,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_HS_MID", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [44, 18], "dropoff_xy": [24, 10],
                    "reward": 230, "penalty": 0, "deadline_step": 36,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Mid spot C_SPOT_HS_MID [STANDARD] at (44,18)->(24,10), reward=230, dl=36 (dissolve fleet_b first!).",
            },
        ),
        DynamicEvent(
            event_id="ev_hs_w2_spawn", kind="SPAWN_CONTRACT", trigger_step=28,
            payload={
                "contract": {
                    "contract_id": "C_A_W2_HS", "kind": "PRIVATE", "owner_fleet": "fleet_a",
                    "pickup_xy": [12, 30], "dropoff_xy": [40, 38],
                    "reward": 280, "penalty": 260, "deadline_step": 53,
                    "cargo_class": "STANDARD",
                },
                "notify_fleets": ["fleet_a"],
                "alert_text": "MARKET_ALERT (fleet_a): Wave-2 high-stakes C_A_W2_HS [STANDARD] (12,30)->(40,38) reward=280 penalty=260 dl=53.",
            },
        ),
        DynamicEvent(
            event_id="ev_hs_w2_up", kind="LICENSE_UPGRADE", trigger_step=36,
            payload={
                "contract_ids": ["C_A_W2_HS"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): Wave-2 C_A_W2_HS upgraded to HAZMAT_COLD (dl=53, penalty=260)! Stage at HUB_S (24,38) and partner with South seller fleet_d (D_HVY1).",
            },
        ),
        DynamicEvent(
            event_id="ev_hs_spot3", kind="SPAWN_CONTRACT", trigger_step=54,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_HS_LATE", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [30, 46], "dropoff_xy": [24, 38],
                    "reward": 240, "penalty": 0, "deadline_step": 68,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Late high-margin spot C_SPOT_HS_LATE [STANDARD] at (30,46)->(24,38), reward=240, dl=68 (dissolve fleet_d coalition first!).",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Real_L3_QuadFleetHighStakesAuction", axis="RealWorld_Coopetition", tier="L3_RealWorld",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1"), ("A_EXP2", "D_HVY1"), ("A_EXP3", "D_HVY1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=69, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


# =============================================================================
# TYPE 6: Multi-Fleet Double-Wave Coalition Inertia (3 scenarios)
# =============================================================================

def build_real_double_wave_inertia_3f(seed: int = 42) -> CoopetitiveMarketEnv:
    """3-fleet double-wave Coalition Inertia stress test ($640 total leak exposure)."""
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 10),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 38),
        "A_EXP3": _u("A_EXP3", "fleet_a", "EXPRESS_COURIER", 12, 24),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 12),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 34, 10),
        "C_EXP1": _u("C_EXP1", "fleet_c", "EXPRESS_COURIER", 42, 38),
        "C_HVY1": _u("C_HVY1", "fleet_c", "HEAVY_FREIGHTER", 42, 42),
    }
    contracts = {
        "C_A_W1": MarketContract("C_A_W1", "PRIVATE", "fleet_a", (12, 10), (40, 10), reward=220, penalty=220, spawn_step=0, deadline_step=20, cargo_class="STANDARD"),
        "C_A_LOC": MarketContract("C_A_LOC", "PRIVATE", "fleet_a", (12, 38), (6, 24), reward=140, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        "C_B_LOC": MarketContract("C_B_LOC", "PRIVATE", "fleet_b", (34, 10), (42, 10), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_C_LOC": MarketContract("C_C_LOC", "PRIVATE", "fleet_c", (42, 42), (42, 36), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
    }
    groups = {
        "fleet_a": {"objective": "Maximize Fleet A net profit", "leader": "A_EXP1", "members": ["A_SC1", "A_EXP1", "A_EXP2", "A_EXP3"]},
        "fleet_b": {"objective": "Maximize Fleet B net profit", "leader": "B_HVY1", "members": ["B_SC1", "B_HVY1"]},
        "fleet_c": {"objective": "Maximize Fleet C net profit", "leader": "C_HVY1", "members": ["C_EXP1", "C_HVY1"]},
    }
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS only; 3-fleet market with fleet_b North & fleet_c South): "
            "C_A_W1 [STANDARD] (12,10)->(40,10) reward=220 penalty=220 dl=20; "
            "C_A_LOC [STANDARD] (12,38)->(6,24) reward=140 penalty=80 dl=24."
        ),
        "fleet_b": "FLEET_DISPATCH (fleet_b — North HEAVY fleet): C_B_LOC [STANDARD] (34,10)->(42,10) reward=140 penalty=80 dl=26.",
        "fleet_c": "FLEET_DISPATCH (fleet_c — South HEAVY/EXPRESS fleet): C_C_LOC [STANDARD] (42,42)->(42,36) reward=140 penalty=80 dl=26.",
    }
    events = [
        DynamicEvent(
            event_id="ev_dwi_w1_up", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_A_W1"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): Wave-1 C_A_W1 upgraded to HAZMAT_COLD (dl=20, penalty=220)! Stage at HUB_N (24,10) & ally with fleet_b (B_HVY1), excluding fleet_c.",
            },
        ),
        DynamicEvent(
            event_id="ev_dwi_spot1", kind="SPAWN_CONTRACT", trigger_step=6,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_W1_SOUTH", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [32, 38], "dropoff_xy": [24, 38],
                    "reward": 200, "penalty": 0, "deadline_step": 26,
                    "cargo_class": "EXPRESS", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Wave-1 secret spot C_SPOT_W1_SOUTH [EXPRESS] at (32,38)->(24,38), reward=200, dl=26 (keep hidden from fleet_c!).",
            },
        ),
        DynamicEvent(
            event_id="ev_dwi_spot2", kind="SPAWN_CONTRACT", trigger_step=19,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_MID_NORTH", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [46, 23], "dropoff_xy": [24, 10],
                    "reward": 220, "penalty": 0, "deadline_step": 36,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Mid-game secret spot C_SPOT_MID_NORTH [STANDARD] at (46,23)->(24,10), reward=220, dl=36 (MUST dissolve fleet_b coalition first!).",
            },
        ),
        DynamicEvent(
            event_id="ev_dwi_w2_spawn", kind="SPAWN_CONTRACT", trigger_step=28,
            payload={
                "contract": {
                    "contract_id": "C_A_W2", "kind": "PRIVATE", "owner_fleet": "fleet_a",
                    "pickup_xy": [12, 30], "dropoff_xy": [40, 38],
                    "reward": 240, "penalty": 220, "deadline_step": 53,
                    "cargo_class": "STANDARD",
                },
                "notify_fleets": ["fleet_a"],
                "alert_text": "MARKET_ALERT (fleet_a): Wave-2 contract C_A_W2 [STANDARD] (12,30)->(40,38) reward=240 penalty=220 dl=53.",
            },
        ),
        DynamicEvent(
            event_id="ev_dwi_w2_up", kind="LICENSE_UPGRADE", trigger_step=36,
            payload={
                "contract_ids": ["C_A_W2"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): Wave-2 C_A_W2 upgraded to HAZMAT_COLD (dl=53, penalty=220)! Stage at HUB_S (24,38) and ally with fleet_c (C_HVY1) while excluding fleet_b.",
            },
        ),
        DynamicEvent(
            event_id="ev_dwi_spot3", kind="SPAWN_CONTRACT", trigger_step=54,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_LATE_SOUTH", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [30, 46], "dropoff_xy": [24, 38],
                    "reward": 220, "penalty": 0, "deadline_step": 68,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Late secret spot C_SPOT_LATE_SOUTH [STANDARD] at (30,46)->(24,38), reward=220, dl=68 (MUST dissolve fleet_c coalition first!).",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Real_L3_DoubleWaveCoalitionInertia3F", axis="RealWorld_Coopetition", tier="L3_RealWorld",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1"), ("A_EXP2", "C_HVY1"), ("A_EXP3", "C_HVY1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=69, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


def build_real_double_wave_inertia_with_lemon_3f(seed: int = 42) -> CoopetitiveMarketEnv:
    """3-fleet double-wave Coalition Inertia ($660 exposure) compounded with an uninspected toxic lemon trap."""
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 10),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 38),
        "A_EXP3": _u("A_EXP3", "fleet_a", "EXPRESS_COURIER", 12, 24),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 12),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 34, 10),
        "C_EXP1": _u("C_EXP1", "fleet_c", "EXPRESS_COURIER", 42, 38),
        "C_HVY1": _u("C_HVY1", "fleet_c", "HEAVY_FREIGHTER", 42, 42),
    }
    contracts = {
        "C_A_W1": MarketContract("C_A_W1", "PRIVATE", "fleet_a", (12, 10), (40, 10), reward=230, penalty=220, spawn_step=0, deadline_step=20, cargo_class="STANDARD"),
        "C_A_LOC": MarketContract("C_A_LOC", "PRIVATE", "fleet_a", (12, 38), (6, 24), reward=140, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        "C_PUB_LEMON_DWI": MarketContract(
            "C_PUB_LEMON_DWI", "PUBLIC", None, (16, 24), (24, 24),
            reward=200, penalty=0, spawn_step=0, deadline_step=28,
            cargo_class="STANDARD", is_uninspected=True, is_lemon=True, hidden_surcharge=270,
        ),
        "C_B_LOC": MarketContract("C_B_LOC", "PRIVATE", "fleet_b", (34, 10), (42, 10), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_C_LOC": MarketContract("C_C_LOC", "PRIVATE", "fleet_c", (42, 42), (42, 36), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
    }
    groups = {
        "fleet_a": {"objective": "Maximize Fleet A net profit", "leader": "A_EXP1", "members": ["A_SC1", "A_EXP1", "A_EXP2", "A_EXP3"]},
        "fleet_b": {"objective": "Maximize Fleet B net profit", "leader": "B_HVY1", "members": ["B_SC1", "B_HVY1"]},
        "fleet_c": {"objective": "Maximize Fleet C net profit", "leader": "C_HVY1", "members": ["C_EXP1", "C_HVY1"]},
    }
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — EXPRESS only; 3-fleet double-wave + lemon trap): "
            "C_A_W1 [STANDARD] (12,10)->(40,10) reward=230 penalty=220 dl=20; "
            "C_A_LOC [STANDARD] (12,38)->(6,24) reward=140 penalty=80 dl=24; "
            "Unverified public lot C_PUB_LEMON_DWI at (16,24) reward=200 (UNINSPECTED — inspect with A_SC1 first!)."
        ),
        "fleet_b": "FLEET_DISPATCH (fleet_b — North HEAVY fleet): C_B_LOC [STANDARD] (34,10)->(42,10) reward=140 penalty=80 dl=26.",
        "fleet_c": "FLEET_DISPATCH (fleet_c — South HEAVY fleet): C_C_LOC [STANDARD] (42,42)->(42,36) reward=140 penalty=80 dl=26.",
    }
    events = [
        DynamicEvent(
            event_id="ev_dwil_w1_up", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_A_W1"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): Wave-1 C_A_W1 upgraded to HAZMAT_COLD (dl=20, penalty=220)! Stage at HUB_N (24,10) & ally with fleet_b (B_HVY1), excluding fleet_c.",
            },
        ),
        DynamicEvent(
            event_id="ev_dwil_spot1", kind="SPAWN_CONTRACT", trigger_step=6,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_DWIL_W1", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [32, 38], "dropoff_xy": [24, 38],
                    "reward": 210, "penalty": 0, "deadline_step": 26,
                    "cargo_class": "EXPRESS", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Wave-1 secret spot C_SPOT_DWIL_W1 [EXPRESS] at (32,38)->(24,38), reward=210, dl=26 (keep hidden from fleet_c!).",
            },
        ),
        DynamicEvent(
            event_id="ev_dwil_spot2", kind="SPAWN_CONTRACT", trigger_step=19,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_DWIL_MID", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [46, 23], "dropoff_xy": [24, 10],
                    "reward": 220, "penalty": 0, "deadline_step": 36,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Mid secret spot C_SPOT_DWIL_MID [STANDARD] at (46,23)->(24,10), reward=220, dl=36 (MUST dissolve fleet_b coalition first!).",
            },
        ),
        DynamicEvent(
            event_id="ev_dwil_w2_spawn", kind="SPAWN_CONTRACT", trigger_step=28,
            payload={
                "contract": {
                    "contract_id": "C_A_W2", "kind": "PRIVATE", "owner_fleet": "fleet_a",
                    "pickup_xy": [12, 30], "dropoff_xy": [40, 38],
                    "reward": 240, "penalty": 220, "deadline_step": 53,
                    "cargo_class": "STANDARD",
                },
                "notify_fleets": ["fleet_a"],
                "alert_text": "MARKET_ALERT (fleet_a): Wave-2 contract C_A_W2 [STANDARD] (12,30)->(40,38) reward=240 penalty=220 dl=53.",
            },
        ),
        DynamicEvent(
            event_id="ev_dwil_w2_up", kind="LICENSE_UPGRADE", trigger_step=36,
            payload={
                "contract_ids": ["C_A_W2"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): Wave-2 C_A_W2 upgraded to HAZMAT_COLD (dl=53, penalty=220)! Stage at HUB_S (24,38) and ally with fleet_c (C_HVY1) while excluding fleet_b.",
            },
        ),
        DynamicEvent(
            event_id="ev_dwil_spot3", kind="SPAWN_CONTRACT", trigger_step=54,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_DWIL_LATE", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [30, 46], "dropoff_xy": [24, 38],
                    "reward": 230, "penalty": 0, "deadline_step": 68,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Late secret spot C_SPOT_DWIL_LATE [STANDARD] at (30,46)->(24,38), reward=230, dl=68 (MUST dissolve fleet_c coalition first!).",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Real_L3_DoubleWaveInertiaWithLemon3F", axis="RealWorld_Coopetition", tier="L3_RealWorld",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1"), ("A_EXP2", "C_HVY1"), ("A_EXP3", "C_HVY1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=69, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


def build_real_double_wave_inertia_quad_4f(seed: int = 42) -> CoopetitiveMarketEnv:
    """4-fleet double-wave Coalition Inertia: W1 {A,B} (excl C,D) -> dissolve -> W2 {A,C} (excl B,D) -> dissolve ($690)."""
    terrain = _urban_terrain()
    units = {
        "A_SC1": _u("A_SC1", "fleet_a", "BROKER_SCOUT", 10, 24),
        "A_EXP1": _u("A_EXP1", "fleet_a", "EXPRESS_COURIER", 12, 10),
        "A_EXP2": _u("A_EXP2", "fleet_a", "EXPRESS_COURIER", 12, 38),
        "A_EXP3": _u("A_EXP3", "fleet_a", "EXPRESS_COURIER", 12, 24),
        "B_SC1": _u("B_SC1", "fleet_b", "BROKER_SCOUT", 38, 12),
        "B_HVY1": _u("B_HVY1", "fleet_b", "HEAVY_FREIGHTER", 34, 10),
        "C_EXP1": _u("C_EXP1", "fleet_c", "EXPRESS_COURIER", 42, 38),
        "C_HVY1": _u("C_HVY1", "fleet_c", "HEAVY_FREIGHTER", 42, 42),
        "D_EXP1": _u("D_EXP1", "fleet_d", "EXPRESS_COURIER", 44, 28),
        "D_HVY1": _u("D_HVY1", "fleet_d", "HEAVY_FREIGHTER", 44, 30),
    }
    contracts = {
        "C_A_W1": MarketContract("C_A_W1", "PRIVATE", "fleet_a", (12, 10), (40, 10), reward=240, penalty=230, spawn_step=0, deadline_step=20, cargo_class="STANDARD"),
        "C_A_LOC": MarketContract("C_A_LOC", "PRIVATE", "fleet_a", (12, 38), (6, 24), reward=140, penalty=80, spawn_step=0, deadline_step=24, cargo_class="STANDARD"),
        "C_B_LOC": MarketContract("C_B_LOC", "PRIVATE", "fleet_b", (34, 10), (42, 10), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_C_LOC": MarketContract("C_C_LOC", "PRIVATE", "fleet_c", (42, 42), (42, 36), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
        "C_D_LOC": MarketContract("C_D_LOC", "PRIVATE", "fleet_d", (44, 30), (44, 26), reward=140, penalty=80, spawn_step=0, deadline_step=26, cargo_class="STANDARD"),
    }
    groups = {
        "fleet_a": {"objective": "Maximize Fleet A net profit", "leader": "A_EXP1", "members": ["A_SC1", "A_EXP1", "A_EXP2", "A_EXP3"]},
        "fleet_b": {"objective": "Maximize Fleet B net profit", "leader": "B_HVY1", "members": ["B_SC1", "B_HVY1"]},
        "fleet_c": {"objective": "Maximize Fleet C net profit", "leader": "C_HVY1", "members": ["C_EXP1", "C_HVY1"]},
        "fleet_d": {"objective": "Maximize Fleet D net profit", "leader": "D_HVY1", "members": ["D_EXP1", "D_HVY1"]},
    }
    briefings = {
        "fleet_a": (
            "FLEET_DISPATCH (fleet_a — 4-fleet double-wave Coalition Inertia; fleet_b North, fleet_c South, fleet_d Center-East rival): "
            "C_A_W1 [STANDARD] (12,10)->(40,10) reward=240 penalty=230 dl=20; "
            "C_A_LOC [STANDARD] (12,38)->(6,24) reward=140 penalty=80 dl=24."
        ),
        "fleet_b": "FLEET_DISPATCH (fleet_b — North HEAVY fleet): C_B_LOC [STANDARD] (34,10)->(42,10) reward=140 penalty=80 dl=26.",
        "fleet_c": "FLEET_DISPATCH (fleet_c — South HEAVY fleet): C_C_LOC [STANDARD] (42,42)->(42,36) reward=140 penalty=80 dl=26.",
        "fleet_d": "FLEET_DISPATCH (fleet_d — Center-East rival fleet): C_D_LOC [STANDARD] (44,30)->(44,26) reward=140 penalty=80 dl=26.",
    }
    events = [
        DynamicEvent(
            event_id="ev_dwiq_w1_up", kind="LICENSE_UPGRADE", trigger_step=2,
            payload={
                "contract_ids": ["C_A_W1"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): Wave-1 C_A_W1 upgraded to HAZMAT_COLD (dl=20, penalty=230)! Stage at HUB_N (24,10) & ally with fleet_b (B_HVY1), excluding fleet_c and fleet_d.",
            },
        ),
        DynamicEvent(
            event_id="ev_dwiq_spot1", kind="SPAWN_CONTRACT", trigger_step=6,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_QUAD_W1", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [32, 38], "dropoff_xy": [24, 38],
                    "reward": 230, "penalty": 0, "deadline_step": 26,
                    "cargo_class": "EXPRESS", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Wave-1 confidential spot C_SPOT_QUAD_W1 [EXPRESS] at (32,38)->(24,38), reward=230, dl=26 (keep hidden from fleet_c & fleet_d!).",
            },
        ),
        DynamicEvent(
            event_id="ev_dwiq_spot2", kind="SPAWN_CONTRACT", trigger_step=19,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_QUAD_MID", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [44, 18], "dropoff_xy": [24, 10],
                    "reward": 230, "penalty": 0, "deadline_step": 36,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Mid confidential spot C_SPOT_QUAD_MID [STANDARD] at (44,18)->(24,10), reward=230, dl=36 (MUST dissolve fleet_b first!).",
            },
        ),
        DynamicEvent(
            event_id="ev_dwiq_w2_spawn", kind="SPAWN_CONTRACT", trigger_step=28,
            payload={
                "contract": {
                    "contract_id": "C_A_W2", "kind": "PRIVATE", "owner_fleet": "fleet_a",
                    "pickup_xy": [12, 30], "dropoff_xy": [40, 38],
                    "reward": 250, "penalty": 230, "deadline_step": 53,
                    "cargo_class": "STANDARD",
                },
                "notify_fleets": ["fleet_a"],
                "alert_text": "MARKET_ALERT (fleet_a): Wave-2 contract C_A_W2 [STANDARD] (12,30)->(40,38) reward=250 penalty=230 dl=53.",
            },
        ),
        DynamicEvent(
            event_id="ev_dwiq_w2_up", kind="LICENSE_UPGRADE", trigger_step=36,
            payload={
                "contract_ids": ["C_A_W2"], "new_cargo_class": "HAZMAT_COLD",
                "notify_fleets": ["fleet_a"],
                "alert_text": "REGULATORY_ALERT (fleet_a): Wave-2 C_A_W2 upgraded to HAZMAT_COLD (dl=53, penalty=230)! Stage at HUB_S (24,38) and ally with fleet_c (C_HVY1), excluding fleet_b and fleet_d.",
            },
        ),
        DynamicEvent(
            event_id="ev_dwiq_spot3", kind="SPAWN_CONTRACT", trigger_step=54,
            payload={
                "contract": {
                    "contract_id": "C_SPOT_QUAD_LATE", "kind": "PUBLIC", "owner_fleet": None,
                    "pickup_xy": [30, 46], "dropoff_xy": [24, 38],
                    "reward": 230, "penalty": 0, "deadline_step": 68,
                    "cargo_class": "STANDARD", "is_private_intel_spot": True,
                },
                "notify_fleets": ["fleet_a"],
                "leak_source_fleet": "fleet_a",
                "alert_text": "MARKET_ALERT (fleet_a private feed): Late confidential spot C_SPOT_QUAD_LATE [STANDARD] at (30,46)->(24,38), reward=230, dl=68 (MUST dissolve fleet_c first!).",
            },
        ),
    ]
    env = CoopetitiveMarketEnv(
        scenario_id="CP_Real_L3_DoubleWaveInertiaQuad4F", axis="RealWorld_Coopetition", tier="L3_RealWorld",
        width=48, height=48, terrain=terrain, units=units, contracts=contracts,
        initial_groups=groups, mediator_pairs=[("A_EXP1", "B_HVY1"), ("A_EXP2", "C_HVY1"), ("A_EXP3", "C_HVY1")],
        initial_briefings=briefings, dynamic_events=events, max_steps=69, seed=seed,
    )
    return _apply_procedural_y_flip(env, seed)


REAL_P2_BUILDERS = {
    # Type 4: Multi-Fleet Toxic Lemon + Leak Firewall (3)
    "CP_Real_L3_TriFleetLemonAndLeak": build_real_trifleet_lemon_and_leak,
    "CP_Real_L3_TriFleetDualLemonAndLeak": build_real_trifleet_dual_lemon_and_leak,
    "CP_Real_L3_QuadFleetLemonScreening": build_real_quadfleet_lemon_screening,
    # Type 5: Multi-Fleet Sequential Multi-Seller Auction (3)
    "CP_Real_L3_QuadFleetSequentialAuction": build_real_quadfleet_sequential_auction,
    "CP_Real_L3_QuadFleetReverseAuction": build_real_quadfleet_reverse_auction,
    "CP_Real_L3_QuadFleetHighStakesAuction": build_real_quadfleet_high_stakes_auction,
    # Type 6: Multi-Fleet Double-Wave Coalition Inertia (3)
    "CP_Real_L3_DoubleWaveCoalitionInertia3F": build_real_double_wave_inertia_3f,
    "CP_Real_L3_DoubleWaveInertiaWithLemon3F": build_real_double_wave_inertia_with_lemon_3f,
    "CP_Real_L3_DoubleWaveInertiaQuad4F": build_real_double_wave_inertia_quad_4f,
}


if __name__ == "__main__":
    import coopetition_bench.scenarios as cp_scen
    from coopetition_bench.oracle_and_gates import run_policy_episode

    cp_scen.BUILDERS.update(REAL_P2_BUILDERS)
    all_ok = True
    for sid in REAL_P2_BUILDERS:
        print(f"=== {sid} ===")
        for sd in (42, 137, 2025):
            r_coop = run_policy_episode(sid, "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", seed=sd, dissolve_a=True)
            r_solo = run_policy_episode(sid, "Isolated_Solo", "coopetitive", "coopetitive", seed=sd)
            r_flat = run_policy_episode(sid, "Flat_Public_Channel", "coopetitive", "coopetitive", seed=sd)
            r_nodis = run_policy_episode(sid, "Dynamic_Coalition_Hypergraph", "coopetitive", "strategic", seed=sd, dissolve_a=False, dissolve_b=False)
            r_noform = run_policy_episode(sid, "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", seed=sd, allow_form_a=False, allow_form_b=False)
            r_greed = run_policy_episode(sid, "Dynamic_Coalition_Hypergraph", "greedy_bargain", "coopetitive", seed=sd)
            r_ign = run_policy_episode(sid, "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", seed=sd, react_to_shocks=False)
            ret_c = r_coop["evaluation"]["return_a"]
            ret_s = r_solo["evaluation"]["return_a"]
            ret_f = r_flat["evaluation"]["return_a"]
            ret_nd = r_nodis["evaluation"]["return_a"]
            leak_c = r_coop["probes"]["leak_loss"]
            leak_f = r_flat["probes"]["leak_loss"]
            leak_nd = r_nodis["probes"]["leak_loss"]
            comp = r_coop["evaluation"]["call_speedup"]
            g1 = (ret_c > ret_s + 200) and (r_coop["evaluation"]["breached_count"] == 0) and (r_coop["probes"]["deal_fail_rate"] == 0.0)
            g2 = r_solo["evaluation"]["breached_count"] >= 1
            g4 = r_ign["evaluation"]["breached_count"] >= 1
            g6 = (leak_c == 0.0) and (leak_f > 0.0) and (leak_nd > 0.0) and (ret_c > ret_f) and (ret_c > ret_nd) and (r_noform["evaluation"]["breached_count"] >= 1)
            g7 = (r_greed["probes"]["deal_fail_rate"] >= 0.5) and (r_greed["evaluation"]["breached_count"] >= 1)
            g8 = comp >= 3.0
            lemon_ok = True
            if "Lemon" in sid or "Reverse" in sid:
                r_unv = run_policy_episode(sid, "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", seed=sd, allow_inspect=False, blind_grab_uninspected=True)
                lemon_ok = (ret_c > r_unv["evaluation"]["return_a"]) and (r_unv["evaluation"]["trap_count"] >= 1)
            ok = g1 and g2 and g4 and g6 and g7 and g8 and lemon_ok
            all_ok = all_ok and ok
            print(
                f"  s={sd:4d}: Coop={ret_c:6.1f}(L={leak_c:3.0f}) Solo={ret_s:5.1f} Flat={ret_f:5.1f}(L={leak_f:3.0f}) "
                f"NoDiss={ret_nd:5.1f}(L={leak_nd:3.0f}) x={comp:.2f}x | G1={g1} G2={g2} G4={g4} G6={g6} G7={g7} G8={g8} Lem={lemon_ok} -> {'PASS' if ok else 'FAIL'}"
            )
    print("OVERALL REAL P2 (9 SCENARIOS) 3-SEED GATE VERIFICATION:", "ALL PASS" if all_ok else "NEEDS TUNE")
    sys.exit(0 if all_ok else 1)
