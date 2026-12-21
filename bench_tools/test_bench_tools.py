"""Unit tests for dual-pillar bench_tools, audit invariants, and trajectory forensics."""

import os
import unittest
from pathlib import Path

from baselines.llm_client import parse_json_obj
from bench_tools.empirical_audit import audit_theorem3_directories
from bench_tools.failure_taxonomy import (
    compare_p1_modes,
    load_p1_audits,
    load_p2_audits,
    summarize_p1,
    summarize_p2,
)
from bench_tools.trajectory_forensics import run_full_forensics
from coopetition_bench.eval_llm import CoopetitionBenchmarkRunner
from coopetition_bench.scenarios import make_scenario as make_p2_scenario
from coopetition_bench.topology import CoopetitionCommGraph
from wildfire_bench.eval_llm import WildfireBenchmarkRunner
from wildfire_bench.scenarios import ALL_16_SCENARIOS, make_scenario as make_p1_scenario
from wildfire_bench.topology import WildfireCommGraph


class TestBenchTools(unittest.TestCase):
    def test_adaptive_thinking_gating(self):
        r1 = WildfireBenchmarkRunner("http://127.0.0.1:8001/v1", "qwen-fp8", adaptive_thinking=True, max_tokens=3072)
        self.assertTrue(r1._should_think(["INIT"], step_num=0))
        self.assertFalse(r1._should_think(["MACRO_COMPLETED"], step_num=5))
        self.assertFalse(r1._should_think(["WATCHDOG"], step_num=5))
        self.assertTrue(r1._should_think(["PRIVATE_EVENT_ALERT:FIRE_SPAWN"], step_num=5))
        self.assertTrue(r1._should_think(["INBOX_MESSAGE:DR1"], step_num=5))

        r2 = CoopetitionBenchmarkRunner("http://127.0.0.1:8002/v1", "qwen-fp8", adaptive_thinking=True, max_tokens=4608)
        self.assertTrue(r2._should_think(["DEAL_UPDATE:C_A_MED"], step_num=6))
        self.assertFalse(r2._should_think(["MACRO_COMPLETED"], step_num=6))

    def test_dissolve_prefix_normalization(self):
        wg = WildfireCommGraph(
            {"sq1": {"leader": "FF1", "members": ["FF1", "FF2"]}, "sq2": {"leader": "DR1", "members": ["DR1"]}},
            topology_mode="Dynamic_Hypergraph",
        )
        self.assertTrue(wg.create_temp_group("rescue", ["FF1", "DR1"], "FF1", ["FF1", "FF2", "DR1"]))
        self.assertTrue(wg.dissolve_temp_group("rescue"))

        cg = CoopetitionCommGraph(
            {"fleet_a": {"leader": "A1", "members": ["A1"]}, "fleet_b": {"leader": "B1", "members": ["B1"]}},
            topology_mode="Dynamic_Coalition_Hypergraph",
        )
        self.assertTrue(cg.create_temp_group("coop", ["A1", "B1"], "A1", ["A1", "B1"], step=1))
        self.assertTrue(cg.dissolve_temp_group("coop", step=4, by="A1"))

    def test_environment_and_baseline_audit_fixes(self):
        # 1. P1 multi-seed distinctness (42, 137, 2025) & deadline breach lowers progress < 1.0
        self.assertEqual(len(ALL_16_SCENARIOS), 16)
        sigs = set()
        for sd in (42, 137, 2025):
            e = make_p1_scenario("WF_Pathology_L3_SunkCostTriage", seed=sd)
            sigs.add((tuple((u.x, u.y) for u in e.units.values()), tuple(sorted(e.fires.keys()))))
        self.assertEqual(len(sigs), 3)

        e_br = make_p1_scenario("WF_Pathology_L3_SunkCostTriage", seed=42)
        e_br.fires.clear()
        for ev in e_br.dynamic_events:
            ev.triggered = True
        next(iter(e_br.regions.values())).breached_deadline = True
        ev_res = e_br.evaluate_contract()
        self.assertFalse(ev_res["strict_success"])
        self.assertLess(ev_res["progress"], 1.0)

        # 2. P2 apply_deal_action rejection logged into local_scan_log
        p2 = make_p2_scenario("CP_Game_L2_BargainHoldUp", seed=42)
        cg = CoopetitionCommGraph(p2.initial_groups, topology_mode="Dynamic_Coalition_Hypergraph")
        self.assertIsNone(p2.apply_deal_action("A_EXP1", {"op": "ACCEPT_DEAL", "contract_id": "C_BAD"}, cg))
        self.assertTrue(any("DEAL_REJECTED(ACCEPT_DEAL,C_BAD)" in ln for ln in p2.units["A_EXP1"].local_scan_log))

        # 3. Baselines parse_json_obj strips <think> containing braces
        raw = '<think>Consider {"skill": "WRONG"} first.</think>\n{"skill": "HOLD", "x": null, "y": null}'
        self.assertEqual(parse_json_obj(raw)["skill"], "HOLD")

        # 4. CoopetitionCommGraph mirror_private_alerts=False suppresses passive leakage
        cg_lg = CoopetitionCommGraph(p2.initial_groups, topology_mode="Flat_Public_Channel")
        cg_lg.mirror_private_alerts = False
        self.assertEqual(cg_lg.dispatch_leak_recipients("fleet_a", p2.active_uids()), [])

    def test_failure_taxonomy_and_empirical_audit(self):
        if os.path.isdir("runs/p1_fp8_s42"):
            p1_rows = load_p1_audits("runs/p1_fp8_s42", topo_filter="Dynamic_Hypergraph")
            self.assertEqual(len(p1_rows), 14)
            s1 = summarize_p1(p1_rows)
            self.assertEqual(s1["passes"], 3)
        if os.path.isdir("runs/p2_fp8_s42"):
            p2_rows = load_p2_audits(
                "runs/p2_fp8_s42", topo_filter="Dynamic_Coalition_Hypergraph", match_filter="self_play", core_only=True
            )
            self.assertEqual(len(p2_rows), 7)
            s2 = summarize_p2(p2_rows)
            self.assertAlmostEqual(s2["avg_norm_score"], 0.718, places=2)
            ea = audit_theorem3_directories([Path("runs/p2_fp8_s42")], seed=42)
            self.assertIn("topo_summary", ea)
            self.assertIn("Dynamic_Coalition_Hypergraph", ea["topo_summary"])
        if os.path.isdir("runs/p1_fp8_s42") and os.path.isdir("runs/p1_fp8_think3k_s42"):
            comp = compare_p1_modes("runs/p1_fp8_s42", "runs/p1_fp8_think3k_s42", topo="Dynamic_Hypergraph")
            self.assertGreaterEqual(comp["common_n"], 14)

    def test_dual_pillar_trajectory_forensics(self):
        res = run_full_forensics(base_dir=".", out_json_path=None)
        self.assertIn("inventory", res)
        self.assertIn("confounders", res)
        self.assertIn("pillar1_mechanisms", res)
        self.assertIn("pillar2_mechanisms", res)
        self.assertNotIn("pillar3_mechanisms", res)
        if os.path.isdir("runs/p1_fp8_s42") and os.path.isdir("runs/p2_fp8_s42"):
            inv = res["inventory"]
            self.assertGreaterEqual(inv["total_unique_episodes"], 330)
            self.assertGreaterEqual(inv["pillar1_episodes"], 224)
            self.assertGreaterEqual(inv["pillar2_episodes"], 106)
            dh = res["pillar1_mechanisms"]["drone_stationary_hallucination_by_cohort"]
            self.assertEqual(dh["fp8_nt"]["overall"]["any_claim_eps"], 0)
            self.assertGreater(dh["fp8_think3k"]["overall"]["any_claim_eps"], 40)
            if "tier1_think8k" in dh:
                self.assertLessEqual(dh["tier1_think8k"]["overall"]["dr_sender_claim_eps"], 5)
            p2 = res["pillar2_mechanisms"]
            self.assertGreater(p2["global_action_speech_dissociation"]["verbal_only_deal_turns"], 1000)
            self.assertGreaterEqual(p2["global_leakage_and_dissolution"]["passive_leak_pct"], 0.80)


if __name__ == "__main__":
    unittest.main()
