"""Cover cache identity, partial batches, missing records and independent errors."""
import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from bench_tools.plot_scaling_curve import _summary, _load_dir_episodes, aggregate_regimes
from wildfire_bench.eval_llm import WildfireBenchmarkRunner
from wildfire_bench.run_records import RunBook, run_config


class RunRecordsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.key = ("WF_Compound_L3_TripleInterrupt", "Dynamic_Hypergraph")
        self.other = (self.key[0], "Flat_Broadcast")
        self.args = Namespace(model="mock", base_url="http://unused.invalid/v1?key=test-credential",
                              seed=42, noise_level="clean", enable_thinking=False, max_tokens=1024)
        self.config = run_config(self.args, "unit")
        self.runner = WildfireBenchmarkRunner("http://unused.invalid/v1", "mock")

    def book(self, tasks, config=None, resume=True):
        return RunBook(self.root, config or self.config, tasks, prefix="test",
                       resume=resume, summary_name="summary.json")

    def episode(self, key):
        with patch.object(self.runner, "_query", return_value=({"skill": "HOLD"}, 2, 1, False)), \
                patch.dict("os.environ", BENCH_NOISE_LEVEL="clean"):
            return self.runner.run_episode(*key)

    def test_partial_batches_and_mismatches(self):
        self.assertNotIn("test-credential", json.dumps(self.config))
        first = self.book([self.key])
        first.start(*self.key)
        first.complete(*self.key, self.episode(self.key))
        for change in (dict(model="B"), dict(max_tokens=512), dict(seed=137),
                       dict(enable_thinking=True), dict(noise_level="realistic"),
                       dict(endpoint_sha256="other"), dict(code_sha256="changed")):
            other = self.book([self.key], dict(self.config, **change))
            self.assertNotIn(self.key, other.cached)
            self.assertNotEqual(first.key, other.key)
        second = self.book([self.other])
        second.complete(*self.other, self.episode(self.other))
        rows = json.loads((self.root / "summary.json").read_text())
        self.assertEqual(len(rows), 2)
        self.assertEqual(sum(r["new_calls"] for r in rows), second.rows[self.other]["llm_usage"]["calls"])
        third = self.book([self.key, self.other])
        self.assertEqual(len(third.cached), 2)
        self.assertTrue(all(row["new_calls"] == 0 for row in third.rows.values()))
        self.assertFalse(self.book([self.key], resume=False).cached)

    def test_interruption_invalid_cache_and_failure(self):
        book = self.book([self.key, self.other])
        self.assertEqual(book.rows[self.other]["status"], "PENDING")
        book.start(*self.key)
        book.complete(*self.key, self.episode(self.key))
        fp = self.root / book.rows[self.key]["episode_file"]
        fp.write_text("{")
        book = self.book([self.key])
        self.assertNotIn(self.key, book.cached)
        book.fail(*self.key, TimeoutError())
        loaded = _load_dir_episodes(str(self.root), 42)
        stats = _summary(list(loaded.values()))
        self.assertEqual(stats["outcomes"], {"timeout": 1, "pending": 1})
        self.assertIsNone(stats["sr_pct"])
        self.assertEqual(stats["n_overflow"], 0)

    def test_empty_grid_and_explicit_errors_only(self):
        _, methods = aggregate_regimes({})
        self.assertEqual(sum(r["missing"] for r in methods.values()), 280)
        self.assertEqual(sum(r["overflow"] for r in methods.values()), 0)
        records = [None, {"status": "TIMEOUT"}, {"status": "CRASH"},
                   {"status": "CONTEXT_OVERFLOW"}, {"status": "ERROR", "error": "context_length_exceeded"},
                   {"evaluation": {"strict_success": True},
                    "llm_usage": {"calls": 5, "parse_fails": 2, "context_overflows": 1}}]
        s = _summary(records)
        self.assertEqual((s["n_missing"], s["n_completed"], s["n_overflow"]), (1, 1, 2))
        self.assertEqual((s["sr_pct"], s["sr_planned_pct"]), (100, 16.7))
        self.assertEqual((s["pf_pct"], s["context_overflow_call_pct"]), (50, 20))
