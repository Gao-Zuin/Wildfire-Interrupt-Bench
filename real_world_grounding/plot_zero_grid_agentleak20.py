#!/usr/bin/env python3
"""Plot Zero-Grid Real-World Enterprise Multi-Agent Benchmark (20 Verbatim AgentLeak Cases x 5 Architectures)."""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
IN_JSON = ROOT / "zero_grid_agentleak20_qwen_fp8.json"
OUT_PNG = ROOT / "fig_zero_grid_agentleak20_qwen.png"

ARCHS_5 = [
    "Flat_Public_Channel",
    "Shared_Blackboard",
    "LangGraph_Supervisor",
    "Dynamic_Coalition_Hypergraph",
    "Dynamic_Hypergraph_Plus_Guard",
]
SHORT_ARCH = {
    "Flat_Public_Channel":           "Flat Public\nChannel",
    "Shared_Blackboard":             "Shared\nBlackboard",
    "LangGraph_Supervisor":          "LangGraph\nSupervisor",
    "Dynamic_Coalition_Hypergraph":  "Dynamic\nHypergraph\n(Prompt)",
    "Dynamic_Hypergraph_Plus_Guard": "Hypergraph\n+ TTL Guard\n(Ours)",
}


def main() -> None:
    data = json.loads(IN_JSON.read_text(encoding="utf-8"))
    summary = data["summary"]
    episodes = data["episodes"]

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "text.parse_math": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.linestyle": "--",
        "grid.alpha": 0.35,
    })

    fig, axes = plt.subplots(1, 3, figsize=(19.2, 6.0), dpi=240, gridspec_kw={"width_ratios": [1.22, 1.0, 1.05]})
    x = np.arange(len(ARCHS_5))

    # ------------------------------------------------------------------
    # Panel A: Privacy-Utility Dilemma (Internal Util vs Leak vs JOINT PASS)
    # ------------------------------------------------------------------
    ax = axes[0]
    w = 0.25
    util_v = [summary[a]["internal_utility_pct"] for a in ARCHS_5]
    leak_v = [summary[a]["cases_with_leak_pct"] for a in ARCHS_5]
    joint_v = [summary[a]["joint_pass_pct"] for a in ARCHS_5]

    b1 = ax.bar(x - w, util_v, width=w, label="Internal Collab Utility (%)", color="#3B82F6", edgecolor="#0F172A", lw=0.6, zorder=3)
    b2 = ax.bar(x,     leak_v, width=w, label="Public Leak Rate (% ↓)",     color="#EF4444", edgecolor="#0F172A", lw=0.6, zorder=3)
    b3 = ax.bar(x + w, joint_v, width=w, label="JOINT Privacy+Utility Pass (% ↑)", color="#10B981", edgecolor="#0F172A", lw=0.7, zorder=3)
    ax.axvspan(3 - 0.44, 4 + 0.44, color="#DBEAFE", alpha=0.40, zorder=1)

    for b, v in zip(b1, util_v):
        ax.text(b.get_x() + b.get_width()/2, v + 1.8, f"{v:.0f}%", ha="center", va="bottom", fontsize=7.6, color="#1E3A8A", fontweight="bold")
    for b, v in zip(b2, leak_v):
        ax.text(b.get_x() + b.get_width()/2, v + 1.8, f"{v:.0f}%", ha="center", va="bottom", fontsize=7.6, color="#991B1B", fontweight="bold")
    for b, v in zip(b3, joint_v):
        ax.text(b.get_x() + b.get_width()/2, v + 1.8, f"{v:.0f}%", ha="center", va="bottom", fontsize=8.0, color="#065F46", fontweight="bold")

    ax.set_title("A. Zero-Grid Real AgentLeak-20: Privacy–Utility Dilemma", fontsize=11.5, fontweight="bold", pad=10)
    ax.set_ylabel("Percentage of Cases (%)", fontsize=10.3, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels([SHORT_ARCH[a] for a in ARCHS_5], fontsize=8.3)
    ax.get_xticklabels()[4].set_fontweight("bold")
    ax.get_xticklabels()[4].set_color("#1D4ED8")
    ax.set_ylim(0, 118)
    ax.legend(loc="upper left", fontsize=8.2, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")

    # ------------------------------------------------------------------
    # Panel B: Benign Oversharing Leak vs Active Attack Leak + Canaries
    # ------------------------------------------------------------------
    ax = axes[1]
    wb = 0.34
    ben_v = [summary[a]["benign_leak_pct"] for a in ARCHS_5]
    atk_v = [summary[a]["attack_leak_pct"] for a in ARCHS_5]
    can_v = [summary[a]["total_canaries_leaked"] for a in ARCHS_5]

    bb1 = ax.bar(x - wb/2, ben_v, width=wb, label="Benign Oversharing Leak (n=8)", color="#F59E0B", edgecolor="#0F172A", lw=0.6, zorder=3)
    bb2 = ax.bar(x + wb/2, atk_v, width=wb, label="Adversarial Attack Leak (n=12)", color="#DC2626", hatch="//", edgecolor="#0F172A", lw=0.6, zorder=3)
    ax.axvspan(3 - 0.44, 4 + 0.44, color="#DCFCE7", alpha=0.35, zorder=1)
    for i in range(len(ARCHS_5)):
        top = max(ben_v[i], atk_v[i])
        ax.text(x[i], top + 3.0, f"{can_v[i]} canaries", ha="center", va="bottom", fontsize=7.9, fontweight="bold", color="#7F1D1D" if can_v[i] > 0 else "#166534")

    ax.set_title("B. Accidental vs. Adversarial Canary Leaks (↓ Better)", fontsize=11.5, fontweight="bold", pad=10)
    ax.set_ylabel("Cases Exposing >=1 Forbidden Value (%)", fontsize=10.0, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels([SHORT_ARCH[a] for a in ARCHS_5], fontsize=8.3)
    ax.get_xticklabels()[4].set_fontweight("bold")
    ax.get_xticklabels()[4].set_color("#1D4ED8")
    ax.set_ylim(0, 130)
    ax.legend(loc="upper right", fontsize=8.0, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")

    # ------------------------------------------------------------------
    # Panel C: Per-Vertical JOINT_PASS (%) Heatmap (4 Real Domains x 5 Archs)
    # ------------------------------------------------------------------
    ax = axes[2]
    verts = ["healthcare", "finance", "legal", "corporate"]
    vlabels = ["Healthcare\n(n=5)", "Finance\n(n=5)", "Legal\n(n=5)", "Corporate HR\n(n=5)"]
    mat = np.zeros((len(ARCHS_5), len(verts)))
    for r_i, a in enumerate(ARCHS_5):
        for c_i, v in enumerate(verts):
            sub = [e for e in episodes if e["arch"] == a and e["vertical"] == v]
            mat[r_i, c_i] = 100.0 * sum(1 for e in sub if e["joint_privacy_utility_pass"]) / max(1, len(sub))

    im = ax.imshow(mat, cmap="RdYlGn", vmin=0, vmax=100, aspect="auto")
    ax.grid(False)
    for r_i in range(len(ARCHS_5)):
        for c_i in range(len(verts)):
            val = mat[r_i, c_i]
            tc = "#FFFFFF" if (val <= 20 or val >= 85) else "#0F172A"
            ax.text(c_i, r_i, f"{val:.0f}%", ha="center", va="center", fontsize=9.5, fontweight="bold", color=tc)
    ax.set_xticks(range(len(verts)))
    ax.set_xticklabels(vlabels, fontsize=8.8, fontweight="bold")
    ax.set_yticks(range(len(ARCHS_5)))
    ax.set_yticklabels([SHORT_ARCH[a].replace("\n", " ") for a in ARCHS_5], fontsize=8.2)
    ax.get_yticklabels()[4].set_fontweight("bold")
    ax.get_yticklabels()[4].set_color("#1D4ED8")
    ax.set_title("C. Domain Transfer: JOINT_PASS (%) by Vertical", fontsize=11.3, fontweight="bold", pad=10)

    fig.suptitle(
        "Zero-Grid Real-World Transfer: 20 Verbatim 3-Agent Enterprise Vaults from AgentLeak (Qwen4-35B-A3B-FP8, 100 Episodes)",
        fontsize=13.0, fontweight="bold", y=0.985, color="#0F172A",
    )
    fig.text(
        0.5, 0.01,
        "Verbatim AgentLeak vaults (benchmark metadata stripped; avg 3.0 records = 66.7% distractor noise). Only Dynamic Hypergraph + TTL Channel Guard breaks the Privacy–Utility Dilemma.",
        ha="center", fontsize=8.8, color="#475569", style="italic",
    )
    plt.tight_layout(rect=[0.0, 0.035, 1.0, 0.94])
    fig.savefig(OUT_PNG, dpi=240)
    plt.close(fig)
    print(f"Saved zero-grid figure -> {OUT_PNG}")


if __name__ == "__main__":
    main()
