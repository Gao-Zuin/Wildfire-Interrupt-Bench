"""Spatial invariants independent of the external ICS files."""
import unittest
from collections import Counter

from wildfire_bench.engine import FOREST, RIVER, STAGING, WATER, SHELTER, DynamicEvent, FireRegion, WildfireInterruptEnv
from wildfire_bench.scenarios import _apply_wildfire_seed_variation, _u


class SeedGeometryTest(unittest.TestCase):
    def world(self):
        w, h = 96, 80
        grid = [[FOREST] * w for _ in range(h)]
        for row in grid:
            row[48:50] = [RIVER, RIVER]
        grid[40][4], grid[40][50], grid[74][85] = SHELTER, STAGING, WATER
        return WildfireInterruptEnv(
            "test", "test", "test", w, h, grid,
            {"A": _u("A", "DRONE", 80, 72, "G"), "B": _u("B", "DRONE", 80, 73, "G")},
            {}, {}, {}, {"BASE": (4, 40)}, {"G": {"members": ["A", "B"], "leader": "A"}}, [],
            {"G": "Pad (50, 40) Fire (89, 77)"},
            [DynamicEvent("spawn", "SPAWN_CIVS", 7, {
                "civilians": [dict(x=89, y=77, relay_staging=[50, 40], target_shelter=[4, 40])],
                "alert_text": "At (89,77), pad (50,40) and base (4,40).",
            })])

    def test_bijective_map_briefings_and_events(self):
        for seed in (42, 137, 2025, 1, 3):
            e = self.world()
            e.fires = {(89, y): i for i, y in enumerate((0, 1, 45, 46, 76, 77, 78, 79), 1)}
            e.regions["zone"] = FireRegion("zone", "initial", (89, 77), 5, 0, 31)
            e.fire_region_map = {xy: "zone" for xy in e.fires}
            terrain = Counter(v for row in e.terrain for v in row)
            _apply_wildfire_seed_variation(e, seed)
            self.assertEqual(terrain, Counter(v for row in e.terrain for v in row))
            self.assertEqual(len(e.fires), 8)
            self.assertEqual(set(e.fires), set(e.fire_region_map))
            self.assertEqual(len({(u.x, u.y) for u in e.units.values()}), 2)
            self.assertEqual(e.terrain[40][50], STAGING)
            p = e.dynamic_events[0].payload
            c = p["civilians"][0]
            point = (c["x"], c["y"])
            self.assertEqual(e.fires[point], 6)
            for line in (e.units["A"].message_history[0]["text"], p["alert_text"]):
                self.assertIn(f"({point[0]},{point[1]})", line.replace(" ", ""))
                self.assertIn("(50,40)", line.replace(" ", ""))
            fire_copy = dict(e.fires)
            _apply_wildfire_seed_variation(e, seed)
            self.assertEqual(e.fires, fire_copy)


    def test_realistic_noise_sources_and_scaled_anchors(self):
        from real_world_grounding.operational_noise import apply_p1_realistic_noise
        env = self.world()
        env.compiled_timeline_log = [{"event_id": "spawn", "t": 7, "source": {"report_id": "r"}}]
        apply_p1_realistic_noise(env, seed=137)
        self.assertEqual([e.event_id for e in env.dynamic_events],
                         [r["event_id"] for r in env.compiled_timeline_log])
        points = set()
        for event, row in zip(env.dynamic_events, env.compiled_timeline_log):
            if event.kind == "UNVERIFIED_REPORT":
                x, y = event.payload["center"]
                self.assertIn(x, (40, 56))
                self.assertIn(y, (10, 70))
                self.assertIn(f"({x},{y})", event.payload["alert_text"])
                self.assertEqual(row["simulation_basis"], "synthetic_noise")
                self.assertIsNone(row["source"])
                points.add((x, y))
        self.assertEqual(len(points), 2)
