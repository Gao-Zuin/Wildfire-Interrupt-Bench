import copy
import json
import tempfile
import unittest
from pathlib import Path

from real_world_grounding.real_world_evaluator_v2 import (
    SCORE_VERSION, compute_real_world_triage_score, score_triage_inputs, triage_inputs,
)
from real_world_grounding.rescore_v2_episodes import rescore_dir, rescore_row, verified_table
from wildfire_bench.scenarios import make_scenario


class TriageTest(unittest.TestCase):
    def test_different_deadlines_and_weights_are_not_collapsed(self):
        state = dict(version=SCORE_VERSION, region_count=3, civilian_count=3, regions={
            "WUI": dict(weight=3.0, deadline_step=5, breached_deadline=False, cleared_step=4),
            "Breach": dict(weight=2.5, deadline_step=5, breached_deadline=True, cleared_step=8),
            "Wild": dict(weight=1.0, deadline_step=5, breached_deadline=True, cleared_step=None),
        }, civilians={
            "a": dict(state="delivered", deadline_step=5, delivery_step=5),
            "b": dict(state="lost", deadline_step=5, delivery_step=None),
            "c": dict(state="delivered", deadline_step=5, delivery_step=6),
        }, remaining_fire_cells=3, diverted_steps=1, unit_count=4, strict_success=False,
                     progress=0.42, step=12, max_steps=12)
        expected = round(55 * 1.2 / 3 + 45 * (3 + 2.5 * 0.4) / 6.5 - 15 / 8, 2)
        self.assertEqual(score_triage_inputs(state)["triage_score"], expected)
        state["regions"]["WUI"]["breached_deadline"] = True
        state["regions"]["Breach"]["breached_deadline"] = False
        self.assertNotEqual(score_triage_inputs(state)["triage_score"], expected)

    def test_versioned_json_round_trip_and_seed_isolation(self):
        env = make_scenario("WF_DynAgent_L2_CrossRiverRelay", seed=137, noise_level="realistic")
        src = triage_inputs(env)
        direct = compute_real_world_triage_score(env)
        row = dict(scenario_id=env.scenario_id, seed=137, noise_level="realistic", arch="Flat_Broadcast",
                   status="OK", episode_file="run137.json", triage={"triage_score": -1})
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "run137.json").write_text(json.dumps(dict(topology=row["arch"], triage_inputs=src)))
            (root / "summary.json").write_text(json.dumps([row, dict(row, seed=42)]))
            good, wrong = rescore_dir(root, "summary.json", "out.json")
            self.assertEqual(good["triage"], direct)
            self.assertEqual(wrong["status"], "UNSCORABLE")
            self.assertEqual(wrong["triage_legacy"], row["triage"])
            self.assertNotIn("triage", wrong)

    def test_table_uses_matching_terminal_inputs_instead_of_rounded_scores(self):
        env = make_scenario("WF_DynAgent_L2_CrossRiverRelay", seed=137, noise_level="clean")
        inputs = triage_inputs(env)
        sid = env.scenario_id
        methods = ("Flat_Broadcast", "Dynamic_Hypergraph")
        rows = [{"scenario_id": sid, "seed": 137, "noise_level": "clean",
                 "run_config": {"runner": "v2", "model": "control"}, "arch": m,
                 "status": "OK", "triage_inputs": inputs, "triage": {"triage_score": 999},
                 "witness_triage": 123, "ifelse_triage": -42,
                 "reference_inputs": {"witness_triage": inputs, "ifelse_triage": inputs}}
                for m in methods]
        with tempfile.TemporaryDirectory() as directory:
            summary = Path(directory) / "summary.json"

            def load(entries):
                summary.write_text(json.dumps(entries))
                return verified_table(summary, [sid], methods, seed=137, noise_level="clean")

            table = load(rows)
            for method in methods:
                score = compute_real_world_triage_score(env)["triage_score"]
                self.assertEqual(table[sid][method]["triage"]["triage_score"], score)
                self.assertEqual(table[sid][method]["witness_triage"], score)
                self.assertEqual(table[sid][method]["ifelse_triage"], score)
            with self.assertRaisesRegex(ValueError, "Missing episode"):
                load(rows[:-1])
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                load(rows + rows[:1])
            mixed = copy.deepcopy(rows)
            mixed[0]["run_config"]["model"] = "other"
            with self.assertRaisesRegex(ValueError, "different configurations"):
                load(mixed)
            damaged = copy.deepcopy(rows)
            del damaged[0]["reference_inputs"]["witness_triage"]
            with self.assertRaisesRegex(ValueError, "incompatible"):
                load(damaged)

    def test_incomplete_terminal_is_rejected(self):
        env = make_scenario("WF_DynAgent_L2_CrossRiverRelay", seed=42, noise_level="clean")
        state = triage_inputs(env)
        state["regions"].popitem()
        with self.assertRaisesRegex(ValueError, "terminal records"):
            score_triage_inputs(state)
        state = triage_inputs(env)
        state["progress"] = float("nan")
        with self.assertRaisesRegex(ValueError, "episode totals"):
            score_triage_inputs(state)

    def test_rounded_legacy_summary_and_unknown_versions_are_not_guessed(self):
        record = dict(status="OK", triage={"wui_cleared": "2/3", "lives_on_time_pct": 66.7})
        result = rescore_row(Path("."), record)
        self.assertEqual(result["status"], "UNSCORABLE")
        self.assertNotIn("triage", result)
        with self.assertRaises(ValueError):
            score_triage_inputs({"version": "unrecognized"})
