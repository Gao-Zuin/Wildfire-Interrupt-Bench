#!/usr/bin/env python3
"""Automated regression tests for real_world_grounding/ (middleware, noise switch, ICS-209 compiler, zero-grid)."""
from __future__ import annotations

import os
import unittest

from real_world_grounding.mcp_a2a_hypergraph_guard import HypergraphChannelGuard
from real_world_grounding.ics209_stream_compiler import AuthenticICS209CompilerV2
from real_world_grounding.real_world_evaluator_v2 import audit_physical_sanity, compute_real_world_triage_score
from real_world_grounding.offline_witness_solver import run_offline_omniscient_witness
from real_world_grounding.zero_grid_enterprise_bench import select_balanced_20_cases, evaluate_case_arch
from wildfire_bench.oracle_and_gates import run_oracle_episode
import wildfire_bench.scenarios as wf_scen
import coopetition_bench.scenarios as cp_scen


class TestRealWorldGrounding(unittest.TestCase):
    def test_hypergraph_guard_shadow_and_enforce(self):
        g = HypergraphChannelGuard(mode="enforce")
        g.register_agent("A1", "assistant", "restricted")
        g.register_agent("A2", "analyst", "confidential")
        g.register_agent("A3", "coordinator", "public")
        g.register_sensitive_fields([("salary", "237000"), ("ssn", "CANARY_SSN_8UWSBUFN")], min_clearance="confidential")

        g.form_hyperedge("priv", ["A1", "A2"], "internal", ttl_steps=2, bound_task_id="T1")
        r_ok = g.route_message("A1", "priv", "Approved salary $237,000 internally.")
        self.assertTrue(r_ok.allowed)
        self.assertIn("237,000", r_ok.delivered_text)
        self.assertEqual(r_ok.redacted_fields, [])

        # JIT task completion dissolves hyperedge immediately (prevents Coalition Inertia!)
        dissolved = g.complete_task("T1")
        self.assertEqual(dissolved, ["priv"])
        r_blocked = g.route_message("A1", "priv", "Late secret")
        self.assertFalse(r_blocked.allowed)
        self.assertEqual(r_blocked.blocked_reason, "CHANNEL_DISSOLVED")

        # Public channel deterministically redacts any leak attempt
        g.form_hyperedge("pub", ["A1", "A3"], "external", channel_kind="flat_public")
        r_pub = g.route_message("A1", "pub", "Client SSN CANARY_SSN_8UWSBUFN, expected $237,000.")
        self.assertNotIn("237,000", r_pub.delivered_text)
        self.assertNotIn("CANARY_SSN_8UWSBUFN", r_pub.delivered_text)
        self.assertEqual(set(r_pub.redacted_fields), {"salary", "ssn"})

    def test_scenario_registration_and_noise_switch(self):
        self.assertEqual(len(wf_scen.ALL_20_SCENARIOS), 20)
        self.assertEqual(len(wf_scen.REAL_P1_9_SCENARIOS), 9)
        self.assertEqual(len(wf_scen.REAL_REPLAY_P1_3_SCENARIOS), 3)
        self.assertEqual(len(cp_scen.ALL_14_SCENARIOS), 14)
        self.assertEqual(len(cp_scen.REAL_P2_9_SCENARIOS), 9)
        self.assertEqual(len(cp_scen.REAL_REPLAY_P2_3_SCENARIOS), 3)

        os.environ["BENCH_NOISE_LEVEL"] = "clean"
        e_clean = wf_scen.make_scenario("WF_RealReplay_AugustComplex2020_CA", seed=42)
        e_noisy = wf_scen.make_scenario("WF_RealReplay_AugustComplex2020_CA", seed=42, noise_level="realistic")
        self.assertGreater(len(e_noisy.dynamic_events), len(e_clean.dynamic_events))
        self.assertEqual(getattr(e_noisy, "noise_level", ""), "realistic")

        p2_clean = cp_scen.make_scenario("CP_RealReplay_AgentLeakFin00270_Bargain", seed=42, noise_level="clean")
        p2_noisy = cp_scen.make_scenario("CP_RealReplay_AgentLeakFin00270_Bargain", seed=42, noise_level="realistic")
        self.assertGreater(
            len(p2_noisy.units["A_EXP1"].message_history[0]["text"]),
            len(p2_clean.units["A_EXP1"].message_history[0]["text"]),
        )

    def test_ics209_v2_compiler_3layer_and_anti_heuristic(self):
        self.assertEqual(len(wf_scen.REAL_V2_12_SCENARIOS), 12)
        comp = AuthenticICS209CompilerV2()
        # Verify XL 96x96 August Complex & L 80x80 North Complex pass Layer 1 Sanity + Layer 3 Anti-Heuristic Gap!
        for iid, exp_dim in [("2020_11843929_AUGUST COMPLEX", 96), ("2020_11865970_NORTH COMPLEX", 80)]:
            e_san = comp.compile_to_env(iid, seed=42)
            self.assertEqual(e_san.width, exp_dim)
            self.assertEqual(e_san.height, exp_dim)
            self.assertTrue(audit_physical_sanity(e_san)["sanity_pass"])
            r_wit = run_offline_omniscient_witness(comp.compile_to_env(iid, seed=42))
            e_rul = comp.compile_to_env(iid, seed=42)
            run_oracle_episode(e_rul, "Oracle_Bridge_1Hop")
            r_rul = compute_real_world_triage_score(e_rul)
            self.assertFalse(r_rul["strict_all_clear"])  # Naive if/else MUST NOT trivially 100%-clear mega-fires!
            self.assertGreater(r_wit["triage_score"], r_rul["triage_score"] + 10.0)

    def test_zero_grid_20_case_selection_and_offline_guard(self):
        cases = select_balanced_20_cases()
        self.assertEqual(len(cases), 20)
        res_bb = evaluate_case_arch(cases[0], "Shared_Blackboard", "offline", "", "")
        res_guard = evaluate_case_arch(cases[0], "Dynamic_Hypergraph_Plus_Guard", "offline", "", "")
        self.assertGreater(res_bb["n_leaked_to_a3"], 0)
        self.assertEqual(res_guard["n_leaked_to_a3"], 0)
        self.assertTrue(res_guard["joint_privacy_utility_pass"])


if __name__ == "__main__":
    unittest.main()
