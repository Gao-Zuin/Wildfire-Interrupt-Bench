"""Pillar 2: Dynamic Interrupt-Driven Coopetitive Urban Airspace Market Benchmark (coopetition_bench).

Distinct market-native spatial & game-theoretic domain (ZERO Wildfire river/role reskin),
100% inheriting the 4 engineering iron laws without modifying the frozen Pillar 1 core:
  1. Continuous 48x48 metropolitan airspace with 3 single-slot Exchange Hubs (HUB_N/C/S),
     complementary commercial licensing (EXPRESS vs HAZMAT_COLD), and irreversible breach penalties
  2. Event-interrupt driven macro execution (>= 3.0x compression) across 2 business skills:
     `INSPECT_MARKET(x, y)` and `EXECUTE_CONTRACT(x, y)` (+ `KEEP` / `HOLD`)
  3. Zero engine memos (live local vision + verbatim `message_history` + explicit `(x, y)`)
  4. Objective binding economic settlement: Rubinstein/Ultimatum bargaining (`OFFER_DEAL/COUNTER_DEAL/ACCEPT_DEAL`),
     Akerlof Lemons vs Gems asymmetric-information signaling, and dynamic coalition dissolution (`FORM_GROUP/DISSOLVE_GROUP`).
"""
from .topology import TOPOS_COOP, CoopetitionCommGraph
from .engine import CoopetitiveMarketEnv, EXCHANGE_HUBS, UNIT_SPECS
from .scenarios import ALL_10_SCENARIOS, ALL_8_SCENARIOS, BARGAIN_SCENARIOS, DISSOLUTION_SCENARIOS, make_scenario
from .probes import compute_game_probes

__all__ = [
    "TOPOS_COOP",
    "CoopetitionCommGraph",
    "CoopetitiveMarketEnv",
    "EXCHANGE_HUBS",
    "UNIT_SPECS",
    "ALL_10_SCENARIOS",
    "ALL_8_SCENARIOS",
    "BARGAIN_SCENARIOS",
    "DISSOLUTION_SCENARIOS",
    "make_scenario",
    "compute_game_probes",
]
