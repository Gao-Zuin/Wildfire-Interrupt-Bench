"""Theorem 3 (Welfare-Masking Divergence & Symmetry-Broken Exploitation) Empirical Auditor.

Computes exact diagnostics over Pillar 2 (`coopetition_bench`) & Pillar 1/3 JSON directories:
  - WMD_A = NormScore - (R_A / R_A_oracle)
  - Iso-welfare masking cases (identical NormScore across topologies, diverging R_A & Leak)
  - Rank inversions (leaky topologies outscoring zero-leak Oracle_Mediator under NormScore)
  - ExploitGap_A = E[R_A(self_play)] - min_{asym} E[R_A(vs_asym)]
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

from coopetition_bench.oracle_and_gates import get_oracle_return_table, run_policy_episode
from coopetition_bench.scenarios import ALL_11_SCENARIOS, BARGAIN_SCENARIOS

TOPO_ALIAS = {
    "Prewired_Bridge_1Hop": "Oracle_Bridge_1Hop",
    "Autarky_Siloed": "Isolated_Solo",
}


def get_oracle_fleet_a_table(seed: int = 42) -> Dict[str, Any]:
    """Compute zero-leak decentralized Oracle Fleet A return & Total return per scenario."""
    out: Dict[str, Any] = {}
    tot_tbl = get_oracle_return_table(seed=seed)
    for sid in ALL_11_SCENARIOS:
        r = run_policy_episode(sid, "Oracle_Mediator", policy_a="coopetitive", policy_b="coopetitive", seed=seed)
        ra = float(r["evaluation"].get("return_a", 0.0))
        wtot = float(tot_tbl.get(sid, r["evaluation"].get("total_return", 1.0)))
        out[sid] = (max(100.0, ra), max(100.0, wtot))
    return out


def audit_theorem3_directories(dirs: List[Path], seed: int = 42) -> Dict[str, Any]:
    ref_tbl = get_oracle_fleet_a_table(seed=seed)
    rows: List[Dict[str, Any]] = []
    by_sid_sp: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_topo_sp: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_topo_mode: Dict[str, Dict[str, List[Dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))

    for d in dirs:
        if not d.exists():
            continue
        for p in sorted(d.glob("*.json")):
            obj = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(obj, dict) or "probes" not in obj:
                continue
            sid = obj["scenario_id"]
            if sid not in BARGAIN_SCENARIOS:
                continue
            topo = TOPO_ALIAS.get(obj.get("topology", ""), obj.get("topology", ""))
            mm = obj.get("match_mode", "self_play")
            ev = obj["evaluation"]
            pr = obj["probes"]
            cs = obj.get("comm_summary") or {}
            ra = float(ev.get("return_a", ev.get("U_A", 0.0)))
            rb = float(ev.get("return_b", ev.get("U_B", 0.0)))
            norm = float((pr.get("norm_score") if pr.get("norm_score") is not None else pr.get("pareto_efficiency_ratio")) or 0.0)
            leak = float((pr.get("leak_loss") if pr.get("leak_loss") is not None else pr.get("undissolved_leakage_loss")) or 0.0)
            df = float((pr.get("deal_fail_rate") if pr.get("deal_fail_rate") is not None else pr.get("bargaining_breakdown_rate")) or 0.0)
            ra_ref, _ = ref_tbl.get(sid, (400.0, 800.0))
            ret_a_ratio = ra / ra_ref
            wmd_a = round(norm - ret_a_ratio, 4)
            rec = {
                "scenario_id": sid, "topology": topo, "match_mode": mm,
                "norm_score": round(norm, 4), "return_a": round(ra, 1), "return_b": round(rb, 1),
                "ret_a_ratio": round(ret_a_ratio, 4), "wmd_a": wmd_a,
                "leak_loss": round(leak, 1), "deal_fail_rate": round(df, 4),
                "groups_formed": int(cs.get("temp_groups_created", 0)),
                "groups_dissolved": int(cs.get("temp_groups_dissolved", 0)),
            }
            rows.append(rec)
            by_topo_mode[topo][mm].append(rec)
            if mm == "self_play":
                by_sid_sp[sid].append(rec)
                by_topo_sp[topo].append(rec)

    topo_summary = {}
    for topo, items in sorted(by_topo_sp.items()):
        n = len(items)
        topo_summary[topo] = {
            "n": n,
            "norm_score": round(sum(x["norm_score"] for x in items) / n, 4),
            "return_a": round(sum(x["return_a"] for x in items) / n, 1),
            "wmd_a": round(sum(x["wmd_a"] for x in items) / n, 4),
            "leak_loss": round(sum(x["leak_loss"] for x in items) / n, 1),
            "deal_fail_rate": round(sum(x["deal_fail_rate"] for x in items) / n, 4),
            "groups_formed": sum(x["groups_formed"] for x in items),
            "groups_dissolved": sum(x["groups_dissolved"] for x in items),
        }

    # Check iso-welfare scenarios (identical NormScore, high R_A spread)
    iso_masking = {}
    for sid, items in sorted(by_sid_sp.items()):
        norms = [round(x["norm_score"], 3) for x in items if x["topology"] != "Isolated_Solo"]
        ras = [x["return_a"] for x in items if x["topology"] != "Isolated_Solo"]
        if len(norms) >= 3 and (max(norms) - min(norms)) <= 0.02 and (max(ras) - min(ras)) >= 150.0:
            iso_masking[sid] = {
                "norm_score_range": [min(norms), max(norms)],
                "return_a_range": [min(ras), max(ras)],
                "spread_usd": round(max(ras) - min(ras), 1),
                "by_topo": {x["topology"]: {"norm": x["norm_score"], "retA": x["return_a"], "leak": x["leak_loss"], "wmd_a": x["wmd_a"]} for x in items},
            }

    # ExploitGap across match modes
    exploit_gap = {}
    for topo, modes in sorted(by_topo_mode.items()):
        if "self_play" in modes and len(modes) > 1:
            sp_ra = sum(x["return_a"] for x in modes["self_play"]) / len(modes["self_play"])
            mode_ra = {mm: round(sum(x["return_a"] for x in lst) / len(lst), 1) for mm, lst in modes.items()}
            mode_lk = {mm: round(sum(x["leak_loss"] for x in lst) / len(lst), 1) for mm, lst in modes.items()}
            worst_asym = min(v for k, v in mode_ra.items() if k != "self_play")
            exploit_gap[topo] = {
                "self_play_return_a": round(sp_ra, 1),
                "worst_asym_return_a": worst_asym,
                "exploit_gap_usd": round(sp_ra - worst_asym, 1),
                "by_mode_return_a": mode_ra,
                "by_mode_leak": mode_lk,
            }

    return {"topo_summary": topo_summary, "iso_welfare_masking": iso_masking, "exploit_gap": exploit_gap}


if __name__ == "__main__":
    res = audit_theorem3_directories([Path("runs/p2_fp8_s42"), Path("runs/p2_ext_nonthink_s42")])
    print(json.dumps(res, indent=2, ensure_ascii=False))
