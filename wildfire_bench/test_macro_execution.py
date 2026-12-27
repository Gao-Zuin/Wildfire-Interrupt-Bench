"""Regression tests for event-driven wildfire macro execution."""
import unittest

from wildfire_bench.engine import MacroTask
from wildfire_bench.scenarios import make_scenario
from wildfire_bench.topology import WildfireCommGraph


class TestMacroExecution(unittest.TestCase):
    def setUp(self):
        self.env = make_scenario("WF_Pathology_L2_StaleCoordDrift", seed=42, noise_level="clean")
        self.graph = WildfireCommGraph(self.env.initial_groups, topology_mode="Siloed_3Hop")

    def tick(self, **orders):
        # Match the runner: clear this turn's wakeups *after* assigning orders.
        woken = self.env.get_wakeup_units()
        for uid, cmd in orders.items():
            self.env.assign_macro(uid, cmd)
        self.env.clear_wakeup_flags(list(woken))
        self.env.step_world(self.graph, len(woken), woken)
        return self.env.get_wakeup_units()

    def test_stale_coord_fly_to_wakes_helicopter_and_allows_retry(self):
        # HELI2 joins at t=4 and wakes from HOLD at t=10 in the archived run.
        for _ in range(4):
            self.tick()
        self.tick(HELI2={"skill": "HOLD"})
        for _ in range(5):
            self.tick()
        self.assertIn("WATCHDOG", self.env.get_wakeup_units()["HELI2"])

        woken = self.tick(HELI2={"skill": "FLY_TO", "x": 13, "y": 11})
        heli = self.env.units["HELI2"]
        self.assertEqual((heli.x, heli.y), (5, 24))
        self.assertEqual(heli.active_macro.status, "BLOCKED")
        self.assertIn("MACRO_BLOCKED", woken["HELI2"])
        obs = self.env.get_agent_observation("HELI2", self.graph)
        self.assertEqual(obs["active_macro"]["note"], "unknown_skill")

        self.tick(HELI2={"skill": "MOVE_TO", "x": 13, "y": 11})
        self.assertEqual(heli.active_macro.status, "RUNNING")
        self.tick(HELI2={"skill": "KEEP"})
        self.assertEqual(heli.active_macro.status, "COMPLETED")
        self.assertLessEqual(max(abs(heli.x - 13), abs(heli.y - 11)), 1)

    def test_unknown_skill_is_rejected_before_coordinate_checks(self):
        for cmd in (
            {"skill": "MOVE", "x": 13, "y": 11},
            {"skill": "URGENT_INTERRUPT"},
            {"skill": "invented", "x": 1, "y": 2},
        ):
            with self.subTest(cmd=cmd):
                woken = self.tick(BD1=cmd)
                macro = self.env.units["BD1"].active_macro
                self.assertEqual(macro.status, "BLOCKED")
                self.assertEqual(macro.note, "unknown_skill")
                self.assertIn("MACRO_BLOCKED", woken["BD1"])

    def test_legacy_running_unknown_macro_cannot_stall(self):
        unit = self.env.units["BD1"]
        unit.active_macro = MacroTask(skill="MOVE", x=13, y=11)
        woken = self.tick()
        self.assertEqual(unit.active_macro.status, "BLOCKED")
        self.assertIn("MACRO_BLOCKED", woken["BD1"])

    def test_unknown_replacement_does_not_cancel_valid_work(self):
        self.tick(BD1={"skill": "MOVE_TO", "x": 5, "y": 24})
        unit = self.env.units["BD1"]
        original = unit.active_macro
        self.assertEqual(original.status, "RUNNING")
        before = (unit.x, unit.y)
        unit.pending_interrupts.append("INBOX_MESSAGE")
        woken = self.tick(BD1={"skill": "MOVE", "x": 1, "y": 1})
        self.assertIs(unit.active_macro, original)
        self.assertNotEqual((unit.x, unit.y), before)
        self.assertIn("MACRO_REJECTED:UNKNOWN_SKILL:MOVE", woken["BD1"])
        woken = self.tick(BD1={"skill": "KEEP"})
        self.assertNotIn("MACRO_REJECTED:UNKNOWN_SKILL:MOVE", woken.get("BD1", []))

    def test_known_alias_and_missing_coordinates_keep_existing_behavior(self):
        self.tick(BD1={"skill": "cut"})
        macro = self.env.units["BD1"].active_macro
        self.assertEqual(macro.skill, "CUT_FIREBREAK")
        self.assertEqual(macro.note, "missing_coordinates")
