"""Unit tests & fairness audits for external SOTA MAS baselines and new scenarios.

Run with official langgraph on PYTHONPATH:
    PYTHONPATH=/home/gzy/.local/lib/mas_pkgs /data/gzy/venvs/vllm/bin/python -m unittest baselines/test_baselines.py -v
"""

from __future__ import annotations

import json
import unittest

from baselines.llm_client import OpenAICompatClient
from baselines.langgraph_supervisor import (
    P1_SUPERVISOR_PRIMER,
    P2_SUPERVISOR_PRIMER,
    run_p1_langgraph_supervisor,
    run_p2_langgraph_supervisor,
)
from baselines.shared_blackboard import (
    P1_BB_ADDENDUM,
    P2_BB_ADDENDUM,
    run_p1_shared_blackboard,
    run_p2_shared_blackboard,
)
from baselines.dylan_importance import (
    P1_DYLAN_ADDENDUM,
    P2_DYLAN_ADDENDUM,
    run_p1_dylan_importance,
    run_p2_dylan_importance,
    select_dylan_cohort,
)
from wildfire_bench.scenarios import ALL_16_SCENARIOS, ALL_17_SCENARIOS, ALL_19_SCENARIOS, ALL_20_SCENARIOS, BASELINE_STRESS_2_SCENARIOS, OVERLOAD_1_SCENARIO
from wildfire_bench.oracle_and_gates import run_all_7_gates
from coopetition_bench.oracle_and_gates import run_all_8_gates


def _mock_p1_supervisor(sys_p: str, usr_p: str) -> str:
    # Ensure zero Fog-of-War cheating: hidden_hotspots ground-truth must never appear un-scanned
    assert "is_real_fire" not in usr_p
    # Parse woken_units from JSON payload
    raw = usr_p.split("Centralized Supervisor State:\n", 1)[1]
    state = json.loads(raw)
    orders = {}
    for uid in state["woken_units"]:
        orders[uid] = {"skill": "HOLD", "x": None, "y": None, "msg_type": "NONE", "msg_to": "", "msg": ""}
    return json.dumps({"orders": orders})


def _mock_p2_supervisor(sys_p: str, usr_p: str) -> str:
    assert "is_lemon" not in usr_p
    assert "hidden_surcharge" not in usr_p
    state = json.loads(usr_p)
    orders = {}
    for uid in state["woken_units"]:
        orders[uid] = {"skill": "HOLD", "x": None, "y": None, "deal_action": None, "msg_type": "NONE", "msg_to": "", "msg": ""}
    return json.dumps({"orders": orders})


def _mock_agent(sys_p: str, usr_p: str) -> str:
    assert "is_lemon" not in usr_p
    assert "hidden_surcharge" not in usr_p
    return json.dumps({
        "skill": "HOLD", "x": None, "y": None,
        "bb_write": {"topic": "status", "content": "holding"},
        "msg_type": "PASSIVE_FYI", "msg_to": "ALL", "msg": "status update",
    })


