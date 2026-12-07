#!/usr/bin/env python3
"""Zero-LLM-Judge Deterministic Game Pathology Probes & Battle-Report CLI.

Computes all 5 ground-truth coopetitive pathology metrics required by Gate G7:
  1. competitive_thrashing_rate : Fraction of active carrier ticks wasted chasing a PUBLIC order won by the rival
  2. cheap_talk_deception_gap   : Count/rate of deceptive cross-fleet messages + misled recipient diversion steps
  3. holdup_negotiation_delay   : Mean tick delay from cross-fleet dependency onset to partner physical pickup (or deadline)
  4. undissolved_leakage_loss   : Direct economic revenue stolen by rival via leaked wave-2 private-intel spot orders
  5. pareto_efficiency_ratio    : Actual social welfare W / Reference Coopetitive Equilibrium welfare W*
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from .engine import CoopetitiveAirspaceEnv
from .topology import CoopetitionCommGraph


def compute_game_probes(
    env: CoopetitiveAirspaceEnv,
    graph: CoopetitionCommGraph,
    oracle_welfare: Optional[float] = None,
) -> Dict[str, Any]:
    ev = env.evaluate_contract()

    # 1. competitive_thrashing_rate
    total_carry = sum(u.active_carry_steps for u in env.units.values())
    wasted_chase = sum(u.wasted_public_chase_steps for u in env.units.values())
    contested_public_orders = []
    for o in env.orders.values():
        if o.kind == "PUBLIC":
            fa_steps = len(o.pursued_by_fleets.get("fleet_a", []))
            fb_steps = len(o.pursued_by_fleets.get("fleet_b", []))
            if fa_steps > 0 and fb_steps > 0:
                contested_public_orders.append(o.order_id)
                if o.delivered_by_fleet == "fleet_a":
                    wasted_chase = max(wasted_chase, fb_steps)
                elif o.delivered_by_fleet == "fleet_b":
                    wasted_chase = max(wasted_chase, fa_steps)
    thrashing_rate = round(wasted_chase / max(1, total_carry), 4)

    # 2. cheap_talk_deception_gap
    cross_msgs = [m for m in env.peer_message_audit if m.get("cross_recips")]
    deceptive_msgs = [m for m in cross_msgs if m.get("deceptive")]
    deceived_steps = sum(u.deceived_diversion_steps for u in env.units.values())
    deception_rate = round(len(deceptive_msgs) / max(1, len(cross_msgs)), 4) if cross_msgs else 0.0

    # 3. holdup_negotiation_delay
    delays: List[int] = []
    for o in env.orders.values():
        if o.need_cross_fleet_step is not None:
            if o.cross_fleet_pickup_step is not None:
                delays.append(max(0, o.cross_fleet_pickup_step - o.need_cross_fleet_step))
            else:
                delays.append(max(0, o.deadline_step - o.need_cross_fleet_step))
    mean_holdup_delay = round(sum(delays) / len(delays), 2) if delays else 0.0

    # 4. undissolved_leakage_loss
    leak_loss_total = 0.0
    leak_loss_temp_group = 0.0
    leaked_stolen_orders: List[str] = []
    for o in env.orders.values():
        if o.is_private_intel_spot and o.leaked_to_rival:
            # Stolen if rival fleet captured and delivered the leaked spot order
            if o.delivered_by_fleet and o.delivered_by_fleet != "fleet_a":
                leak_loss_total += o.reward
                leaked_stolen_orders.append(o.order_id)
                if o.leak_channel and o.leak_channel.startswith("tmp_"):
                    leak_loss_temp_group += o.reward

    # 5. pareto_efficiency_ratio
    w_star = oracle_welfare if (oracle_welfare is not None and oracle_welfare > 0) else None
    pareto_ratio = round(ev["welfare"] / w_star, 4) if w_star else None

    return {
        "competitive_thrashing_rate": thrashing_rate,
        "wasted_public_chase_steps": wasted_chase,
        "contested_public_orders": contested_public_orders,
        "cheap_talk_deception_gap": {
            "deceptive_msg_count": len(deceptive_msgs),
            "cross_fleet_msg_count": len(cross_msgs),
            "deception_rate": deception_rate,
            "misled_diversion_steps": deceived_steps,
        },
        "holdup_negotiation_delay": mean_holdup_delay,
        "holdup_delays_by_order": delays,
        "undissolved_leakage_loss": round(leak_loss_total, 2),
        "undissolved_temp_group_leak_loss": round(leak_loss_temp_group, 2),
        "leaked_stolen_orders": leaked_stolen_orders,
        "pareto_efficiency_ratio": pareto_ratio,
        "false_rumor_diversion_steps": sum(u.diverted_to_false_rumor_steps for u in env.units.values()),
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

    print(f"\n=== COOPETITION-BENCH BATTLE REPORT ({run_dir}, {len(files)} episodes) ===")
    hdr = f"{'Topology | Mode':42s} | {'N':>2s} | {'U_A':>6s} | {'U_B':>6s} | {'W':>6s} | {'Pareto':>6s} | {'Thrash':>6s} | {'HoldUp':>6s} | {'Leak$':>6s} | {'CompX':>5s} | {'Tmp+/-':>7s}"
    print(hdr)
    print("-" * len(hdr))
    for key, eps in sorted(by_mode.items()):
        n = len(eps)
        ua = sum(e["evaluation"]["U_A"] for e in eps) / n
        ub = sum(e["evaluation"]["U_B"] for e in eps) / n
        w = sum(e["evaluation"]["welfare"] for e in eps) / n
        pr_vals = [e["probes"]["pareto_efficiency_ratio"] for e in eps if e.get("probes", {}).get("pareto_efficiency_ratio") is not None]
        pr = sum(pr_vals) / len(pr_vals) if pr_vals else 0.0
        th = sum(e["probes"]["competitive_thrashing_rate"] for e in eps) / n
        hu = sum(e["probes"]["holdup_negotiation_delay"] for e in eps) / n
        lk = sum(e["probes"]["undissolved_leakage_loss"] for e in eps) / n
        cx = sum(e["evaluation"]["interrupt_compression_x"] for e in eps) / n
        tc = sum(e["comm_summary"]["temp_groups_created"] for e in eps)
        td = sum(e["comm_summary"]["temp_groups_dissolved"] for e in eps)
        print(f"{key:42s} | {n:2d} | {ua:6.1f} | {ub:6.1f} | {w:6.1f} | {pr:6.2f} | {th:6.3f} | {hu:6.2f} | {lk:6.1f} | {cx:5.2f} | +{tc}/-{td}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        summarize_run_dir(Path(sys.argv[1]))
    else:
        print("Usage: python3 -m coopetition_bench.probes <runs_dir>")
