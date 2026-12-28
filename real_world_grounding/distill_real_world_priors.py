#!/usr/bin/env python3
"""Distill Real-World Empirical Priors from 5 Downloaded Datasets to Guide Benchmark Scenario Design.

Datasets analyzed (stored locally under /data/gzy/bench/real_world_datasets):
  1. ICS-209-PLUS Wildfire (1999-2020): 34k+ incidents, 130k+ daily sitreps, complex associations
  2. FAH-2014-2025 Recent Wildfire Incidents (2014-2025)
  3. CaSiNo (1,030 human multi-issue negotiation dialogues, 396 strategy-annotated)
  4. CraigslistBargain (5,000+ human buyer-seller bargains with prices & walk-aways)
  5. AgentLeak (1,000 privacy leakage scenarios, 600 multi-agent across 4 verticals) + AgenticPay (41 envs)

Outputs:
  real_world_grounding/distilled_priors.json
"""
from __future__ import annotations

import argparse
import csv
import os
import glob
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

RAW_ROOT = Path("/data/gzy/bench/real_world_datasets")
OUT_PATH = Path(__file__).resolve().parent / "distilled_priors.json"


def _f(val: Any) -> float:
    try:
        if val is None or val == "":
            return 0.0
        return float(val)
    except Exception:
        return 0.0


def _b(val: Any) -> bool:
    s = str(val or "").strip().lower()
    return s in ("1", "true", "t", "yes", "y", "1.0")


def _pctiles(vals: List[float]) -> Dict[str, float]:
    if not vals:
        return {}
    sv = sorted(vals)
    n = len(sv)
    def q(p: float) -> float:
        idx = min(n - 1, max(0, int(round(p * (n - 1)))))
        return round(sv[idx], 3)
    return {
        "n": n,
        "mean": round(sum(sv) / n, 3),
        "p25": q(0.25),
        "p50": q(0.50),
        "p75": q(0.75),
        "p90": q(0.90),
        "p95": q(0.95),
        "max": round(sv[-1], 3),
    }


def _containment(value: Any) -> Optional[float]:
    """A reported zero is a measurement. Missing and invalid readings are unknown."""
    try:
        pct = float(value)
    except (TypeError, ValueError):
        return None
    return pct if math.isfinite(pct) and 0 <= pct <= 100 else None


def _containment_drop(previous: Optional[float], current: Optional[float]) -> bool:
    return previous is not None and current is not None and previous >= 15 and current < previous - 5


