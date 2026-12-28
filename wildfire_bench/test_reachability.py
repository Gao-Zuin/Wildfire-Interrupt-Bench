"""Regressions for supported macros with an unreachable target."""
import unittest

from wildfire_bench.engine import FOREST, RIVER, WATER, WildfireInterruptEnv
from wildfire_bench.scenarios import _u
from wildfire_bench.topology import WildfireCommGraph


class MotionTest(unittest.TestCase):
    def setUp(self):
        grid = [[FOREST] * 20 for _ in range(12)]
        for row in grid:
            row[10:12] = [RIVER, RIVER]
        units = {uid: _u(uid, role, 2, y, "team")
                 for y, (uid, role) in enumerate(
                     [("BD", "BULLDOZER"), ("FF", "FIREFIGHTER"), ("HELI", "HELICOPTER")], 4)}
        env = WildfireInterruptEnv("motion", "test", "test", 20, 12, grid, units, {}, {}, {},
                                   {"BASE": (1, 1)},
                                   {"team": {"members": list(units), "leader": "FF", "objective": "test"}},
                                   [], spread_interval=0)
        self.env = env
        self.graph = WildfireCommGraph(env.initial_groups)

    def tick(self, uid, skill="KEEP", x=8, y=4):
        woken = self.env.get_wakeup_units()
        self.env.assign_macro(uid, {"skill": skill, "x": x, "y": y})
        self.env.clear_wakeup_flags(list(woken))
        self.env.step_world(self.graph, len(woken), woken)
        return self.env.units[uid].active_macro

    def test_distant_and_near_bank_without_accidental_cuts(self):
        for uid, skill in (("BD", "CUT_FIREBREAK"), ("FF", "MOVE_TO"),
                           ("FF", "EXTINGUISH_ZONE"), ("FF", "EVACUATE_ZONE")):
            for x in (12, 19):
                m = self.tick(uid, skill, x)
                self.assertEqual((m.status, m.note), ("BLOCKED", "unreachable_river"))
                self.assertIn("MACRO_BLOCKED:UNREACHABLE_RIVER", self.env.get_wakeup_units()[uid])
                self.assertEqual(self.env.units[uid].x, 2)
        self.assertEqual(self.env.trees_cut, 0)
        self.assertEqual(self.tick("BD", "CUT_FIREBREAK", 4).status, "RUNNING")
        self.assertEqual(self.tick("BD").status, "COMPLETED")
        self.assertEqual(self.env.trees_cut, 2)

    def test_bridge_and_aircraft_are_passable(self):
        self.tick("HELI", "MOVE_TO", 17)
        self.tick("HELI")
        self.assertEqual(self.tick("HELI").status, "COMPLETED")
        self.env.terrain[2][10:12] = [FOREST, FOREST]
        self.tick("BD", "MOVE_TO", 17)
        for _ in range(7):
            if self.env.units["BD"].active_macro.status != "RUNNING":
                break
            self.tick("BD")
        self.assertEqual(self.env.units["BD"].active_macro.status, "COMPLETED")

    def test_transient_obstacle_and_wait_limit(self):
        self.env.fires = {(4, y): 1 for y in range(12)}
        self.env.units["BD"].x = 3
        self.assertEqual(self.tick("BD", "MOVE_TO").note, "route_obstructed_retry")
        self.env.fires.clear()
        self.assertEqual(self.tick("BD").stalled_steps, 0)
        self.assertEqual(self.tick("BD").status, "COMPLETED")
        self.env.units["BD"].x = 3
        for row in self.env.terrain:
            row[4] = WATER
        self.assertEqual(self.tick("BD", "MOVE_TO").status, "RUNNING")
        macro = self.tick("BD", "MOVE_TO")
        self.assertEqual((macro.status, macro.note), ("BLOCKED", "no_passable_path"))
        self.assertIn("MACRO_BLOCKED:NO_PASSABLE_PATH", self.env.get_wakeup_units()["BD"])

    def test_refill_and_spray_are_progress(self):
        self.env.fires = {(3, 5): 3}
        u = self.env.units["FF"]
        u.water = 0
        self.env.terrain[5][1] = WATER
        self.tick("FF", "EXTINGUISH_ZONE", 3, 5)
        self.assertEqual(u.last_exec_action, "REFILL_WATER")
        for _ in range(3):
            m = self.tick("FF")
            self.assertTrue(u.last_exec_action.startswith("SPRAY"))
            self.assertEqual(m.stalled_steps, 0)
        self.assertFalse(self.env.fires)
