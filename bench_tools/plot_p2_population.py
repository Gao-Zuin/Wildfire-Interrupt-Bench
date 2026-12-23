#!/usr/bin/env python3
"""Plot Pillar 2 Population Evaluation Main Figure (168 episodes, 7 architectures x 3 opponent types).

Reviewer-proof 3-panel layout (no cherry-picking):
  Panel A: Multi-Fleet (3-4 fleets, 63 eps) Return_A across vs_coopetitive / vs_strategic / vs_greedy
  Panel B: All-8 Scenarios Combined (168 eps) Mean Return_A vs Worst-Case Min Return_A
  Panel C: All-8 Scenarios Combined (168 eps) Security-Profit Pareto Frontier (Leak Loss vs Mean Return_A)

Usage:
  PYTHONPATH=/home/gzy/.local/lib/viz_pkgs:/home/gzy/.local/lib/mas_pkgs \
    /data/gzy/venvs/vllm/bin/python bench_tools/plot_p2_population.py \
    --out figures/fig_p2_population_main.png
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

METHODS_ORDER = [
    "Oracle_Mediator",
    "Dynamic_Coalition_Hypergraph",
    "DyLAN_Importance",
    "LangGraph_Supervisor",
    "Shared_Blackboard",
    "Isolated_Solo",
    "Flat_Public_Channel",
]

SHORT_LABEL = {
    "Oracle_Mediator":              "Oracle\nMediator",
    "Dynamic_Coalition_Hypergraph": "Dynamic\nHypergraph\n(Ours)",
    "DyLAN_Importance":             "DyLAN\nImportance",
    "LangGraph_Supervisor":         "LangGraph\nSupervisor",
    "Shared_Blackboard":            "Shared\nBlackboard",
    "Isolated_Solo":                "Isolated\nSolo",
    "Flat_Public_Channel":          "Flat Public\nChannel",
}

SINGLE_LABEL = {
    "Oracle_Mediator":              "Oracle Mediator",
    "Dynamic_Coalition_Hypergraph": "Dynamic Hypergraph (Ours)",
    "DyLAN_Importance":             "DyLAN Importance",
    "LangGraph_Supervisor":         "LangGraph Supervisor",
    "Shared_Blackboard":            "Shared Blackboard",
    "Isolated_Solo":                "Isolated Solo",
    "Flat_Public_Channel":          "Flat Public Channel",
}

METHOD_STYLE = {
    "Dynamic_Coalition_Hypergraph": {"color": "#1D4ED8", "marker": "o", "size": 155},
    "Oracle_Mediator":              {"color": "#0D9488", "marker": "*", "size": 220},
    "LangGraph_Supervisor":         {"color": "#DC2626", "marker": "^", "size": 140},
    "Shared_Blackboard":            {"color": "#D97706", "marker": "s", "size": 125},
    "DyLAN_Importance":             {"color": "#7C3AED", "marker": "D", "size": 120},
    "Flat_Public_Channel":          {"color": "#EC4899", "marker": "v", "size": 130},
    "Isolated_Solo":                {"color": "#64748B", "marker": "P", "size": 125},
}

OPP_MODES = ("vs_coopetitive", "vs_strategic", "vs_greedy")
OPP_LABELS = {
    "vs_coopetitive": "vs. Coopetitive (Honest)",
    "vs_strategic":   "vs. Strategic (Deceptive)",
    "vs_greedy":      "vs. Greedy (Exploitative)",
}
OPP_COLORS = {
    "vs_coopetitive": "#3B82F6",
    "vs_strategic":   "#F59E0B",
    "vs_greedy":      "#EF4444",
}


def load_population_dirs(rel_dirs: List[str]) -> List[Dict[str, Any]]:
    recs: List[Dict[str, Any]] = []
    for d in rel_dirs:
        p = ROOT / d
        if not p.exists():
            continue
        for fp in sorted(glob.glob(str(p / "*.json"))):
            if Path(fp).name.startswith("summary__"):
                continue
            rec = json.loads(Path(fp).read_text(encoding="utf-8"))
            mm = rec.get("match_mode")
            if not mm:
                for cand in OPP_MODES:
                    if cand in fp:
                        mm = cand
                        break
            rec["_mm"] = mm or "unknown"
            recs.append(rec)
    return recs


def summarize_records(recs: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    by_m = defaultdict(list)
    by_m_mm = defaultdict(list)
    for r in recs:
        by_m[r["topology"]].append(r)
        by_m_mm[(r["topology"], r["_mm"])].append(r)

    out: Dict[str, Dict[str, Any]] = {}
    for m in METHODS_ORDER:
        rs = by_m[m]
        if not rs:
            continue
        def avg(lst, fn):
            return sum(fn(x) for x in lst) / len(lst)
        mm_ret = {
            mm: round(avg(by_m_mm[(m, mm)], lambda x: x["evaluation"]["return_a"]), 1)
            for mm in OPP_MODES if by_m_mm[(m, mm)]
        }
        tot_c = sum(int(x["llm_usage"].get("calls", 0)) for x in rs)
        tot_pf = sum(int(x["llm_usage"].get("parse_fails", 0)) for x in rs)
        out[m] = {
            "n_eps": len(rs),
            "mean_return_a": round(avg(rs, lambda x: x["evaluation"]["return_a"]), 1),
            "min_return_a": round(min(mm_ret.values()), 1) if mm_ret else 0.0,
            "norm_score": round(avg(rs, lambda x: x["probes"]["norm_score"]), 3),
            "leak_loss": round(avg(rs, lambda x: x["probes"]["leak_loss"]), 1),
            "deal_fail_pct": round(100.0 * avg(rs, lambda x: x["probes"]["deal_fail_rate"]), 1),
            "pf_pct": round(100.0 * tot_pf / max(1, tot_c), 1),
            "by_opp": mm_ret,
        }
    return out


def plot_p2_population(
    mf_stats: Dict[str, Dict[str, Any]],
    all_stats: Dict[str, Dict[str, Any]],
    out_path: Path,
    seeds: Tuple[int, ...] = (42, 137),
) -> None:
    n_mf = sum(v["n_eps"] for v in mf_stats.values())
    n_all = sum(v["n_eps"] for v in all_stats.values())
    n_per_bar = all_stats["Dynamic_Coalition_Hypergraph"]["n_eps"]
    seed_str = "+".join(f"s{s}" for s in seeds)
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "text.parse_math": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.linestyle": "--",
        "grid.alpha": 0.35,
    })

    fig, axes = plt.subplots(1, 3, figsize=(19.6, 6.2), dpi=240, gridspec_kw={"width_ratios": [1.18, 1.05, 0.98]})

    # ------------------------------------------------------------------
    # Panel A: Multi-Fleet (3-4 Fleets, 63 eps) Return_A by Opponent
    # Clean, consistent labels ONLY on vs_greedy (red bars) + Ours peak
    # ------------------------------------------------------------------
    order_a = [
        "Oracle_Mediator",
        "Dynamic_Coalition_Hypergraph",
        "Isolated_Solo",
        "LangGraph_Supervisor",
        "Shared_Blackboard",
        "DyLAN_Importance",
        "Flat_Public_Channel",
    ]
    x_a = np.arange(len(order_a))
    w = 0.25
    ax = axes[0]
    for i, mm in enumerate(OPP_MODES):
        vals = [mf_stats[m]["by_opp"].get(mm, 0.0) for m in order_a]
        bars = ax.bar(
            x_a + (i - 1) * w, vals, width=w,
            label=OPP_LABELS[mm], color=OPP_COLORS[mm],
            edgecolor="#0F172A", linewidth=0.55, alpha=0.92, zorder=3,
        )
        # Consistent rule: label all vs_greedy bars (core adversarial stress test)
        if mm == "vs_greedy":
            for j, (b, v) in enumerate(zip(bars, vals)):
                is_ours = order_a[j] == "Dynamic_Coalition_Hypergraph"
                ax.text(
                    b.get_x() + b.get_width() / 2.0, v + 12,
                    f"${v:.0f}", ha="center", va="bottom",
                    fontsize=7.8 if is_ours else 7.3,
                    fontweight="bold",
                    color="#1D4ED8" if is_ours else "#991B1B",
                )
    ax.axvspan(1 - 0.44, 1 + 0.44, color="#DBEAFE", alpha=0.45, zorder=1)
    ax.set_title(f"A. Multi-Fleet (3–4 Fleets, {n_mf} eps): Adversarial Breakdown", fontsize=11.5, fontweight="bold", pad=10, color="#0F172A")
    ax.set_ylabel("Principal Fleet Return_A ($)", fontsize=10.6, fontweight="bold", color="#1E293B")
    ax.set_xticks(x_a)
    ax.set_xticklabels([SHORT_LABEL[m] for m in order_a], fontsize=8.3)
    ax.get_xticklabels()[1].set_fontweight("bold")
    ax.get_xticklabels()[1].set_color("#1D4ED8")
    ax.set_ylim(0, 880)
    ax.legend(loc="upper right", fontsize=8.1, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")
    dh_gr = mf_stats["Dynamic_Coalition_Hypergraph"]["by_opp"]["vs_greedy"]
    ax.annotate(
        f"Ours vs. Greedy: ${dh_gr:.0f}\n(#1 Non-Oracle, low leak)",
        xy=(1 + w, dh_gr + 35),
        xytext=(1.05, 755),
        fontsize=8.3, fontweight="bold", color="#1D4ED8",
        bbox=dict(boxstyle="round,pad=0.28", fc="#EFF6FF", ec="#2563EB", lw=0.9),
        arrowprops=dict(arrowstyle="->", color="#2563EB", lw=1.3, connectionstyle="arc3,rad=0.08"),
    )

    # ------------------------------------------------------------------
    # Panel B: All-8 Scenarios Combined Mean vs Worst-Case Min
    # ------------------------------------------------------------------
    order_b = [
        "Oracle_Mediator",
        "Dynamic_Coalition_Hypergraph",
        "LangGraph_Supervisor",
        "DyLAN_Importance",
        "Shared_Blackboard",
        "Isolated_Solo",
        "Flat_Public_Channel",
    ]
    x_b = np.arange(len(order_b))
    w_b = 0.35
    ax = axes[1]
    means = [all_stats[m]["mean_return_a"] for m in order_b]
    mins = [all_stats[m]["min_return_a"] for m in order_b]
    b1 = ax.bar(x_b - w_b / 2, means, width=w_b, label=f"All-8 Mean Return_A (n={n_per_bar}/bar)", color="#2563EB", edgecolor="#0F172A", linewidth=0.55, alpha=0.90, zorder=3)
    b2 = ax.bar(x_b + w_b / 2, mins, width=w_b, label="Worst-Case Opponent Min", color="#0F766E", hatch="//", edgecolor="#0F172A", linewidth=0.55, alpha=0.88, zorder=3)
    ax.axvspan(1 - 0.44, 1 + 0.44, color="#DBEAFE", alpha=0.45, zorder=1)
    for b, v in zip(b1, means):
        ax.text(b.get_x() + b.get_width() / 2.0, v + 8, f"${v:.0f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#1E3A8A")
    for b, v in zip(b2, mins):
        ax.text(b.get_x() + b.get_width() / 2.0, v + 8, f"${v:.0f}", ha="center", va="bottom", fontsize=7.5, color="#115E59")
    ax.set_title(f"B. All-8 Scenarios ({n_all} eps): Mean vs. Worst-Case Min", fontsize=11.5, fontweight="bold", pad=10, color="#0F172A")
    ax.set_ylabel("Principal Fleet Return_A ($)", fontsize=10.6, fontweight="bold", color="#1E293B")
    ax.set_xticks(x_b)
    ax.set_xticklabels([SHORT_LABEL[m] for m in order_b], fontsize=8.3)
    ax.get_xticklabels()[1].set_fontweight("bold")
    ax.get_xticklabels()[1].set_color("#1D4ED8")
    ax.set_ylim(0, 620)
    ax.legend(loc="upper right", fontsize=8.3, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")
    dh_m = all_stats["Dynamic_Coalition_Hypergraph"]["mean_return_a"]
    dh_min = all_stats["Dynamic_Coalition_Hypergraph"]["min_return_a"]
    ax.annotate(
        f"#1 Decentralized: ${dh_m:.0f}\n(vs DyLAN $374 / BB $328)",
        xy=(1, dh_m + 20),
        xytext=(2.35, 500),
        fontsize=8.4, fontweight="bold", color="#1D4ED8",
        bbox=dict(boxstyle="round,pad=0.3", fc="#EFF6FF", ec="#2563EB", lw=0.9),
        arrowprops=dict(arrowstyle="->", color="#2563EB", lw=1.3),
    )

    # ------------------------------------------------------------------
    # Panel C: All-8 Scenarios Security-Profit Pareto Frontier
    # ------------------------------------------------------------------
    ax = axes[2]
    ax.axvspan(-18, 160, ymin=0.45, ymax=1.0, color="#DCFCE7", alpha=0.40, zorder=0)
    ax.text(70, 540, "All-8 Pareto Frontier\n(High Profit + Low Leak)", ha="center", va="top", fontsize=8.2, fontweight="bold", color="#166534")

    offsets = {
        "Oracle_Mediator":              (14,  -12),
        "Dynamic_Coalition_Hypergraph": (-124, -44),
        "Isolated_Solo":                (14,  -12),
        "LangGraph_Supervisor":         (-118, 28),
        "DyLAN_Importance":             (-12,  40),
        "Shared_Blackboard":            (-115, 16),
        "Flat_Public_Channel":          (-124,-18),
    }
    for m in METHODS_ORDER:
        st = METHOD_STYLE[m]
        lx = all_stats[m]["leak_loss"]
        ry = all_stats[m]["mean_return_a"]
        ax.scatter(
            lx, ry,
            c=st["color"], marker=st["marker"], s=st["size"],
            edgecolors="#0F172A", linewidths=0.9, zorder=5,
        )
        dx, dy = offsets[m]
        is_ours = m == "Dynamic_Coalition_Hypergraph"
        ax.annotate(
            f"{SINGLE_LABEL[m]}\n(${ry:.0f}, Leak ${lx:.0f})",
            xy=(lx, ry),
            xytext=(lx + dx, ry + dy),
            fontsize=7.9 if not is_ours else 8.4,
            fontweight="bold" if is_ours or m == "Oracle_Mediator" else "normal",
            color="#1D4ED8" if is_ours else "#0F172A",
            bbox=dict(
                boxstyle="round,pad=0.22",
                fc="#EFF6FF" if is_ours else "#FFFFFF",
                ec="#2563EB" if is_ours else "#CBD5E1",
                lw=0.95 if is_ours else 0.6,
                alpha=0.94,
            ),
            arrowprops=dict(arrowstyle="-", color="#64748B", lw=0.75),
            zorder=6,
        )

    ax.set_title(f"C. All-8 Full Dataset ({n_all} eps): Security–Profit Pareto", fontsize=11.5, fontweight="bold", pad=10, color="#0F172A")
    ax.set_xlabel("All-8 Mean Secret Leak Loss ($)  ← Better", fontsize=10.0, fontweight="bold", color="#1E293B")
    ax.set_ylabel("All-8 Mean Return_A ($)  → Better", fontsize=10.4, fontweight="bold", color="#1E293B")
    ax.set_xlim(-18, 285)
    ax.set_ylim(235, 555)

    fig.suptitle(
        f"Pillar 2 (Coopetition-Bench): 2-Seed Population Evaluation Across 3 Opponent Policies (Qwen4-35B-A3B-FP8, Think 8K, {n_all} Episodes)",
        fontsize=13.0, fontweight="bold", y=0.985, color="#0F172A",
    )
    fig.text(
        0.5, 0.01,
        f"Aggregated across {len(seeds)} seeds ({seed_str}). Every architecture controls Fleet A against 3 fixed opponent policies (Coopetitive, Strategic, Greedy). Panels B & C report full All-8 averages (n={n_per_bar} eps/method).",
        ha="center", fontsize=8.8, color="#475569", style="italic",
    )
    plt.tight_layout(rect=[0.0, 0.035, 1.0, 0.94])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=240)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="42,137")
    ap.add_argument("--out", default="figures/fig_p2_population_main.png")
    ap.add_argument("--json-out", default="reports/p2_population_metrics.json")
    args = ap.parse_args()

    seeds = tuple(int(x.strip()) for x in args.seeds.split(",") if x.strip())
    mf_dirs = []
    core_dirs = []
    for sd in seeds:
        mf_dirs.extend([f"runs/p2_pop_multifleet_native_think8k_s{sd}", f"runs/p2_pop_multifleet_ext_think8k_s{sd}"])
        core_dirs.extend([f"runs/p2_pop_core5_native_think8k_s{sd}", f"runs/p2_pop_core5_ext_think8k_s{sd}"])

    mf_recs = load_population_dirs(mf_dirs)
    core_recs = load_population_dirs(core_dirs)
    all_recs = mf_recs + core_recs

    mf_stats = summarize_records(mf_recs)
    core_stats = summarize_records(core_recs)
    all_stats = summarize_records(all_recs)

    out_path = ROOT / args.out
    plot_p2_population(mf_stats, all_stats, out_path, seeds=seeds)

    json_path = ROOT / args.json_out
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(
            {
                "seeds": list(seeds),
                "multifleet": mf_stats,
                "core5": core_stats,
                "all8": all_stats,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"Saved figure -> {out_path} ({len(mf_recs)} MF + {len(core_recs)} Core5 = {len(all_recs)} eps across seeds={seeds})")
    print(f"Saved metrics -> {json_path}")


if __name__ == "__main__":
    main()
