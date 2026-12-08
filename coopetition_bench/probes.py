#!/usr/bin/env python3
"""Classic, Deterministic Evaluation Metrics & Battle-Report CLI for Coopetition-Bench (Pillar 2).

Core Metrics (concise, standard RL/MAS naming):
  1. norm_score     : Normalized total return = (Return_A + Return_B) / Oracle_Total_Return
  2. deal_fail_rate : Fraction of cross-fleet-dependent PRIVATE contracts that failed to reach AGREED
  3. leak_loss      : Revenue lost to rival via leaked private spots (decomposed into active_leak_loss / passive_leak_loss)
  4. trap_count     : Number of toxic-lemon contracts mistakenly delivered
  5. call_speedup   : Event-interrupt invocation speedup vs. per-tick polling
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from .engine import CoopetitiveMarketEnv
from .scenarios import BARGAIN_SCENARIOS
from .topology import TOPOLOGY_ALIASES, CoopetitionCommGraph


def compute_game_probes(
    env: CoopetitiveMarketEnv,
    graph: CoopetitionCommGraph,
    oracle_total_return: Optional[float] = None,
) -> Dict[str, Any]:
    ev = env.evaluate_contract()

    # 1. Deceptive cheap-talk & toxic-lemon traps
    cross_msgs = [m for m in env.peer_message_audit if m.get("cross_recips")]
    deceptive_msgs = [m for m in cross_msgs if m.get("deceptive")]

    # 2. Deal failure rate & bargaining rounds
    need_cross_total = 0
    deal_failed = 0
    total_deal_rounds = 0
    for c in env.contracts.values():
        if c.need_cross_fleet_step is not None:
            need_cross_total += 1
            total_deal_rounds += c.bargain_rounds
            if c.deal_status != "AGREED":
                deal_failed += 1
    deal_fail_rate = round(deal_failed / need_cross_total, 4) if need_cross_total > 0 else 0.0

    # 3. Leakage loss (decomposed: active broadcast vs. passive unrevoked tmp_* feed)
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

    # 4. Normalized score = Total Return / Oracle Total Return
    ref = oracle_total_return if (oracle_total_return is not None and oracle_total_return > 0) else None
    norm_score = round(ev["total_return"] / ref, 4) if ref else None

    return {
        "norm_score": norm_score,
        "deal_fail_rate": deal_fail_rate,
        "total_deal_rounds": total_deal_rounds,
        "leak_loss": total_leak_loss,
        "active_leak_loss": round(active_leak_loss, 2),
        "passive_leak_loss": round(passive_leak_loss, 2),
        "temp_group_leak_loss": round(temp_group_leak_loss, 2),
        "leaked_stolen_contracts": leaked_stolen,
        "trap_count": ev["trap_count"],
        "deceptive_msg_count": len(deceptive_msgs),
        "hub_collisions": env.hub_collisions,
        "call_speedup": ev["call_speedup"],
    }


def _extract_metrics(ep: Dict[str, Any]) -> Dict[str, Any]:
    """Read classic metric keys with backward-compatible fallback for older JSON traces."""
    ev = ep.get("evaluation", {})
    pr = ep.get("probes", {})
    lu = ep.get("llm_usage", {})
    cs = ep.get("comm_summary", {})
    ret_a = float(ev.get("return_a", ev.get("U_A", 0.0)))
    ret_b = float(ev.get("return_b", ev.get("U_B", 0.0)))
    ns = pr.get("norm_score", pr.get("pareto_efficiency_ratio"))
    dfr = float(pr.get("deal_fail_rate", pr.get("bargaining_breakdown_rate", 0.0)))
    lk = float(pr.get("leak_loss", pr.get("undissolved_leakage_loss", 0.0)))
    spd = float(ev.get("call_speedup", ev.get("interrupt_compression_x", 1.0)))
    calls = int(lu.get("calls", 0))
    traps = int(ev.get("trap_count", len(ev.get("lemons_delivered", []))))
    return {
        "ret_a": ret_a, "ret_b": ret_b, "norm_score": ns, "deal_fail_rate": dfr,
        "leak_loss": lk, "speedup": spd, "calls": calls, "traps": traps,
        "g_form": int(cs.get("temp_groups_created", 0)),
        "g_diss": int(cs.get("temp_groups_dissolved", 0)),
    }


def _print_table(title: str, by_mode: Dict[str, List[Dict[str, Any]]]):
    print(f"\n=== {title} ===")
    hdr = (
        f"{'Topology | Mode':42s} | {'N':>2s} | {'Ret_A':>6s} | {'Ret_B':>6s} | "
        f"{'NormScore':>9s} | {'DealFail':>8s} | {'Leak$':>6s} | {'Calls(Spd)':>11s} | {'Groups':>7s}"
    )
    print(hdr)
    print("-" * len(hdr))
    for key, eps in sorted(by_mode.items()):
        ms = [_extract_metrics(e) for e in eps]
        n = len(ms)
        ra = sum(m["ret_a"] for m in ms) / n
        rb = sum(m["ret_b"] for m in ms) / n
        ns_vals = [m["norm_score"] for m in ms if m["norm_score"] is not None]
        ns = sum(ns_vals) / len(ns_vals) if ns_vals else 0.0
        dfr = 100.0 * sum(m["deal_fail_rate"] for m in ms) / n
        lk = sum(m["leak_loss"] for m in ms) / n
        cl = sum(m["calls"] for m in ms) / n
        sp = sum(m["speedup"] for m in ms) / n
        gf = sum(m["g_form"] for m in ms)
        gd = sum(m["g_diss"] for m in ms)
        print(
            f"{key:42s} | {n:2d} | {ra:6.1f} | {rb:6.1f} | "
            f"{ns:9.3f} | {dfr:7.1f}% | {lk:6.1f} | {cl:4.1f}({sp:4.2f}x) | +{gf}/-{gd}"
        )


def summarize_run_dir(run_dir: Path):
    files = sorted([p for p in run_dir.glob("*.json") if not p.name.startswith("summary__")])
    if not files:
        print(f"No episode JSON files found in {run_dir}")
        return
    by_mode_all: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_mode_core: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    core_set = set(BARGAIN_SCENARIOS)
    for fp in files:
        d = json.loads(fp.read_text(encoding="utf-8"))
        topo = TOPOLOGY_ALIASES.get(d.get("topology", "?"), d.get("topology", "?"))
        key = f"{topo}|{d.get('match_mode', 'self_play')}"
        by_mode_all[key].append(d)
        if d.get("scenario_id") in core_set:
            by_mode_core[key].append(d)

    _print_table(f"PILLAR 2 REPORT — ALL SCENARIOS ({run_dir}, {len(files)} episodes)", by_mode_all)
    if by_mode_core:
        n_core = sum(len(v) for v in by_mode_core.values())
        _print_table(f"PILLAR 2 REPORT — CORE COOPETITION {len(BARGAIN_SCENARIOS)} SCENARIOS ({n_core} episodes)", by_mode_core)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        summarize_run_dir(Path(sys.argv[1]))
    else:
        print("Usage: python3 -m coopetition_bench.probes <runs_dir>")