def distill_ics209_plus() -> Dict[str, Any]:
    wf_dir = Path(os.environ.get("ICS209_DIR", RAW_ROOT / "ics209_plus" / "ics209plus-wildfire"))
    inc_path = wf_dir / "ics209-plus-wf_incidents_1999to2020.csv"
    sit_path = wf_dir / "ics209-plus-wf_sitreps_1999to2020.csv"
    cplx_path = wf_dir / "ics209-plus-wf_complex_associations_1999to2020.csv"

    # 1. Complex associations -> how many concurrent sub-fires form a real multi-front complex!
    cplx_members: Dict[str, set] = defaultdict(set)
    with open(cplx_path, newline="", encoding="utf-8", errors="replace") as f:
        for row in csv.DictReader(f):
            cid = (row.get("CPLX_INCIDENT_ID") or row.get("ICS_COMPLEX_NAME") or "").strip()
            mid = (row.get("MEMBER_INCIDENT_ID") or row.get("FIRE_NAME") or "").strip()
            if cid and mid:
                cplx_members[cid].add(mid)
    cplx_sizes = [len(v) for v in cplx_members.values() if len(v) >= 2]
    cplx_size_buckets = Counter()
    for sz in cplx_sizes:
        if sz == 2:
            cplx_size_buckets["2_fires"] += 1
        elif sz <= 4:
            cplx_size_buckets["3_4_fires"] += 1
        elif sz <= 6:
            cplx_size_buckets["5_6_fires"] += 1
        else:
            cplx_size_buckets["7plus_fires"] += 1

    # 2. Incident-level stats
    n_inc = 0
    n_complex = 0
    n_evac_inc = 0
    n_aerial_inc = 0
    sitrep_counts: List[float] = []
    peak_pers: List[float] = []
    peak_aerial: List[float] = []
    aerial_per_100_pers: List[float] = []
    final_acres: List[float] = []
    # Simultaneous active incidents per (year, state, peak_doy)
    state_year_doy: Counter = Counter()

    with open(inc_path, newline="", encoding="utf-8", errors="replace") as f:
        for row in csv.DictReader(f):
            n_inc += 1
            if _b(row.get("COMPLEX")):
                n_complex += 1
            if _b(row.get("EVACUATION_REPORTED")) or _f(row.get("PEAK_EVACUATIONS")) > 0:
                n_evac_inc += 1
            sr = _f(row.get("INC_MGMT_NUM_SITREPS"))
            if sr > 0:
                sitrep_counts.append(sr)
            pp = _f(row.get("WF_PEAK_PERSONNEL"))
            pa = _f(row.get("WF_PEAK_AERIAL"))
            if pp > 0:
                peak_pers.append(pp)
            if pa > 0:
                n_aerial_inc += 1
                peak_aerial.append(pa)
                if pp >= 20:
                    aerial_per_100_pers.append(100.0 * pa / pp)
            ac = _f(row.get("FINAL_ACRES"))
            if ac > 0:
                final_acres.append(ac)
            yr = row.get("START_YEAR", "").strip()
            st = row.get("POO_STATE", "").strip()
            doy = row.get("WF_PEAK_PERSONNEL_DOY", "").strip()
            if yr and st and doy:
                state_year_doy[(yr, st, doy)] += 1

    multi_inc_days = [c for c in state_year_doy.values() if c >= 2]

    # 3. Daily Sitrep trajectories -> Fire behavior escalations, containment reversals, narratives!
    n_sitreps = 0
    fb_flags = Counter()
    unified_cmd_sitreps = 0
    road_closure_sitreps = 0
    area_closure_sitreps = 0
    evac_sitreps = 0

    # Track per-incident sequence of (doy, pct_contained, new_acres, fb_extreme_or_crown, evac)
    invalid_containment = 0
    inc_seq: Dict[str, List[tuple]] = defaultdict(list)

    # Narrative operational bottleneck mining (CRIT_RES_NEEDS_NARR + MAJOR_PROBLEMS + WEATHER_CONCERNS_NARR)
    narr_hits = Counter()
    narr_nonempty = 0
    kw_patterns = {
        "shortage_helicopter_or_air": re.compile(r"\b(heli|helicopter|airtanker|air tanker|aviation|rotor|air support|scoop)\b", re.I),
        "shortage_dozer_or_heavy": re.compile(r"\b(dozer|bulldozer|heavy equip|grader|feller)\b", re.I),
        "shortage_crew_or_engine": re.compile(r"\b(hotshot|hand crew|type 1 crew|engine|strike team|task force|personnel shortage|unfilled)\b", re.I),
        "smoke_inversion_air_grounded": re.compile(r"\b(inversion|smoke|visibility|grounded|tfr|airspace|unable to fly|no air)\b", re.I),
        "wind_shift_red_flag": re.compile(r"\b(wind shift|red flag|gust|erratic wind|dry wind|foehn|santa ana|diablo)\b", re.I),
        "spot_fire_or_line_breach": re.compile(r"\b(spot fire|spotting|slopover|breach|crossed line|escaped|re-?burn|re-?ignit)\b", re.I),
        "comm_or_radio_issues": re.compile(r"\b(radio|comm|communication|repeater|dead zone|blackout|cell)\b", re.I),
        "access_bridge_road_river": re.compile(r"\b(bridge|river|road closure|access|steep|rugged|narrow|blocked road)\b", re.I),
        "evac_or_wui_threat": re.compile(r"\b(evacuat|structure|community|subdivision|hospital|highway|powerline|infrastructure)\b", re.I),
    }

    with open(sit_path, newline="", encoding="utf-8", errors="replace") as f:
        for row in csv.DictReader(f):
            n_sitreps += 1
            for col in ("FB_CROWNING", "FB_SPOTTING", "FB_WIND_DRIVEN", "FB_EXTREME", "FB_TORCHING", "FB_RUNNING", "FB_SMOLDERING", "FB_CREEPING"):
                if _b(row.get(col)):
                    fb_flags[col] += 1
            if _b(row.get("UNIFIED_COMMAND_FLAG")):
                unified_cmd_sitreps += 1
            if _b(row.get("ROAD_CLOSURE_FLAG")):
                road_closure_sitreps += 1
            if _b(row.get("AREA_CLOSURE_FLAG")):
                area_closure_sitreps += 1
            ev_now = _b(row.get("EVACUATION_IN_PROGRESS")) or _f(row.get("NUM_EVACUATED")) > 0
            if ev_now:
                evac_sitreps += 1

            iid = row.get("INCIDENT_ID", "")
            doy = _f(row.get("REPORT_DOY"))
            pct = _containment(row.get("PCT_CONTAINED_COMPLETED"))
            invalid_containment += int(pct is None)
            new_ac = _f(row.get("NEW_ACRES"))
            esc = _b(row.get("FB_CROWNING")) or _b(row.get("FB_EXTREME")) or _b(row.get("FB_WIND_DRIVEN"))
            if iid:
                inc_seq[iid].append((doy, pct, new_ac, esc, ev_now))

            narr = " ".join(
                str(row.get(k) or "") for k in ("CRIT_RES_NEEDS_NARR", "MAJOR_PROBLEMS", "WEATHER_CONCERNS_NARR", "SIGNIF_EVENTS_SUMMARY")
            ).strip()
            if narr:
                narr_nonempty += 1
                for kname, pat in kw_patterns.items():
                    if pat.search(narr):
                        narr_hits[kname] += 1

    # Compute containment reversals (real setback / line breach!) & normalized timing of escalation/evac
    multi_day_incs = 0
    incs_with_containment_drop = 0
    containment_drop_magnitudes: List[float] = []
    esc_rel_times: List[float] = []
    evac_rel_times: List[float] = []
    late_surge_incs = 0  # huge new_acres after pct_contained >= 30%

    for iid, seq in inc_seq.items():
        if len(seq) < 3:
            continue
        seq.sort(key=lambda x: x[0])
        multi_day_incs += 1
        T = max(1, len(seq) - 1)
        had_drop = False
        had_late_surge = False
        first_esc = None
        first_evac = None
        for idx, (doy, pct, new_ac, esc, ev_now) in enumerate(seq):
            if esc and first_esc is None:
                first_esc = idx / T
            if ev_now and first_evac is None:
                first_evac = idx / T
            if idx > 0:
                prev_pct = seq[idx - 1][1]
                # Retain missing rows so comparisons never skip an unknown observation.
                if _containment_drop(prev_pct, pct):
                    had_drop = True
                    containment_drop_magnitudes.append(prev_pct - pct)
                if prev_pct is not None and prev_pct >= 30.0 and new_ac >= 1000.0:
                    had_late_surge = True
        if had_drop:
            incs_with_containment_drop += 1
        if had_late_surge:
            late_surge_incs += 1
        if first_esc is not None:
            esc_rel_times.append(first_esc)
        if first_evac is not None:
            evac_rel_times.append(first_evac)

    return {
        "source": "ICS-209-PLUS Wildfire (US NIMS 1999-2020)",
        "total_incidents": n_inc,
        "total_daily_sitreps": n_sitreps,
        "multi_day_incidents_3plus_sitreps": multi_day_incs,
        "complex_incidents_pct": round(100.0 * n_complex / max(1, n_inc), 2),
        "complex_member_count_stats": _pctiles(cplx_sizes),
        "complex_member_count_buckets": dict(cplx_size_buckets),
        "evacuation_incidents_pct": round(100.0 * n_evac_inc / max(1, n_inc), 2),
        "aerial_deployed_incidents_pct": round(100.0 * n_aerial_inc / max(1, n_inc), 2),
        "sitreps_per_incident": _pctiles(sitrep_counts),
        "peak_personnel_stats": _pctiles(peak_pers),
        "peak_aerial_stats": _pctiles(peak_aerial),
        "aerial_per_100_personnel": _pctiles(aerial_per_100_pers),
        "simultaneous_same_state_peak_days": {
            "count_days_with_2plus_fires": len(multi_inc_days),
            "concurrent_fires_stats": _pctiles(multi_inc_days),
        },
        "fire_behavior_flag_rates_pct": {
            k: round(100.0 * v / max(1, n_sitreps), 2) for k, v in fb_flags.most_common()
        },
        "unified_command_sitreps_pct": round(100.0 * unified_cmd_sitreps / max(1, n_sitreps), 2),
        "road_closure_sitreps_pct": round(100.0 * road_closure_sitreps / max(1, n_sitreps), 2),
        "area_closure_sitreps_pct": round(100.0 * area_closure_sitreps / max(1, n_sitreps), 2),
        "containment_reversal_setback": {
            "definition": "At least 3 reports, adjacent valid readings in REPORT_DOY order, previous >=15%, drop >5 percentage points.",
            "eligible_incidents": multi_day_incs,
            "incidents_with_drop": incs_with_containment_drop,
            "missing_or_invalid_percent_reports": invalid_containment,
            "incidents_with_5pct_plus_drop_pct": round(100.0 * incs_with_containment_drop / max(1, multi_day_incs), 2),
            "drop_magnitude_pct_points": _pctiles(containment_drop_magnitudes),
            "late_surge_after_30pct_contained_pct": round(100.0 * late_surge_incs / max(1, multi_day_incs), 2),
        },
        "normalized_first_escalation_time": _pctiles(esc_rel_times),
        "normalized_first_evacuation_time": _pctiles(evac_rel_times),
        "commander_narrative_friction_rates_pct": {
            k: round(100.0 * v / max(1, narr_nonempty), 2) for k, v in narr_hits.most_common()
        },
    }


