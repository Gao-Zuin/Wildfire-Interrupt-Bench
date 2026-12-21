#!/usr/bin/env python3
"""Plot Pillar 1 Agent-Scale Scaling Curves (8 -> 9-10 -> 14 -> 16 -> 20 -> 24 units).

Plots a 3-panel publication-grade figure:
  Panel A: Agent Scale vs Strict Success Rate (%)
  Panel B: Agent Scale vs Reasoning Collapse / Parse-Fail Rate (%)
  Panel C: Agent Scale vs Mean Total Tokens per Episode (Millions)

Usage:
  PYTHONPATH=/home/gzy/.local/lib/viz_pkgs:/home/gzy/.local/lib/mas_pkgs \
    /data/gzy/venvs/vllm/bin/python bench_tools/plot_scaling_curve.py \
    --source auto --out figures/fig_p1_agent_scaling_curve.png
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from wildfire_bench.scenarios import ALL_20_SCENARIOS, MULTI_FRONT_4_SCENARIOS, make_scenario

METHODS_ORDER = [
    "Dynamic_Hypergraph",
    "Oracle_Bridge_1Hop",
    "Siloed_3Hop",
    "Flat_Broadcast",
    "Shared_Blackboard",
    "DyLAN_Importance",
    "LangGraph_Supervisor",
]

METHOD_STYLE: Dict[str, Dict[str, Any]] = {
    "Dynamic_Hypergraph":   {"label": "Dynamic Hypergraph (Ours)", "color": "#1D4ED8", "marker": "o", "ls": "-",  "lw": 2.8, "ms": 7.5, "z": 6},
    "LangGraph_Supervisor": {"label": "LangGraph Supervisor",      "color": "#DC2626", "marker": "^", "ls": "-",  "lw": 2.6, "ms": 7.5, "z": 5},
    "Shared_Blackboard":    {"label": "Shared Blackboard",         "color": "#D97706", "marker": "s", "ls": "-",  "lw": 2.1, "ms": 6.5, "z": 4},
    "DyLAN_Importance":     {"label": "DyLAN Importance",          "color": "#7C3AED", "marker": "D", "ls": "-",  "lw": 2.1, "ms": 6.2, "z": 4},
    "Flat_Broadcast":       {"label": "Flat Broadcast",            "color": "#EC4899", "marker": "v", "ls": "--", "lw": 1.9, "ms": 6.2, "z": 3},
    "Siloed_3Hop":          {"label": "Siloed 3-Hop",              "color": "#64748B", "marker": "P", "ls": ":",  "lw": 1.9, "ms": 6.0, "z": 2},
    "Oracle_Bridge_1Hop":   {"label": "Oracle Bridge 1-Hop",       "color": "#0D9488", "marker": "*", "ls": "--", "lw": 1.9, "ms": 8.0, "z": 3},
}

# Ordered scale buckets: (bucket_key, x_label, unit_count_set)
SCALE_BUCKETS: List[Tuple[str, str, set]] = [
    ("8u",   "8u\n(10 scens)",  {8}),
    ("9-10u","9–10u\n(5 scens)",{9, 10}),
    ("14u",  "14u\n(1 scen)",   {14}),
    ("16u",  "16u\n(2 scens)",  {16}),
    ("20u",  "20u\n(1 scen)",   {20}),
    ("24u",  "24u\n(1 scen)",   {24}),
]


def _scenario_unit_counts() -> Dict[str, int]:
    return {sid: len(make_scenario(sid, seed=42).units) for sid in ALL_20_SCENARIOS}


def _load_dir_episodes(rel_dir: str) -> Dict[Tuple[str, str], Dict[str, Any]]:
    out: Dict[Tuple[str, str], Dict[str, Any]] = {}
    d = ROOT / rel_dir
    if not d.exists():
        return out
    for fp in sorted(glob.glob(str(d / "*.json"))):
        if Path(fp).name.startswith("summary__"):
            continue
        try:
            rec = json.loads(Path(fp).read_text(encoding="utf-8"))
        except Exception:
            continue
        sid = rec.get("scenario_id")
        topo = rec.get("topology")
        if sid and topo:
            out[(topo, sid)] = rec
    return out


def collect_records(source: str = "auto") -> Tuple[Dict[Tuple[str, str], Dict[str, Any]], str]:
    """Load tier-1 (8-14u) and large-scale (16-24u) episode JSONs."""
    records: Dict[Tuple[str, str], Dict[str, Any]] = {}
    # Base 16 scenarios (8u, 9-10u, 14u)
    for d in ("runs/tier1_p1_think8k_s42", "runs/tier1_p1_ext_think8k_s42"):
        records.update(_load_dir_episodes(d))

    tight_recs: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for d in ("runs/p1_scale_tight_native_think8k_s42", "runs/p1_scale_tight_ext_think8k_s42"):
        tight_recs.update(_load_dir_episodes(d))

    loose_recs: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for d in ("runs/newq_p1_native_think8k_s42", "runs/newq_p1_ext_think8k_s42"):
        loose_recs.update(_load_dir_episodes(d))

    n_tight = sum(1 for (_, sid) in tight_recs if sid in MULTI_FRONT_4_SCENARIOS)
    expected_tight = len(METHODS_ORDER) * len(MULTI_FRONT_4_SCENARIOS)  # 28

    if source == "tight":
        records.update(tight_recs)
        mode_note = f"Tightened 16–24u Frontier ({n_tight}/{expected_tight} eps complete)"
    elif source == "loose":
        records.update(loose_recs)
        mode_note = "Pre-Tightening 16–20u Baseline (slack 45–50%)"
    else:  # auto
        if n_tight >= expected_tight:
            records.update(tight_recs)
            mode_note = f"Full Tightened 8–24u Frontier (28/28 tight 16–24u eps complete)"
        else:
            # Show loose 16-20u preview overlaid with any completed tight 24u (or tight overrides)
            records.update(loose_recs)
            records.update(tight_recs)
            mode_note = (
                f"Mixed Preview: {n_tight}/{expected_tight} tightened 16–24u eps complete "
                f"(loose 16–20u fallback where tight pending)"
            )
    return records, mode_note


def aggregate_by_scale(
    records: Dict[Tuple[str, str], Dict[str, Any]],
    count_missing_tight_as_overflow: bool = False,
) -> Tuple[List[Tuple[str, str]], Dict[str, Dict[str, Dict[str, Any]]]]:
    unit_counts = _scenario_unit_counts()
    active_buckets: List[Tuple[str, str]] = []
    # stats[method][bucket_key] = {sr_pct, prog_pct, pf_pct, tok_m, n_eps, overflow_eps}
    stats: Dict[str, Dict[str, Dict[str, Any]]] = {m: {} for m in METHODS_ORDER}

    for bkey, blabel, uset in SCALE_BUCKETS:
        scens_in_b = [s for s in ALL_20_SCENARIOS if unit_counts[s] in uset]
        any_present = False
        for m in METHODS_ORDER:
            eps = [records[(m, s)] for s in scens_in_b if (m, s) in records]
            is_large_bucket = bkey in ("16u", "20u", "24u")
            missing_n = len(scens_in_b) - len(eps)
            if not eps and not (count_missing_tight_as_overflow and is_large_bucket):
                continue
            any_present = True
            denom = len(scens_in_b) if (count_missing_tight_as_overflow and is_large_bucket) else len(eps)
            sr = 100.0 * sum(1 for e in eps if e["evaluation"].get("strict_success")) / max(1, denom)
            prog = 100.0 * sum(float(e["evaluation"].get("progress", 0.0)) for e in eps) / max(1, denom)
            tot_calls = sum(int(e["llm_usage"].get("calls", 0)) for e in eps)
            tot_pf = sum(int(e["llm_usage"].get("parse_fails", 0)) for e in eps)
            pf_pct = (100.0 * tot_pf / tot_calls) if tot_calls > 0 else float("nan")
            tok_m = (sum(int(e["llm_usage"].get("total_tokens", 0)) for e in eps) / len(eps)) / 1e6 if eps else float("nan")
            stats[m][bkey] = {
                "n_eps": len(eps),
                "expected_eps": len(scens_in_b),
                "overflow_eps": missing_n if (count_missing_tight_as_overflow and is_large_bucket) else 0,
                "sr_pct": round(sr, 2),
                "prog_pct": round(prog, 2),
                "pf_pct": round(pf_pct, 2) if not np.isnan(pf_pct) else None,
                "tot_calls": tot_calls,
                "tot_pf": tot_pf,
                "tok_m": round(tok_m, 3) if not np.isnan(tok_m) else None,
            }
        if any_present:
            active_buckets.append((bkey, blabel))
    return active_buckets, stats


def plot_figure(
    active_buckets: List[Tuple[str, str]],
    stats: Dict[str, Dict[str, Dict[str, Any]]],
    mode_note: str,
    out_path: Path,
) -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.linestyle": "--",
        "grid.alpha": 0.35,
    })

    fig, axes = plt.subplots(1, 3, figsize=(18.8, 5.9), dpi=240)
    x_pos = np.arange(len(active_buckets))
    bkeys = [b[0] for b in active_buckets]
    blabels = [b[1] for b in active_buckets]

    panel_specs = [
        (axes[0], "sr_pct", "A. Strict Success Rate vs. Agent Scale", "Strict Success Rate (%)", (-4, 108)),
        (axes[1], "pf_pct", "B. Reasoning Collapse / Parse-Fail Rate", "Parse-Fail / Collapse Rate (%)", None),
        (axes[2], "tok_m",  "C. Compute Cost per Episode vs. Scale",  "Mean Total Tokens / Episode (M)", None),
    ]

    for ax, metric_key, title, ylabel, ylim in panel_specs:
        for m in METHODS_ORDER:
            st = METHOD_STYLE[m]
            xs, ys = [], []
            for idx, bk in enumerate(bkeys):
                if bk in stats[m] and stats[m][bk][metric_key] is not None:
                    xs.append(idx)
                    ys.append(stats[m][bk][metric_key])
            if not xs:
                continue
            ax.plot(
                xs, ys,
                label=st["label"],
                color=st["color"],
                marker=st["marker"],
                linestyle=st["ls"],
                linewidth=st["lw"],
                markersize=st["ms"],
                zorder=st["z"],
                alpha=0.95 if m in ("Dynamic_Hypergraph", "LangGraph_Supervisor") else 0.85,
            )

        ax.set_title(title, fontsize=12.5, fontweight="bold", pad=10, color="#0F172A")
        ax.set_ylabel(ylabel, fontsize=11, fontweight="bold", color="#1E293B")
        ax.set_xlabel("Team Scale (Active Units per Scenario)", fontsize=10.5, color="#334155")
        ax.set_xticks(x_pos)
        ax.set_xticklabels(blabels, fontsize=9.5)
        if ylim is not None:
            ax.set_ylim(*ylim)
        else:
            ax.set_ylim(bottom=0)

        # Shade large-scale frontier (>=16u)
        first_large = next((i for i, bk in enumerate(bkeys) if bk in ("16u", "20u", "24u")), None)
        if first_large is not None:
            ax.axvspan(first_large - 0.35, len(bkeys) - 0.65, color="#FEF3C7", alpha=0.35, zorder=0)
            ax.axvline(first_large - 0.35, color="#F59E0B", linestyle=":", linewidth=1.2, alpha=0.8)

    # Smart callout on Panel A for 32K context overflow on Flat_Broadcast & Shared_Blackboard
    ov_idx = [i for i, bk in enumerate(bkeys) if bk in ("20u", "24u") and stats["Flat_Broadcast"].get(bk, {}).get("overflow_eps", 0) > 0]
    if ov_idx:
        axes[0].annotate(
            "Flat_Broadcast & Shared_Blackboard:\n32K context overflow (HTTP 400 -> 0% SR)",
            xy=(ov_idx[0], 0.0),
            xytext=(max(0.2, ov_idx[0] - 2.9), 18.0),
            fontsize=8.6, fontweight="bold", color="#9A3412",
            bbox=dict(boxstyle="round,pad=0.3", fc="#FFEDD5", ec="#EA580C", lw=0.9, alpha=0.95),
            arrowprops=dict(arrowstyle="->", color="#EA580C", lw=1.25),
        )

    # Smart callout on Panel B for LangGraph_Supervisor peak collapse
    lg_points = [
        (i, stats["LangGraph_Supervisor"][bk]["pf_pct"])
        for i, bk in enumerate(bkeys)
        if bk in stats["LangGraph_Supervisor"] and stats["LangGraph_Supervisor"][bk]["pf_pct"] is not None
    ]
    if lg_points:
        peak_i, peak_v = max(lg_points, key=lambda t: t[1])
        if peak_v >= 8.0:
            axes[1].annotate(
                f"Supervisor collapse:\n{peak_v:.1f}% PF @ {bkeys[peak_i]}",
                xy=(peak_i, peak_v),
                xytext=(max(0.2, peak_i - 1.9), peak_v * 0.88),
                fontsize=9.2, fontweight="bold", color="#B91C1C",
                bbox=dict(boxstyle="round,pad=0.3", fc="#FEE2E2", ec="#DC2626", lw=0.9),
                arrowprops=dict(arrowstyle="->", color="#DC2626", lw=1.3),
            )

    # Smart callout on Panel C comparing Dynamic_Hypergraph vs Flat/Blackboard/DyLAN at largest common bucket
    for bk_i in range(len(bkeys) - 1, -1, -1):
        bk = bkeys[bk_i]
        cands = [
            m for m in ("Flat_Broadcast", "Shared_Blackboard", "DyLAN_Importance")
            if bk in stats[m] and stats[m][bk]["tok_m"] is not None
        ]
        if bk in stats["Dynamic_Hypergraph"] and stats["Dynamic_Hypergraph"][bk]["tok_m"] is not None and cands:
            dh_tok = stats["Dynamic_Hypergraph"][bk]["tok_m"]
            hi_m = max(cands, key=lambda m: stats[m][bk]["tok_m"])
            hi_tok = stats[hi_m][bk]["tok_m"]
            if dh_tok > 0 and hi_tok / dh_tok >= 1.5:
                axes[2].annotate(
                    f"Ours @ {bk}: {dh_tok:.2f}M vs {hi_tok:.2f}M\n({hi_tok/dh_tok:.1f}× token savings)",
                    xy=(bk_i, dh_tok),
                    xytext=(0.15, hi_tok * 0.80),
                    fontsize=9.0, fontweight="bold", color="#1D4ED8",
                    bbox=dict(boxstyle="round,pad=0.35", fc="#EFF6FF", ec="#2563EB", lw=0.95, alpha=0.95),
                    arrowprops=dict(arrowstyle="->", color="#2563EB", lw=1.35, connectionstyle="arc3,rad=0.12"),
                )
            break

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles, labels,
        loc="upper center", bbox_to_anchor=(0.5, 0.945),
        ncol=4, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=9.8,
    )
    fig.suptitle(
        "Pillar 1 (Wildfire-Interrupt-Bench): Multi-Agent Scaling Law Across Coordination Architectures (Qwen4-35B-A3B-FP8, Think 8K)",
        fontsize=13.5, fontweight="bold", y=0.99, color="#0F172A",
    )
    fig.text(
        0.5, 0.008,
        f"Data Scope: {mode_note}  |  Shaded region marks large-scale multi-front frontier (>=16 units).",
        ha="center", fontsize=9.2, color="#475569", style="italic",
    )
    plt.tight_layout(rect=[0.0, 0.03, 1.0, 0.85])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=240)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["auto", "tight", "loose"], default="auto")
    ap.add_argument("--out", default="figures/fig_p1_agent_scaling_curve.png")
    ap.add_argument("--json-out", default="reports/p1_scaling_curve_metrics.json")
    args = ap.parse_args()

    records, mode_note = collect_records(source=args.source)
    active_buckets, stats = aggregate_by_scale(records, count_missing_tight_as_overflow=(args.source == "tight"))
    out_path = ROOT / args.out
    plot_figure(active_buckets, stats, mode_note, out_path)

    json_path = ROOT / args.json_out
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(
            {
                "mode_note": mode_note,
                "buckets": [b[0] for b in active_buckets],
                "stats": stats,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"Saved figure -> {out_path}")
    print(f"Saved metrics -> {json_path}")
    print(f"Mode: {mode_note}")
    header = f"{'Method':22s} | " + " | ".join(f"{bk:18s}" for bk, _ in active_buckets)
    print(header)
    print("-" * len(header))
    for m in METHODS_ORDER:
        cells = []
        for bk, _ in active_buckets:
            s = stats[m].get(bk)
            if not s:
                cells.append(f"{'---':18s}")
            elif s["pf_pct"] is None:
                cells.append(f"SR{s['sr_pct']:3.0f} CTX_OVF({s['overflow_eps']})".ljust(18))
            else:
                cells.append(f"SR{s['sr_pct']:3.0f} PF{s['pf_pct']:4.1f} {s['tok_m']:.2f}M".ljust(18))
        print(f"{m:22s} | " + " | ".join(cells))


if __name__ == "__main__":
    main()
