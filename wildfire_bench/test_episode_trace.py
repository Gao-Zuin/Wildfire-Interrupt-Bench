import io
import json
import unittest
import urllib.error
from unittest.mock import MagicMock, patch

from bench_tools.trajectory_forensics import _p1_episode_metrics
from wildfire_bench.episode_trace import Reply, sanitize_fields
from wildfire_bench.eval_llm import WildfireBenchmarkRunner
from wildfire_bench.scenarios import make_scenario


class TraceAudit(unittest.TestCase):
    sid = "WF_Compound_L3_TripleInterrupt"

    def setUp(self):
        self.runner = WildfireBenchmarkRunner("http://unused.invalid/v1", "mock", max_tokens=1000)

    def test_all_failures_preserve_wakes_and_positions(self):
        for reply, outcome in (({}, "parse_error"), (Reply(overflow=True), "context_overflow"),
                               ({"skill": None}, "parse_error")):
            with patch.object(self.runner, "_query", return_value=(reply, 0, 0, not reply)):
                ep = self.runner.run_episode(self.sid, "Dynamic_Hypergraph")
            q = _p1_episode_metrics(ep)
            self.assertGreater(q["calls"], 0)
            self.assertEqual(q["calls"], q["total_decs"])
            self.assertEqual(q["fallback_count"], q["calls"])
            self.assertEqual(q["hold_keep_decs"], 0)
            self.assertEqual(q["parse_fails"], q["calls"] if outcome == "parse_error" else 0)
            self.assertEqual(q["context_overflows"], q["calls"] - q["parse_fails"])
            actual = sum(t["step"] > .7 * q["max_steps"] and t["woken_count"] == 0
                         for t in ep["step_trace"])
            self.assertEqual(q["late_zero_wake_steps"], actual)
            for step in ep["step_trace"]:
                self.assertEqual(step["decision_step"] + 1, step["step"])
                for dc in step["decisions"].values():
                    self.assertEqual(dc["outcome"], outcome)
                    self.assertEqual(dc["source_xy"], dc["actual_xy"])

    def test_failure_during_running_move_really_continues(self):
        env = make_scenario(self.sid, noise_level="clean")
        uid = next(u for u in env.active_uids() if env.units[u].role == "DRONE")
        unit = env.units[uid]
        tx = 0 if unit.x >= 24 else 47

        def dispatch(prompt, **kwargs):
            obs = json.loads(prompt.split("Observation: ", 1)[1])
            if obs["step"] == 0 and obs["unit_id"] == uid:
                return {"skill": "MOVE_TO", "x": tx, "y": 20}, 3, 4, False
            return {}, 2, 3, True

        with patch.object(self.runner, "_query", side_effect=dispatch):
            ep = self.runner.run_episode(self.sid, "Dynamic_Hypergraph", force_poll_all=True)
        dc = ep["step_trace"][1]["decisions"][uid]
        self.assertEqual(dc["skill"], "KEEP")
        self.assertNotEqual(dc["source_xy"], dc["actual_xy"])
        self.assertTrue(dc["fallback"] and dc["parse_fail"])

    def test_no_imputed_drone_birth_or_shifted_message_clock(self):
        trace = [{"step": 1, "decisions": {"DR1": {"skill": "INSPECT_ZONE", "xy": [40, 40]}}},
                 {"step": 2, "decisions": {}, "woken_count": 1}]
        ep = {"evaluation": {"max_steps": 2}, "step_trace": trace,
              "messages": [{"sender": "DR1", "step": 1, "text": "fixed at base"}]}
        q = _p1_episode_metrics(ep)
        self.assertEqual(q["late_zero_wake_steps"], 0)
        self.assertEqual(q["unrecorded_decisions"], 1)
        self.assertEqual(q["dr_claim_bucket"], "position_or_time_unavailable")
        trace[0]["positions"] = {"DR1": {"start": [2, 2], "end": [8, 2]}}
        trace[1]["positions"] = {"DR1": {"start": [8, 2], "end": [14, 2]}}
        self.assertEqual(_p1_episode_metrics(ep)["dr_claim_bucket"], "moved_far_after_claim")
        ep["messages"][0]["step"] = 2
        self.assertEqual(_p1_episode_metrics(ep)["dr_claim_bucket"], "moved_far_before_claim")

    def test_context_limit_and_retry_metadata(self):
        def error(text):
            return urllib.error.HTTPError("http://unused.invalid", 400, "error", {}, io.BytesIO(text.encode()))

        body = {"choices": [{"message": {"content": '{"skill":"KEEP"}'}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 900, "completion_tokens": 5}}
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(body).encode()
        with patch("urllib.request.build_opener") as opener:
            opener.return_value.open.side_effect = [
                error("maximum context length is 1200 tokens (900 in the messages"), response,
                error('{"code":"context_length_exceeded"}'), error("unrelated invalid request")]
            reply, pt, ct, failed = self.runner._query("one")
            self.assertEqual((pt, ct, failed, reply.attempts, reply.finish_reason), (900, 5, False, 2, "stop"))
            req = opener.return_value.open.call_args_list[1].args[0]
            self.assertEqual(json.loads(req.data)["max_tokens"], 236)
            reply, pt, ct, failed = self.runner._query("two")
            self.assertTrue(reply.overflow and failed)
            self.assertEqual(pt + ct, 0)
            with self.assertRaises(urllib.error.HTTPError):
                self.runner._query("three")
        self.assertEqual(sanitize_fields({"x": "nan", "y": "inf", "count": "-inf"}),
                         {"x": None, "y": None, "count": 2})