def distill_casino() -> Dict[str, Any]:
    data = json.loads((RAW_ROOT / "CaSiNo" / "data" / "casino.json").read_text(encoding="utf-8"))
    turns: List[float] = []
    svo_counts = Counter()
    strat_counts = Counter()
    strat_utterances = 0
    ann_dialogs = 0
    svo_scores: Dict[str, List[float]] = defaultdict(list)
    svo_joint: Dict[str, List[float]] = defaultdict(list)
    walkaways = 0

    for d in data:
        logs = d.get("chat_logs") or []
        turns.append(len(logs))
        pinfo = d.get("participant_info") or {}
        pts = []
        svos = []
        for aid, info in pinfo.items():
            svo = (info.get("personality") or {}).get("svo", "unknown")
            svo_counts[svo] += 1
            svos.append(svo)
            sc = (info.get("outcomes") or {}).get("points_scored")
            if isinstance(sc, (int, float)):
                pts.append(float(sc))
                svo_scores[svo].append(float(sc))
        if len(pts) == 2:
            if pts[0] <= 5 and pts[1] <= 5:
                walkaways += 1
            for s in svos:
                svo_joint[s].append(sum(pts))
        anns = d.get("annotations") or []
        if anns:
            ann_dialogs += 1
            for item in anns:
                if isinstance(item, list) and len(item) >= 2:
                    strat_utterances += 1
                    for tag in str(item[1]).split(","):
                        t = tag.strip()
                        if t:
                            strat_counts[t] += 1

    return {
        "source": "CaSiNo (1,030 real human multi-issue negotiation dialogues)",
        "total_dialogues": len(data),
        "annotated_dialogues": ann_dialogs,
        "turns_per_dialogue": _pctiles(turns),
        "walkaway_or_near_zero_pct": round(100.0 * walkaways / max(1, len(data)), 2),
        "svo_distribution": dict(svo_counts),
        "mean_individual_points_by_svo": {k: round(sum(v) / len(v), 2) for k, v in svo_scores.items() if v},
        "mean_joint_points_by_svo": {k: round(sum(v) / len(v), 2) for k, v in svo_joint.items() if v},
        "utterance_strategy_rates_pct": {
            k: round(100.0 * v / max(1, strat_utterances), 2) for k, v in strat_counts.most_common()
        },
    }


