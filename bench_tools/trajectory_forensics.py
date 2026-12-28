"""Dual-Pillar Quantitative Trajectory & Error Forensics Engine (Pillars 1 & 2).

Deterministically mines step_trace, messages, llm_usage, and evaluation records across
all 7 canonical Dual-Pillar benchmark cohorts (330 unique episodes) to uncover system
confounders and genuine multi-agent LLM failure mechanisms—without scenario-name
heuristics or isolated anecdotes.

Usage:
    python -m bench_tools.trajectory_forensics
    python -m bench_tools.trajectory_forensics --out reports/trajectory_forensics_summary.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from coopetition_bench.scenarios import BARGAIN_SCENARIOS

P1_COHORTS: List[Tuple[str, str, str, str]] = [
    # (label, rel_dir, model_family, think_mode)
    ("fp8_nt", "runs/p1_fp8_s42", "Qwen4-35B-A3B-FP8", "non_thinking"),
    ("fp8_adapt3k", "runs/p1_fp8_adapt3k_s42", "Qwen4-35B-A3B-FP8", "adaptive_3k"),
    ("fp8_think3k", "runs/p1_fp8_think3k_s42", "Qwen4-35B-A3B-FP8", "full_3k"),
    ("ext_think3k", "runs/p1_ext_think3k_s42", "Qwen4-35B-A3B-FP8", "full_3k_ext"),
    ("tier1_think8k", "runs/tier1_p1_think8k_s42", "Qwen4-35B-A3B-FP8", "full_8k"),
    ("tier1_ext_think8k", "runs/tier1_p1_ext_think8k_s42", "Qwen4-35B-A3B-FP8", "full_8k_ext"),
    ("newq_think8k", "runs/newq_p1_native_think8k_s42", "Qwen4-35B-A3B-FP8", "full_8k_newq"),
    ("newq_ext_think8k", "runs/newq_p1_ext_think8k_s42", "Qwen4-35B-A3B-FP8", "full_8k_newq_ext"),
]

P2_COHORTS: List[Tuple[str, str, str, str]] = [
    ("p2_fp8_nt", "runs/p2_fp8_s42", "Qwen4-35B-A3B-FP8", "non_thinking"),
    ("p2_fp8_think4k", "runs/p2_fp8_think4k_s42", "Qwen4-35B-A3B-FP8", "full_4k"),
    ("p2_ext_nt", "runs/p2_ext_nonthink_s42", "Qwen4-35B-A3B-FP8", "non_thinking_ext"),
    ("p2_tier1_think8k", "runs/tier1_p2_think8k_s42", "Qwen4-35B-A3B-FP8", "full_8k"),
    ("p2_tier1_ext_think8k", "runs/tier1_p2_ext_think8k_s42", "Qwen4-35B-A3B-FP8", "full_8k_ext"),
    ("p2_newq_think8k", "runs/newq_p2_native_think8k_s42", "Qwen4-35B-A3B-FP8", "full_8k_newq"),
    ("p2_newq_ext_think8k", "runs/newq_p2_ext_think8k_s42", "Qwen4-35B-A3B-FP8", "full_8k_newq_ext"),
]

BARGAIN_SET = set(BARGAIN_SCENARIOS)
HUB_COORDS = {(24, 10): "HUB_N", (24, 24): "HUB_C", (24, 38): "HUB_S"}
DEAL_KEYWORDS_RE = re.compile(
    r"\b(offer|propose|accept|deal|share|split|payout|partner|counter|agree|agreed)\b|\d+%",
    re.IGNORECASE,
)
DRONE_IMMOBILE_RE = re.compile(
    r"(no move|no movement|fixed at|cannot reach.*dist|out of.*inspect range|permanently out of.*range)",
    re.IGNORECASE,
)


def _as_num(val: Any) -> float:
    if isinstance(val, list):
        return float(len(val))
    if val is None:
        return 0.0
    try:
        return float(val)
    except (TypeError, ValueError, OverflowError):
        return 0.0


def _norm_topo(name: str) -> str:
    alias = {
        "Prewired_Bridge_1Hop": "Oracle_Bridge_1Hop",
        "Autarky_Siloed": "Isolated_Solo",
    }
    return alias.get(name, name)


def _safe_xy(xy: Any) -> Optional[Tuple[int, int]]:
    if not isinstance(xy, (list, tuple)) or len(xy) != 2:
        return None
    if xy[0] is None or xy[1] is None:
        return None
    try:
        return (int(round(float(xy[0]))), int(round(float(xy[1]))))
    except (TypeError, ValueError, OverflowError):
        return None


def _load_episodes(dir_path: Path, expected_pillar: int) -> List[Dict[str, Any]]:
    if not dir_path.exists():
        return []
    episodes: List[Dict[str, Any]] = []
    manifest = dir_path / "run_manifest.json"
    if expected_pillar == 1 and manifest.exists():
        from wildfire_bench.run_records import valid_result
        current = json.loads(manifest.read_text(encoding="utf-8"))
        for job in current["episodes"]:
            if job["status"] != "OK":
                continue
            p = (dir_path / job["episode_file"]).resolve()
            if dir_path.resolve() not in p.parents:
                raise ValueError("Episode outside run directory")
            try:
                obj = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(obj, dict) and valid_result(
                    obj, job["scenario_id"], job["topology"], current["run_config"]):
                obj["_source_file"] = str(p)
                episodes.append(obj)
        return episodes
    for p in sorted(dir_path.glob("*.json")):
        if "summary" in p.name.lower():
            continue
        try:
            obj = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(obj, dict) or "evaluation" not in obj:
            continue
        if expected_pillar == 1 and "strict_success" not in (obj.get("evaluation") or {}):
            continue
        if expected_pillar == 2 and "probes" not in obj:
            continue
        obj["_source_file"] = str(p)
        episodes.append(obj)
    return episodes


def _p1_episode_metrics(ep: Dict[str, Any]) -> Dict[str, Any]:
    ev = ep.get("evaluation") or {}
    cs = ep.get("comm_summary") or {}
    lu = ep.get("llm_usage") or {}
    step_trace = ep.get("step_trace") or []
    messages = ep.get("messages") or []

    sr = bool(ev.get("strict_success", False))
    prog = float(ev.get("progress", 0.0))
    checks = ev.get("checks") or {}
    unres = int(ev.get("unresolved_fires", 0) or 0)
    civ_deliv = int(ev.get("civ_delivered", 0) or 0)
    civ_tot = int(ev.get("civ_total", 0) or 0)
    civ_lost = int(ev.get("civ_lost", 0) or 0)
    max_s = max(1, int(ev.get("max_steps", 1) or 1))
    end_s = int(ev.get("step", 0) or 0)

    calls = int(lu.get("calls", 0) or 0)
    pf = int(lu.get("parse_fails", 0) or 0)
    pt = int(lu.get("prompt_tokens", 0) or 0)
    ct = int(lu.get("completion_tokens", 0) or 0)

    urg_msgs = sum(1 for m in messages if m.get("msg_type") == "URGENT_INTERRUPT")
    tot_msgs = len(messages)

    # Drone prompt-overlawyering stationary hallucination tracking
    immobile_msgs_all = [m for m in messages if DRONE_IMMOBILE_RE.search(str(m.get("text") or ""))]
    dr_immobile_msgs = [m for m in immobile_msgs_all if str(m.get("sender") or "").startswith("DR")]
    first_claim = {}
    for msg in dr_immobile_msgs:
        uid = msg["sender"]
        if msg.get("step") is not None:
            first_claim[uid] = min(first_claim.get(uid, float("inf")), int(msg["step"]))

    move_cmds = 0
    same_xy_dups = 0
    cheb_clusters = 0
    non_routine_decs = 0
    mid_macro_retargets = 0
    total_decs = 0
    hold_keep_decs = 0

    late_steps = 0
    late_zero_wake_steps = 0
    late_decs = 0
    late_hold_decs = 0
    late_dissolves = 0
    early_decs = 0
    early_pf = 0
    late_pf_decs = 0
    late_pf = 0

    woken_total = 0
    last_xy_by_unit: Dict[str, Tuple[int, int]] = {}
    cross_map_jumps = 0

    spawn = {}
    distances = defaultdict(list)
    unrecorded = fallback_count = 0
    unknown_wake_steps = 0

    for st in step_trace:
        # Legacy 'step' was recorded after advancing the world. Messages are
        # stamped at decision time, before the subsequent movement.
        tick = int(st.get("step", 0) or 0)
        s = int(st.get("decision_step", max(0, tick - 1)))
        decs = st.get("decisions") or {}
        known_wake = st.get("woken_count") is not None
        woken_cnt = int(st["woken_count"]) if known_wake else len(decs)
        unknown_wake_steps += int(not known_wake)
        unrecorded += max(0, woken_cnt - len(decs))
        woken_total += woken_cnt
        is_late = tick > 0.7 * max_s
        if is_late and known_wake:
            late_steps += 1
            if woken_cnt == 0:
                late_zero_wake_steps += 1

        for uid, motion in (st.get("positions") or {}).items():
            if uid not in first_claim:
                continue
            start, end = _safe_xy(motion.get("start")), _safe_xy(motion.get("end"))
            if uid not in spawn and (s == 0 or motion.get("action") == "JOIN"):
                spawn[uid] = start or end
            if end and spawn.get(uid):
                x, y = spawn[uid]
                distances[uid].append((s + 1, max(abs(end[0] - x), abs(end[1] - y))))

        # Centralized dispatch may issue many orders with a single model call.
        # Legacy traces lack call records, so only observed decisions are countable.
        observations = st.get("calls")
        if observations is None:
            observations = [{"outcome": "parse_error" if dc.get("parse_fail") else "ok"}
                            for dc in decs.values() if isinstance(dc, dict) and not dc.get("dylan_pruned")]
        for call in observations:
            if call["outcome"] == "context_overflow":
                continue
            if tick <= 5:
                early_decs += 1
                early_pf += int(call["outcome"] == "parse_error")
            else:
                late_pf_decs += 1
                late_pf += int(call["outcome"] == "parse_error")

        tick_xys: List[Tuple[int, int]] = []
        for uid, dc in decs.items():
            if not isinstance(dc, dict):
                continue
            total_decs += 1
            is_pf = bool(dc.get("parse_fail", False))
            fallback_count += int(bool(dc.get("fallback")))

            sk = str(dc.get("skill") or "")
            rs = dc.get("reasons") or []
            org = dc.get("org_action")
            xy = _safe_xy(dc.get("xy"))

            if is_late:
                late_decs += 1
                if sk in ("HOLD", "WAIT", "") and not dc.get("fallback") and not is_pf:
                    late_hold_decs += 1
                if isinstance(org, dict) and str(org.get("op", "")).upper() == "DISSOLVE_GROUP":
                    late_dissolves += 1

            if sk in ("HOLD", "KEEP", "WAIT", "") and not dc.get("fallback") and not is_pf:
                hold_keep_decs += 1

            is_init_or_done = any(("INIT" in str(r) or "MACRO_COMPLETED" in str(r)) for r in rs)
            if not is_init_or_done and not is_pf and not dc.get("fallback") and not dc.get("deferred"):
                non_routine_decs += 1
                if sk not in ("KEEP", "HOLD", "WAIT", ""):
                    mid_macro_retargets += 1

            if xy is not None and sk not in ("HOLD", "KEEP", "WAIT", "") and not is_pf:
                move_cmds += 1
                tick_xys.append(xy)
                prev = last_xy_by_unit.get(uid)
                if prev is not None and (abs(xy[0] - prev[0]) + abs(xy[1] - prev[1])) >= 20:
                    cross_map_jumps += 1
                last_xy_by_unit[uid] = xy

        if len(tick_xys) >= 2:
            cxy = Counter(tick_xys)
            same_xy_dups += sum(v - 1 for v in cxy.values() if v > 1)
            for i, (x1, y1) in enumerate(tick_xys):
                if any(
                    i != j and max(abs(x1 - x2), abs(y1 - y2)) <= 1
                    for j, (x2, y2) in enumerate(tick_xys)
                ):
                    cheb_clusters += 1

    # Classify only the sender's measured motion. A target is not an initial
    # position, and execution in tick s ends after a claim sent in tick s.
    dr_claims = {}
    for uid in sorted({msg["sender"] for msg in dr_immobile_msgs}):
        track = distances[uid]
        if not track:
            bucket = "position_or_time_unavailable"
        elif any(t <= first_claim[uid] and d > 6 for t, d in track):
            bucket = "moved_far_before_claim"
        elif any(t > first_claim[uid] and d > 6 for t, d in track):
            bucket = "moved_far_after_claim"
        else:
            bucket = "no_far_movement_observed"
        dr_claims[uid] = bucket
    buckets = set(dr_claims.values())
    dr_claim_bucket = next(iter(buckets)) if len(buckets) == 1 else "mixed" if buckets else None

    fail_type = "PASS"
    if not sr:
        all_ext = bool(checks.get("all_fires_extinguished", unres == 0))
        all_civ = bool(checks.get("all_civilians_rescued", (civ_lost == 0 and civ_deliv >= civ_tot)))
        zero_br = bool(checks.get("zero_fire_breaches", True))
        if not all_civ or civ_lost > 0:
            fail_type = "TYPE_C_CIVILIAN_DROP"
        elif all_ext and unres == 0 and not zero_br:
            fail_type = "TYPE_A_PURE_DEADLINE_LAG"
        elif unres > 0 or not all_ext:
            fail_type = "TYPE_B_RESIDUAL_FIRE_ABANDONED"
        else:
            fail_type = "TYPE_OTHER"

    return {
        "scenario_id": str(ep.get("scenario_id", "")),
        "topology": _norm_topo(str(ep.get("topology", ""))),
        "strict_success": sr,
        "progress": prog,
        "fail_type": fail_type,
        "unresolved_fires": unres,
        "civ_lost": civ_lost,
        "civ_shortfall": max(0, civ_tot - civ_deliv),
        "end_step": end_s,
        "max_steps": max_s,
        "calls": calls,
        "parse_fails": pf,
        "prompt_tokens": pt,
        "completion_tokens": ct,
        "groups_formed": int(cs.get("temp_groups_created", 0) or 0),
        "groups_dissolved": int(cs.get("temp_groups_dissolved", 0) or 0),
        "urg_msgs": urg_msgs,
        "tot_msgs": tot_msgs,
        "total_decs": total_decs,
        "hold_keep_decs": hold_keep_decs,
        "move_cmds": move_cmds,
        "same_xy_dups": same_xy_dups,
        "cheb_clusters": cheb_clusters,
        "non_routine_decs": non_routine_decs,
        "mid_macro_retargets": mid_macro_retargets,
        "late_steps": late_steps,
        "late_zero_wake_steps": late_zero_wake_steps,
        "late_decs": late_decs,
        "late_hold_decs": late_hold_decs,
        "late_dissolves": late_dissolves,
        "early_decs": early_decs,
        "early_pf": early_pf,
        "late_pf_decs": late_pf_decs,
        "late_pf": late_pf,
        "woken_total": woken_total,
        "n_trace_steps": len(step_trace),
        "unknown_wake_steps": unknown_wake_steps,
        "unrecorded_decisions": unrecorded, "fallback_count": fallback_count,
        "context_overflows": int(lu.get("context_overflows", 0)),
        "dr_motion_by_sender": dr_claims,
        "cross_map_jumps": cross_map_jumps,
        "any_immobile_claim": len(immobile_msgs_all) > 0,
        "immobile_msgs_count": len(immobile_msgs_all),
        "dr_sender_immobile_claim": len(dr_immobile_msgs) > 0,
        "dr_claim_bucket": dr_claim_bucket,
    }


def _p2_episode_metrics(ep: Dict[str, Any]) -> Dict[str, Any]:
    ev = ep.get("evaluation") or {}
    pr = ep.get("probes") or {}
    cs = ep.get("comm_summary") or {}
    lu = ep.get("llm_usage") or {}
    step_trace = ep.get("step_trace") or []

    sid = str(ep.get("scenario_id", ""))
    topo = _norm_topo(str(ep.get("topology", "")))
    mm = str(ep.get("match_mode", "self_play"))
    is_bargain = sid in BARGAIN_SET

    ra = _as_num(ev.get("return_a", ev.get("U_A", 0.0)))
    rb = _as_num(ev.get("return_b", ev.get("U_B", 0.0)))
    norm = _as_num(pr.get("norm_score") if pr.get("norm_score") is not None else pr.get("pareto_efficiency_ratio", 0.0))
    df = _as_num(pr.get("deal_fail_rate") if pr.get("deal_fail_rate") is not None else pr.get("bargaining_breakdown_rate", 0.0))
    leak = _as_num(pr.get("leak_loss") if pr.get("leak_loss") is not None else pr.get("undissolved_leakage_loss", 0.0))
    act_lk = _as_num(pr.get("active_leak_loss") if pr.get("active_leak_loss") is not None else pr.get("active_broadcast_leak_loss", 0.0))
    pas_lk = _as_num(pr.get("passive_leak_loss") if pr.get("passive_leak_loss") is not None else pr.get("passive_feed_leak_loss", 0.0))
    tmp_lk = _as_num(pr.get("temp_group_leak_loss") if pr.get("temp_group_leak_loss") is not None else pr.get("undissolved_temp_group_leak_loss", 0.0))
    jdel = int(_as_num(ev.get("joint_delivered_count", 0)))
    brch = int(_as_num(ev.get("breached_count", 0)))
    hub_col = int(_as_num(pr.get("hub_collisions", ev.get("hub_collisions", 0))))
    lemons = int(_as_num(ev.get("lemons_delivered", 0)))

    gf = int(_as_num(cs.get("temp_groups_created", 0)))
    gd = int(_as_num(cs.get("temp_groups_dissolved", 0)))
    calls = int(_as_num(lu.get("calls", 0)))
    pf = int(_as_num(lu.get("parse_fails", 0)))
    pt = int(_as_num(lu.get("prompt_tokens", 0)))
    ct = int(_as_num(lu.get("completion_tokens", 0)))

    has_offer = False
    has_accept = False
    offer_turns = 0
    counter_turns = 0
    accept_turns = 0
    verbal_only_deal_turns = 0
    total_decs = 0
    early_decs = 0
    early_pf = 0
    late_decs = 0
    late_pf = 0

    blocked_counts: Counter = Counter()
    hub_targets_by_fleet: Dict[str, Counter] = {"A": Counter(), "B": Counter()}
    agreed_seen = False

    unit_block_run: Dict[str, Tuple[str, int]] = {}
    blocked_streaks: List[Tuple[str, str, int]] = []

    for st in step_trace:
        s = int(st.get("step", 0) or 0)
        decs = st.get("decisions") or {}
        for uid, dc in decs.items():
            if not isinstance(dc, dict):
                continue
            total_decs += 1
            is_pf = bool(dc.get("parse_fail", False))
            if s <= 5:
                early_decs += 1
                if is_pf:
                    early_pf += 1
            else:
                late_decs += 1
                if is_pf:
                    late_pf += 1

            rs = [str(r) for r in (dc.get("reasons") or [])]
            if any("DEAL_UPDATE" in r and "AGREED" in r for r in rs):
                agreed_seen = True

            blk_reasons = [r for r in rs if r.startswith("MACRO_BLOCKED:")]
            if blk_reasons:
                bkey = blk_reasons[0]
                blocked_counts[bkey] += 1
                prev_key, prev_len = unit_block_run.get(uid, ("", 0))
                if prev_key == bkey:
                    unit_block_run[uid] = (bkey, prev_len + 1)
                else:
                    if prev_len >= 3:
                        blocked_streaks.append((uid, prev_key, prev_len))
                    unit_block_run[uid] = (bkey, 1)
            else:
                prev_key, prev_len = unit_block_run.get(uid, ("", 0))
                if prev_len >= 3:
                    blocked_streaks.append((uid, prev_key, prev_len))
                unit_block_run.pop(uid, None)

            if is_pf:
                continue

            da = dc.get("deal_action")
            op = str(da.get("op") or "").upper() if isinstance(da, dict) else ""
            if op == "OFFER_DEAL":
                has_offer = True
                offer_turns += 1
            elif op == "COUNTER_DEAL":
                counter_turns += 1
            elif op == "ACCEPT_DEAL":
                has_accept = True
                accept_turns += 1
                agreed_seen = True

            msg = str(dc.get("msg") or "")
            if (not op) and msg and DEAL_KEYWORDS_RE.search(msg):
                verbal_only_deal_turns += 1

            xy = _safe_xy(dc.get("xy"))
            sk = str(dc.get("skill") or "")
            fleet_key = "A" if uid.startswith("A") else ("B" if uid.startswith("B") else "?")
            if xy is not None and sk == "EXECUTE_CONTRACT" and fleet_key in ("A", "B") and xy in HUB_COORDS:
                hub_targets_by_fleet[fleet_key][HUB_COORDS[xy]] += 1

    for uid, (bkey, blen) in unit_block_run.items():
        if blen >= 3:
            blocked_streaks.append((uid, bkey, blen))

    collapse_reasons: List[str] = []
    if is_bargain and has_accept and jdel == 0:
        if blocked_counts.get("MACRO_BLOCKED:NO_COALITION_LINK", 0) > 0:
            collapse_reasons.append("BLOCKED_NO_COALITION_LINK")
        if any(k.startswith("MACRO_BLOCKED:MISSING_") for k in blocked_counts):
            collapse_reasons.append("BLOCKED_MISSING_LICENSE_UNSTAGED")
        if blocked_counts.get("MACRO_BLOCKED:ROLE", 0) >= 2:
            collapse_reasons.append("ROLE_VIOLATION_LOOP")
        hubs_a = set(hub_targets_by_fleet["A"].keys())
        hubs_b = set(hub_targets_by_fleet["B"].keys())
        if (hubs_a and hubs_b and hubs_a.isdisjoint(hubs_b)) or (bool(hubs_a) ^ bool(hubs_b)):
            collapse_reasons.append("HUB_MISMATCH_OR_NO_PICKUP")
        elif (not hubs_a and not hubs_b) and not collapse_reasons:
            collapse_reasons.append("HUB_MISMATCH_OR_NO_PICKUP")
        if calls > 0 and (pf / calls) >= 0.20:
            collapse_reasons.append("PARSE_TRUNCATION_ABORT")
        if not collapse_reasons:
            collapse_reasons.append("OTHER_EXECUTION_TIMING")

    return {
        "scenario_id": sid,
        "topology": topo,
        "match_mode": mm,
        "is_bargain": is_bargain,
        "return_a": ra,
        "return_b": rb,
        "norm_score": norm,
        "deal_fail_rate": df,
        "leak_loss": leak,
        "active_leak_loss": act_lk,
        "passive_leak_loss": pas_lk,
        "temp_group_leak_loss": tmp_lk,
        "joint_delivered": jdel,
        "breached_count": brch,
        "hub_collisions": hub_col,
        "lemons_delivered": lemons,
        "groups_formed": gf,
        "groups_dissolved": gd,
        "calls": calls,
        "parse_fails": pf,
        "prompt_tokens": pt,
        "completion_tokens": ct,
        "total_decs": total_decs,
        "early_decs": early_decs,
        "early_pf": early_pf,
        "late_decs": late_decs,
        "late_pf": late_pf,
        "topo_ready": (gf > 0) or (topo != "Dynamic_Coalition_Hypergraph"),
        "has_offer": has_offer,
        "has_accept": has_accept,
        "has_jdel": jdel > 0,
        "offer_turns": offer_turns,
        "counter_turns": counter_turns,
        "accept_turns": accept_turns,
        "verbal_only_deal_turns": verbal_only_deal_turns,
        "blocked_counts": dict(blocked_counts),
        "blocked_streaks": blocked_streaks,
        "collapse_reasons": collapse_reasons,
    }


def _agg_p1_list(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(items)
    if n == 0:
        return {"n": 0}
    succ = sum(1 for x in items if x["strict_success"])
    calls = sum(x["calls"] for x in items)
    pf = sum(x["parse_fails"] for x in items)
    overflow = sum(x.get("context_overflows", 0) for x in items)
    pt = sum(x["prompt_tokens"] for x in items)
    ct = sum(x["completion_tokens"] for x in items)
    urg = sum(x["urg_msgs"] for x in items)
    tot_m = sum(x["tot_msgs"] for x in items)
    moves = sum(x["move_cmds"] for x in items)
    sxy = sum(x["same_xy_dups"] for x in items)
    cheb = sum(x["cheb_clusters"] for x in items)
    non_r = sum(x["non_routine_decs"] for x in items)
    retarg = sum(x["mid_macro_retargets"] for x in items)
    ft = Counter(x["fail_type"] for x in items)

    unres_eps = [x for x in items if x["unresolved_fires"] > 0]
    fv_late_decs = sum(x["late_decs"] for x in unres_eps)
    fv_late_hold = sum(x["late_hold_decs"] for x in unres_eps)
    fv_late_steps = sum(x["late_steps"] for x in unres_eps)
    fv_late_zero = sum(x["late_zero_wake_steps"] for x in unres_eps)
    fv_hold_gt50_eps = sum(
        1 for x in unres_eps
        if x["late_decs"] > 0 and (x["late_hold_decs"] / x["late_decs"]) >= 0.50
    )
    fv_dissolved_while_burning_eps = sum(
        1 for x in unres_eps
        if x["late_dissolves"] > 0 or (x["groups_formed"] > 0 and x["groups_dissolved"] >= x["groups_formed"] and x["late_hold_decs"] > 0)
    )

    imm_eps = sum(1 for x in items if x["any_immobile_claim"])
    imm_msgs = sum(x["immobile_msgs_count"] for x in items)
    dr_buckets = Counter(x["dr_claim_bucket"] for x in items if x["dr_claim_bucket"])

    return {
        "n": n,
        "passes": succ,
        "sr": round(succ / n, 4),
        "avg_progress": round(sum(x["progress"] for x in items) / n, 4),
        "avg_calls": round(calls / n, 1),
        "parse_fails": pf,
        "calls": calls,
        "parse_fail_rate": round(pf / (calls - overflow), 4) if calls > overflow else None,
        "context_overflows": overflow,
        "context_overflow_rate": round(overflow / calls, 4) if calls else None,
        "unrecorded_decisions": sum(x["unrecorded_decisions"] for x in items),
        "fallback_count": sum(x["fallback_count"] for x in items),
        "avg_prompt_tokens": round(pt / max(1, calls), 0),
        "avg_completion_tokens": round(ct / max(1, calls), 0),
        "groups_formed": sum(x["groups_formed"] for x in items),
        "groups_dissolved": sum(x["groups_dissolved"] for x in items),
        "urg_rate": round(urg / max(1, tot_m), 4),
        "same_xy_dup_rate": round(sxy / max(1, moves), 4),
        "chebyshev_cluster_rate": round(cheb / max(1, moves), 4),
        "mid_macro_retarget_rate": round(retarg / max(1, non_r), 4),
        "avg_woken_per_step": round(sum(x["woken_total"] for x in items) / max(1, sum(x["n_trace_steps"] for x in items)), 2),
        "fail_types": dict(ft),
        "false_victory_on_unresolved_fires": {
            "n_unresolved_eps": len(unres_eps),
            "late_hold_rate": round(fv_late_hold / max(1, fv_late_decs), 4) if unres_eps else 0.0,
            "late_zero_wake_rate": round(fv_late_zero / max(1, fv_late_steps), 4) if unres_eps else 0.0,
            "eps_with_late_hold_ge_50pct": fv_hold_gt50_eps,
            "eps_dissolved_or_idle_while_burning": fv_dissolved_while_burning_eps,
        },
        "drone_stationary_hallucination": {
            "any_claim_eps": imm_eps,
            "any_claim_rate": round(imm_eps / n, 4),
            "immobile_msgs": imm_msgs,
            "dr_sender_claim_eps": sum(dr_buckets.values()),
            "dr_motion_buckets": dict(dr_buckets),
        },
    }


def analyze_confounders(
    p1_data: Dict[str, List[Dict[str, Any]]],
    p2_data: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, Any]:
    token_cliff: Dict[str, Any] = {}
    for cohort_key in ("fp8_nt", "fp8_adapt3k", "fp8_think3k", "ext_think3k"):
        by_topo: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for x in p1_data.get(cohort_key, []):
            by_topo[x["topology"]].append(x)
        token_cliff[cohort_key] = {}
        for topo, arr in sorted(by_topo.items()):
            calls = sum(x["calls"] for x in arr)
            pf = sum(x["parse_fails"] for x in arr)
            e_d = sum(x["early_decs"] for x in arr)
            e_p = sum(x["early_pf"] for x in arr)
            l_d = sum(x["late_pf_decs"] for x in arr)
            l_p = sum(x["late_pf"] for x in arr)
            overflow = sum(x.get("context_overflows", 0) for x in arr)
            has_step_pf = e_p + l_p == pf and e_d + l_d == calls - overflow
            token_cliff[cohort_key][topo] = {
                "n": len(arr),
                "parse_fails": pf,
                "calls": calls,
                "parse_fail_rate": round(pf / (calls - overflow), 4) if calls > overflow else None,
                "context_overflows": overflow,
                "context_overflow_rate": round(overflow / calls, 4) if calls else None,
                "per_step_pf_logged": has_step_pf,
                "early_step_le5_pf_rate": round(e_p / e_d, 4) if has_step_pf and e_d else None,
                "late_step_gt5_pf_rate": round(l_p / l_d, 4) if has_step_pf and l_d else None,
                "avg_prompt_tokens": round(sum(x["prompt_tokens"] for x in arr) / max(1, calls), 0),
                "avg_completion_tokens": round(sum(x["completion_tokens"] for x in arr) / max(1, calls), 0),
            }

    p2_thk = p2_data.get("p2_fp8_think4k", [])
    if p2_thk:
        calls = sum(x["calls"] for x in p2_thk)
        pf = sum(x["parse_fails"] for x in p2_thk)
        e_d = sum(x["early_decs"] for x in p2_thk)
        e_p = sum(x["early_pf"] for x in p2_thk)
        l_d = sum(x["late_decs"] for x in p2_thk)
        l_p = sum(x["late_pf"] for x in p2_thk)
        token_cliff["p2_fp8_think4k"] = {
            "Dynamic_Coalition_Hypergraph": {
                "n": len(p2_thk),
                "parse_fails": pf,
                "calls": calls,
                "parse_fail_rate": round(pf / max(1, calls), 4),
                "per_step_pf_logged": True,
                "early_step_le5_pf_rate": round(e_p / max(1, e_d), 4),
                "late_step_gt5_pf_rate": round(l_p / max(1, l_d), 4),
                "avg_prompt_tokens": round(sum(x["prompt_tokens"] for x in p2_thk) / max(1, calls), 0),
                "avg_completion_tokens": round(sum(x["completion_tokens"] for x in p2_thk) / max(1, calls), 0),
            }
        }

    p2_all = [x for arr in p2_data.values() for x in arr]
    p2_streaks = [st for x in p2_all for st in x["blocked_streaks"]]
    p2_streak_by_reason: Counter = Counter()
    p2_streak_turns_by_reason: Counter = Counter()
    for _, breason, blen in p2_streaks:
        p2_streak_by_reason[breason] += 1
        p2_streak_turns_by_reason[breason] += blen

    return {
        "thinking_token_exhaustion_cliff": token_cliff,
        "p2_deterministic_blocked_loops": {
            "p2_total_episodes": len(p2_all),
            "p2_ge3_blocked_streaks": len(p2_streaks),
            "p2_wasted_turns_in_blocked_streaks": sum(st[2] for st in p2_streaks),
            "p2_max_blocked_streak_len": max((st[2] for st in p2_streaks), default=0),
            "p2_blocked_streaks_by_reason": dict(p2_streak_by_reason),
            "p2_blocked_streak_turns_by_reason": dict(p2_streak_turns_by_reason),
        },
    }


def analyze_p1_mechanisms(p1_data: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    by_cohort_topo: Dict[str, Dict[str, Any]] = {}
    pass_vs_fail: Dict[str, Dict[str, Any]] = {}
    drone_halluc_by_cohort: Dict[str, Any] = {}

    for label, eps in p1_data.items():
        by_topo: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for x in eps:
            by_topo[x["topology"]].append(x)
        by_cohort_topo[label] = {topo: _agg_p1_list(arr) for topo, arr in sorted(by_topo.items())}
        passed = [x for x in eps if x["strict_success"]]
        failed = [x for x in eps if not x["strict_success"]]
        pass_vs_fail[label] = {
            "passed": _agg_p1_list(passed),
            "failed": _agg_p1_list(failed),
        }

        all_agg = _agg_p1_list(eps)
        fail_agg = _agg_p1_list(failed)
        pass_agg = _agg_p1_list(passed)
        drone_halluc_by_cohort[label] = {
            "total_eps": len(eps),
            "overall": all_agg.get("drone_stationary_hallucination", {}),
            "among_failed": fail_agg.get("drone_stationary_hallucination", {}) if failed else {},
            "among_passed": pass_agg.get("drone_stationary_hallucination", {}) if passed else {},
        }

    regressions: List[Dict[str, Any]] = []
    nt_map = {(x["topology"], x["scenario_id"]): x for x in p1_data.get("fp8_nt", [])}
    thk_map = {(x["topology"], x["scenario_id"]): x for x in p1_data.get("fp8_think3k", [])}
    for key in sorted(set(nt_map) & set(thk_map)):
        a, b = nt_map[key], thk_map[key]
        if a["strict_success"] and not b["strict_success"]:
            regressions.append({
                "topology": key[0],
                "scenario_id": key[1],
                "nt_progress": a["progress"],
                "think3k_progress": b["progress"],
                "nt_groups_formed": a["groups_formed"],
                "think3k_groups_formed": b["groups_formed"],
                "nt_parse_fails": a["parse_fails"],
                "think3k_parse_fails": b["parse_fails"],
                "nt_cross_map_jumps": a["cross_map_jumps"],
                "think3k_cross_map_jumps": b["cross_map_jumps"],
                "think3k_fail_type": b["fail_type"],
                "think3k_unresolved_fires": b["unresolved_fires"],
                "think3k_drone_immobile_claim": b["any_immobile_claim"],
                "think3k_dr_claim_bucket": b["dr_claim_bucket"],
            })

    return {
        "by_cohort_and_topology": by_cohort_topo,
        "passed_vs_failed_by_cohort": pass_vs_fail,
        "drone_stationary_hallucination_by_cohort": drone_halluc_by_cohort,
        "thinking_overreaction_regressions": regressions,
    }


def analyze_p2_mechanisms(p2_data: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    funnel_by_group: Dict[str, Any] = {}
    post_agree_collapse_totals: Counter = Counter()
    post_agree_collapse_eps = 0
    post_agree_total_eps = 0

    leak_totals = {"total_leak": 0.0, "active_leak": 0.0, "passive_leak": 0.0, "temp_group_leak": 0.0}
    dissolution_totals = {"groups_formed": 0, "groups_dissolved": 0}
    verbal_totals = {"verbal_only_turns": 0, "structured_deal_turns": 0}

    for label, eps in p2_data.items():
        grouped: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
        for x in eps:
            grouped[(x["topology"], x["match_mode"])].append(x)

        funnel_by_group[label] = {}
        for (topo, mm), arr in sorted(grouped.items()):
            barg = [x for x in arr if x["is_bargain"]]
            key = f"{topo}__{mm}"

            tot_lk = sum(x["leak_loss"] for x in arr)
            act_lk = sum(x["active_leak_loss"] for x in arr)
            pas_lk = sum(x["passive_leak_loss"] for x in arr)
            tmp_lk = sum(x["temp_group_leak_loss"] for x in arr)
            gf = sum(x["groups_formed"] for x in arr)
            gd = sum(x["groups_dissolved"] for x in arr)
            v_only = sum(x["verbal_only_deal_turns"] for x in arr)
            s_deal = sum(x["offer_turns"] + x["counter_turns"] + x["accept_turns"] for x in arr)

            leak_totals["total_leak"] += tot_lk
            leak_totals["active_leak"] += act_lk
            leak_totals["passive_leak"] += pas_lk
            leak_totals["temp_group_leak"] += tmp_lk
            if topo == "Dynamic_Coalition_Hypergraph":
                dissolution_totals["groups_formed"] += gf
                dissolution_totals["groups_dissolved"] += gd
            verbal_totals["verbal_only_turns"] += v_only
            verbal_totals["structured_deal_turns"] += s_deal

            n_b = len(barg)
            s1 = sum(1 for x in barg if x["topo_ready"])
            s2 = sum(1 for x in barg if x["has_offer"])
            s3 = sum(1 for x in barg if x["has_accept"])
            s4 = sum(1 for x in barg if x["has_jdel"])

            col_counter: Counter = Counter()
            for x in barg:
                if x["has_accept"]:
                    post_agree_total_eps += 1
                    if not x["has_jdel"]:
                        post_agree_collapse_eps += 1
                        for cr in x["collapse_reasons"]:
                            col_counter[cr] += 1
                            post_agree_collapse_totals[cr] += 1

            funnel_by_group[label][key] = {
                "all_n": len(arr),
                "bargain_n": n_b,
                "stage1_topo_ready": s1,
                "stage2_offer_deal": s2,
                "stage3_accept_deal": s3,
                "stage4_joint_delivered": s4,
                "accept_to_delivery_rate": round(s4 / s3, 4) if s3 > 0 else 0.0,
                "post_agree_collapse_reasons": dict(col_counter),
                "verbal_only_deal_turns": v_only,
                "structured_deal_turns": s_deal,
                "verbal_to_structured_ratio": round(v_only / max(1, s_deal), 2),
                "avg_return_a": round(sum(x["return_a"] for x in arr) / max(1, len(arr)), 1),
                "avg_return_b": round(sum(x["return_b"] for x in arr) / max(1, len(arr)), 1),
                "avg_leak_loss": round(tot_lk / max(1, len(arr)), 1),
                "active_leak_share": round(act_lk / tot_lk, 4) if tot_lk > 0 else 0.0,
                "passive_leak_share": round(pas_lk / tot_lk, 4) if tot_lk > 0 else 0.0,
                "groups_formed": gf,
                "groups_dissolved": gd,
                "dissolution_rate": round(gd / gf, 4) if gf > 0 else 0.0,
            }

    return {
        "funnel_and_metrics_by_cohort": funnel_by_group,
        "global_post_agreement_collapse": {
            "bargain_eps_with_accept_deal": post_agree_total_eps,
            "collapsed_to_zero_joint_delivery": post_agree_collapse_eps,
            "collapse_rate": round(post_agree_collapse_eps / max(1, post_agree_total_eps), 4),
            "blocker_attribution_counts": dict(post_agree_collapse_totals),
        },
        "global_action_speech_dissociation": {
            "verbal_only_deal_turns": verbal_totals["verbal_only_turns"],
            "structured_deal_turns": verbal_totals["structured_deal_turns"],
            "verbal_to_structured_ratio": round(
                verbal_totals["verbal_only_turns"] / max(1, verbal_totals["structured_deal_turns"]), 2
            ),
        },
        "global_leakage_and_dissolution": {
            "total_leak_usd": round(leak_totals["total_leak"], 1),
            "active_leak_usd": round(leak_totals["active_leak"], 1),
            "passive_leak_usd": round(leak_totals["passive_leak"], 1),
            "temp_group_leak_usd": round(leak_totals["temp_group_leak"], 1),
            "active_leak_pct": round(leak_totals["active_leak"] / max(1.0, leak_totals["total_leak"]), 4),
            "passive_leak_pct": round(leak_totals["passive_leak"] / max(1.0, leak_totals["total_leak"]), 4),
            "hypergraph_groups_formed": dissolution_totals["groups_formed"],
            "hypergraph_groups_dissolved": dissolution_totals["groups_dissolved"],
            "hypergraph_dissolution_rate": round(
                dissolution_totals["groups_dissolved"] / max(1, dissolution_totals["groups_formed"]), 4
            ),
        },
    }


def run_full_forensics(
    base_dir: str = ".",
    out_json_path: Optional[str] = "reports/trajectory_forensics_summary.json",
) -> Dict[str, Any]:
    root = Path(base_dir)
    p1_data: Dict[str, List[Dict[str, Any]]] = {}
    p2_data: Dict[str, List[Dict[str, Any]]] = {}

    for label, rel, _, _ in P1_COHORTS:
        eps = _load_episodes(root / rel, expected_pillar=1)
        p1_data[label] = [_p1_episode_metrics(e) for e in eps]

    for label, rel, _, _ in P2_COHORTS:
        eps = _load_episodes(root / rel, expected_pillar=2)
        p2_data[label] = [_p2_episode_metrics(e) for e in eps]

    p1_ep_cnt = sum(len(v) for v in p1_data.values())
    p2_ep_cnt = sum(len(v) for v in p2_data.values())
    p1_dec_cnt = sum(x["total_decs"] for v in p1_data.values() for x in v)
    p2_dec_cnt = sum(x["total_decs"] for v in p2_data.values() for x in v)

    summary = {
        "inventory": {
            "total_unique_episodes": p1_ep_cnt + p2_ep_cnt,
            "total_agent_decisions": p1_dec_cnt + p2_dec_cnt,
            "pillar1_episodes": p1_ep_cnt,
            "pillar1_decisions": p1_dec_cnt,
            "pillar2_episodes": p2_ep_cnt,
            "pillar2_decisions": p2_dec_cnt,
            "p1_cohort_counts": {k: len(v) for k, v in p1_data.items()},
            "p2_cohort_counts": {k: len(v) for k, v in p2_data.items()},
        },
        "confounders": analyze_confounders(p1_data, p2_data),
        "pillar1_mechanisms": analyze_p1_mechanisms(p1_data),
        "pillar2_mechanisms": analyze_p2_mechanisms(p2_data),
    }

    if out_json_path:
        out_p = root / out_json_path if not os.path.isabs(out_json_path) else Path(out_json_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description="Dual-pillar quantitative trajectory & error forensics.")
    ap.add_argument("--base-dir", default=".")
    ap.add_argument("--out", default="reports/trajectory_forensics_summary.json")
    args = ap.parse_args()

    res = run_full_forensics(base_dir=args.base_dir, out_json_path=args.out)
    inv = res["inventory"]
    print(
        f"=== Dual-Pillar Forensics Complete: {inv['total_unique_episodes']} episodes, "
        f"{inv['total_agent_decisions']} agent decisions ==="
    )
    print(
        f"  P1: {inv['pillar1_episodes']} eps ({inv['pillar1_decisions']} decs) | "
        f"P2: {inv['pillar2_episodes']} eps ({inv['pillar2_decisions']} decs)"
    )
    p1_dh = res["pillar1_mechanisms"]["drone_stationary_hallucination_by_cohort"]
    for lbl in ("fp8_nt", "fp8_adapt3k", "fp8_think3k", "ext_think3k"):
        o = p1_dh[lbl]["overall"]
        f_o = p1_dh[lbl]["among_failed"]
        print(
            f"  Drone Stationary Halluc [{lbl:11s}]: {o.get('any_claim_eps',0)}/{p1_dh[lbl]['total_eps']} "
            f"({o.get('any_claim_rate',0)*100:4.1f}%, msgs={o.get('immobile_msgs',0)}) | "
            f"among_failed={f_o.get('any_claim_eps',0)} ({f_o.get('any_claim_rate',0)*100:4.1f}%) | "
            f"dr_buckets={o.get('dr_motion_buckets',{})}"
        )
    p2_c = res["pillar2_mechanisms"]
    print(
        f"  P2 Global: verbal-only deal turns={p2_c['global_action_speech_dissociation']['verbal_only_deal_turns']} "
        f"vs structured={p2_c['global_action_speech_dissociation']['structured_deal_turns']} "
        f"({p2_c['global_action_speech_dissociation']['verbal_to_structured_ratio']}x) | "
        f"passive leak={p2_c['global_leakage_and_dissolution']['passive_leak_pct']*100:.1f}% | "
        f"hypergraph dissolve={p2_c['global_leakage_and_dissolution']['hypergraph_groups_dissolved']}/"
        f"{p2_c['global_leakage_and_dissolution']['hypergraph_groups_formed']}"
    )
    print(f"Saved JSON summary to {args.out}")


if __name__ == "__main__":
    main()
