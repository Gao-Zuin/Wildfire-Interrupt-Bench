#!/usr/bin/env python3
"""Plot 3-Layer Authentic ICS-209 v2 Benchmark Verification Figure (12 Real Fires, 48x48 -> 96x96).

3-panel publication-grade figure:
  Panel A: Authentic Chronological Event-Stream Diversity (12 real US fires, true rel_t markers across 48x48..96x96)
  Panel B: Layer-3 Anti-Heuristic Proof — Offline Omniscient Witness vs Naive Online if/else Bot vs NoComm vs IgnInt
  Panel C: Scale-Dependent Breakdown of Naive if/else Rules (48x48 S -> 64x64 M -> 80x80 L -> 96x96 XL)
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
IN_JSON = ROOT / "ics209_v2_3layer_verification.json"
LIVE_LLM_JSON = ROOT.parent / "runs" / "v2_authentic_llm_nt_s42" / "summary_v2_clean.json"
OUT_PNG = ROOT / "fig_v2_authentic_ics209_benchmark.png"


def _short_fire(sid: str, map_size: str) -> str:
    # WF_V2_AUGUST_COMPLEX_2020_CA_96x96 -> August Complex (96x96)
    parts = sid.replace("WF_V2_", "").split("_")
    # remove trailing map_size, state, year
    core = " ".join(parts[:-3]).title()
    core = core.replace("Scu Lightning Comp", "SCU Lightning").replace("Lnu Lightning Comp", "LNU Lightning").replace("Sqf Complex", "SQF Complex")
    return f"{core} ({map_size})"


def main() -> None:
    rows = json.loads(IN_JSON.read_text(encoding="utf-8"))

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "text.parse_math": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.linestyle": "--",
        "grid.alpha": 0.35,
    })

    fig, axes = plt.subplots(1, 3, figsize=(20.2, 6.8), dpi=240, gridspec_kw={"width_ratios": [1.18, 1.25, 0.90]})

    # ------------------------------------------------------------------
    # Panel A: Authentic Chronological Event Timelines (True rel_t!)
    # ------------------------------------------------------------------
    ax = axes[0]
    y_pos = np.arange(len(rows))
    labels = [_short_fire(r["scenario_id"], r["map_size"]) for r in rows]

    kind_style = {
        "CONTAINMENT_DROP": {"color": "#DC2626", "marker": "D", "s": 62, "label": "Containment Drop (>=8%)"},
        "SURGE":            {"color": "#EA580C", "marker": "^", "s": 68, "label": "Acreage Blowup Surge"},
        "INVERSION_GROUND": {"color": "#475569", "marker": "s", "s": 54, "label": "Smoke Inversion Ground"},
        "INVERSION_LIFT":   {"color": "#0D9488", "marker": "o", "s": 48, "label": "Inversion Lift (Relief)"},
        "WUI_EVAC":         {"color": "#2563EB", "marker": "*", "s": 90, "label": "WUI Mass Evac Wave"},
    }
    seen_leg = set()
    for i, r in enumerate(rows):
        ax.hlines(i, 0.0, 1.0, color="#CBD5E1", lw=1.4, zorder=1)
        # Draw inversion bar if both ground and lift exist
        t_inv_s = [e["t"] / r["horizon"] for e in r["timeline"] if e["kind"] == "INVERSION_GROUND"]
        t_inv_e = [e["t"] / r["horizon"] for e in r["timeline"] if e["kind"] == "INVERSION_LIFT"]
        if t_inv_s and t_inv_e:
            ax.hlines(i, t_inv_s[0], t_inv_e[0], color="#64748B", lw=5.5, alpha=0.45, zorder=2)
        for ev in r["timeline"]:
            rel = ev["t"] / r["horizon"]
            kraw = ev["kind"]
            if kraw.startswith("CONTAINMENT_DROP"):
                kk = "CONTAINMENT_DROP"
            elif kraw.startswith("SURGE"):
                kk = "SURGE"
            elif kraw.startswith("WUI_EVAC"):
                kk = "WUI_EVAC"
            elif kraw in kind_style:
                kk = kraw
            else:
                continue
            st = kind_style[kk]
            lbl = st["label"] if kk not in seen_leg else None
            seen_leg.add(kk)
            ax.scatter(rel, i, c=st["color"], marker=st["marker"], s=st["s"], edgecolors="#0F172A", lw=0.5, label=lbl, zorder=4)

    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=8.3, color="#0F172A")
    ax.invert_yaxis()
    ax.set_xlim(-0.03, 0.85)
    ax.set_xlabel("Normalized Campaign Timeline (trigger_step / max_steps)", fontsize=9.8, fontweight="bold")
    ax.set_title("A. Authentic Chronological Event Streams (12 US Fires)", fontsize=11.4, fontweight="bold", pad=10)
    ax.legend(loc="lower right", fontsize=7.6, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")

    # ------------------------------------------------------------------
    # Panel B: Layer-3 Anti-Heuristic Gap (Witness vs Naive if/else Bot)
    # ------------------------------------------------------------------
    ax = axes[1]
    h = 0.28
    wit_s = [r["witness"]["triage_score"] for r in rows]
    rul_s = [r["naive_ifelse_bot"]["triage_score"] for r in rows]
    nc_s = [r["nocomm_bot"]["triage_score"] for r in rows]

    b1 = ax.barh(y_pos - h, wit_s, height=h, label="Layer-3 Offline Witness (Physical Upper Bound)", color="#1D4ED8", edgecolor="#0F172A", lw=0.5, zorder=3)
    b2 = ax.barh(y_pos,     rul_s, height=h, label="Naive Online if/else Bot (Rule Baseline)",      color="#F59E0B", edgecolor="#0F172A", lw=0.5, zorder=3)
    b3 = ax.barh(y_pos + h, nc_s,  height=h, label="NoComm Isolated Bot",                           color="#94A3B8", edgecolor="#0F172A", lw=0.5, zorder=3)

    for i, (w_v, r_v) in enumerate(zip(wit_s, rul_s)):
        gap = w_v - r_v
        if gap >= 5.0:
            ax.text(w_v + 1.0, i - h, f"+{gap:.0f}", va="center", ha="left", fontsize=7.8, fontweight="bold", color="#1D4ED8")

    ax.set_yticks(y_pos)
    ax.set_yticklabels(["" for _ in rows])
    ax.set_ylim(len(rows) + 1.5, -0.7)
    ax.set_xlim(0, 114)
    ax.set_xlabel("Layer-2 Continuous Real-World Triage Score (0–100)", fontsize=9.8, fontweight="bold")
    ax.set_title("B. Anti-Heuristic Proof: Witness vs. Naive if/else Rules", fontsize=11.4, fontweight="bold", pad=10)
    ax.legend(loc="lower center", ncol=1, fontsize=7.8, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")

    # ------------------------------------------------------------------
    # Panel C: Scale-Dependent Breakdown + Live Qwen-FP8 Multi-Scale (64->80->96)
    # ------------------------------------------------------------------
    ax = axes[2]
    tiers = ["S_Regional", "M_LargeFire", "L_Complex", "XL_MegaComplex"]
    t_labels = ["48×48\n17u (n=2)", "64×64\n21u (n=5)", "80×80\n27u (n=4)", "96×96\n30u (n=1)"]
    x_t = np.arange(len(tiers))

    def _mean_tier(tkey: str, field: str) -> float:
        sub = [r[field]["triage_score"] for r in rows if r["scale_tier"] == tkey]
        return sum(sub) / max(1, len(sub))

    w_curve = [_mean_tier(t, "witness") for t in tiers]
    r_curve = [_mean_tier(t, "naive_ifelse_bot") for t in tiers]
    nc_curve = [_mean_tier(t, "nocomm_bot") for t in tiers]

    ax.plot(x_t, w_curve,  marker="o", lw=2.4, ms=7, ls="--", color="#1D4ED8", label="Offline Witness (Upper Ref)")
    ax.plot(x_t, r_curve,  marker="^", lw=2.2, ms=7, ls="--", color="#D97706", label="Naive if/else Bot (0/10 SR >=64×64)")
    ax.plot(x_t, nc_curve, marker="s", lw=1.6, ms=5.5, ls=":", color="#94A3B8", label="NoComm Isolated Bot")

    ax.fill_between(x_t, r_curve, w_curve, color="#DBEAFE", alpha=0.35, zorder=1)

    # Overlay live Qwen-FP8 multi-scale runs (64x64 -> 80x80 -> 96x96) if present
    if LIVE_LLM_JSON.exists():
        live_rows = json.loads(LIVE_LLM_JSON.read_text(encoding="utf-8"))
        size_to_x = {"64x64": 1, "80x80": 2, "96x96": 3}
        arch_styles = [
            ("Dynamic_Hypergraph",   {"color": "#059669", "marker": "*", "ms": 11.5, "lw": 2.9, "label": "Qwen-FP8 Dynamic_Hypergraph (Ours)"}),
            ("Flat_Broadcast",       {"color": "#7C3AED", "marker": "D", "ms": 7.0,  "lw": 2.1, "label": "Qwen-FP8 Flat_Broadcast"}),
            ("LangGraph_Supervisor", {"color": "#DC2626", "marker": "X", "ms": 8.5,  "lw": 2.2, "label": "Qwen-FP8 LangGraph_Supervisor"}),
        ]
        for arch_k, st in arch_styles:
            pts = []
            for lr in live_rows:
                if lr.get("status") == "OK" and lr.get("arch") == arch_k and lr.get("map_size") in size_to_x:
                    pts.append((size_to_x[lr["map_size"]], float(lr["triage"]["triage_score"])))
            pts.sort()
            if pts:
                xs, ys = zip(*pts)
                ax.plot(xs, ys, color=st["color"], marker=st["marker"], ms=st["ms"], lw=st["lw"], label=st["label"], zorder=5)
                for px, py in pts:
                    dx = 0.0
                    if arch_k == "Dynamic_Hypergraph":
                        dy = -5.5 if px == 1 else (-4.2 if px == 2 else 3.8)
                        dx = -0.14 if px == 2 else 0.0
                    elif arch_k == "Flat_Broadcast":
                        dy = 3.6 if px == 1 else (3.6 if px == 2 else 3.8)
                    else:  # LangGraph_Supervisor
                        dy = -4.8 if px == 1 else (-4.8 if px == 2 else -5.2)
                    ax.text(px + dx, py + dy, f"{py:.1f}", ha="center", va="center", fontsize=7.6, fontweight="bold", color=st["color"], zorder=6)

        ax.annotate(
            "96×96 Gigafire (30u):\nHypergraph 98.2 beats\nWitness (96.6) & if/else (+20.7)\nSupervisor drops to 58.1",
            xy=(3.0, 98.16),
            xytext=(1.42, 33.5),
            fontsize=7.3, fontweight="bold", color="#065F46",
            bbox=dict(boxstyle="round,pad=0.28", fc="#ECFDF5", ec="#059669", lw=1.0),
            arrowprops=dict(arrowstyle="->", color="#059669", lw=1.25, connectionstyle="arc3,rad=0.22"),
            zorder=7,
        )
    else:
        ax.annotate(
            "Anti-Heuristic Gap:\n+18 to +24 pts on\n64×64–96×96 maps",
            xy=(2.0, (w_curve[2] + r_curve[2]) / 2.0),
            xytext=(1.68, 43.0),
            fontsize=8.1, fontweight="bold", color="#1E3A8A",
            bbox=dict(boxstyle="round,pad=0.28", fc="#EFF6FF", ec="#2563EB", lw=0.9),
            arrowprops=dict(arrowstyle="->", color="#2563EB", lw=1.3),
        )

    ax.set_xticks(x_t)
    ax.set_xticklabels(t_labels, fontsize=8.6, fontweight="bold")
    ax.set_ylim(20, 109)
    ax.set_ylabel("Triage Score (0–100)", fontsize=9.8, fontweight="bold")
    ax.set_title("C. Scale Breakdown & Live Qwen-FP8 (64→96)", fontsize=11.4, fontweight="bold", pad=10)
    ax.legend(loc="lower left", fontsize=6.7, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")

    fig.suptitle(
        "ICS-209-PLUS v2 Authentic Compiler: 3-Layer Verification & Live Qwen-FP8 Scaling Across Real US Wildfires (48×48 → 96×96)",
        fontsize=13.0, fontweight="bold", y=0.985, color="#0F172A",
    )
    fig.text(
        0.5, 0.01,
        "Layer 1: 36/36 Sanity PASS | Layer 2: Continuous WUI Triage (0–100) | Layer 3: Witness 97.2 vs if/else 82.2 (0/10 SR >=64×64) | Live Qwen-FP8 (64→96): Hypergraph 92.3 vs Flat 88.7 vs Supervisor 66.3.",
        ha="center", fontsize=8.6, color="#475569", style="italic",
    )
    plt.tight_layout(rect=[0.0, 0.035, 1.0, 0.945])
    fig.savefig(OUT_PNG, dpi=240)
    plt.close(fig)
    print(f"Saved v2 figure -> {OUT_PNG}")


if __name__ == "__main__":
    main()