class TestExternalBaselinesAndNewScenarios(unittest.TestCase):
    def test_official_langgraph_stategraph_p1_and_p2(self):
        c1 = OpenAICompatClient(mock_fn=_mock_p1_supervisor)
        r1 = run_p1_langgraph_supervisor("WF_Org_L3_CommandBlackoutRelay", c1, seed=42)
        self.assertEqual(r1["topology"], "LangGraph_Supervisor")
        self.assertEqual(r1["framework"], "langgraph.graph.StateGraph")
        self.assertGreater(r1["llm_usage"]["calls"], 0)
        self.assertEqual(r1["llm_usage"]["parse_fails"], 0)

        c2 = OpenAICompatClient(mock_fn=_mock_p2_supervisor)
        r2 = run_p2_langgraph_supervisor("CP_Org_L3_DualSecretCompartment", c2, seed=42)
        self.assertEqual(r2["topology"], "LangGraph_Supervisor")
        self.assertEqual(r2["framework"], "langgraph.graph.StateGraph")
        self.assertIn("norm_score", r2["probes"])
        self.assertEqual(r2["llm_usage"]["parse_fails"], 0)

    def test_shared_blackboard_p1_and_p2_leak_audit(self):
        c = OpenAICompatClient(mock_fn=_mock_agent)
        r1 = run_p1_shared_blackboard("WF_Org_L3_DualFrontCompartment", c, seed=42)
        self.assertEqual(r1["topology"], "Shared_Blackboard")
        self.assertGreater(r1["comm_summary"]["blackboard_writes"], 0)

        r2 = run_p2_shared_blackboard("CP_Org_L3_DualSecretCompartment", c, seed=42)
        self.assertEqual(r2["topology"], "Shared_Blackboard")
        self.assertGreater(r2["comm_summary"]["blackboard_entries"], 0)
        self.assertIn("norm_score", r2["probes"])

    def test_dylan_importance_ranking_and_pruning(self):
        # Unit test selection logic: never prune at t=0; prune bottom ~30% when |woken| >= 4
        scores = {"DR1": 0.95, "BD1": 0.88, "HELI1": 0.85, "FF1": 0.60, "FF2": 0.45, "FF3": 0.30}
        sel0, pr0 = select_dylan_cohort(scores, step_num=0)
        self.assertEqual(len(sel0), 6)
        self.assertEqual(len(pr0), 0)

        sel5, pr5 = select_dylan_cohort(scores, step_num=5, keep_ratio=0.70)
        self.assertEqual(sel5, ["DR1", "BD1", "HELI1", "FF1", "FF2"])
        self.assertEqual(pr5, ["FF3"])

        # End-to-end episode check on large 10-unit scenario
        c = OpenAICompatClient(mock_fn=_mock_agent)
        r1 = run_p1_dylan_importance("WF_Org_L3_DualFrontCompartment", c, seed=42)
        self.assertEqual(r1["topology"], "DyLAN_Importance")
        self.assertGreater(r1["comm_summary"]["dylan_pruned_calls"], 0)

        r2 = run_p2_dylan_importance("CP_Org_L3_DualSecretCompartment", c, seed=42)
        self.assertEqual(r2["topology"], "DyLAN_Importance")
        self.assertIn("norm_score", r2["probes"])

    def test_deconfounded_neutral_prompt_lengths(self):
        # No bloated strawman prompts, and strict exact-skill / deal-field parity with native primers!
        self.assertLess(len(P1_BB_ADDENDUM), 600)
        self.assertLess(len(P1_DYLAN_ADDENDUM), 600)
        self.assertLess(len(P2_BB_ADDENDUM), 600)
        self.assertLess(len(P2_DYLAN_ADDENDUM), 600)
        self.assertLess(len(P1_SUPERVISOR_PRIMER), 3200)
        self.assertLess(len(P2_SUPERVISOR_PRIMER), 4500)
        # Exact engine skill & schema regression guards
        self.assertIn("VERIFY_REPORT", P1_SUPERVISOR_PRIMER)
        self.assertIn("EXTINGUISH_ZONE", P1_SUPERVISOR_PRIMER)
        self.assertNotIn("VERIFY_ALERT", P1_SUPERVISOR_PRIMER)
        self.assertNotIn("WATER_DROP", P1_SUPERVISOR_PRIMER)
        self.assertIn("partner_fleet", P2_SUPERVISOR_PRIMER)
        self.assertNotIn("partner_uid", P2_SUPERVISOR_PRIMER)
        self.assertIn("EXECUTE_CONTRACT", P2_SUPERVISOR_PRIMER)

    def test_supervisor_dispatch_cap_defers_excess_orders(self):
        def _active_sup(sys_p: str, usr_p: str) -> str:
            import re
            uids = re.findall(r'"([A-Z]+[0-9]+)"', usr_p)
            orders = {u: {"skill": "INSPECT_ZONE" if u.startswith("DR") else "EXTINGUISH_ZONE", "x": 10, "y": 10, "msg_type": "NONE", "msg_to": "ALL", "msg": ""} for u in set(uids)}
            return json.dumps({"orders": orders})

        c = OpenAICompatClient(mock_fn=_active_sup)
        r = run_p1_langgraph_supervisor("WF_Scale_L3_MultiFrontOverload", c, seed=42, supervisor_dispatch_cap=2)
        self.assertEqual(r["llm_usage"]["supervisor_dispatch_cap"], 2)
        self.assertGreater(r["llm_usage"]["deferred_dispatches"], 0)

    def test_p2_baselines_match_mode_and_three_fleets(self):
        c_sup = OpenAICompatClient(mock_fn=_mock_p2_supervisor)
        c_ag = OpenAICompatClient(mock_fn=_mock_agent)
        for fn, cl, expected_topo in [
            (run_p2_langgraph_supervisor, c_sup, "LangGraph_Supervisor"),
            (run_p2_shared_blackboard, c_ag, "Shared_Blackboard"),
            (run_p2_dylan_importance, c_ag, "DyLAN_Importance"),
        ]:
            res = fn("CP_Org_L3_TriFleetSelectiveCoalition", cl, seed=42, match_mode="vs_strategic")
            self.assertEqual(res["topology"], expected_topo)
            self.assertEqual(res["match_mode"], "vs_strategic")
            self.assertIn("return_c", res["evaluation"])
            self.assertIn("norm_score", res["probes"])

    def test_new_scenarios_pass_all_gates(self):
        self.assertEqual(len(ALL_16_SCENARIOS), 16)
        self.assertEqual(len(ALL_17_SCENARIOS), 17)
        self.assertEqual(len(BASELINE_STRESS_2_SCENARIOS), 2)
        self.assertEqual(len(OVERLOAD_1_SCENARIO), 1)
        p1_gates = run_all_7_gates(seed=42, verbose=False, scenarios=ALL_20_SCENARIOS)
        self.assertTrue(p1_gates["all_7_gates_pass"], f"P1 19-scenario gates failed: {p1_gates}")
        p2_gates = run_all_8_gates(seed=42, verbose=False)
        self.assertTrue(p2_gates["all_8_gates_pass"], f"P2 14-scenario gates failed: {p2_gates}")


if __name__ == "__main__":
    unittest.main()