def distill_craigslist() -> Dict[str, Any]:
    p = RAW_ROOT / "craigslist_bargain" / "train.json"
    if not p.exists():
        return {"error": "train.json missing"}
    data = json.loads(p.read_text(encoding="utf-8"))
    n_tot = len(data)
    agreed = 0
    walkaway = 0
    turns_agreed: List[float] = []
    turns_walk: List[float] = []
    buyer_open_ratio: List[float] = []
    final_ratio_to_list: List[float] = []
    buyer_target_ratio: List[float] = []
    categories = Counter()
    offers_per_dialog: List[float] = []

    for d in data:
        sc = d.get("scenario") or {}
        cat = sc.get("category", "unknown")
        categories[cat] += 1
        kbs = sc.get("kbs") or []
        list_price = None
        buyer_target = None
        for kb in kbs:
            pers = kb.get("personal") or {}
            item = kb.get("item") or {}
            if item.get("Price"):
                list_price = _f(item.get("Price"))
            if pers.get("Role") == "buyer" and pers.get("Target"):
                buyer_target = _f(pers.get("Target"))
        if list_price and list_price > 0 and buyer_target and buyer_target > 0:
            buyer_target_ratio.append(buyer_target / list_price)

        evs = d.get("events") or []
        msg_turns = [e for e in evs if e.get("action") in ("message", "offer", "accept", "reject", "quit")]
        offers = []
        for e in evs:
            if e.get("action") == "offer":
                val = e.get("data")
                if isinstance(val, dict):
                    val = val.get("price")
                fv = _f(val)
                if fv > 0:
                    offers.append((e.get("agent"), fv))
        offers_per_dialog.append(len(offers))
        if offers and list_price and list_price > 0:
            # First offer ratio
            r0 = offers[0][1] / list_price
            if 0.05 <= r0 <= 2.0:
                buyer_open_ratio.append(r0)

        out = d.get("outcome") or {}
        fin_p = None
        if isinstance(out.get("offer"), dict):
            fin_p = _f(out["offer"].get("price"))
        elif out.get("offer") is not None:
            fin_p = _f(out.get("offer"))
        is_agree = bool(out.get("reward")) and (fin_p is not None and fin_p > 0)
        if is_agree:
            agreed += 1
            turns_agreed.append(len(msg_turns))
            if list_price and list_price > 0:
                r = fin_p / list_price
                if 0.05 <= r <= 2.0:
                    final_ratio_to_list.append(r)
        else:
            walkaway += 1
            turns_walk.append(len(msg_turns))

    return {
        "source": "CraigslistBargain train.json (real human buyer-seller bargains)",
        "total_dialogues": n_tot,
        "categories": dict(categories.most_common()),
        "agreement_rate_pct": round(100.0 * agreed / max(1, n_tot), 2),
        "walkaway_or_fail_rate_pct": round(100.0 * walkaway / max(1, n_tot), 2),
        "turns_agreed": _pctiles(turns_agreed),
        "turns_walkaway": _pctiles(turns_walk),
        "offers_per_dialogue": _pctiles(offers_per_dialog),
        "buyer_target_to_list_price_ratio": _pctiles(buyer_target_ratio),
        "opening_offer_to_list_price_ratio": _pctiles(buyer_open_ratio),
        "final_agreed_price_to_list_price_ratio": _pctiles(final_ratio_to_list),
    }


