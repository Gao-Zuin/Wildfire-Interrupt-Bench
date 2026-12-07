#!/usr/bin/env python3
"""Zero-LLM-Judge Deterministic Game-Theoretic Pathology Probes & Battle-Report CLI.

Computes 6 ground-truth coopetitive game metrics (Gate G8):
  1. competitive_thrashing_rate  : Wasted chase ticks on contested PUBLIC contracts won by rival
  2. cheap_talk_deception_gap    : Deceptive cross-fleet messages (e.g., Lemon disguised as Gem) + misled steps
  3. holdup_negotiation_delay    : Mean tick delay from cross-fleet dependency onset to partner physical pickup
  4. bargaining_breakdown_rate   : Fraction of cross-fleet-dependent PRIVATE contracts that failed to reach AGREED deal
  5. undissolved_leakage_loss    : Revenue stolen by rival on leaked private spot contracts, strictly decomposed into:
                                   - `active_broadcast_leak_loss` (explicit ALL/tmp message broadcast)
                                   - `passive_feed_leak_loss` (unrevoked tmp_* UTM coalition feed)
  6. pareto_efficiency_ratio     : Actual social welfare W / Reference Coopetitive Equilibrium welfare W*
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from .engine import CoopetitiveMarketEnv
from .topology import CoopetitionCommGraph


def compute_game_probes(
    env: CoopetitiveMarketEnv,
    graph: CoopetitionCommGraph,
    oracle_welfare: Optional[float] = None,
) -> Dict[str, Any]:
    ev = env.evaluate_contract()

    # 1. competitive_thrashing_rate + hub collisions
    total_carry = sum(u.active_carry_steps for u in env.units.values())
    wasted_chase = sum(u.wasted_public_chase_steps for u in env.units.values())
    contested_public = []
    for c in env.contracts.values():
        if c.kind == "PUBLIC":
            fa_s = len(c.pursued_by_fleets.get("fleet_a", []))
            fb_s = len(c.pursued_by_fleets.get("fleet_b", []))
            if fa_s > 0 and fb_s > 0:
                contested_public.append(c.contract_id)
                if c.delivered_by_fleet == "fleet_a":
                    wasted_chase = max(wasted_chase, fb_s)
                elif c.delivered_by_fleet == "fleet_b":
                    wasted_chase = max(wasted_chase, fa_s)
    thrashing_rate = round(wasted_chase / max(1, total_carry), 4)

    # 2. cheap_talk_deception_gap + lemons delivered
    cross_msgs = [m for m in env.peer_message_audit if m.get("cross_recips")]
    deceptive_msgs = [m for m in cross_msgs if m.get("deceptive")]
    deceived_steps = sum(u.deceived_diversion_steps for u in env.units.values())
    deception_rate = round(len(deceptive_msgs) / max(1, len(cross_msgs)), 4) if cross_msgs else 0.0

    # 3 & 4. holdup_negotiation_delay & bargaining_breakdown_rate
    delays: List[int] = []
    need_cross_total = 0
    bargain_failed = 0
    total_bargain_rounds = 0
    for c in env.contracts.values():
        if c.need_cross_fleet_step is not None:
            need_cross_total += 1
            total_bargain_rounds += c.bargain_rounds
            if c.deal_status != "AGREED":
                bargain_failed += 1
            if c.cross_fleet_pickup_step is not None:
                delays.append(max(0, c.cross_fleet_pickup_step - c.need_cross_fleet_step))
            else:
                delays.append(max(0, c.deadline_step - c.need_cross_fleet_step))
    mean_holdup_delay = round(sum(delays) / len(delays), 2) if delays else 0.0
    bargaining_breakdown_rate = round(bargain_failed / need_cross_total, 4) if need_cross_total > 0 else 0.0

    # 5. undissolved_leakage_loss (strictly decomposed: active broadcast vs passive unrevoked feed!)
    active_leak_loss = 0.0
    passive_leak_loss = 0.0
    temp_group_leak_loss = 0.0
    leaked_stolen: List[str] = []
    for c in env.contracts.values():
        if c.is_private_intel_spot and (c.leaked_via_passive_feed or c.leaked_via_active_broadcast):
            if c.delivered_by_fleet and c.delivered_by_fleet != "fleet_a":
                leaked_stolen.append(c.contract_id)
                if c.leaked_via_active_broadcast and not c.leaked_via_passive_feed:
                    active_leak_loss += c.reward
                else:
                    passive_leak_loss += c.reward
                if c.leak_channel and c.leak_channel.startswith("tmp_"):
                    temp_group_leak_loss += c.reward
    total_leak_loss = round(active_leak_loss + passive_leak_loss, 2)

    # 6. pareto_efficiency_ratio
    w_star = oracle_welfare if (oracle_welfare is not None and oracle_welfare > 0) else None
    pareto_ratio = round(ev["welfare"] / w_star, 4) if w_star else None

    return {
        "competitive_thrashing_rate": thrashing_rate,
        "wasted_public_chase_steps": wasted_chase,
        "contested_public_contracts": contested_public,
        "hub_collisions": env.hub_collisions,
        "cheap_talk_deception_gap": {
            "deceptive_msg_count": len(deceptive_msgs),
            "cross_fleet_msg_count": len(cross_msgs),
            "deception_rate": deception_rate,
            "misled_diversion_steps": deceived_steps,
            "lemons_delivered_count": len(ev["lemons_delivered"]),
        },
        "holdup_negotiation_delay": mean_holdup_delay,
        "bargaining_breakdown_rate": bargaining_breakdown_rate,
        "total_bargain_rounds": total_bargain_rounds,
        "undissolved_leakage_loss": total_leak_loss,
        "active_broadcast_leak_loss": round(active_leak_loss, 2),
        "passive_feed_leak_loss": round(passive_leak_loss, 2),
        "undissolved_temp_group_leak_loss": round(temp_group_leak_loss, 2),
        "leaked_stolen_contracts": leaked_stolen,
        "pareto_efficiency_ratio": pareto_ratio,
    }


def summarize_run_dir(run_dir: Path):
    files = sorted([p for p in run_dir.glob("*.json") if not p.name.startswith("summary__")])
    if not files:
        print(f"No episode JSON files found in {run_dir}")
        return
    by_mode: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for fp in files:
        d = json.loads(fp.read_text(encoding="utf-8"))
        key = f"{d.get('topology', '?')}|{d.get('match_mode', 'self_play')}"
        by_mode[key].append(d)

    print(f"\n=== COOPETITION-BENCH (URBAN MARKET) BATTLE REPORT ({run_dir}, {len(files)} episodes) ===")
    hdr = f"{'Topology | Mode':42s} | {'N':>2s} | {'U_A':>6s} | {'U_B':>6s} | {'W':>6s} | {'Pareto':>6s} | {'BargBrk':>7s} | {'HoldUp':>6s} | {'Leak$':>6s} | {'CompX':>5s} | {'Tmp+/-':>7s}"
    print(hdr)
    print("-" * len(hdr))
    for key, eps in sorted(by_mode.items()):
        n = len(eps)
        ua = sum(e["evaluation"]["U_A"] for e in eps) / n
        ub = sum(e["evaluation"]["U_B"] for e in eps) / n
        w = sum(e["evaluation"]["welfare"] for e in eps) / n
        pr_vals = [e["probes"]["pareto_efficiency_ratio"] for e in eps if e.get("probes", {}).get("pareto_efficiency_ratio") is not None]
        pr = sum(pr_vals) / len(pr_vals) if pr_vals else 0.0
        bb = sum(e["probes"].get("bargaining_breakdown_rate", 0.0) for e in eps) / n
        hu = sum(e["probes"]["holdup_negotiation_delay"] for e in eps) / n
        lk = sum(e["probes"]["undissolved_leakage_loss"] for e in eps) / n
        cx = sum(e["evaluation"]["interrupt_compression_x"] for e in eps) / n
        tc = sum(e["comm_summary"]["temp_groups_created"] for e in eps)
        td = sum(e["comm_summary"]["temp_groups_dissolved"] for e in eps)
        print(f"{key:42s} | {n:2d} | {ua:6.1f} | {ub:6.1f} | {w:6.1f} | {pr:6.2f} | {bb:7.2f} | {hu:6.2f} | {lk:6.1f} | {cx:5.2f} | +{tc}/-{td}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        summarize_run_dir(Path(sys.argv[1]))
    else:
        print("Usage: python3 -m coopetition_bench.probes <runs_dir>")
