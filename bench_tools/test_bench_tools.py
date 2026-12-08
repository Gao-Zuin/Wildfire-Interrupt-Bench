"""Unit tests for bench_tools (failure_taxonomy, rl_data_factory, adaptive thinking)."""

import json
import os
import tempfile
import unittest

from bench_tools.failure_taxonomy import (
    compare_p1_modes,
    load_p1_audits,
    load_p2_audits,
    summarize_p1,
    summarize_p2,
)
from bench_tools.rl_data_factory import (
    VerifiableMultiAgentEnv,
    assert_no_test_leakage,
    export_dpo_pairs,
    export_sft_jsonl,
    get_split_seeds,
)
from wildfire_bench.eval_llm import WildfireBenchmarkRunner
from coopetition_bench.eval_llm import CoopetitionBenchmarkRunner


class TestBenchTools(unittest.TestCase):
    def test_seed_contamination_guard(self):
        train_seeds = get_split_seeds("train", 5)
        val_seeds = get_split_seeds("val", 5)
        test_seeds = get_split_seeds("test", 5)
        self.assertTrue(all(s >= 1000 for s in train_seeds))
        self.assertTrue(set(train_seeds).isdisjoint(set(val_seeds)))
        self.assertTrue(set(train_seeds).isdisjoint(set(test_seeds)))
        with self.assertRaises(ValueError):
            assert_no_test_leakage("train", 42)
        with self.assertRaises(ValueError):
            assert_no_test_leakage("val", 0)
        assert_no_test_leakage("test", 42)

    def test_verifiable_env_pillar1_rollout(self):
        env = VerifiableMultiAgentEnv(pillar=1, scenario_id="WF_DynReq_L2_WindCrownFuel", seed=1001)
        prompts, info = env.reset()
        self.assertIn("system_prompt", info)
        self.assertGreater(len(prompts), 0)
        steps = 0
        done = False
        while not done and steps < 40:
            acts = {uid: {"skill": "HOLD", "msg_type": "NONE"} for uid in prompts}
            prompts, rewards, done, info = env.step(acts)
            self.assertIsInstance(rewards, dict)
            steps += 1
        self.assertTrue(done)
        self.assertIn("strict_success", info["evaluation"])

    def test_verifiable_env_pillar2_rollout(self):
        env = VerifiableMultiAgentEnv(pillar=2, scenario_id="CP_Game_L2_BargainHoldUp", seed=1001)
        prompts, info = env.reset()
        self.assertIn("system_prompt", info)
        self.assertGreater(len(prompts), 0)
        steps = 0
        done = False
        while not done and steps < 60:
            acts = {uid: {"skill": "HOLD", "msg_type": "NONE"} for uid in prompts}
            prompts, rewards, done, info = env.step(acts)
            self.assertIsInstance(rewards, dict)
            steps += 1
        self.assertTrue(done)
        self.assertIn("probes", info)

    def test_export_sft_jsonl_train_split(self):
        with tempfile.TemporaryDirectory() as td:
            out_path = os.path.join(td, "sft_train.jsonl")
            stats = export_sft_jsonl(out_path, split="train", num_seeds=1, pillars=(1, 2), include_rationale=True)
            self.assertGreaterEqual(stats["p1_episodes"], 12)
            self.assertGreaterEqual(stats["p2_episodes"], 8)
            self.assertGreater(stats["p1_turns"], 100)
            self.assertGreater(stats["p2_turns"], 100)
            with open(out_path, "r", encoding="utf-8") as f:
                lines = [json.loads(line) for line in f]
            self.assertEqual(len(lines), stats["p1_turns"] + stats["p2_turns"])
            for rec in lines[:20]:
                self.assertEqual([m["role"] for m in rec["messages"]], ["system", "user", "assistant"])
                self.assertGreaterEqual(rec["meta"]["seed"], 1000)
                self.assertIn("</think>\n{", rec["messages"][2]["content"])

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

    def test_failure_taxonomy_and_dpo_on_existing_runs(self):
        if os.path.isdir("runs/p1_fp8_s42"):
            p1_rows = load_p1_audits("runs/p1_fp8_s42", topo_filter="Dynamic_Hypergraph")
            self.assertEqual(len(p1_rows), 14)
            s1 = summarize_p1(p1_rows)
            self.assertEqual(s1["passes"], 3)
        if os.path.isdir("runs/p2_fp8_s42"):
            p2_rows = load_p2_audits("runs/p2_fp8_s42", topo_filter="Dynamic_Coalition_Hypergraph", match_filter="self_play", core_only=True)
            self.assertEqual(len(p2_rows), 7)
            s2 = summarize_p2(p2_rows)
            self.assertAlmostEqual(s2["avg_norm_score"], 0.718, places=2)
        if os.path.isdir("runs/p1_fp8_s42") and os.path.isdir("runs/p1_fp8_think3k_s42"):
            comp = compare_p1_modes("runs/p1_fp8_s42", "runs/p1_fp8_think3k_s42", topo="Dynamic_Hypergraph")
            self.assertGreaterEqual(comp["common_n"], 4)
            with tempfile.TemporaryDirectory() as td:
                dpo_out = os.path.join(td, "dpo.jsonl")
                dpo_stats = export_dpo_pairs(1, "runs/p1_fp8_s42", "runs/p1_fp8_think3k_s42", dpo_out, topo="Dynamic_Hypergraph")
                self.assertGreaterEqual(dpo_stats["pairs_written"], 2)


if __name__ == "__main__":
    unittest.main()
