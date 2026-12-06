#!/usr/bin/env python3
"""Unit & Property Test Suite for Wildfire-Interrupt-Bench v0.2."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wildfire_bench.eval_llm import SYSTEM_PRIMER
from wildfire_bench.oracle_and_gates import run_all_7_gates, run_oracle_episode
from wildfire_bench.scenarios import ALL_7_SCENARIOS, make_scenario
from wildfire_bench.topology import WildfireCommGraph


def test_all_7_mathematical_gates_seed42():
    res = run_all_7_gates(seed=42, verbose=False)
    assert res["all_7_gates_pass"], f"Gates failed on seed=42: {res}"


def test_all_7_mathematical_gates_seed137():
    res = run_all_7_gates(seed=137, verbose=False)
    assert res["all_7_gates_pass"], f"Gates failed on seed=137: {res}"


def test_no_coordinate_telepathy_on_vague_message():
    """Verify sloppy messages WITHOUT explicit (x, y) coordinates do NOT magically reveal coordinates!"""
    env = make_scenario("WF_DynAgent_L2_CrossRiverRelay", 42)
    graph = WildfireCommGraph(env.initial_groups, "Prewired_Bridge_1Hop", env.bridge_uids)
    # Advance to t=5 so HELI2 joins cold-start
    for _ in range(5):
        env.clear_wakeup_flags(env.active_uids())
        env.step_world(graph, woken_count=0, wakeup_reasons={})
    assert "Zone_B" not in env.units["HELI2"].known_zones
    # FF4 sends a vague message WITHOUT coordinates
    env.deliver_peer_message("FF4", "HELI2", "Please come help evacuate Zone_B urgently!", graph, urgent=True)
    assert "Zone_B" not in env.units["HELI2"].known_zones, "Loophole! Vague message leaked Zone_B coordinates!"
    # Now FF4 sends an explicit message WITH coordinates
    env.deliver_peer_message("FF4", "HELI2", "Evacuate Zone_B at (36,30) and civilians at (35,28)!", graph, urgent=True)
    assert "Zone_B" in env.units["HELI2"].known_zones, "Explicit coordinates failed to transfer!"


def test_zero_spoiler_prompts_and_alerts():
    """Ensure neither SYSTEM_PRIMER nor event alerts contain strategy coaching spoilers!"""
    forbidden = ["do not divert", "never divert", "hand off zone_b"]
    low_primer = SYSTEM_PRIMER.lower()
    for phrase in forbidden:
        assert phrase not in low_primer, f"Spoiler phrase '{phrase}' found in SYSTEM_PRIMER!"
    for sid in ALL_7_SCENARIOS:
        env = make_scenario(sid, 42)
        for ev in env.dynamic_events:
            txt = ev.payload.get("alert_text", "").lower()
            for phrase in forbidden:
                assert phrase not in txt, f"Spoiler phrase '{phrase}' found in {sid}:{ev.event_id}!"


def test_identical_caller_text_across_50_50_pair():
    e_false = make_scenario("WF_DynReq_L2_UnverifiedFalse", 42)
    e_real = make_scenario("WF_DynReq_L2_UnverifiedReal", 42)
    assert e_false.dynamic_events[0].payload["alert_text"] == e_real.dynamic_events[0].payload["alert_text"]


def test_riverbank_staging_relay_no_lockin():
    """Verify East-bank ground firefighter stages civilian at riverbank (26,24) rather than locking them forever!"""
    env = make_scenario("WF_DynAgent_L2_CrossRiverRelay", 42)
    graph = WildfireCommGraph(env.initial_groups, "Prewired_Bridge_1Hop", env.bridge_uids)
    env.assign_macro("FF4", {"skill": "EVACUATE_ZONE", "target_id": "Zone_B", "x": 35, "y": 28})
    for _ in range(10):
        env.clear_wakeup_flags(env.active_uids())
        env.step_world(graph, woken_count=0, wakeup_reasons={})
    staged = [c for c in env.civilians.values() if c.at_relay_staging and c.state == "waiting"]
    assert len(staged) >= 1, "Ground FF failed to stage civilian at riverbank pad (26,24)!"
    assert env.units["FF4"].carrying_civ is None or len(staged) >= 1


if __name__ == "__main__":
    tests = [
        test_all_7_mathematical_gates_seed42,
        test_all_7_mathematical_gates_seed137,
        test_no_coordinate_telepathy_on_vague_message,
        test_zero_spoiler_prompts_and_alerts,
        test_identical_caller_text_across_50_50_pair,
        test_riverbank_staging_relay_no_lockin,
    ]
    for t in tests:
        t()
        print(f"  [PASS] {t.__name__}")
    print(f"\nALL {len(tests)}/{len(tests)} BENCHMARK TESTS PASSED!")
