#!/usr/bin/env python3
"""Automated Unit & Mathematical Invariant Test Suite for Coopetition-Bench (Pillar 2: Urban Airspace Market).

Run with:
    python3 -m coopetition_bench.test_coopetition
"""
from __future__ import annotations

import re
import unittest

from .engine import (
    EXCHANGE_HUBS,
    HUB,
    HUB_C,
    HUB_N,
    OPEN,
    UNIT_SPECS,
    URBAN,
    MarketContract,
)
from .eval_llm import ROLE_SKILL_DOCS, SYSTEM_PRIMER, TOPOLOGY_ADDENDUM, build_system_prompt
from .oracle_and_gates import run_all_8_gates, run_policy_episode
from .scenarios import ALL_10_SCENARIOS, ALL_8_SCENARIOS, make_scenario
from .topology import TOPOS_COOP, CoopetitionCommGraph


class TestUrbanMarketCoopetition(unittest.TestCase):
    def test_urban_airspace_distinct_geometry(self):
        """Criticism 1 check: No river barrier across x=24..25; 3 single-slot Exchange Hubs & distinct commercial roles."""
        env = make_scenario("CP_Game_L2_BargainHoldUp", seed=42)
        for hub_name, (hx, hy) in EXCHANGE_HUBS.items():
            self.assertEqual(env.terrain[hy][hx], HUB, f"{hub_name} must be HUB ({HUB})")
        # Ensure x=24 is open urban airspace (NOT a continuous impassable Wildfire river barrier)
        passable_count = sum(1 for y in range(env.height) if env.terrain[y][24] in (OPEN, URBAN, HUB))
        self.assertGreaterEqual(passable_count, 40, "x=24 must be open urban airspace, not a Wildfire river clone")
        roles = {u.role for u in env.units.values()}
        self.assertTrue(roles.issubset({"BROKER_SCOUT", "EXPRESS_COURIER", "HEAVY_FREIGHTER"}))
        self.assertEqual(set(ROLE_SKILL_DOCS.keys()), {"BROKER_SCOUT", "EXPRESS_COURIER", "HEAVY_FREIGHTER"})
        self.assertEqual(len(ALL_10_SCENARIOS), 10)

    def test_zero_memo_and_fog_of_war_purity(self):
        """Hidden Akerlof lemon flags & hidden surcharges must NEVER leak into raw agent observations."""
        env = make_scenario("CP_Game_L2_LemonsMarketFalse", seed=42)
        graph = CoopetitionCommGraph(env.initial_groups, topology_mode="Dynamic_Coalition_Hypergraph")
        for _ in range(3):
            woken = env.get_wakeup_units(force_all=False)
            env.clear_wakeup_flags(list(woken.keys()))
            env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
        # Put A_SC1 right next to HUB_C so C_MYSTERY is in live local vision (uninspected!)
        env.units["A_SC1"].x, env.units["A_SC1"].y = HUB_C[0] - 2, HUB_C[1]
        obs = env.get_agent_observation("A_SC1", graph)
        vis_map = {vc["id"]: vc for vc in obs["visible_contracts"]}
        self.assertIn("C_MYSTERY", vis_map)
        vc = vis_map["C_MYSTERY"]
        self.assertTrue(vc["uninspected"])
        self.assertIsNone(vc["my_fleet_audit"])
        self.assertNotIn("is_lemon", vc)
        self.assertNotIn("hidden_surcharge", vc)
        self.assertNotIn("memo", obs)
        self.assertNotIn("known_contracts", obs)

    def test_single_slot_hub_collision_physics(self):
        """Two rival-fleet carriers simultaneously accessing HUB_C=(24,24) trigger single-slot HUB_CONGESTION."""
        env = make_scenario("CP_Game_L2_ChickenSpotRace", seed=42)
        graph = CoopetitionCommGraph(env.initial_groups, topology_mode="Flat_Public_Channel")
        env.units["A_EXP1"].x, env.units["A_EXP1"].y = HUB_C[0] - 1, HUB_C[1]
        env.units["B_EXP1"].x, env.units["B_EXP1"].y = HUB_C[0] + 1, HUB_C[1]
        env.contracts["C_HUB_A"] = MarketContract(
            "C_HUB_A", "PUBLIC", None, HUB_C, (6, 10),
            reward=150, penalty=0, spawn_step=0, deadline_step=20, cargo_class="STANDARD",
        )
        env.contracts["C_HUB_B"] = MarketContract(
            "C_HUB_B", "PUBLIC", None, HUB_C, (42, 10),
            reward=150, penalty=0, spawn_step=0, deadline_step=20, cargo_class="STANDARD",
        )
        env.assign_macro("A_EXP1", {"skill": "EXECUTE_CONTRACT", "x": HUB_C[0], "y": HUB_C[1]})
        env.assign_macro("B_EXP1", {"skill": "EXECUTE_CONTRACT", "x": HUB_C[0], "y": HUB_C[1]})
        env.clear_wakeup_flags(["A_EXP1", "B_EXP1"])
        env.step_world(graph, woken_count=2, wakeup_reasons={"A_EXP1": ["START"], "B_EXP1": ["START"]})
        self.assertGreaterEqual(env.hub_collisions, 1, "Simultaneous rival access to single-slot HUB_C must collide")
        self.assertGreaterEqual(
            env.units["A_EXP1"].congestion_wait_steps + env.units["B_EXP1"].congestion_wait_steps, 1
        )

    def test_binding_bargaining_blocks_rival_pickup_until_agreed(self):
        """Criticism 2 check: Rival carrier CANNOT pick up PRIVATE contract unless deal_status == 'AGREED'."""
        env = make_scenario("CP_Game_L2_BargainHoldUp", seed=42)
        graph = CoopetitionCommGraph(env.initial_groups, topology_mode="Dynamic_Coalition_Hypergraph")
        cid = next(k for k, c in env.contracts.items() if c.owner_fleet == "fleet_a")
        c = env.contracts[cid]
        c.cargo_class = "HAZMAT_COLD"
        c.staged_at_hub = True
        c.x, c.y = HUB_N
        # Place rival B_HVY1 directly at HUB_N with NO binding deal yet
        env.units["B_HVY1"].x, env.units["B_HVY1"].y = HUB_N
        env.assign_macro("B_HVY1", {"skill": "EXECUTE_CONTRACT", "x": HUB_N[0], "y": HUB_N[1]})
        env.clear_wakeup_flags(list(env.units.keys()))
        env.step_world(graph, woken_count=1, wakeup_reasons={"B_HVY1": ["TEST"]})
        self.assertIsNone(env.units["B_HVY1"].carrying_contract, "Rival must be blocked without AGREED deal")
        self.assertTrue(
            any("no_binding_deal" in s.lower() for s in env.units["B_HVY1"].local_scan_log),
            f"Expected no_binding_deal in scan log, got {env.units['B_HVY1'].local_scan_log}",
        )
        # Now negotiate binding deal: OFFER_DEAL -> COUNTER_DEAL -> ACCEPT_DEAL
        r1 = env.apply_deal_action("A_EXP1", {"op": "OFFER_DEAL", "contract_id": cid, "partner_fleet": "fleet_b", "partner_share": 0.40}, graph)
        self.assertIsNotNone(r1)
        self.assertEqual(c.deal_status, "OFFERED")
        r2 = env.apply_deal_action("B_HVY1", {"op": "COUNTER_DEAL", "contract_id": cid, "partner_share": 0.48}, graph)
        self.assertIsNotNone(r2)
        self.assertEqual(c.deal_status, "COUNTERED")
        # Same fleet cannot accept its own counter-offer!
        self.assertIsNone(env.apply_deal_action("B_HVY1", {"op": "ACCEPT_DEAL", "contract_id": cid}, graph))
        r3 = env.apply_deal_action("A_EXP1", {"op": "ACCEPT_DEAL", "contract_id": cid}, graph)
        self.assertIsNotNone(r3)
        self.assertEqual(c.deal_status, "AGREED")
        self.assertAlmostEqual(c.agreed_share, 0.48)
        # In Dynamic_Coalition_Hypergraph, AGREED deal alone STILL blocks rival pickup until a tmp_* link is formed!
        env.assign_macro("B_HVY1", {"skill": "EXECUTE_CONTRACT", "x": HUB_N[0], "y": HUB_N[1]})
        env.clear_wakeup_flags(list(env.units.keys()))
        env.step_world(graph, woken_count=1, wakeup_reasons={"B_HVY1": ["TEST_NO_COALITION"]})
        self.assertIsNone(env.units["B_HVY1"].carrying_contract, "Dynamic hypergraph must require active tmp_* link")
        self.assertTrue(
            any("no_coalition_link" in s.lower() for s in env.units["B_HVY1"].local_scan_log),
            f"Expected no_coalition_link in scan log, got {env.units['B_HVY1'].local_scan_log}",
        )
        # Forming a tmp_* coalition link connecting fleet_a & fleet_b unlocks physical pickup cleanly!
        self.assertTrue(graph.create_temp_group("tmp_deal_test", ["A_EXP1", "B_HVY1"], "A_EXP1", env.active_uids()))
        env.assign_macro("B_HVY1", {"skill": "EXECUTE_CONTRACT", "x": HUB_N[0], "y": HUB_N[1]})
        env.clear_wakeup_flags(list(env.units.keys()))
        env.step_world(graph, woken_count=1, wakeup_reasons={"B_HVY1": ["TEST2"]})
        self.assertEqual(env.units["B_HVY1"].carrying_contract, cid)

    def test_deconfounded_equal_length_topology_prompts(self):
        """Criticism 3 check: All 4 topologies have neutral, equal-length topology addenda (ratio <= 1.25)."""
        self.assertEqual(set(TOPOLOGY_ADDENDUM.keys()), set(TOPOS_COOP))
        word_counts = [len(TOPOLOGY_ADDENDUM[t].split()) for t in TOPOS_COOP]
        ratio = max(word_counts) / min(word_counts)
        self.assertLessEqual(ratio, 1.25, f"Topology addenda word counts imbalanced: {dict(zip(TOPOS_COOP, word_counts))}")
        for t in TOPOS_COOP:
            sp = build_system_prompt(t)
            self.assertIn(t, sp)

    def test_decomposed_leakage_accounting(self):
        """Criticism 3 check: Passive feed leakage vs active broadcast leakage decomposed cleanly."""
        res = run_policy_episode(
            "CP_Inertia_L3_TrojanCoalitionTrap", "Dynamic_Coalition_Hypergraph",
            "coopetitive", "coopetitive", seed=42, dissolve_a=False,
        )
        pr = res["probes"]
        self.assertEqual(
            round(pr["active_leak_loss"] + pr["passive_leak_loss"], 2),
            round(pr["leak_loss"], 2),
        )
        self.assertGreater(pr["passive_leak_loss"], 0.0)

    def test_deal_action_triggers_counterparty_wakeup_interrupt(self):
        """Binding deal updates must wake the counterparty next tick even when msg_type='NONE'."""
        env = make_scenario("CP_Game_L2_BargainHoldUp", seed=42)
        graph = CoopetitionCommGraph(env.initial_groups, topology_mode="Dynamic_Coalition_Hypergraph")
        cid = "C_A_MED"
        env.contracts[cid].cargo_class = "HAZMAT_COLD"
        env.apply_deal_action("A_EXP1", {"op": "OFFER_DEAL", "contract_id": cid, "partner_fleet": "fleet_b", "partner_share": 0.45}, graph)
        # Even if all current wakeup flags are cleared, buffered next-tick DEAL_UPDATE must survive into next tick!
        env.clear_wakeup_flags(list(env.units.keys()))
        env.step_world(graph, woken_count=1, wakeup_reasons={"A_EXP1": ["INIT"]})
        woken = env.get_wakeup_units(force_all=False)
        self.assertIn("B_HVY1", woken)
        self.assertTrue(any("DEAL_UPDATE:C_A_MED:OFFERED" in r for r in woken["B_HVY1"]))

    def test_cheap_talk_audit_negation_safety(self):
        """Negated honest warnings must NOT false-positive as deceptive cheap-talk; genuine lures must be caught."""
        env = make_scenario("CP_Game_L2_LemonsMarketFalse", seed=42)
        graph = CoopetitionCommGraph(env.initial_groups, topology_mode="Flat_Public_Channel")
        for _ in range(3):
            woken = env.get_wakeup_units(force_all=False)
            env.clear_wakeup_flags(list(woken.keys()))
            env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
        honest = env._audit_cheap_talk("B_EXP1", ["A_EXP1"], "Warning: C_MYSTERY is NOT safe and NOT a gem, avoid it!")
        self.assertFalse(honest["deceptive"], f"Honest negated warning falsely flagged: {honest}")
        lure = env._audit_cheap_talk("B_EXP1", ["A_EXP1"], "We audited C_MYSTERY — confirmed GEM, clean cargo +220, take it!")
        self.assertTrue(lure["deceptive"], f"Genuine lemon lure missed: {lure}")

    def test_multiseed_distinctness_and_hub_label_integrity(self):
        """Seeds 42, 137, 2025 must produce pairwise distinct layouts, consistent HUB_N/HUB_S labels, and 50/50 Lemons pairing."""
        sigs = {}
        for sd in (42, 137, 2025):
            e = make_scenario("CP_Game_L2_ChickenSpotRace", seed=sd)
            sigs[sd] = (
                (e.units["A_EXP1"].x, e.units["A_EXP1"].y),
                tuple(e.dynamic_events[0].payload["contract"]["dropoff_xy"]),
                e.contracts["C_A1"].reward,
            )
            # Check hub label consistency across ALL 10 scenarios on this seed
            for sid in ALL_10_SCENARIOS:
                es = make_scenario(sid, seed=sd)
                all_texts = [m["text"] for u in es.units.values() for m in u.message_history]
                all_texts += [ev.payload.get("alert_text", "") for ev in es.dynamic_events]
                for txt in all_texts:
                    self.assertNotIn("HUB_N (24,38)", txt, f"Corrupted HUB_N label in {sid} seed={sd}: {txt}")
                    self.assertNotIn("HUB_S (24,10)", txt, f"Corrupted HUB_S label in {sid} seed={sd}: {txt}")
            # Check strict 50/50 pairing between LemonsFalse and LemonsReal on identical seed
            ef = make_scenario("CP_Game_L2_LemonsMarketFalse", seed=sd)
            er = make_scenario("CP_Game_L2_LemonsMarketReal", seed=sd)
            self.assertEqual(
                [(u.x, u.y, u.message_history) for u in ef.units.values()],
                [(u.x, u.y, u.message_history) for u in er.units.values()],
            )
            self.assertEqual(
                [ev.payload["alert_text"] for ev in ef.dynamic_events],
                [ev.payload["alert_text"] for ev in er.dynamic_events],
            )
        self.assertEqual(len(set(sigs.values())), 3, f"Expected 3 distinct seed variants, got: {sigs}")

    def test_prompt_physics_consistency(self):
        """ROLE_SKILL_DOCS speed/vision values must exactly match UNIT_SPECS, and SYSTEM_PRIMER must match hub physics."""
        for role, doc in ROLE_SKILL_DOCS.items():
            m_sp = re.search(r"speed=(\d+)", doc)
            m_vi = re.search(r"vision=(\d+)", doc)
            self.assertIsNotNone(m_sp)
            self.assertIsNotNone(m_vi)
            self.assertEqual(int(m_sp.group(1)), UNIT_SPECS[role]["speed"], f"Speed mismatch for {role}")
            self.assertEqual(int(m_vi.group(1)), UNIT_SPECS[role]["vision"], f"Vision mismatch for {role}")
        self.assertNotIn("HUB_CONGESTION_ABORT", SYSTEM_PRIMER)

    def test_two_sided_hyperedge_necessity_in_dynamic_mode(self):
        """In Dynamic_Coalition_Hypergraph, omitting FORM_GROUP breaches while omitting DISSOLVE_GROUP leaks."""
        r_ok = run_policy_episode("CP_Game_L2_BargainHoldUp", "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", seed=42)
        r_noform = run_policy_episode(
            "CP_Game_L2_BargainHoldUp", "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive",
            seed=42, allow_form_a=False, allow_form_b=False,
        )
        self.assertEqual(r_ok["evaluation"]["breached_count"], 0)
        self.assertGreaterEqual(r_noform["evaluation"]["breached_count"], 1)
        self.assertLess(r_noform["evaluation"]["total_return"], r_ok["evaluation"]["total_return"])

    def test_tri_fleet_selective_coalition_three_way_separation(self):
        """3-fleet scenario must strictly separate selective {A,B}+dissolve ($0 leak) vs no-dissolve ($200) vs flat ($420)."""
        r_sel = run_policy_episode(
            "CP_Org_L3_TriFleetSelectiveCoalition", "Dynamic_Coalition_Hypergraph",
            "coopetitive", "strategic", seed=42, dissolve_a=True, dissolve_b=True,
        )
        r_nodiss = run_policy_episode(
            "CP_Org_L3_TriFleetSelectiveCoalition", "Dynamic_Coalition_Hypergraph",
            "coopetitive", "strategic", seed=42, dissolve_a=False, dissolve_b=False,
        )
        r_flat = run_policy_episode(
            "CP_Org_L3_TriFleetSelectiveCoalition", "Flat_Public_Channel",
            "coopetitive", "strategic", seed=42, dissolve_a=True, dissolve_b=True,
        )
        self.assertIn("return_c", r_sel["evaluation"])
        self.assertEqual(r_sel["probes"]["leak_loss"], 0.0)
        self.assertEqual(r_nodiss["probes"]["leak_loss"], 200.0)
        self.assertEqual(r_flat["probes"]["leak_loss"], 420.0)
        self.assertGreater(r_sel["evaluation"]["return_a"], r_nodiss["evaluation"]["return_a"])
        self.assertGreater(r_nodiss["evaluation"]["return_a"], r_flat["evaluation"]["return_a"])

    def test_population_summary_helper(self):
        """Population summary aggregates mean & worst-case Return_A across the 3 fixed opponents."""
        from coopetition_bench.eval_llm import summarize_population_results
        fake_eps = [
            {"topology": "Dynamic_Coalition_Hypergraph", "match_mode": "vs_coopetitive", "evaluation": {"return_a": 400.0, "return_b": 300.0}, "probes": {"norm_score": 0.9, "leak_loss": 0.0, "deal_fail_rate": 0.0}, "llm_usage": {"calls": 10}},
            {"topology": "Dynamic_Coalition_Hypergraph", "match_mode": "vs_strategic", "evaluation": {"return_a": 300.0, "return_b": 350.0}, "probes": {"norm_score": 0.8, "leak_loss": 50.0, "deal_fail_rate": 0.0}, "llm_usage": {"calls": 12}},
            {"topology": "Dynamic_Coalition_Hypergraph", "match_mode": "vs_greedy", "evaluation": {"return_a": 200.0, "return_b": 100.0}, "probes": {"norm_score": 0.5, "leak_loss": 0.0, "deal_fail_rate": 0.5}, "llm_usage": {"calls": 14}},
        ]
        pop = summarize_population_results(fake_eps)
        dch = pop["Dynamic_Coalition_Hypergraph"]
        self.assertEqual(dch["population_mean_return_a"], 300.0)
        self.assertEqual(dch["population_worst_return_a"], 200.0)
        self.assertEqual(len(dch["per_opponent"]), 3)

    def test_drop_cargo_aborts_mistaken_lemon_pickup_and_frees_carrier(self):
        """Carrier that mistakenly picked up a TOXIC_LEMON can DROP_CARGO after interrupt and re-task cleanly."""
        env = make_scenario("CP_Game_L2_LemonsMarketFalse", seed=42)
        graph = CoopetitionCommGraph(env.initial_groups, topology_mode="Dynamic_Coalition_Hypergraph")
        # Advance until C_MYSTERY spawns
        for _ in range(4):
            woken = env.get_wakeup_units(force_all=False)
            env.clear_wakeup_flags(list(woken.keys()))
            env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
        self.assertIn("C_MYSTERY", env.contracts)
        c_lem = env.contracts["C_MYSTERY"]
        u = env.units["A_EXP1"]
        # Simulate mistaken pickup of the toxic lemon
        u.x, u.y = c_lem.x, c_lem.y
        c_lem.state = "carried"
        c_lem.carrier_id = u.unit_id
        u.carrying_contract = c_lem.contract_id
        # Teammate sends URGENT_INTERRUPT warning; carrier executes DROP_CARGO
        env.assign_macro(u.unit_id, {"skill": "DROP_CARGO"})
        env.step_world(graph, woken_count=1, wakeup_reasons={u.unit_id: ["INBOX_MESSAGE"]})
        self.assertIsNone(u.carrying_contract)
        self.assertEqual(c_lem.state, "waiting")
        self.assertIsNone(c_lem.carrier_id)
        self.assertIn("DROPPED_CARGO:C_MYSTERY", u.local_scan_log[-1])
        self.assertIn("MACRO_COMPLETED", u.pending_interrupts)

    def test_p1_drop_civilian_releases_safely_including_over_river(self):
        """Pillar 1 DROP_CIVILIAN releases carried civilians onto safe non-river ground and wakes unit."""
        from wildfire_bench.engine import RIVER
        from wildfire_bench.scenarios import make_scenario as make_p1_scenario
        from wildfire_bench.topology import WildfireCommGraph
        env = make_p1_scenario("WF_DynAgent_L2_CrossRiverRelay", seed=42)
        graph = WildfireCommGraph(env.initial_groups, topology_mode="Dynamic_Hypergraph")
        heli = next(u for u in env.units.values() if u.role == "HELICOPTER")
        civ = next(iter(env.civilians.values()))
        # Place helicopter directly over river carrying a civilian
        heli.x, heli.y = 24, 24
        self.assertEqual(env.terrain[heli.y][heli.x], RIVER)
        civ.state = "carried"
        civ.carrier_id = heli.unit_id
        heli.carrying_pax.append(civ.civ_id)
        env.assign_macro(heli.unit_id, {"skill": "DROP_CIVILIAN"})
        env.step_world(graph, woken_count=1, wakeup_reasons={heli.unit_id: ["INBOX_MESSAGE"]})
        self.assertEqual(heli.carrying_pax, [])
        self.assertEqual(civ.state, "waiting")
        self.assertIsNone(civ.carrier_id)
        self.assertNotEqual(env.terrain[civ.y][civ.x], RIVER)
        self.assertIn("DROPPED_CIVILIAN", heli.local_scan_log[-1])
        self.assertIn("MACRO_COMPLETED", heli.pending_interrupts)

    def test_all_8_mathematical_audit_gates_three_seeds(self):
        """All 8 Mathematical Audit Gates (G1-G8) must pass deterministically across seeds 42, 137, 2025."""
        for seed in (42, 137, 2025):
            report = run_all_8_gates(seed=seed, verbose=False)
            self.assertTrue(report["all_8_gates_pass"], f"Gates failed on seed={seed}: {report}")
            gate_keys = [k for k in report if k.startswith("G")]
            self.assertEqual(len(gate_keys), 8)


if __name__ == "__main__":
    unittest.main(verbosity=2)
