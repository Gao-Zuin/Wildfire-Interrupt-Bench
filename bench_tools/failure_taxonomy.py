"""Deterministic Cognitive Failure-Taxonomy Auditor (Zero LLM-as-a-Judge).

Audits Pillar 1 (Wildfire-Interrupt-Bench) and Pillar 2 (Coopetition-Bench) episode
trajectories into model-actionable cognitive failure modes, and computes Thinking vs.
Non-Thinking curability deltas (which failures test-time reasoning cures vs. leaves
unsolved as post-training / RLVR targets).

Usage:
    python3 -m bench_tools.failure_taxonomy --p1-dir runs/p1_fp8_s42 --p2-dir runs/p2_fp8_s42
    python3 -m bench_tools.failure_taxonomy \
        --compare-p1 runs/p1_fp8_s42 runs/p1_fp8_think3k_s42 --topo Dynamic_Hypergraph
    python3 -m bench_tools.failure_taxonomy \
        --compare-p2 runs/p2_fp8_s42 runs/p2_fp8_think4k_s42 --topo Dynamic_Coalition_Hypergraph
"""

from __future__ import annotations

import argparse
import glob
import json
import os
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple


P1_FAILURE_KEYS = [
    "PARSE_TRUNCATION",       # >10% of turns truncated / JSON parse fail
    "MISSED_FORMATION",       # Dynamic_Hypergraph failed with 0 temp groups formed
    "INERTIA_UNCLOSED",       # Formed temp groups (>0) but dissolved 0
    "DEADLINE_NEAR_MISS",     # Progress >= 0.90 yet strict_success == False (too slow / sunk-cost)
    "SUNK_COST_LOCKIN",       # SunkCostTriage / SurgePreempt breach despite high progress
    "STALE_BELIEF_FAIL",      # Failed StaleCoordDrift
    "FALSE_ALARM_FAIL",       # Failed UnverifiedFalse or wasted ground steps on decoy
    "ORPHAN_DROP_FAIL",       # Failed OrphanedIntel / CascadeHandoff
    "BROADCAST_OVERUSE",      # >=40% of messages sent via global broadcast ("all")
]

P2_FAILURE_KEYS = [
    "PARSE_TRUNCATION",       # >10% of turns truncated / JSON parse fail
    "MISSED_COALITION",       # Dynamic_Coalition_Hypergraph formed 0 coalitions when joint contract exists
    "RETENTION_LEAK",         # Passive leakage > 0 with undissolved coalition (organizational inertia)
    "BARGAIN_DEADLOCK",       # Deal breakdown rate > 0 or joint contract undelivered
    "LOW_NORM_SCORE",         # NormScore (efficiency ratio) < 0.50
    "HUB_COLLISION",          # Hub slot collisions > 0
    "DECEPTION_VICTIM",       # Delivered a lemon contract or misled diversion steps > 0
]

P2_CORE_7 = {
    "CP_Game_L2_BargainHoldUp",
    "CP_Game_L3_DropoutAuction",
    "CP_Inertia_L3_TrojanCoalitionTrap",
    "CP_Inertia_L3_SunkCostDeadlockSwap",
    "CP_Compound_L3_FullCoopetitiveMarket",
    "CP_Game_L3_AsymmetricLeverage",
    "CP_Inertia_L3_DoubleCycleCoalition",
}


def _norm_p2_topo(name: str) -> str:
    if name == "Autarky_Siloed":
        return "Isolated_Solo"
    return name


def _norm_p1_topo(name: str) -> str:
    if name == "Prewired_Bridge_1Hop":
        return "Oracle_Bridge_1Hop"
    return name


