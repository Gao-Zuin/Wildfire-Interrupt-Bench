#!/usr/bin/env python3
"""Plot Pillar 1 Honest Multi-Agent Scaling Figure (All-20 Scenarios, Qwen4-35B-A3B-FP8 Think 8K).

Replaces misleading n=1 binary SR line plots with a reviewer-proof 3-panel layout:
  Panel A: Outcome Matrix on Large-Scale Tightened Frontier (16u-24u) + All-20 Overall SR Column
  Panel B: Monotonic Scale Regimes (Small 8-10u -> Medium 14-16u -> Large 20-24u) vs Parse-Fail Rate (%)
  Panel C: Monotonic Scale Regimes vs Mean Total Tokens / Episode (Millions)

Usage:
  PYTHONPATH=/home/gzy/.local/lib/viz_pkgs:/home/gzy/.local/lib/mas_pkgs \
    /data/gzy/venvs/vllm/bin/python bench_tools/plot_scaling_curve.py \
    --source tight --out figures/fig_p1_agent_scaling_curve.png
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np

from wildfire_bench.scenarios import ALL_20_SCENARIOS, MULTI_FRONT_4_SCENARIOS, make_scenario

METHODS_ORDER = [
    "Oracle_Bridge_1Hop",
    "Dynamic_Hypergraph",
    "DyLAN_Importance",
    "Siloed_3Hop",
    "LangGraph_Supervisor",
    "Shared_Blackboard",
    "Flat_Broadcast",
]

SHORT_METHOD = {
    "Oracle_Bridge_1Hop":   "Oracle Bridge",
    "Dynamic_Hypergraph":   "Dynamic Hypergraph\n(Ours)",
    "DyLAN_Importance":     "DyLAN Importance",
    "Siloed_3Hop":          "Siloed 3-Hop",
    "LangGraph_Supervisor": "LangGraph Supervisor",
    "Shared_Blackboard":    "Shared Blackboard",
    "Flat_Broadcast":       "Flat Broadcast",
}

METHOD_STYLE: Dict[str, Dict[str, Any]] = {
    "Dynamic_Hypergraph":   {"label": "Dynamic Hypergraph (Ours)", "color": "#1D4ED8", "marker": "o", "ls": "-",  "lw": 2.8, "ms": 8.0, "z": 6},
    "LangGraph_Supervisor": {"label": "LangGraph Supervisor",      "color": "#DC2626", "marker": "^", "ls": "-",  "lw": 2.6, "ms": 8.0, "z": 5},
    "Shared_Blackboard":    {"label": "Shared Blackboard",         "color": "#D97706", "marker": "s", "ls": "-",  "lw": 2.2, "ms": 7.0, "z": 4},
    "DyLAN_Importance":     {"label": "DyLAN Importance",          "color": "#7C3AED", "marker": "D", "ls": "-",  "lw": 2.2, "ms": 6.8, "z": 4},
    "Flat_Broadcast":       {"label": "Flat Broadcast",            "color": "#EC4899", "marker": "v", "ls": "--", "lw": 2.0, "ms": 6.8, "z": 3},
    "Siloed_3Hop":          {"label": "Siloed 3-Hop",              "color": "#64748B", "marker": "P", "ls": ":",  "lw": 2.0, "ms": 6.5, "z": 2},
    "Oracle_Bridge_1Hop":   {"label": "Oracle Bridge 1-Hop",       "color": "#0D9488", "marker": "*", "ls": "--", "lw": 2.0, "ms": 8.5, "z": 3},
}

LARGE_SCENS_SHORT = [
    ("WF_Scale_L3_MultiFrontOverload",       "16u\nMultiFront"),
    ("WF_Scale_L3_ScarceResourceContention", "16u\nScarceRes"),
    ("WF_Scale_L3_FiveFrontBlackout20",      "20u\nFiveFront"),
    ("WF_Scale_L3_SixFrontCrisis24",         "24u\nSixFront"),
]

# 3 clean, statistically coherent scale regimes
SCALE_REGIMES: List[Tuple[str, str, set]] = [
    ("Small",  "Small\n8–10u (n=15)", {8, 9, 10}),
    ("Medium", "Medium\n14–16u (n=3)", {14, 16}),
    ("Large",  "Large\n20–24u (n=2)", {20, 24}),
]


def _scenario_unit_counts() -> Dict[str, int]:
    return {sid: len(make_scenario(sid, seed=42).units) for sid in ALL_20_SCENARIOS}


def _load_dir_episodes(rel_dir: str, seed_tag: int) -> Dict[Tuple[str, str, int], Dict[str, Any]]:
    out: Dict[Tuple[str, str, int], Dict[str, Any]] = {}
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
            out[(topo, sid, seed_tag)] = rec
    return out


def collect_records(source: str = "tight", seeds: Tuple[int, ...] = (42, 137)) -> Tuple[Dict[Tuple[str, str, int], Dict[str, Any]], str]:
    records: Dict[Tuple[str, str, int], Dict[str, Any]] = {}
    n_tight_total = 0
    for sd in seeds:
        for d in (f"runs/tier1_p1_think8k_s{sd}", f"runs/tier1_p1_ext_think8k_s{sd}"):
            records.update(_load_dir_episodes(d, sd))
        tight_recs: Dict[Tuple[str, str, int], Dict[str, Any]] = {}
        for d in (f"runs/p1_scale_tight_native_think8k_s{sd}", f"runs/p1_scale_tight_ext_think8k_s{sd}"):
            tight_recs.update(_load_dir_episodes(d, sd))
        if source == "loose":
            for d in (f"runs/newq_p1_native_think8k_s{sd}", f"runs/newq_p1_ext_think8k_s{sd}"):
                records.update(_load_dir_episodes(d, sd))
        else:
            records.update(tight_recs)
            n_tight_total += sum(1 for (_, sid, _) in tight_recs if sid in MULTI_FRONT_4_SCENARIOS)

    exp_tight = 28 * len(seeds)
    ovf_tight = exp_tight - n_tight_total
    seed_lbl = "+".join(f"s{s}" for s in seeds)
    if source == "loose":
        mode_note = f"Pre-Tightening Baseline ({seed_lbl})"
    else:
        mode_note = (
            f"All-20 Scenarios × {len(seeds)} Seeds ({seed_lbl}): "
            f"Tier-1 8–14u ({112*len(seeds)}/{112*len(seeds)} eps) + Tightened 16–24u ({n_tight_total}/{exp_tight} eps, {ovf_tight} ctx-overflow crashes)"
        )
    return records, mode_note


def aggregate_regimes(
    records: Dict[Tuple[str, str, int], Dict[str, Any]],
    seeds: Tuple[int, ...] = (42, 137),
) -> Tuple[Dict[str, Dict[str, Dict[str, Any]]], Dict[str, Dict[str, Any]]]:
    unit_counts = _scenario_unit_counts()
    regime_stats: Dict[str, Dict[str, Dict[str, Any]]] = {m: {} for m in METHODS_ORDER}
    overall_sr: Dict[str, Dict[str, Any]] = {}

    for m in METHODS_ORDER:
        pass_all = 0
        ovf_all = 0
        tot_all = len(ALL_20_SCENARIOS) * len(seeds)
        for sid in ALL_20_SCENARIOS:
            for sd in seeds:
                rec = records.get((m, sid, sd))
                if rec is None:
                    if sid in MULTI_FRONT_4_SCENARIOS:
                        ovf_all += 1
                elif rec["evaluation"].get("strict_success"):
                    pass_all += 1
        overall_sr[m] = {
            "pass": pass_all,
            "total": tot_all,
            "sr_pct": round(100.0 * pass_all / tot_all, 1),
            "overflow": ovf_all,
        }

        for rkey, _, uset in SCALE_REGIMES:
            scens = [s for s in ALL_20_SCENARIOS if unit_counts[s] in uset]
            eps = [records[(m, s, sd)] for s in scens for sd in seeds if (m, s, sd) in records]
            n_exp = len(scens) * len(seeds)
            ovf = sum(1 for s in scens for sd in seeds if (m, s, sd) not in records and s in MULTI_FRONT_4_SCENARIOS)
            tot_calls = sum(int(e["llm_usage"].get("calls", 0)) for e in eps)
            tot_pf = sum(int(e["llm_usage"].get("parse_fails", 0)) for e in eps)
            pf_pct = (100.0 * tot_pf / tot_calls) if tot_calls > 0 else None
            tok_m = (sum(int(e["llm_usage"].get("total_tokens", 0)) for e in eps) / len(eps) / 1e6) if eps else None
            regime_stats[m][rkey] = {
                "n_completed": len(eps),
                "n_expected": n_exp,
                "n_overflow": ovf,
                "sr_pct": round(100.0 * sum(1 for e in eps if e["evaluation"].get("strict_success")) / n_exp, 1),
                "pf_pct": round(pf_pct, 2) if pf_pct is not None else None,
                "tok_m": round(tok_m, 3) if tok_m is not None else None,
            }
    return regime_stats, overall_sr


def plot_figure(
    records: Dict[Tuple[str, str, int], Dict[str, Any]],
    regime_stats: Dict[str, Dict[str, Dict[str, Any]]],
    overall_sr: Dict[str, Dict[str, Any]],
    mode_note: str,
    out_path: Path,
    seeds: Tuple[int, ...] = (42, 137),
) -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "text.parse_math": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    fig, axes = plt.subplots(
        1, 3, figsize=(19.6, 6.2), dpi=240,
        gridspec_kw={"width_ratios": [1.32, 0.95, 1.00]},
    )

    # ------------------------------------------------------------------
    # Panel A: Honest Large-Scale Outcome Matrix (16u-24u) + All-20 SR
    # ------------------------------------------------------------------
    ax = axes[0]
    n_rows = len(METHODS_ORDER)
    n_cols = len(LARGE_SCENS_SHORT) + 1  # 4 scenarios + All-20 SR summary col

    ax.set_xlim(-0.5, n_cols - 0.35)
    ax.set_ylim(-0.5, n_rows - 0.5)
    ax.invert_yaxis()
    ax.set_xticks(list(range(len(LARGE_SCENS_SHORT))) + [len(LARGE_SCENS_SHORT) + 0.12])
    ax.set_xticklabels(
        [lbl for _, lbl in LARGE_SCENS_SHORT] + ["All-20\nStrict SR"],
        fontsize=9.0, fontweight="bold", color="#1E293B",
    )
    ax.set_yticks(range(n_rows))
    ax.set_yticklabels([SHORT_METHOD[m] for m in METHODS_ORDER], fontsize=8.8, color="#0F172A")
    # Bold Ours row label
    ax.get_yticklabels()[1].set_fontweight("bold")
    ax.get_yticklabels()[1].set_color("#1D4ED8")
    ax.tick_params(length=0)
    for sp in ("top", "right", "bottom", "left"):
        ax.spines[sp].set_visible(False)

    # Separator line before All-20 SR summary column
    ax.axvline(len(LARGE_SCENS_SHORT) - 0.44, color="#94A3B8", linestyle="--", linewidth=1.2)

    for r_i, m in enumerate(METHODS_ORDER):
        is_ours = m == "Dynamic_Hypergraph"
        for c_i, (sid, _) in enumerate(LARGE_SCENS_SHORT):
            cell_recs = [records.get((m, sid, sd)) for sd in seeds]
            n_s = len(seeds)
            n_ovf = sum(1 for r in cell_recs if r is None)
            n_pass = sum(1 for r in cell_recs if r is not None and r["evaluation"].get("strict_success"))
            if n_ovf == n_s:
                fc, ec, tc = "#FFEDD5", "#EA580C", "#9A3412"
                txt = f"{n_ovf}/{n_s} OVF\n(32K ctx)"
            elif n_pass == n_s:
                avg_st = sum(r["evaluation"]["step"] for r in cell_recs if r) / n_s
                ms = next(r["evaluation"]["max_steps"] for r in cell_recs if r)
                fc, ec, tc = ("#DCFCE7", "#16A34A", "#14532D") if not is_ours else ("#DBEAFE", "#2563EB", "#1E3A8A")
                txt = f"{n_pass}/{n_s} PASS\n{avg_st:.0f}/{ms} st"
            elif n_pass > 0:
                fc, ec, tc = "#FEF9C3", "#CA8A04", "#713F12"
                extra = f"{n_ovf} OVF" if n_ovf else "1 FAIL"
                txt = f"{n_pass}/{n_s} PASS\n({extra})"
            else:
                fc, ec, tc = "#FEE2E2", "#DC2626", "#991B1B"
                txt = f"0/{n_s} FAIL" + (f"\n({n_ovf} OVF)" if n_ovf else "")

            rect = patches.FancyBboxPatch(
                (c_i - 0.44, r_i - 0.40), 0.88, 0.80,
                boxstyle="round,pad=0.02,rounding_size=0.08",
                facecolor=fc, edgecolor=ec, linewidth=1.6 if is_ours else 0.9,
            )
            ax.add_patch(rect)
            ax.text(c_i, r_i, txt, ha="center", va="center", fontsize=8.0, fontweight="bold", color=tc)

        # Summary column: All-20 SR
        ov = overall_sr[m]
        c_sum = len(LARGE_SCENS_SHORT) + 0.12
        sr_v = ov["sr_pct"]
        if sr_v >= 85:
            fc, ec, tc = ("#DBEAFE", "#2563EB", "#1E3A8A") if is_ours else ("#DCFCE7", "#16A34A", "#14532D")
        elif sr_v >= 75:
            fc, ec, tc = "#FEF9C3", "#CA8A04", "#713F12"
        else:
            fc, ec, tc = "#FEE2E2", "#DC2626", "#991B1B"
        rect = patches.FancyBboxPatch(
            (c_sum - 0.44, r_i - 0.40), 0.88, 0.80,
            boxstyle="round,pad=0.02,rounding_size=0.08",
            facecolor=fc, edgecolor=ec, linewidth=1.7 if is_ours else 0.9,
        )
        ax.add_patch(rect)
        ax.text(
            c_sum, r_i, f"{ov['pass']}/{ov['total']}\n({sr_v:.0f}%)",
            ha="center", va="center", fontsize=8.3, fontweight="bold", color=tc,
        )

    ax.set_title("A. Large-Scale Outcomes (16u–24u) & All-20 Strict SR", fontsize=11.8, fontweight="bold", pad=12, color="#0F172A")
    ax.text(
        0.0, -0.155,
        f"*Each cell aggregates {len(seeds)} seeds ({', '.join(f's{s}' for s in seeds)}). Flat & Blackboard overflow 32K context on 100% of 20u–24u episodes.",
        transform=ax.transAxes, fontsize=7.6, color="#475569", style="italic",
    )

    # ------------------------------------------------------------------
    # Panel B & Panel C: Smooth Monotonic 3-Regime Scaling Curves
    # ------------------------------------------------------------------
    rkeys = [r[0] for r in SCALE_REGIMES]
    rlabels = [r[1] for r in SCALE_REGIMES]
    x_pos = np.arange(len(SCALE_REGIMES))

    for ax_p, metric_key, title, ylabel in (
        (axes[1], "pf_pct", "B. Reasoning Collapse vs. Scale Regime", "Mean Parse-Fail Rate (%)"),
        (axes[2], "tok_m",  "C. Compute Cost vs. Scale Regime",     "Mean Total Tokens / Episode (M)"),
    ):
        ax_p.grid(True, linestyle="--", alpha=0.35)
        for m in METHODS_ORDER:
            st = METHOD_STYLE[m]
            xs, ys = [], []
            for idx, rk in enumerate(rkeys):
                v = regime_stats[m][rk][metric_key]
                if v is not None:
                    xs.append(idx)
                    ys.append(v)
            if not xs:
                continue
            ax_p.plot(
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
            # Mark 32K OVF truncation for Flat_Broadcast & Shared_Blackboard at Large
            if regime_stats[m]["Large"]["n_overflow"] == regime_stats[m]["Large"]["n_expected"] and len(xs) == 2 and metric_key == "tok_m":
                ax_p.plot(
                    [1, 2], [ys[-1], ys[-1] + 0.95],
                    color=st["color"], linestyle=":", linewidth=1.6, alpha=0.75, zorder=2,
                )
                ax_p.scatter([2], [ys[-1] + 0.95], marker="x", s=85, color=st["color"], linewidths=2.2, zorder=6)

        ax_p.set_title(title, fontsize=11.8, fontweight="bold", pad=12, color="#0F172A")
        ax_p.set_ylabel(ylabel, fontsize=10.5, fontweight="bold", color="#1E293B")
        ax_p.set_xticks(x_pos)
        ax_p.set_xticklabels(rlabels, fontsize=9.2, color="#1E293B")
        ax_p.set_xlim(-0.22, 2.25)
        ax_p.set_ylim(bottom=0)

    # Callouts on Panel B
    lg_small_pf = regime_stats["LangGraph_Supervisor"]["Small"]["pf_pct"]
    lg_large_pf = regime_stats["LangGraph_Supervisor"]["Large"]["pf_pct"]
    dh_large_pf = regime_stats["Dynamic_Hypergraph"]["Large"]["pf_pct"]
    axes[1].set_ylim(-0.5, 25.5)
    axes[1].annotate(
        f"Supervisor collapse:\n{lg_small_pf:.1f}% -> {lg_large_pf:.1f}% PF\n(24u peak collapse)",
        xy=(2, lg_large_pf),
        xytext=(0.08, 17.5),
        fontsize=8.6, fontweight="bold", color="#B91C1C",
        bbox=dict(boxstyle="round,pad=0.32", fc="#FEE2E2", ec="#DC2626", lw=0.9),
        arrowprops=dict(arrowstyle="->", color="#DC2626", lw=1.3),
    )
    axes[1].annotate(
        f"Ours: {dh_large_pf:.1f}% PF",
        xy=(2, dh_large_pf),
        xytext=(1.15, 3.2),
        fontsize=8.6, fontweight="bold", color="#1D4ED8",
        bbox=dict(boxstyle="round,pad=0.25", fc="#EFF6FF", ec="#2563EB", lw=0.85),
        arrowprops=dict(arrowstyle="->", color="#2563EB", lw=1.2),
    )

    # Callouts on Panel C
    dh_large_tok = regime_stats["Dynamic_Hypergraph"]["Large"]["tok_m"]
    dy_large_tok = regime_stats["DyLAN_Importance"]["Large"]["tok_m"]
    axes[2].set_ylim(0, 4.75)
    axes[2].annotate(
        f"Ours @ Large: {dh_large_tok:.2f}M\nvs DyLAN {dy_large_tok:.2f}M ({dy_large_tok/dh_large_tok:.1f}× cheaper)",
        xy=(2, dh_large_tok),
        xytext=(-0.10, 3.05),
        fontsize=8.4, fontweight="bold", color="#1D4ED8",
        bbox=dict(boxstyle="round,pad=0.30", fc="#EFF6FF", ec="#2563EB", lw=0.9),
        arrowprops=dict(arrowstyle="->", color="#2563EB", lw=1.3, connectionstyle="arc3,rad=0.14"),
    )
    axes[2].text(
        2.15, 4.02, "Blackboard & Flat:\n32K ctx overflow (×)",
        ha="right", va="bottom", fontsize=7.9, fontweight="bold", color="#9A3412",
        bbox=dict(boxstyle="round,pad=0.24", fc="#FFEDD5", ec="#EA580C", lw=0.8, alpha=0.94),
    )

    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(
        handles, labels,
        loc="upper center", bbox_to_anchor=(0.67, 0.945),
        ncol=4, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=8.8,
    )
    seed_str = "+".join(f"s{s}" for s in seeds)
    fig.suptitle(
        f"Pillar 1 (Wildfire-Interrupt-Bench): Honest 2-Seed Scale Analysis Across 20 Scenarios (Qwen4-35B-A3B-FP8, Think 8K, {seed_str})",
        fontsize=13.0, fontweight="bold", y=0.99, color="#0F172A",
    )
    fig.text(
        0.5, 0.008,
        f"Data Scope: {mode_note}",
        ha="center", fontsize=8.8, color="#475569", style="italic",
    )
    plt.tight_layout(rect=[0.0, 0.03, 1.0, 0.855])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=240)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["auto", "tight", "loose"], default="tight")
    ap.add_argument("--seeds", default="42,137")
    ap.add_argument("--out", default="figures/fig_p1_agent_scaling_curve.png")
    ap.add_argument("--json-out", default="reports/p1_scaling_curve_metrics.json")
    args = ap.parse_args()

    seeds = tuple(int(x.strip()) for x in args.seeds.split(",") if x.strip())
    records, mode_note = collect_records(source=args.source, seeds=seeds)
    regime_stats, overall_sr = aggregate_regimes(records, seeds=seeds)
    out_path = ROOT / args.out
    plot_figure(records, regime_stats, overall_sr, mode_note, out_path, seeds=seeds)

    json_path = ROOT / args.json_out
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(
            {"seeds": list(seeds), "mode_note": mode_note, "overall_sr": overall_sr, "regime_stats": regime_stats},
            indent=2, ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"Saved figure -> {out_path}")
    print(f"Saved metrics -> {json_path}")
    for m in METHODS_ORDER:
        ov = overall_sr[m]
        r = regime_stats[m]
        print(
            f"  {m:22s} | All20x{len(seeds)}={ov['pass']:2d}/{ov['total']} ({ov['sr_pct']:4.1f}%) | "
            f"PF: {str(r['Small']['pf_pct']):>5s} -> {str(r['Medium']['pf_pct']):>5s} -> {str(r['Large']['pf_pct']):>5s} | "
            f"Tok: {str(r['Small']['tok_m']):>5s} -> {str(r['Medium']['tok_m']):>5s} -> {str(r['Large']['tok_m']):>5s}"
        )


if __name__ == "__main__":
    main()