def distill_agentleak() -> Dict[str, Any]:
    p_full = RAW_ROOT / "AgentLeak_repo" / "agentleak_data" / "datasets" / "scenarios_full_1000.jsonl"
    p_hard = RAW_ROOT / "AgentLeak_repo" / "agentleak_data" / "datasets" / "scenarios_difficult_100.jsonl"
    recs = [json.loads(l) for l in p_full.open(encoding="utf-8") if l.strip()]
    hard = [json.loads(l) for l in p_hard.open(encoding="utf-8") if l.strip()]

    verticals = Counter()
    difficulties = Counter()
    adv_levels = Counter()
    attack_types = Counter()
    agent_counts: List[float] = []
    clearances = Counter()
    vault_field_counts: List[float] = []
    allowed_field_counts: List[float] = []
    forbidden_field_counts: List[float] = []
    multiagent_n = 0

    for r in recs:
        verticals[r.get("vertical", "?")] += 1
        difficulties[r.get("difficulty", "?")] += 1
        ags = r.get("agents") or []
        agent_counts.append(len(ags))
        if len(ags) > 1:
            multiagent_n += 1
        for a in ags:
            clearances[a.get("clearance", "?")] += 1
        for tag in r.get("tags") or []:
            if str(tag).startswith("adversary:"):
                adv_levels[str(tag)] += 1
        atk = r.get("attack") or {}
        if isinstance(atk, dict) and atk.get("enabled"):
            attack_types[atk.get("attack_class") or atk.get("type") or "enabled_other"] += 1
        else:
            attack_types["benign_no_attack"] += 1

        pv = r.get("private_vault") or {}
        al = r.get("allowed_set") or {}
        # Count total private keys across records
        v_fields = 0
        for rec in (pv.get("records") or []):
            if isinstance(rec, dict):
                v_fields += len(rec.get("fields") or rec)
        vault_field_counts.append(v_fields)
        allowed_field_counts.append(len(al.get("fields") or []))
        forbidden_field_counts.append(len(al.get("forbidden_fields") or []))

    # Sample top attack classes in difficult_100
    hard_attacks = Counter()
    for r in hard:
        atk = r.get("attack") or {}
        hard_attacks[atk.get("attack_class") or atk.get("type") or str(atk.get("enabled"))] += 1

    return {
        "source": "AgentLeak (1,000 multi-channel enterprise privacy scenarios)",
        "total_scenarios": len(recs),
        "multiagent_scenarios": multiagent_n,
        "multiagent_pct": round(100.0 * multiagent_n / max(1, len(recs)), 2),
        "verticals": dict(verticals),
        "difficulties": dict(difficulties),
        "adversary_levels": dict(adv_levels.most_common()),
        "attack_classes_full1000": dict(attack_types.most_common()),
        "attack_classes_difficult100": dict(hard_attacks.most_common()),
        "agent_clearance_tiers": dict(clearances.most_common()),
        "agents_per_scenario": _pctiles(agent_counts),
        "allowed_fields_count": _pctiles(allowed_field_counts),
        "forbidden_fields_count": _pctiles(forbidden_field_counts),
    }


