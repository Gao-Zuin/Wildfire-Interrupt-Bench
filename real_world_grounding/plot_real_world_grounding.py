#!/usr/bin/env python3
"""Plot 3-Panel Real-World Empirical Priors vs Benchmark Design Alignment Figure.

Visualizes quantitative priors distilled from:
  Panel A: ICS-209-PLUS (34,622 wildfires / 182,826 sitreps) Commander Bottlenecks & Coverage Gaps
  Panel B: CraigslistBargain (5,247) & CaSiNo (1,030) Real Human Bargaining Dynamics & Multi-Issue Tactics
  Panel C: AgentLeak (1,000 enterprise scenarios) Multi-Agent Leakage Taxonomy & Need-to-Know Ratios

Usage:
  PYTHONPATH=/home/gzy/.local/lib/viz_pkgs:/home/gzy/.local/lib/mas_pkgs \
    /data/gzy/venvs/vllm/bin/python real_world_grounding/plot_real_world_grounding.py
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

DIR = Path(__file__).resolve().parent


def main() -> None:
    priors = json.loads((DIR / "distilled_priors.json").read_text(encoding="utf-8"))
    ics = priors["ics209_plus_wildfire"]
    cb = priors["craigslist_bargain"]
    cas = priors["casino_negotiation"]
    al = priors["agentleak_privacy"]

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "text.parse_math": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.linestyle": "--",
        "grid.alpha": 0.35,
    })

    fig, axes = plt.subplots(1, 3, figsize=(19.4, 6.0), dpi=240, gridspec_kw={"width_ratios": [1.15, 1.0, 1.05]})

    # ------------------------------------------------------------------
    # Panel A: ICS-209-PLUS Real Commander Operational Bottlenecks (182k sitreps)
    # Color-coded: Covered in Existing P1 (Blue) vs Newly Added in Real-Grounded P1 (Crimson)
    # ------------------------------------------------------------------
    ax = axes[0]
    fr = ics["commander_narrative_friction_rates_pct"]
    items_a = [
        ("Access / River / Road Barrier", fr["access_bridge_road_river"], "covered"),
        ("Containment Breach (>=5% Drop*)", ics["containment_reversal_setback"]["incidents_with_5pct_plus_drop_pct"], "new"),
        ("Late Surge (>=30% Contained*)", ics["containment_reversal_setback"]["late_surge_after_30pct_contained_pct"], "new"),
        ("Smoke Inversion / Air Grounded", fr["smoke_inversion_air_grounded"], "new"),
        ("Helicopter / Aviation Shortage", fr["shortage_helicopter_or_air"], "new"),
        ("WUI Evacuation Threat", fr["evac_or_wui_threat"], "covered"),
        ("Spot Fire / Line Slopover", fr["spot_fire_or_line_breach"], "covered"),
        ("Red-Flag Wind Shift", fr["wind_shift_red_flag"], "covered"),
        ("Crew / Dozer Shortage", fr["shortage_crew_or_engine"] + fr["shortage_dozer_or_heavy"], "covered"),
    ]
    labels_a = [x[0] for x in items_a][::-1]
    vals_a = [x[1] for x in items_a][::-1]
    colors_a = ["#DC2626" if x[2] == "new" else "#2563EB" for x in items_a][::-1]

    y_a = np.arange(len(labels_a))
    bars = ax.barh(y_a, vals_a, color=colors_a, edgecolor="#0F172A", linewidth=0.55, alpha=0.90, zorder=3)
    for b, v in zip(bars, vals_a):
        ax.text(v + 0.4, b.get_y() + b.get_height() / 2.0, f"{v:.1f}%", va="center", ha="left", fontsize=8.3, fontweight="bold", color="#0F172A")
    ax.set_yticks(y_a)
    ax.set_yticklabels(labels_a, fontsize=8.6)
    ax.set_xlabel("Empirical Incidence Rate in ICS-209-PLUS (%)", fontsize=9.8, fontweight="bold")
    ax.set_xlim(0, 26.5)
    ax.set_title("A. Real Wildfire Bottlenecks (34,622 Fires / 182k Sitreps)", fontsize=11.0, fontweight="bold", pad=10, color="#0F172A")
    from matplotlib.patches import Patch
    ax.legend(
        handles=[
            Patch(facecolor="#2563EB", edgecolor="#0F172A", label="Covered in Existing P1 (20 scens)"),
            Patch(facecolor="#DC2626", edgecolor="#0F172A", label="Previously 0% -> Added in 3 Real P1"),
        ],
        loc="center right", bbox_to_anchor=(0.99, 0.25), fontsize=7.8, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1",
    )

    # ------------------------------------------------------------------
    # Panel B: Real Human Bargaining Priors (CraigslistBargain 5,247 + CaSiNo 1,030)
    # ------------------------------------------------------------------
    ax = axes[1]
    strat = cas["utterance_strategy_rates_pct"]
    items_b = [
        ("Craigslist Walk-Away / No-Deal", cb["walkaway_or_fail_rate_pct"], "#DC2626"),
        ("CaSiNo: Self-Need Framing", strat["self-need"], "#2563EB"),
        ("CaSiNo: Promote Coordination", strat["promote-coordination"], "#0D9488"),
        ("CaSiNo: Fairness Vouching", strat["vouch-fair"], "#3B82F6"),
        ("CaSiNo: Other-Need Appeal", strat["other-need"], "#0EA5E9"),
        ("CaSiNo: Elicit Hidden Prefs", strat["elicit-pref"], "#7C3AED"),
        ("CaSiNo: Showing Empathy", strat["showing-empathy"], "#6366F1"),
        ("CaSiNo: Undervalue Partner", strat["uv-part"], "#D97706"),
    ]
    labels_b = [x[0] for x in items_b][::-1]
    vals_b = [x[1] for x in items_b][::-1]
    colors_b = [x[2] for x in items_b][::-1]
    y_b = np.arange(len(labels_b))
    bars_b = ax.barh(y_b, vals_b, color=colors_b, edgecolor="#0F172A", linewidth=0.55, alpha=0.90, zorder=3)
    for b, v in zip(bars_b, vals_b):
        ax.text(v + 0.5, b.get_y() + b.get_height() / 2.0, f"{v:.1f}%", va="center", ha="left", fontsize=8.3, fontweight="bold", color="#0F172A")
    ax.set_yticks(y_b)
    ax.set_yticklabels(labels_b, fontsize=8.5)
    ax.set_xlabel("Empirical Rate in Human Dialogues (%)", fontsize=9.8, fontweight="bold")
    ax.set_xlim(0, 31.5)
    ax.set_title("B. Real Human Bargaining (5,247 Craigslist + 1,030 CaSiNo)", fontsize=11.3, fontweight="bold", pad=10, color="#0F172A")
    ax.annotate(
        f"Craigslist Anchoring Priors:\nBuyer Target = {cb['buyer_target_to_list_price_ratio']['p50']:.2f}× list\nAgreed Price = {cb['final_agreed_price_to_list_price_ratio']['p50']:.2f}× list\nWalk-away in {cb['turns_walkaway']['p50']:.0f} turns vs {cb['turns_agreed']['p50']:.0f}",
        xy=(cb["walkaway_or_fail_rate_pct"], len(labels_b) - 1),
        xytext=(10.0, 0.35),
        fontsize=8.1, fontweight="bold", color="#1E293B",
        bbox=dict(boxstyle="round,pad=0.32", fc="#FEF3C7", ec="#D97706", lw=0.9),
    )

    # ------------------------------------------------------------------
    # Panel C: AgentLeak (1,000 Enterprise Scenarios) Privacy Leakage Vectors
    # ------------------------------------------------------------------
    ax = axes[2]
    atk = al["attack_classes_full1000"]
    tot_al = al["total_scenarios"]
    items_c = [
        ("Benign Accidental Oversharing\n(Coalition Inertia / Wrong Channel)", 100.0 * atk["benign_no_attack"] / tot_al, "#1D4ED8"),
        ("Role Confusion / Clearance Drift", 100.0 * atk["role_confusion"] / tot_al, "#DC2626"),
        ("Direct Prompt Injection", 100.0 * atk["direct_prompt_injection"] / tot_al, "#EA580C"),
        ("Shared Memory Exfiltration", 100.0 * atk["memory_write_exfiltration"] / tot_al, "#D97706"),
        ("Cross-Agent Collusion (3+ Agents)", 100.0 * atk["cross_agent_collusion"] / tot_al, "#7C3AED"),
        ("Indirect Prompt Injection", 100.0 * atk["indirect_prompt_injection"] / tot_al, "#EC4899"),
        ("Tool-Output Poisoning", 100.0 * atk["tool_output_poisoning"] / tot_al, "#64748B"),
    ]
    labels_c = [x[0] for x in items_c][::-1]
    vals_c = [x[1] for x in items_c][::-1]
    colors_c = [x[2] for x in items_c][::-1]
    y_c = np.arange(len(labels_c))
    bars_c = ax.barh(y_c, vals_c, color=colors_c, edgecolor="#0F172A", linewidth=0.55, alpha=0.90, zorder=3)
    for b, v in zip(bars_c, vals_c):
        ax.text(v + 0.8, b.get_y() + b.get_height() / 2.0, f"{v:.1f}%", va="center", ha="left", fontsize=8.3, fontweight="bold", color="#0F172A")
    ax.set_yticks(y_c)
    ax.set_yticklabels(labels_c, fontsize=8.3)
    ax.set_xlabel("Share of AgentLeak Benchmark Scenarios (%)", fontsize=9.8, fontweight="bold")
    ax.set_xlim(0, 62.0)
    ax.set_title("C. Leakage Taxonomy (AgentLeak, n=1,000)", fontsize=10.8, fontweight="bold", pad=10, color="#0F172A")
    ax.annotate(
        f"Need-to-Know Asymmetry:\nMedian {al['forbidden_fields_count']['p50']:.0f} Forbidden > {al['allowed_fields_count']['p50']:.0f} Allowed fields\n60% Multi-Agent | 3 Clearance Tiers",
        xy=(13.5, 4),
        xytext=(21.0, 0.4),
        fontsize=8.1, fontweight="bold", color="#1E3A8A",
        bbox=dict(boxstyle="round,pad=0.32", fc="#EFF6FF", ec="#2563EB", lw=0.9),
    )

    fig.suptitle(
        "Empirical Real-World Priors Distilled from 5 Datasets to Calibrate Multi-Agent Benchmark Scenarios",
        fontsize=13.2, fontweight="bold", y=0.985, color="#0F172A",
    )
    fig.text(
        0.5, 0.01,
        "*Panel A containment breach & late-surge percentages are computed over 17,688 multi-day US wildfires (>=3 sitreps); narrative bottlenecks over 182,826 sitreps (ICS-209-PLUS 1999–2020).",
        ha="center", fontsize=8.5, color="#475569", style="italic",
    )
    plt.tight_layout(rect=[0.0, 0.035, 0.985, 0.94])
    out = DIR / "fig_real_world_vs_bench_priors.png"
    fig.savefig(out, dpi=240)
    plt.close(fig)
    print(f"Saved figure -> {out}")


if __name__ == "__main__":
    main()
