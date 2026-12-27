"""Regression tests for wildfire radio routing, feedback and the legacy control."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from wildfire_bench.eval_llm import WildfireBenchmarkRunner, main
from wildfire_bench.scenarios import make_scenario
from wildfire_bench.topology import WildfireCommGraph


SCENARIO = "WF_Compound_L3_TripleInterrupt"
FAILED = "MESSAGE_DELIVERY_FAILED"


class TestMessageDelivery(unittest.TestCase):
    def setUp(self):
        self.env = make_scenario(SCENARIO, seed=42, noise_level="clean")
        self.graph = WildfireCommGraph(self.env.initial_groups, "Dynamic_Hypergraph",
                                       self.env.bridge_uids)
        for _ in range(17):
            self.tick()

    def tick(self):
        woken = self.env.get_wakeup_units()
        for uid in woken:
            self.env.assign_macro(uid, {"skill": "HOLD"})
        self.env.clear_wakeup_flags(list(woken))
        self.env.step_world(self.graph, len(woken), woken)
        return self.env.get_wakeup_units()

    def test_triple_interrupt_reject_then_form_group_and_retry(self):
        active = self.env.active_uids()
        self.assertEqual(self.graph.shortest_hops("FF5", "HELI2", active), 2)
        self.env.units["FF5"].pending_interrupts.append("INBOX_MESSAGE")
        result = self.env.deliver_peer_message("FF5", "HELI2", "airlift", self.graph)
        self.assertEqual(result, ([], "rejected"))
        self.assertFalse(any(self.env.next_tick_messages.values()))
        self.assertNotIn(FAILED, self.env.get_wakeup_units()["FF5"])
        self.assertIn(FAILED, self.tick()["FF5"])
        obs = self.env.get_agent_observation("FF5", self.graph)
        self.assertEqual(obs["delivery_failures"][0]["failed_targets"], {"HELI2": "NO_CROSS_SQUAD_LINK"})
        self.assertEqual(self.graph.total_deliveries, 0)

        self.assertTrue(self.graph.create_temp_group("rescue", ["FF5", "HELI2"], "FF5", active))
        result = self.env.deliver_peer_message("FF5", "HELI2", "retry", self.graph)
        self.assertEqual(result, (["HELI2"], "direct"))
        woken = self.tick()
        self.assertIn("INBOX_MESSAGE", woken["HELI2"])
        self.assertNotIn(FAILED, woken.get("FF5", []))
        self.assertNotIn("delivery_failures", self.env.get_agent_observation("FF5", self.graph))
        self.assertEqual(self.env.units["HELI2"].message_history[-1]["text"], "retry")
        self.assertTrue(self.graph.dissolve_temp_group("rescue"))
        self.assertEqual(self.graph.route_message("FF5", "HELI2", active), ([], "rejected"))

    def test_partial_passive_delivery_reports_only_failed_targets(self):
        result = self.env.deliver_peer_message(
            "FF5", ["FF6", "FF6", "HELI2", "HELI1"], "FYI", self.graph, urgent=False,
        )
        self.assertEqual(result, (["FF6"], "partial"))
        woken = self.tick()
        self.assertIn(FAILED, woken["FF5"])
        self.assertNotIn("INBOX_MESSAGE", woken.get("FF6", []))
        self.assertEqual(self.env.units["FF6"].message_history[-1]["text"], "FYI")
        receipt = self.env.get_agent_observation("FF5", self.graph)["delivery_failures"][0]
        self.assertEqual(receipt["recips"], ["FF6"])
        self.assertEqual(receipt["failed_targets"], {
            "HELI2": "NO_CROSS_SQUAD_LINK", "HELI1": "TARGET_UNAVAILABLE",
        })
        self.assertEqual(self.graph.total_deliveries, 1)
        self.assertEqual(self.graph.routing_modes["partial"], 1)

    def test_existing_routes_and_unavailable_targets(self):
        active = self.env.active_uids()
        route = self.graph.route_message
        self.assertEqual(route("FF5", "team_gamma", active), (["FF6"], "edge"))
        self.assertEqual(route("FF5", "FF6,FF1", active), (["FF1", "FF6"], "multi_target"))
        self.assertEqual(route("FF5", "ALL", active), (["FF1", "FF3", "FF6"], "all"))
        for bad in ("team_alpha", "unknown", "FF5", [], " ", None):
            with self.subTest(target=bad):
                self.assertEqual(route("FF5", bad, active), ([], "rejected"))
        self.assertEqual(route("FF5", "FF1", ["FF5"]), ([], "rejected"))
        self.assertEqual(sum(self.graph.routing_modes.values()), self.graph.total_messages_sent)
        flat = WildfireCommGraph(self.env.initial_groups, "Flat_Broadcast")
        self.assertEqual(flat.route_message("FF5", "FF1", active), (sorted(set(active) - {"FF5"}), "all"))

    def test_legacy_fallback_does_not_trigger_sender_interrupt(self):
        self.graph = WildfireCommGraph(self.env.initial_groups, "Dynamic_Hypergraph", routing_policy="fallback")
        expected = ["FF1", "FF3", "FF6"]
        result = self.env.deliver_peer_message("FF5", "HELI2", "airlift", self.graph)
        self.assertEqual(result, (expected, "fallback"))
        woken = self.tick()
        self.assertNotIn(FAILED, woken.get("FF5", []))
        for uid in expected:
            self.assertIn("INBOX_MESSAGE", woken[uid])
        self.assertEqual(self.graph.routing_modes["fallback"], 1)
        self.assertEqual(self.graph.total_deliveries, 3)

    def test_multiple_failures_are_private_and_coalesced(self):
        graph = WildfireCommGraph(self.env.initial_groups, "Siloed_3Hop")
        for target in ("HELI2", "DR1"):
            self.env.deliver_peer_message("FF5", target, "request", graph)
        self.assertEqual(self.tick()["FF5"].count(FAILED), 1)
        failures = self.env.get_agent_observation("FF5", graph)["delivery_failures"]
        self.assertEqual([f["msg_to"] for f in failures], ["HELI2", "DR1"])
        self.assertNotIn("delivery_failures", self.env.get_agent_observation("FF1", graph))
        self.assertNotIn(FAILED, self.tick().get("FF5", []))


class TestRoutingEvaluation(unittest.TestCase):
    @staticmethod
    def query(prompt, **kwargs):
        obs = json.loads(prompt.split("Observation: ", 1)[1])
        cmd = {"skill": "HOLD"}
        if obs["unit_id"] == "FF5" and obs["step"] == 6:
            cmd.update(msg_type="URGENT_INTERRUPT", msg_to="HELI2", msg="airlift")
        if obs.get("delivery_failures"):
            cmd.update(org_action={"op": "FORM_GROUP", "group_id": "tmp_help", "members": ["FF5", "HELI2"]},
                       msg_type="URGENT_INTERRUPT", msg_to="HELI2", msg="retry")
        return cmd, 1, 1, False

    def test_cli_logs_retry_and_resumes_policies_separately(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict("os.environ"), \
                patch.object(WildfireBenchmarkRunner, "_query", side_effect=self.query) as query:
            args = ["eval_llm", "--model", "mock", "--out-dir", directory, "--scenarios", SCENARIO,
                    "--topos", "Dynamic_Hypergraph", "--workers", "1", "--resume"]
            for flags in (["--routing-policy", "fallback"], []):
                with patch("sys.argv", args + flags):
                    main()
            episodes = {}
            for path in Path(directory).glob("eval*json"):
                data = json.loads(path.read_text(encoding="utf-8"))
                episodes[data["comm_summary"]["routing_policy"]] = data
            control, = episodes["fallback"]["messages"]
            self.assertEqual(control["routing_mode"], "fallback")
            self.assertEqual(control["recips"], ["FF1", "FF3", "FF6"])
            failed, retry = episodes["strict"]["messages"]
            self.assertEqual(failed["failed_targets"], {"HELI2": "NO_CROSS_SQUAD_LINK"})
            self.assertEqual(failed["recips"], [])
            self.assertEqual(retry["step"], failed["step"] + 1)
            self.assertEqual(retry["recips"], ["HELI2"])
            query.reset_mock()
            with patch("sys.argv", args):
                main()
            query.assert_not_called()