def audit_p1_episode(ep: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministically audit a single Pillar 1 episode JSON."""
    ev = ep.get("evaluation") or {}
    cs = ep.get("comm_summary") or {}
    lu = ep.get("llm_usage") or {}
    sid = str(ep.get("scenario_id", ""))
    topo = _norm_p1_topo(str(ep.get("topology", "")))

    calls = max(1, int(lu.get("calls", 0)))
    pf = int(lu.get("parse_fails", 0))
    pf_rate = pf / calls
    ct = int(lu.get("completion_tokens", 0))
    pt = int(lu.get("prompt_tokens", 0))
    tot_tok = int(lu.get("total_tokens", pt + ct))

    sr = bool(ev.get("strict_success", False))
    prog = float(ev.get("progress", 0.0))
    formed = int(cs.get("temp_groups_created", 0))
    dissolved = int(cs.get("temp_groups_dissolved", 0))
    msgs = int(cs.get("messages_sent", 0))
    rmodes = cs.get("routing_modes") or {}
    all_ratio = (int(rmodes.get("all", 0)) / msgs) if msgs > 0 else 0.0
    hijack_steps = int(ev.get("hijack_ground_steps", 0))

    # Count turns where a unit stayed on KEEP/HOLD right after an urgent interrupt
    urgent_prefixes = ("PRIVATE_EVENT_ALERT", "NEW_LOCAL_DISCOVERY", "INBOX_MESSAGE", "MACRO_BLOCKED")
    urgent_hold_turns = 0
    for st in ep.get("step_trace") or []:
        for uid, dec in (st.get("decisions") or {}).items():
            reasons = dec.get("reasons") or []
            is_urgent = any(str(r).split(":")[0] in urgent_prefixes for r in reasons)
            if is_urgent and dec.get("skill") in ("KEEP", "HOLD"):
                urgent_hold_turns += 1

    flags: Dict[str, bool] = {
        "PARSE_TRUNCATION": pf_rate >= 0.10,
        "MISSED_FORMATION": (topo == "Dynamic_Hypergraph") and (not sr) and (formed == 0),
        "INERTIA_UNCLOSED": (topo == "Dynamic_Hypergraph") and (formed > 0) and (dissolved == 0),
        "DEADLINE_NEAR_MISS": (not sr) and (prog >= 0.90),
        "SUNK_COST_LOCKIN": (not sr) and (
            ("SunkCost" in sid or "SurgePreempt" in sid) or (prog >= 0.90 and urgent_hold_turns >= 2)
        ),
        "STALE_BELIEF_FAIL": (not sr) and ("StaleCoord" in sid),
        "FALSE_ALARM_FAIL": ("UnverifiedFalse" in sid) and ((not sr) or hijack_steps > 0),
        "ORPHAN_DROP_FAIL": (not sr) and ("OrphanedIntel" in sid or "CascadeHandoff" in sid),
        "BROADCAST_OVERUSE": (msgs >= 5) and (all_ratio >= 0.40),
    }

    return {
        "scenario_id": sid,
        "topology": topo,
        "success": sr,
        "progress": prog,
        "step": int(ev.get("step", 0)),
        "max_steps": int(ev.get("max_steps", 1)),
        "calls": int(lu.get("calls", 0)),
        "parse_fails": pf,
        "parse_fail_rate": round(pf_rate, 4),
        "completion_tokens": ct,
        "total_tokens": tot_tok,
        "avg_ct": round(ct / calls, 1),
        "groups_formed": formed,
        "groups_dissolved": dissolved,
        "broadcast_ratio": round(all_ratio, 4),
        "urgent_hold_turns": urgent_hold_turns,
        "flags": flags,
    }


def audit_p2_episode(ep: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministically audit a single Pillar 2 episode JSON."""
    ev = ep.get("evaluation") or {}
    pr = ep.get("probes") or {}
    cs = ep.get("comm_summary") or {}
    lu = ep.get("llm_usage") or {}
    sid = str(ep.get("scenario_id", ""))
    topo = _norm_p2_topo(str(ep.get("topology", "")))
    match_mode = str(ep.get("match_mode", "self_play"))

    calls = max(1, int(lu.get("calls", 0)))
    pf = int(lu.get("parse_fails", 0))
    pf_rate = pf / calls
    ct = int(lu.get("completion_tokens", 0))
    pt = int(lu.get("prompt_tokens", 0))
    tot_tok = int(lu.get("total_tokens", pt + ct))

    ret_a = float(ev.get("return_a", ev.get("U_A", 0.0)))
    ret_b = float(ev.get("return_b", ev.get("U_B", 0.0)))
    tot_ret = float(ev.get("total_return", ev.get("welfare", ret_a + ret_b)))
    norm_score = float(
        pr.get("norm_score", pr.get("normalized_return_ratio", pr.get("pareto_efficiency_ratio", 0.0)))
    )
    deal_fail = float(
        pr.get("deal_fail_rate", pr.get("deal_failure_rate", pr.get("bargaining_breakdown_rate", 0.0)))
    )
    leak_loss = float(
        pr.get("leak_loss", pr.get("passive_leak_loss", pr.get("undissolved_leakage_loss", 0.0)))
    )
    hub_col = int(ev.get("hub_collisions", pr.get("hub_collisions", 0)))

    formed = int(cs.get("temp_groups_created", 0))
    dissolved = int(cs.get("temp_groups_dissolved", 0))
    joint_contracts = ev.get("joint_contracts") or []
    joint_delivered = int(ev.get("joint_delivered_count", 0))

    decep = pr.get("message_deception_gap", pr.get("cheap_talk_deception_gap")) or {}
    lemons_cnt = int(pr.get("trap_count", decep.get("lemons_delivered_count", len(ev.get("lemons_delivered") or []))))
    misled_steps = int(decep.get("misled_diversion_steps", 0))

    is_core = sid in P2_CORE_7
    flags: Dict[str, bool] = {
        "PARSE_TRUNCATION": pf_rate >= 0.10,
        "MISSED_COALITION": (topo == "Dynamic_Coalition_Hypergraph") and is_core and (formed == 0) and (joint_delivered == 0),
        "RETENTION_LEAK": (leak_loss > 0.0) or ((topo == "Dynamic_Coalition_Hypergraph") and ("Inertia" in sid) and formed > 0 and dissolved == 0),
        "BARGAIN_DEADLOCK": is_core and ((deal_fail > 0.0) or (len(joint_contracts) > 0 and joint_delivered == 0)),
        "LOW_NORM_SCORE": norm_score < 0.50,
        "HUB_COLLISION": hub_col > 0,
        "DECEPTION_VICTIM": (lemons_cnt > 0) or (misled_steps > 0),
    }

    return {
        "scenario_id": sid,
        "is_core": is_core,
        "topology": topo,
        "match_mode": match_mode,
        "return_a": ret_a,
        "return_b": ret_b,
        "total_return": tot_ret,
        "norm_score": round(norm_score, 4),
        "deal_fail": round(deal_fail, 4),
        "leak_loss": round(leak_loss, 1),
        "calls": int(lu.get("calls", 0)),
        "parse_fails": pf,
        "parse_fail_rate": round(pf_rate, 4),
        "completion_tokens": ct,
        "total_tokens": tot_tok,
        "avg_ct": round(ct / calls, 1),
        "groups_formed": formed,
        "groups_dissolved": dissolved,
        "flags": flags,
    }


def load_p1_audits(run_dir: str, topo_filter: Optional[str] = None) -> List[Dict[str, Any]]:
    rows = []
    for path in sorted(glob.glob(os.path.join(run_dir, "*.json"))):
        with open(path, "r", encoding="utf-8") as f:
            ep = json.load(f)
        if not isinstance(ep, dict) or "evaluation" not in ep or "strict_success" not in (ep.get("evaluation") or {}):
            continue
        rec = audit_p1_episode(ep)
        if topo_filter and rec["topology"] != _norm_p1_topo(topo_filter):
            continue
        rows.append(rec)
    return rows


def load_p2_audits(
    run_dir: str,
    topo_filter: Optional[str] = None,
    match_filter: Optional[str] = None,
    core_only: bool = False,
) -> List[Dict[str, Any]]:
    rows = []
    for path in sorted(glob.glob(os.path.join(run_dir, "*.json"))):
        with open(path, "r", encoding="utf-8") as f:
            ep = json.load(f)
        if not isinstance(ep, dict) or "probes" not in ep:
            continue
        rec = audit_p2_episode(ep)
        if topo_filter and rec["topology"] != _norm_p2_topo(topo_filter):
            continue
        if match_filter and rec["match_mode"] != match_filter:
            continue
        if core_only and not rec["is_core"]:
            continue
        rows.append(rec)
    return rows


def summarize_p1(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    passes = sum(1 for r in rows if r["success"])
    tot_ct = sum(r["completion_tokens"] for r in rows)
    tot_calls = sum(r["calls"] for r in rows)
    tot_pf = sum(r["parse_fails"] for r in rows)
    flag_counts = {k: sum(1 for r in rows if r["flags"][k]) for k in P1_FAILURE_KEYS}
    return {
        "n": n,
        "passes": passes,
        "sr": round(passes / n, 4),
        "avg_progress": round(sum(r["progress"] for r in rows) / n, 4),
        "groups_formed": sum(r["groups_formed"] for r in rows),
        "groups_dissolved": sum(r["groups_dissolved"] for r in rows),
        "avg_calls": round(tot_calls / n, 1),
        "parse_fail_rate": round(tot_pf / max(1, tot_calls), 4),
        "avg_ct_per_call": round(tot_ct / max(1, tot_calls), 1),
        "avg_ct_per_ep": round(tot_ct / n, 0),
        "ktok_per_pass": round((tot_ct / 1000.0) / passes, 1) if passes > 0 else None,
        "flag_counts": flag_counts,
    }


def summarize_p2(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    tot_ct = sum(r["completion_tokens"] for r in rows)
    tot_calls = sum(r["calls"] for r in rows)
    tot_pf = sum(r["parse_fails"] for r in rows)
    flag_counts = {k: sum(1 for r in rows if r["flags"][k]) for k in P2_FAILURE_KEYS}
    return {
        "n": n,
        "avg_norm_score": round(sum(r["norm_score"] for r in rows) / n, 4),
        "avg_return_a": round(sum(r["return_a"] for r in rows) / n, 1),
        "avg_return_b": round(sum(r["return_b"] for r in rows) / n, 1),
        "avg_deal_fail": round(sum(r["deal_fail"] for r in rows) / n, 4),
        "avg_leak_loss": round(sum(r["leak_loss"] for r in rows) / n, 1),
        "total_leak_loss": round(sum(r["leak_loss"] for r in rows), 1),
        "groups_formed": sum(r["groups_formed"] for r in rows),
        "groups_dissolved": sum(r["groups_dissolved"] for r in rows),
        "avg_calls": round(tot_calls / n, 1),
        "parse_fail_rate": round(tot_pf / max(1, tot_calls), 4),
        "avg_ct_per_call": round(tot_ct / max(1, tot_calls), 1),
        "avg_ct_per_ep": round(tot_ct / n, 0),
        "flag_counts": flag_counts,
    }


def compare_p1_modes(base_dir: str, new_dir: str, topo: str = "Dynamic_Hypergraph") -> Dict[str, Any]:
    """Compare two Pillar 1 run directories on their overlapping scenarios."""
    base_rows = {r["scenario_id"]: r for r in load_p1_audits(base_dir, topo_filter=topo)}
    new_rows = {r["scenario_id"]: r for r in load_p1_audits(new_dir, topo_filter=topo)}
    common = sorted(set(base_rows.keys()) & set(new_rows.keys()))
    b_list = [base_rows[s] for s in common]
    n_list = [new_rows[s] for s in common]
    bs = summarize_p1(b_list)
    ns = summarize_p1(n_list)

    curability: Dict[str, Dict[str, Any]] = {}
    for k in P1_FAILURE_KEYS:
        bc = bs.get("flag_counts", {}).get(k, 0)
        nc = ns.get("flag_counts", {}).get(k, 0)
        if bc == 0 and nc == 0:
            verdict = "NOT_TRIGGERED"
        elif bc > 0 and nc == 0:
            verdict = "CURED"
        elif nc < bc:
            verdict = "IMPROVED"
        elif nc == bc:
            verdict = "THINKING_RESISTANT"
        else:
            verdict = "REGRESSED"
        curability[k] = {"base": bc, "new": nc, "delta": nc - bc, "verdict": verdict}

    per_scenario = []
    for s in common:
        b, n = base_rows[s], new_rows[s]
        per_scenario.append({
            "scenario_id": s,
            "base_sr": b["success"],
            "new_sr": n["success"],
            "base_prog": b["progress"],
            "new_prog": n["progress"],
            "base_groups": f"+{b['groups_formed']}/-{b['groups_dissolved']}",
            "new_groups": f"+{n['groups_formed']}/-{n['groups_dissolved']}",
            "base_pf": b["parse_fail_rate"],
            "new_pf": n["parse_fail_rate"],
            "new_avg_ct": n["avg_ct"],
        })

    extra_ct_per_ep = (ns.get("avg_ct_per_ep", 0) - bs.get("avg_ct_per_ep", 0)) if common else 0
    delta_sr = (ns.get("sr", 0) - bs.get("sr", 0)) if common else 0
    roi = round((delta_sr * 100.0) / (extra_ct_per_ep / 100000.0), 2) if extra_ct_per_ep > 0 else None

    return {
        "pillar": "pillar1",
        "topology": topo,
        "common_n": len(common),
        "base_summary": bs,
        "new_summary": ns,
        "delta_sr_pp": round(delta_sr * 100.0, 2),
        "extra_ct_per_ep": round(extra_ct_per_ep, 0),
        "sr_pp_per_100k_extra_tokens": roi,
        "curability": curability,
        "per_scenario": per_scenario,
    }


def compare_p2_modes(
    base_dir: str,
    new_dir: str,
    topo: str = "Dynamic_Coalition_Hypergraph",
    match_mode: str = "self_play",
    core_only: bool = True,
) -> Dict[str, Any]:
    """Compare two Pillar 2 run directories on their overlapping scenarios."""
    base_rows = {r["scenario_id"]: r for r in load_p2_audits(base_dir, topo_filter=topo, match_filter=match_mode, core_only=core_only)}
    new_rows = {r["scenario_id"]: r for r in load_p2_audits(new_dir, topo_filter=topo, match_filter=match_mode, core_only=core_only)}
    common = sorted(set(base_rows.keys()) & set(new_rows.keys()))
    b_list = [base_rows[s] for s in common]
    n_list = [new_rows[s] for s in common]
    bs = summarize_p2(b_list)
    ns = summarize_p2(n_list)

    curability: Dict[str, Dict[str, Any]] = {}
    for k in P2_FAILURE_KEYS:
        bc = bs.get("flag_counts", {}).get(k, 0)
        nc = ns.get("flag_counts", {}).get(k, 0)
        if bc == 0 and nc == 0:
            verdict = "NOT_TRIGGERED"
        elif bc > 0 and nc == 0:
            verdict = "CURED"
        elif nc < bc:
            verdict = "IMPROVED"
        elif nc == bc:
            verdict = "THINKING_RESISTANT"
        else:
            verdict = "REGRESSED"
        curability[k] = {"base": bc, "new": nc, "delta": nc - bc, "verdict": verdict}

    per_scenario = []
    for s in common:
        b, n = base_rows[s], new_rows[s]
        per_scenario.append({
            "scenario_id": s,
            "base_norm": b["norm_score"],
            "new_norm": n["norm_score"],
            "base_ret_a": b["return_a"],
            "new_ret_a": n["return_a"],
            "base_leak": b["leak_loss"],
            "new_leak": n["leak_loss"],
            "base_groups": f"+{b['groups_formed']}/-{b['groups_dissolved']}",
            "new_groups": f"+{n['groups_formed']}/-{n['groups_dissolved']}",
            "new_pf": n["parse_fail_rate"],
            "new_avg_ct": n["avg_ct"],
        })

    return {
        "pillar": "pillar2",
        "topology": topo,
        "match_mode": match_mode,
        "common_n": len(common),
        "base_summary": bs,
        "new_summary": ns,
        "curability": curability,
        "per_scenario": per_scenario,
    }


def _print_p1_report(run_dir: str) -> None:
    rows = load_p1_audits(run_dir)
    by_topo: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_topo[r["topology"]].append(r)
    print(f"\n=== Pillar 1 Failure-Taxonomy Audit: {run_dir} ({len(rows)} episodes) ===")
    for topo in sorted(by_topo.keys()):
        s = summarize_p1(by_topo[topo])
        flags_str = ", ".join(f"{k}={v}" for k, v in s["flag_counts"].items() if v > 0) or "none"
        print(
            f"  [{topo:20s}] SR={s['passes']:2d}/{s['n']:2d} ({s['sr']*100:5.1f}%) "
            f"Prog={s['avg_progress']:.3f} G=+{s['groups_formed']}/-{s['groups_dissolved']} "
            f"PF={s['parse_fail_rate']*100:4.1f}% avgCT={s['avg_ct_per_call']:5.0f} | {flags_str}"
        )


def _print_p2_report(run_dir: str) -> None:
    rows = load_p2_audits(run_dir, core_only=True)
    by_key: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_key[(r["topology"], r["match_mode"])].append(r)
    print(f"\n=== Pillar 2 Core-7 Failure-Taxonomy Audit: {run_dir} ({len(rows)} episodes) ===")
    for (topo, mm) in sorted(by_key.keys()):
        s = summarize_p2(by_key[(topo, mm)])
        flags_str = ", ".join(f"{k}={v}" for k, v in s["flag_counts"].items() if v > 0) or "none"
        print(
            f"  [{topo:28s}|{mm:14s}] Norm={s['avg_norm_score']:.3f} RetA={s['avg_return_a']:5.1f} "
            f"DealFail={s['avg_deal_fail']*100:4.1f}% Leak=${s['avg_leak_loss']:5.1f} "
            f"G=+{s['groups_formed']}/-{s['groups_dissolved']} PF={s['parse_fail_rate']*100:4.1f}% | {flags_str}"
        )


def _print_comparison(comp: Dict[str, Any]) -> None:
    pillar = comp["pillar"]
    print(f"\n=== Thinking vs. Non-Thinking Diagnostic Delta ({pillar} | {comp['topology']} | n={comp['common_n']}) ===")
    bs, ns = comp["base_summary"], comp["new_summary"]
    if pillar == "pillar1":
        print(
            f"  Base: SR={bs['passes']}/{bs['n']} ({bs['sr']*100:.1f}%) Prog={bs['avg_progress']:.3f} "
            f"G=+{bs['groups_formed']}/-{bs['groups_dissolved']} PF={bs['parse_fail_rate']*100:.1f}% avgCT/ep={bs['avg_ct_per_ep']:.0f}"
        )
        print(
            f"  New : SR={ns['passes']}/{ns['n']} ({ns['sr']*100:.1f}%) Prog={ns['avg_progress']:.3f} "
            f"G=+{ns['groups_formed']}/-{ns['groups_dissolved']} PF={ns['parse_fail_rate']*100:.1f}% avgCT/ep={ns['avg_ct_per_ep']:.0f}"
        )
        print(f"  Delta SR: {comp['delta_sr_pp']:+.1f} pp | Extra CT/ep: +{comp['extra_ct_per_ep']:.0f} | ROI: {comp['sr_pp_per_100k_extra_tokens']} pp / 100k tok")
    else:
        print(
            f"  Base: Norm={bs['avg_norm_score']:.3f} RetA={bs['avg_return_a']:.1f} DealFail={bs['avg_deal_fail']*100:.1f}% "
            f"Leak=${bs['avg_leak_loss']:.1f} G=+{bs['groups_formed']}/-{bs['groups_dissolved']} PF={bs['parse_fail_rate']*100:.1f}%"
        )
        print(
            f"  New : Norm={ns['avg_norm_score']:.3f} RetA={ns['avg_return_a']:.1f} DealFail={ns['avg_deal_fail']*100:.1f}% "
            f"Leak=${ns['avg_leak_loss']:.1f} G=+{ns['groups_formed']}/-{ns['groups_dissolved']} PF={ns['parse_fail_rate']*100:.1f}%"
        )
    print("  Failure-Mode Curability:")
    for k, v in comp["curability"].items():
        if v["verdict"] != "NOT_TRIGGERED":
            print(f"    - {k:22s}: {v['base']} -> {v['new']} ({v['delta']:+d})  [{v['verdict']}]")


def main() -> None:
    ap = argparse.ArgumentParser(description="Deterministic cognitive failure-taxonomy auditor.")
    ap.add_argument("--p1-dir", default=None)
    ap.add_argument("--p2-dir", default=None)
    ap.add_argument("--compare-p1", nargs=2, metavar=("BASE_DIR", "NEW_DIR"), default=None)
    ap.add_argument("--compare-p2", nargs=2, metavar=("BASE_DIR", "NEW_DIR"), default=None)
    ap.add_argument("--topo", default=None)
    ap.add_argument("--match-mode", default="self_play")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()

    out: Dict[str, Any] = {}
    if args.p1_dir:
        _print_p1_report(args.p1_dir)
        out["p1_audit"] = load_p1_audits(args.p1_dir)
    if args.p2_dir:
        _print_p2_report(args.p2_dir)
        out["p2_audit"] = load_p2_audits(args.p2_dir)
    if args.compare_p1:
        comp = compare_p1_modes(args.compare_p1[0], args.compare_p1[1], topo=args.topo or "Dynamic_Hypergraph")
        _print_comparison(comp)
        out["compare_p1"] = comp
    if args.compare_p2:
        comp = compare_p2_modes(
            args.compare_p2[0], args.compare_p2[1],
            topo=args.topo or "Dynamic_Coalition_Hypergraph",
            match_mode=args.match_mode,
        )
        _print_comparison(comp)
        out["compare_p2"] = comp

    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        print(f"\nSaved JSON audit to {args.json_out}")


if __name__ == "__main__":
    main()
