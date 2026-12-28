"""Check the model-facing boundary without issuing network requests."""
import json
import unittest
from unittest.mock import Mock, patch

from baselines.langgraph_supervisor import run_p1_langgraph_supervisor
from wildfire_bench.engine import UNIT_SPECS
from wildfire_bench.eval_llm import WildfireBenchmarkRunner, map_primer
from wildfire_bench.scenarios import make_scenario


class FirstTick(Exception):
    pass


def collect_inputs(sid):
    """Exercise both complete prompt paths and stop before inference."""
    state, local = {}, {}
    client = Mock(enable_thinking=False, max_tokens=1024)

    def capture(system, prompt, **kwargs):
        state.update(json.loads(prompt.split("\n", 1)[1]))
        state["system"] = system
        raise FirstTick

    client.query = capture
    try:
        run_p1_langgraph_supervisor(sid, client, seed=42)
    except FirstTick:
        pass

    def unit_query(prompt, system_prompt, **kwargs):
        obs = json.loads(prompt.split("\nObservation: ", 1)[1])
        local[obs["unit_id"]] = (obs, system_prompt)
        if len(local) == len(state["woken_reports"]):
            raise FirstTick
        return {"skill": "HOLD"}, 0, 0, False

    runner = WildfireBenchmarkRunner("http://unused.invalid", "offline_test")
    with patch.object(runner, "_query", unit_query):
        try:
            runner.run_episode(sid, "Flat_Broadcast", seed=42)
        except FirstTick:
            pass
    return state, local


class WildfireInputsTest(unittest.TestCase):
    def test_reports_match_native_inputs(self):
        state, local = collect_inputs("WF_DynAgent_L2_CrossRiverRelay")
        self.assertTrue(local)
        self.assertEqual(set(local), set(state["woken_reports"]))
        for uid, (obs, system) in local.items():
            report = state["woken_reports"][uid]
            self.assertEqual(report["pos"], obs["xy"])
            for field in ("water", "carrying", "new_messages", "visible_civilians", "visible_fires"):
                self.assertEqual(report[field], obs[field])
            self.assertIn("(26,24)", system)
            self.assertIn("(26,24)", state["system"])
        self.assertIn(f"speed={UNIT_SPECS['DRONE']['speed']}", state["system"])
        self.assertTrue(state["supervisor_recent_alerts"])
        self.assertFalse(any("rx from None" in s for s in state["supervisor_recent_alerts"]))

    def test_large_map_uses_its_actual_dimensions(self):
        from wildfire_bench.engine import RIVER, STAGING
        env = make_scenario("WF_DynAgent_L2_CrossRiverRelay")
        env.height = env.width = 96
        env.terrain = [[0] * 96 for _ in range(96)]
        for row in env.terrain:
            row[48:50] = [RIVER, RIVER]
        env.terrain[48][50] = STAGING
        env.shelters = {"BASE": (4, 48)}
        text = map_primer(env)
        for fact in ("96x96", "x=48..49", "(50,48)", "BASE (4,48)"):
            self.assertIn(fact, text)
        for stale in ("48x48", "(26,24)", "speed=7"):
            self.assertNotIn(stale, text)

    def test_no_river_has_no_relay_pad(self):
        env = make_scenario("WF_DynTask_L2_SurgePreempt")
        self.assertIn("River: none", map_primer(env))
        self.assertNotIn("(26,24)", map_primer(env))