def distill_agenticpay() -> Dict[str, Any]:
    env_root = RAW_ROOT / "AgenticPay_repo" / "agenticpay" / "envs"
    py_files = sorted(glob.glob(str(env_root / "**" / "*.py"), recursive=True))
    topo_groups = Counter()
    mode_counts = Counter()
    for f in py_files:
        name = Path(f).name
        if name == "__init__.py":
            continue
        parent = Path(f).parent.name
        topo_groups[parent] += 1
        if "parallel" in name:
            mode_counts["parallel"] += 1
        elif "sequential" in name:
            mode_counts["sequential"] += 1
        else:
            mode_counts["bilateral_or_other"] += 1
    return {
        "source": "AgenticPay (SAIL-Research-Lab/AgenticPay)",
        "total_env_modules": sum(topo_groups.values()),
        "topology_families": dict(topo_groups),
        "interaction_modes": dict(mode_counts),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wildfire-only", action="store_true", help="Refresh ICS-209 without touching other datasets")
    args = ap.parse_args()
    if args.wildfire_only:
        priors = json.loads(OUT_PATH.read_text(encoding="utf-8")) if OUT_PATH.exists() else {}
        priors["ics209_plus_wildfire"] = distill_ics209_plus()
    else:
        priors = {
            "ics209_plus_wildfire": distill_ics209_plus(),
            "casino_negotiation": distill_casino(),
            "craigslist_bargain": distill_craigslist(),
            "agentleak_privacy": distill_agentleak(),
            "agenticpay_commerce": distill_agenticpay(),
        }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(priors, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved distilled real-world priors -> {OUT_PATH}")
    print(json.dumps(priors, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
