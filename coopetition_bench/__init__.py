"""Pillar 2: Dynamic Interrupt-Driven Coopetitive Multi-Fleet Benchmark (coopetition_bench).

100% isomorphic to wildfire_bench's 4 engineering iron laws without modifying the frozen Pillar 1 core:
  1. Continuous 48x48 physical spacetime & irreversible breach penalties
  2. Event-interrupt driven macro execution (>= 3.0x invocation compression)
  3. Zero engine memos (pure local vision + verbatim message_history + explicit (x, y))
  4. Zero-spoiler prompts & 100% objective physical/economic settlement
"""
from .topology import TOPOS_COOP, CoopetitionCommGraph
from .engine import CoopetitiveAirspaceEnv, UNIT_SPECS
from .scenarios import ALL_10_SCENARIOS, ALL_6_SCENARIOS, INERTIA_4_SCENARIOS, make_scenario
from .probes import compute_game_probes

__all__ = [
    "TOPOS_COOP",
    "CoopetitionCommGraph",
    "CoopetitiveAirspaceEnv",
    "UNIT_SPECS",
    "ALL_6_SCENARIOS",
    "INERTIA_4_SCENARIOS",
    "ALL_10_SCENARIOS",
    "make_scenario",
    "compute_game_probes",
]
