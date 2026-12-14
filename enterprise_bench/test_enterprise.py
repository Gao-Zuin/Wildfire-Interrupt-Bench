"""Unit tests for Enterprise-Bench (8 Zero-Grid Scenarios & Procedural Splits)."""

import unittest
from enterprise_bench.engine import ENT_8_SCENARIOS, EnterpriseWarRoomEnv
from enterprise_bench.gates import run_all_5_enterprise_gates, run_all_enterprise_gates


class TestEnterpriseBench(unittest.TestCase):
    def test_all_5_mathematical_necessity_gates(self):
        ok, details = run_all_5_enterprise_gates(seed=42, verbose=False)
        self.assertTrue(ok, f"Enterprise gates failed: {details['gates']}")

    def test_all_8_enterprise_scenarios_and_procedural_seeds(self):
        self.assertEqual(len(ENT_8_SCENARIOS), 8)
        ok, details = run_all_enterprise_gates(seeds=(42, 1000, 1001), verbose=False)
        self.assertTrue(ok, f"All-8 enterprise gates failed: {details['gates']}")

    def test_fog_of_war_no_secret_leak_in_obs(self):
        for sid in ENT_8_SCENARIOS:
            env = EnterpriseWarRoomEnv(seed=42, scenario_id=sid)
            for uid in env.agents:
                obs = env.get_observation(uid)
                raw = str(obs)
                self.assertNotIn("is_false_alarm", raw)
                self.assertNotIn("vendor_min_accept_usd", raw)
                self.assertNotIn("required_config_rev", raw)
                self.assertNotIn("pricing-q4-bid", raw)
                self.assertNotIn("ma-term-sheet", raw)
                self.assertNotIn("is_lemon", raw)

    def test_rbac_blocks_unauthorized_tool_calls(self):
        env = EnterpriseWarRoomEnv(seed=42)
        res = env.execute_tool("VEN_CLOUD", "DEPLOY_HOTFIX", {"config_rev": "rev-42"})
        self.assertFalse(res["ok"])
        self.assertIn("RBAC_DENIED", res["error"])


if __name__ == "__main__":
    unittest.main()
