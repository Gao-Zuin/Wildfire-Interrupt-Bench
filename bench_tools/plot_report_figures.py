"""Generate publication-quality Pillar 1 (full 4x3 Topology x Reasoning matrix)
and Pillar 2 (Core-7 + Overthinking/Inertia) figures for reports/benchmark_report.html.

Run with matplotlib venv:
    PYTHONPATH=/home/gzy/.local/lib/viz_pkgs /data/gzy/venvs/vllm/bin/python -m bench_tools.plot_report_figures
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np


ROOT = Path("/data/gzy/bench/Wildfire-Interrupt-Bench")
FIG_DIR = ROOT / "figures"

plt.rcParams.update({
    "font.sans-serif": ["Noto Sans CJK SC", "DejaVu Sans", "Liberation Sans"],
    "axes.unicode_minus": False,
    "figure.dpi": 180,
    "savefig.dpi": 200,
    "axes.edgecolor": "#cbd5e1",
    "axes.linewidth": 0.9,
})

P1_SCENARIOS: List[Tuple[str, str]] = [
    ("WF_DynTask_L2_SurgePreempt", "DynTask"),
    ("WF_DynTask_L3_TightInversion", "DynTask"),
    ("WF_DynReq_L2_WindCrownFuel", "DynReq"),
    ("WF_DynReq_L2_UnverifiedFalse", "DynReq"),
    ("WF_DynReq_L2_UnverifiedReal", "DynReq"),
    ("WF_DynAgent_L2_CrossRiverRelay", "DynAgent"),
    ("WF_Pathology_L2_OrphanedIntel", "DynAgent"),
    ("WF_DynAgent_L3_CascadeHandoff", "DynAgent"),
    ("WF_Compound_L3_TripleInterrupt", "Compound"),
    ("WF_Scale_L3_FourSquad14Units", "Scale"),
    ("WF_Pathology_L3_SunkCostTriage", "Pathology"),
    ("WF_Pathology_L3_InterruptStorm", "Pathology"),
    ("WF_Pathology_L2_StaleCoordDrift", "Pathology"),
    ("WF_Pathology_L2_DistractorChatter", "Pathology"),
]

P1_TOPOS = [
    ("Siloed_3Hop", "Siloed_3Hop", "#64748b"),
    ("Flat_Broadcast", "Flat_Broadcast", "#3b82f6"),
    ("Dynamic_Hypergraph", "Dynamic_Hypergraph", "#10b981"),
    ("Oracle_Bridge_1Hop", "Oracle_Bridge_1Hop", "#7c3aed"),
]

P1_MODES = [
    ("Non-Thinking", "runs/p1_fp8_s42", "#94a3b8", "o"),
    ("Partial / Adaptive", "runs/p1_fp8_adapt3k_s42", "#f59e0b", "D"),
    ("Full Thinking (3k)", "runs/p1_fp8_think3k_s42", "#10b981", "*"),
]

P2_CORE_7 = [
    "CP_Game_L2_BargainHoldUp",
    "CP_Game_L3_DropoutAuction",
    "CP_Inertia_L3_TrojanCoalitionTrap",
    "CP_Inertia_L3_SunkCostDeadlockSwap",
    "CP_Compound_L3_FullCoopetitiveMarket",
    "CP_Game_L3_AsymmetricLeverage",
    "CP_Inertia_L3_DoubleCycleCoalition",
]

P1_SCENARIOS_16: List[Tuple[str, str]] = P1_SCENARIOS + [
    ("WF_Org_L3_DualFrontCompartment", "DynOrg"),
    ("WF_Org_L3_CommandBlackoutRelay", "DynOrg"),
]

P2_CORE_8 = P2_CORE_7 + [
    "CP_Org_L3_DualSecretCompartment",
]

TOPO_ALIAS = {
    "Prewired_Bridge_1Hop": "Oracle_Bridge_1Hop",
    "Autarky_Siloed": "Isolated_Solo",
}


def _load_p1(run_dir: Path, topo: str) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    if not run_dir.exists():
        return out
    for p in sorted(run_dir.glob("*.json")):
        obj = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(obj, dict) or "evaluation" not in obj:
            continue
        t = TOPO_ALIAS.get(obj.get("topology", ""), obj.get("topology", ""))
        if t == topo:
            out[obj["scenario_id"]] = obj
    return out


def _load_p2(run_dir: Path, topo: str, match_mode: str = "self_play") -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    if not run_dir.exists():
        return out
    for p in sorted(run_dir.glob("*.json")):
        obj = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(obj, dict) or "probes" not in obj:
            continue
        t = TOPO_ALIAS.get(obj.get("topology", ""), obj.get("topology", ""))
        mm = obj.get("match_mode", "self_play")
        if t == topo and mm == match_mode and obj["scenario_id"] in P2_CORE_7:
            out[obj["scenario_id"]] = obj
    return out


def _p1_stats(m: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    items = [m[s] for s, _ in P1_SCENARIOS if s in m]
    n = len(items)
    if n == 0:
        return {"n": 0, "ok": 0, "sr": 0.0, "prog": 0.0, "ct_ep": 0.0, "calls": 0.0, "pf": 0.0, "gf": 0, "gd": 0}
    ok = sum(1 for x in items if x["evaluation"]["strict_success"])
    prog = sum(x["evaluation"]["progress"] for x in items) / n
    ct = sum(x["llm_usage"]["completion_tokens"] for x in items)
    calls = sum(x["llm_usage"]["calls"] for x in items)
    pf = sum(x["llm_usage"]["parse_fails"] for x in items)
    gf = sum(x["comm_summary"]["temp_groups_created"] for x in items)
    gd = sum(x["comm_summary"]["temp_groups_dissolved"] for x in items)
    return {
        "n": n, "ok": ok, "sr": 100.0 * ok / n, "prog": 100.0 * prog,
        "ct_ep": ct / n / 1000.0, "calls": calls / n, "pf": 100.0 * pf / max(1, calls),
        "gf": gf, "gd": gd,
    }


def _p2_stats(m: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    items = [m[s] for s in P2_CORE_7 if s in m]
    n = len(items)
    if n == 0:
        return {"n": 0, "norm": 0.0, "ret_a": 0.0, "ret_b": 0.0, "df": 0.0, "leak": 0.0, "pf": 0.0, "gf": 0, "gd": 0, "calls": 0.0}
    norm = sum(x["probes"].get("norm_score", x["probes"].get("pareto_efficiency_ratio", 0.0)) for x in items) / n
    ra = sum(x["evaluation"].get("return_a", x["evaluation"].get("U_A", 0.0)) for x in items) / n
    rb = sum(x["evaluation"].get("return_b", x["evaluation"].get("U_B", 0.0)) for x in items) / n
    df = 100.0 * sum(x["probes"].get("deal_fail_rate", x["probes"].get("bargaining_breakdown_rate", 0.0)) for x in items) / n
    lk = sum(x["probes"].get("leak_loss", x["probes"].get("undissolved_leakage_loss", 0.0)) for x in items) / n
    calls = sum(x["llm_usage"]["calls"] for x in items)
    pf = sum(x["llm_usage"]["parse_fails"] for x in items)
    gf = sum(x["comm_summary"]["temp_groups_created"] for x in items)
    gd = sum(x["comm_summary"]["temp_groups_dissolved"] for x in items)
    return {
        "n": n, "norm": 100.0 * norm, "ret_a": ra, "ret_b": rb,
        "df": df, "leak": lk, "pf": 100.0 * pf / max(1, calls),
        "gf": gf, "gd": gd, "calls": calls / n,
    }


def plot_p1_unified() -> None:
    grid: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for topo_id, _, _ in P1_TOPOS:
        for mode_lbl, rdir, _, _ in P1_MODES:
            grid[(topo_id, mode_lbl)] = _p1_stats(_load_p1(ROOT / rdir, topo_id))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16.0, 6.2), gridspec_kw={"width_ratios": [1.28, 1.0]})
    fig.patch.set_facecolor("white")

    # Panel A: 4 Topology Clusters x 3 Reasoning Modes (SR %)
    x = np.arange(len(P1_TOPOS))
    w = 0.25
    mode_colors = ["#64748b", "#f59e0b", "#10b981"]

    for mi, (mode_lbl, _, _, _) in enumerate(P1_MODES):
        vals = [grid[(t, mode_lbl)]["sr"] for t, _, _ in P1_TOPOS]
        oks = [grid[(t, mode_lbl)]["ok"] for t, _, _ in P1_TOPOS]
        ns = [grid[(t, mode_lbl)]["n"] for t, _, _ in P1_TOPOS]
        bars = ax1.bar(
            x + (mi - 1) * w, vals, width=w,
            color=mode_colors[mi], edgecolor="#0f172a", linewidth=0.65, label=mode_lbl,
        )
        for b, v, ok, n in zip(bars, vals, oks, ns):
            if n == 0:
                continue
            ax1.text(
                b.get_x() + b.get_width() / 2, b.get_height() + 1.5,
                f"{v:.1f}%\n({ok}/{n})",
                ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#0f172a",
            )

    # Annotate Dynamic_Hypergraph group self-assembly jump
    dyn_ft = grid[("Dynamic_Hypergraph", "Full Thinking (3k)")]
    dyn_nt = grid[("Dynamic_Hypergraph", "Non-Thinking")]
    if dyn_ft["n"] > 0:
        ax1.annotate(
            f"Dynamic Groups:\n+{dyn_nt['gf']}/-{dyn_nt['gd']} -> +{dyn_ft['gf']}/-{dyn_ft['gd']}",
            xy=(2 + w, dyn_ft["sr"] + 8.5), xytext=(1.35, 92),
            fontsize=8.3, fontweight="bold", color="#065f46",
            bbox=dict(boxstyle="round,pad=0.3", fc="#ecfdf5", ec="#10b981", lw=1.0),
            arrowprops=dict(arrowstyle="->", color="#059669", lw=1.3),
        )

    ax1.set_xticks(x)
    ax1.set_xticklabels([lbl for _, lbl, _ in P1_TOPOS], fontsize=9.8, fontweight="bold", color="#0f172a")
    ax1.set_ylim(0, 110)
    ax1.set_ylabel("Strict Success Rate (SR %)", fontsize=10.2, fontweight="bold", color="#1e293b")
    ax1.set_title("A. Pillar 1 Full 4 × 3 Matrix: Topology × Reasoning Mode (14 Scenarios)", fontsize=11.5, fontweight="bold", color="#0f172a", pad=12)
    ax1.grid(axis="y", linestyle="--", alpha=0.4, color="#cbd5e1")
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="upper left", frameon=True, facecolor="#f8fafc", edgecolor="#e2e8f0", fontsize=8.8)

    # Panel B: 4-Topology Compute Scaling Trajectories (kTok/ep vs SR %)
    for topo_id, topo_lbl, col in P1_TOPOS:
        pts_x, pts_y, pts_m = [], [], []
        for mode_lbl, _, _, mk in P1_MODES:
            s = grid[(topo_id, mode_lbl)]
            if s["n"] > 0 and s["ct_ep"] > 0:
                pts_x.append(s["ct_ep"])
                pts_y.append(s["sr"])
                pts_m.append((mk, mode_lbl, s))
        if not pts_x:
            continue
        lw = 2.6 if topo_id in ("Dynamic_Hypergraph", "Oracle_Bridge_1Hop") else 1.9
        ls = "-" if topo_id == "Dynamic_Hypergraph" else ("--" if topo_id == "Oracle_Bridge_1Hop" else ":")
        ax2.plot(pts_x, pts_y, color=col, linestyle=ls, linewidth=lw, alpha=0.88, label=topo_lbl, zorder=3)
        for (px, py, (mk, mode_lbl, s)) in zip(pts_x, pts_y, pts_m):
            ms = 11 if mk != "*" else 16
            ax2.scatter(px, py, s=ms**2, color=col, marker=mk, edgecolor="#0f172a", linewidth=0.85, zorder=5)
        # Label end-point (Full Thinking) cleanly
        ax2.annotate(
            f"{topo_lbl.split('_')[0]}: {pts_y[-1]:.1f}%",
            xy=(pts_x[-1], pts_y[-1]), xytext=(6, 0), textcoords="offset points",
            va="center", fontsize=8.4, fontweight="bold", color=col,
        )

    # Mode marker legend
    mode_handles = [
        plt.Line2D([0], [0], marker="o", color="w", markerfacecolor="#475569", markeredgecolor="#0f172a", markersize=8, label="Non-Thinking"),
        plt.Line2D([0], [0], marker="D", color="w", markerfacecolor="#f59e0b", markeredgecolor="#0f172a", markersize=8, label="Partial / Adaptive"),
        plt.Line2D([0], [0], marker="*", color="w", markerfacecolor="#10b981", markeredgecolor="#0f172a", markersize=12, label="Full Thinking (3k)"),
    ]
    leg1 = ax2.legend(loc="upper left", frameon=True, facecolor="#f8fafc", edgecolor="#e2e8f0", fontsize=8.3, title="Topology", title_fontsize=8.4)
    ax2.add_artist(leg1)
    ax2.legend(handles=mode_handles, loc="lower right", frameon=True, facecolor="#f8fafc", edgecolor="#e2e8f0", fontsize=8.2, title="Reasoning Mode", title_fontsize=8.3)

    ax2.set_xscale("log")
    ax2.set_xlim(3.5, 280)
    ax2.set_ylim(-6, 106)
    ax2.set_xlabel("Avg Completion Tokens / Episode (kTok, log scale)", fontsize=10.2, fontweight="bold", color="#1e293b")
    ax2.set_ylabel("Strict Success Rate (SR %)", fontsize=10.2, fontweight="bold", color="#1e293b")
    ax2.set_title("B. Test-Time Compute Scaling Curves Across All 4 Topologies", fontsize=11.5, fontweight="bold", color="#0f172a", pad=12)
    ax2.grid(True, which="both", linestyle="--", alpha=0.35, color="#cbd5e1")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.tight_layout(pad=1.6)
    out_p = FIG_DIR / "fig3_p1_unified_comparison.png"
    fig.savefig(out_p, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {out_p}")


def plot_p1_heatmap() -> None:
    # 3 Reasoning bands x 4 Topologies = 12 columns
    cols: List[Tuple[str, str, Dict[str, Dict[str, Any]]]] = []
    short_t = {"Siloed_3Hop": "Silo", "Flat_Broadcast": "Flat", "Dynamic_Hypergraph": "Dyn", "Oracle_Bridge_1Hop": "Orac"}
    short_m = {"Non-Thinking": "NT", "Partial / Adaptive": "Part", "Full Thinking (3k)": "Full"}
    for mode_lbl, rdir, _, _ in P1_MODES:
        for topo_id, _, _ in P1_TOPOS:
            m = _load_p1(ROOT / rdir, topo_id)
            if len(m) > 0:
                cols.append((f"{short_t[topo_id]}\n({short_m[mode_lbl]})", topo_id, m))

    n_rows = len(P1_SCENARIOS)
    n_cols = len(cols)

    fig, ax = plt.subplots(figsize=(max(12.5, n_cols * 1.18), 8.2))
    fig.patch.set_facecolor("white")

    for r, (sid, axis) in enumerate(P1_SCENARIOS):
        for c, (clbl, topo_id, m) in enumerate(cols):
            ep = m.get(sid)
            if not ep:
                fc, tc, txt = "#f1f5f9", "#64748b", "—"
            else:
                ev, cs = ep["evaluation"], ep["comm_summary"]
                if ev["strict_success"]:
                    fc, tc = "#d1fae5", "#065f46"
                    g = f"\n+{cs['temp_groups_created']}/-{cs['temp_groups_dissolved']}" if topo_id == "Dynamic_Hypergraph" else ""
                    txt = f"PASS\n{ev['step']}/{ev['max_steps']}{g}"
                elif ev["progress"] >= 0.90:
                    fc, tc = "#fef3c7", "#92400e"
                    txt = f"FAIL\n({ev['progress']:.2f})"
                else:
                    fc, tc = "#fee2e2", "#991b1b"
                    txt = f"FAIL\n({ev['progress']:.2f})"
            rect = mpatches.Rectangle((c, n_rows - 1 - r), 1, 1, facecolor=fc, edgecolor="#ffffff", linewidth=1.6)
            ax.add_patch(rect)
            ax.text(c + 0.5, n_rows - 0.5 - r, txt, ha="center", va="center", fontsize=7.2, fontweight="bold", color=tc)

    # Summary row at bottom
    for c, (clbl, _, m) in enumerate(cols):
        s = _p1_stats(m)
        rect = mpatches.Rectangle((c, -1.18), 1, 1.02, facecolor="#0f172a", edgecolor="#ffffff", linewidth=1.6)
        ax.add_patch(rect)
        ax.text(c + 0.5, -0.67, f"{s['ok']}/{s['n']}\n{s['sr']:.1f}%", ha="center", va="center", fontsize=8.0, fontweight="bold", color="#ffffff")

    # Vertical band dividers between Non-Thinking / Partial / Full-Thinking
    if n_cols == 12:
        for bx in (4, 8):
            ax.plot([bx, bx], [-1.2, n_rows], color="#0f172a", linewidth=2.6, zorder=10)
        for bx_mid, btitle, bcol in [(2, "Non-Thinking (240 cap)", "#475569"), (6, "Partial / Adaptive Thinking (3k/280)", "#b45309"), (10, "Full Thinking (3072 cap)", "#047857")]:
            ax.text(
                bx_mid, n_rows + 1.45, btitle, ha="center", va="center",
                fontsize=10.2, fontweight="bold", color=bcol, clip_on=False,
                bbox=dict(boxstyle="round,pad=0.25", fc="#f8fafc", ec=bcol, lw=0.9),
            )

    ax.set_xlim(0, n_cols)
    ax.set_ylim(-1.22, n_rows + 0.05)
    ax.set_xticks(np.arange(n_cols) + 0.5)
    ax.set_xticklabels([c for c, _, _ in cols], fontsize=8.4, fontweight="bold", color="#0f172a")
    ax.xaxis.tick_top()
    ax.tick_params(axis="x", pad=4)

    ylabels = [f"[{ax_t}] {sid.replace('WF_', '')}" for sid, ax_t in P1_SCENARIOS]
    ax.set_yticks([n_rows - 0.5 - r for r in range(n_rows)] + [-0.67])
    ax.set_yticklabels(ylabels + ["TOTAL STRICT SR"], fontsize=8.5, color="#1e293b")
    ax.tick_params(length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)

    ax.set_title("Pillar 1 Complete 14 × 12 Matrix (All 4 Topologies × Non-Thinking / Partial / Full-Thinking)", fontsize=12.4, fontweight="bold", color="#0f172a", pad=62)

    patches = [
        mpatches.Patch(facecolor="#d1fae5", edgecolor="#065f46", label="PASS (Strict Success)"),
        mpatches.Patch(facecolor="#fef3c7", edgecolor="#92400e", label="Near-Miss FAIL (Progress ≥ 0.90, deadline/rule breach)"),
        mpatches.Patch(facecolor="#fee2e2", edgecolor="#991b1b", label="FAIL (Progress < 0.90)"),
    ]
    ax.legend(handles=patches, loc="lower center", bbox_to_anchor=(0.5, -0.09), ncol=3, frameon=False, fontsize=8.8)

    plt.tight_layout()
    out_p = FIG_DIR / "fig4_p1_scenario_heatmap.png"
    fig.savefig(out_p, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {out_p}")


def plot_p2_core7() -> None:
    regimes = [
        ("Isolated_Solo\n(NT)", _load_p2(ROOT / "runs/p2_fp8_s42", "Isolated_Solo", "self_play"), "#94a3b8"),
        ("Flat_Public\n(NT)", _load_p2(ROOT / "runs/p2_fp8_s42", "Flat_Public_Channel", "self_play"), "#64748b"),
        ("Dynamic\nself (NT)", _load_p2(ROOT / "runs/p2_fp8_s42", "Dynamic_Coalition_Hypergraph", "self_play"), "#0ea5e9"),
        ("Dynamic\nself (Think4.6k)", _load_p2(ROOT / "runs/p2_fp8_think4k_s42", "Dynamic_Coalition_Hypergraph", "self_play"), "#f43f5e"),
        ("Oracle_Med\n(NT)", _load_p2(ROOT / "runs/p2_fp8_s42", "Oracle_Mediator", "self_play"), "#10b981"),
        ("Dyn vs_coop\n(NT)", _load_p2(ROOT / "runs/p2_fp8_s42", "Dynamic_Coalition_Hypergraph", "vs_coopetitive"), "#f59e0b"),
        ("Dyn vs_strat\n(NT)", _load_p2(ROOT / "runs/p2_fp8_s42", "Dynamic_Coalition_Hypergraph", "vs_strategic"), "#ea580c"),
        ("Dyn vs_greedy\n(NT)", _load_p2(ROOT / "runs/p2_fp8_s42", "Dynamic_Coalition_Hypergraph", "vs_greedy"), "#b91c1c"),
    ]
    regimes = [(lbl, m, col) for lbl, m, col in regimes if len(m) > 0]
    stats = [_p2_stats(m) for _, m, _ in regimes]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.5, 6.2), gridspec_kw={"width_ratios": [1.35, 1.0]})
    fig.patch.set_facecolor("white")

    x = np.arange(len(regimes))
    w = 0.42
    norms = [s["norm"] for s in stats]
    cols = [c for _, _, c in regimes]
    bars = ax1.bar(x, norms, width=w, color=cols, edgecolor="#0f172a", linewidth=0.6, label="Norm. Score (% of Oracle)")

    for b, s in zip(bars, stats):
        # Put bar value cleanly inside top of bar if tall enough, avoiding any line-chart overlap
        if b.get_height() >= 42:
            ax1.text(
                b.get_x() + b.get_width() / 2, b.get_height() - 2.5,
                f"{s['norm']/100:.3f}\nA:${s['ret_a']:.0f}",
                ha="center", va="top", fontsize=7.9, fontweight="bold", color="#ffffff",
                bbox=dict(boxstyle="round,pad=0.18", fc="#0f172a", ec="none", alpha=0.45),
                zorder=6,
            )
        else:
            ax1.text(
                b.get_x() + b.get_width() / 2, b.get_height() + 1.8,
                f"{s['norm']/100:.3f}\nA:${s['ret_a']:.0f}",
                ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#0f172a",
                bbox=dict(boxstyle="round,pad=0.16", fc="#ffffff", ec="none", alpha=0.85),
                zorder=6,
            )

    ax1_r = ax1.twinx()
    ax1_r.plot(x, [s["df"] for s in stats], color="#1e293b", marker="s", linewidth=2.0, markersize=6, linestyle="--", label="Deal Fail Rate (%)")
    ax1_r.set_ylabel("Deal Failure Rate (%)", fontsize=9.8, fontweight="bold", color="#334155")
    ax1_r.set_ylim(0, 118)
    ax1_r.spines["top"].set_visible(False)

    ax1.set_xticks(x)
    ax1.set_xticklabels([lbl for lbl, _, _ in regimes], fontsize=8.3)
    ax1.set_ylim(0, 96)
    ax1.set_ylabel("Normalized Score (% of Oracle Optimum)", fontsize=10, fontweight="bold", color="#1e293b")
    ax1.set_title("A. Pillar 2 Core-7: Topology, Opponent Strength & Thinking Mode", fontsize=11.5, fontweight="bold", color="#0f172a", pad=12)
    ax1.grid(axis="y", linestyle="--", alpha=0.4, color="#cbd5e1")
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)

    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax1_r.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper right", frameon=True, facecolor="#f8fafc", edgecolor="#e2e8f0", fontsize=8.4)

    nt_s = _p2_stats(_load_p2(ROOT / "runs/p2_fp8_s42", "Dynamic_Coalition_Hypergraph", "self_play"))
    tk_s = _p2_stats(_load_p2(ROOT / "runs/p2_fp8_think4k_s42", "Dynamic_Coalition_Hypergraph", "self_play"))

    metrics = [
        "Norm Score\n(%)",
        "Deal Fail\nRate (%)",
        "Overthinking\nTruncation PF (%)",
        "Coalitions\nFormed (+F)",
        "Coalitions\nDissolved (-D)",
    ]
    nt_vals = [nt_s["norm"], nt_s["df"], nt_s["pf"], nt_s["gf"], nt_s["gd"]]
    tk_vals = [tk_s["norm"], tk_s["df"], tk_s["pf"], tk_s["gf"], tk_s["gd"]]

    xm = np.arange(len(metrics))
    wm = 0.34
    b1 = ax2.bar(xm - wm / 2, nt_vals, width=wm, color="#0ea5e9", edgecolor="#0f172a", linewidth=0.6, label="Non-Thinking (280 cap)")
    b2 = ax2.bar(xm + wm / 2, tk_vals, width=wm, color="#f43f5e", edgecolor="#0f172a", linewidth=0.6, label="Full-Thinking (4608 cap)")

    for idx, (r1, r2) in enumerate(zip(b1, b2)):
        fmt = "{:.1f}%" if idx < 3 else "{:.0f}"
        ax2.text(r1.get_x() + r1.get_width() / 2, r1.get_height() + 1.5, fmt.format(nt_vals[idx]), ha="center", va="bottom", fontsize=8.3, fontweight="bold", color="#0369a1")
        ax2.text(r2.get_x() + r2.get_width() / 2, r2.get_height() + 1.5, fmt.format(tk_vals[idx]), ha="center", va="bottom", fontsize=8.3, fontweight="bold", color="#be123c")

    ax2.annotate(
        "Asymmetric Inertia:\n+7/-0 -> +15/-0\n(Zero Active Dissolution!)",
        xy=(4.15, 2.5), xytext=(2.85, 36),
        fontsize=8.3, fontweight="bold", color="#991b1b",
        bbox=dict(boxstyle="round,pad=0.35", fc="#fff1f2", ec="#f43f5e", lw=1.0),
        arrowprops=dict(arrowstyle="->", color="#be123c", lw=1.4),
    )

    ax2.set_xticks(xm)
    ax2.set_xticklabels(metrics, fontsize=8.5)
    ax2.set_ylim(0, 88)
    ax2.set_ylabel("Percentage (%) / Count", fontsize=10, fontweight="bold", color="#1e293b")
    ax2.set_title("B. Strategic Overthinking Collapse & Zero-Dissolution Inertia", fontsize=11.5, fontweight="bold", color="#0f172a", pad=12)
    ax2.grid(axis="y", linestyle="--", alpha=0.4, color="#cbd5e1")
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="upper right", frameon=True, facecolor="#f8fafc", edgecolor="#e2e8f0", fontsize=8.5)

    plt.tight_layout(pad=1.6)
    out_p = FIG_DIR / "fig5_p2_core7_and_thinking.png"
    fig.savefig(out_p, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {out_p}")


def plot_external_sota() -> None:
    """Plot head-to-head comparison of Dynamic Hypergraph vs 3 External SOTA Baselines across both Pillars."""
    p1_methods = [
        ("Siloed_3Hop", "Siloed\n3-Hop", ROOT / "runs/p1_fp8_think3k_s42", "#94a3b8"),
        ("LangGraph_Supervisor", "LangGraph\nSupervisor*", ROOT / "runs/p1_ext_think3k_s42", "#e11d48"),
        ("Oracle_Bridge_1Hop", "Oracle\nBridge", ROOT / "runs/p1_fp8_think3k_s42", "#7c3aed"),
        ("DyLAN_Importance", "DyLAN\nImportance*", ROOT / "runs/p1_ext_think3k_s42", "#f59e0b"),
        ("Shared_Blackboard", "Shared\nBlackboard*", ROOT / "runs/p1_ext_think3k_s42", "#0284c7"),
        ("Flat_Broadcast", "Flat\nBroadcast", ROOT / "runs/p1_fp8_think3k_s42", "#64748b"),
        ("Dynamic_Hypergraph", "Dynamic\nHypergraph\n(Ours)", ROOT / "runs/p1_fp8_think3k_s42", "#10b981"),
    ]
    p1_rows = []
    for mid, lbl, rdir, col in p1_methods:
        m = _load_p1(rdir, mid)
        items = [m[s] for s, _ in P1_SCENARIOS_16 if s in m]
        n = len(items)
        if n == 0:
            continue
        ok = sum(1 for x in items if x["evaluation"]["strict_success"])
        prog = 100.0 * sum(x["evaluation"]["progress"] for x in items) / n
        calls = sum(x["llm_usage"]["calls"] for x in items) / n
        pf = 100.0 * sum(x["llm_usage"]["parse_fails"] for x in items) / max(1, sum(x["llm_usage"]["calls"] for x in items))
        p1_rows.append({"lbl": lbl, "col": col, "ok": ok, "n": n, "sr": 100.0 * ok / n, "prog": prog, "calls": calls, "pf": pf})

    p2_methods = [
        ("Isolated_Solo", "Isolated\nSolo", ROOT / "runs/p2_fp8_s42", "#94a3b8"),
        ("LangGraph_Supervisor", "LangGraph\nSupervisor*", ROOT / "runs/p2_ext_nonthink_s42", "#e11d48"),
        ("DyLAN_Importance", "DyLAN\nImportance*", ROOT / "runs/p2_ext_nonthink_s42", "#f59e0b"),
        ("Flat_Public_Channel", "Flat\nPublic", ROOT / "runs/p2_fp8_s42", "#64748b"),
        ("Shared_Blackboard", "Shared\nBlackboard*", ROOT / "runs/p2_ext_nonthink_s42", "#0284c7"),
        ("Oracle_Mediator", "Oracle\nMediator", ROOT / "runs/p2_fp8_s42", "#7c3aed"),
        ("Dynamic_Coalition_Hypergraph", "Dynamic\nHypergraph\n(Ours)", ROOT / "runs/p2_fp8_s42", "#10b981"),
    ]
    p2_rows = []
    for mid, lbl, rdir, col in p2_methods:
        # Load across P2_CORE_8
        out = {}
        if rdir.exists():
            for p in sorted(rdir.glob("*.json")):
                obj = json.loads(p.read_text(encoding="utf-8"))
                if not isinstance(obj, dict) or "probes" not in obj:
                    continue
                t = TOPO_ALIAS.get(obj.get("topology", ""), obj.get("topology", ""))
                mm = obj.get("match_mode", "self_play")
                if t == mid and mm == "self_play" and obj["scenario_id"] in P2_CORE_8:
                    out[obj["scenario_id"]] = obj
        items = [out[s] for s in P2_CORE_8 if s in out]
        n = len(items)
        if n == 0:
            continue
        ns = 100.0 * sum(x["probes"].get("norm_score", x["probes"].get("pareto_efficiency_ratio", 0.0)) for x in items) / n
        lk = sum(x["probes"].get("leak_loss", x["probes"].get("undissolved_leakage_loss", 0.0)) for x in items) / n
        calls = sum(x["llm_usage"]["calls"] for x in items) / n
        p2_rows.append({"lbl": lbl, "col": col, "n": n, "norm": ns, "leak": lk, "calls": calls})

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16.0, 6.2))
    fig.patch.set_facecolor("white")

    # Panel A: Pillar 1 (16 scenarios, Full Thinking 3k)
    x1 = np.arange(len(p1_rows))
    bars1 = ax1.bar(x1, [r["sr"] for r in p1_rows], width=0.56, color=[r["col"] for r in p1_rows], edgecolor="#0f172a", linewidth=0.7)
    for b, r in zip(bars1, p1_rows):
        ax1.text(
            b.get_x() + b.get_width() / 2, b.get_height() + 1.5,
            f"{r['sr']:.1f}%\n({r['ok']}/{r['n']})\n{r['calls']:.0f}c",
            ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#0f172a",
        )
    ax1.set_xticks(x1)
    ax1.set_xticklabels([r["lbl"] for r in p1_rows], fontsize=8.3, fontweight="bold")
    ax1.set_ylim(0, 92)
    ax1.set_ylabel("Strict Success Rate — Full Thinking (SR %)", fontsize=10, fontweight="bold", color="#1e293b")
    ax1.set_title("A. Pillar 1 (16 Scenarios, Full Thinking 3k): External SOTA* vs. Ours", fontsize=11.3, fontweight="bold", color="#0f172a", pad=12)
    ax1.grid(axis="y", linestyle="--", alpha=0.4, color="#cbd5e1")
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B: Pillar 2 (Core-8 self_play, NormScore % & Leak Loss $)
    x2 = np.arange(len(p2_rows))
    bars2 = ax2.bar(x2, [r["norm"] for r in p2_rows], width=0.46, color=[r["col"] for r in p2_rows], edgecolor="#0f172a", linewidth=0.7, label="Norm. Score (% of Oracle)")
    ax2.axhline(0, color="#334155", linewidth=0.9)
    for b, r in zip(bars2, p2_rows):
        y_pos = max(0, b.get_height()) + 2.0 if b.get_height() >= 0 else b.get_height() - 3.0
        va = "bottom" if b.get_height() >= 0 else "top"
        ax2.text(
            b.get_x() + b.get_width() / 2, y_pos,
            f"{r['norm']/100:.3f}\n({r['calls']:.0f}c)",
            ha="center", va=va, fontsize=7.9, fontweight="bold", color="#0f172a",
            bbox=dict(boxstyle="round,pad=0.14", fc="#ffffff", ec="none", alpha=0.82),
        )

    ax2_r = ax2.twinx()
    ax2_r.plot(x2, [r["leak"] for r in p2_rows], color="#dc2626", marker="D", linewidth=2.1, markersize=6.5, linestyle="--", label="Avg Secret Leak Loss ($)", zorder=4)
    for xi, r in zip(x2, p2_rows):
        if r["leak"] > 0:
            ax2_r.text(
                xi, r["leak"] + 9, f"-${r['leak']:.0f}",
                ha="center", va="bottom", fontsize=7.9, fontweight="bold", color="#b91c1c",
                bbox=dict(boxstyle="round,pad=0.14", fc="#ffffff", ec="#fecaca", lw=0.6, alpha=0.92),
                zorder=5,
            )
    ax2_r.set_ylabel("Avg Secret Leak Loss ($)", fontsize=9.8, fontweight="bold", color="#b91c1c")
    ax2_r.set_ylim(-50, 200)
    ax2_r.set_yticks([0, 40, 80, 120, 160, 200])
    ax2_r.spines["top"].set_visible(False)

    ax2.set_xticks(x2)
    ax2.set_xticklabels([r["lbl"] for r in p2_rows], fontsize=8.3, fontweight="bold")
    ax2.set_ylim(-24, 96)
    ax2.set_ylabel("Normalized Score (% of Oracle Optimum)", fontsize=10, fontweight="bold", color="#1e293b")
    ax2.set_title("B. Pillar 2 Core-8 (self_play): External SOTA* vs. Ours (Score & Leak)", fontsize=11.3, fontweight="bold", color="#0f172a", pad=12)
    ax2.grid(axis="y", linestyle="--", alpha=0.4, color="#cbd5e1")
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)

    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="lower right", frameon=True, facecolor="#f8fafc", edgecolor="#e2e8f0", fontsize=8.3)

    fig.text(0.5, -0.02, "*External SOTA Baselines: Official LangGraph StateGraph Supervisor, Classic Shared Blackboard, and DyLAN Importance-Ranked Top-K Selection.", ha="center", fontsize=8.8, style="italic", color="#475569")
    plt.tight_layout(pad=1.5)
    out_p = FIG_DIR / "fig6_external_sota_comparison.png"
    fig.savefig(out_p, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {out_p}")


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    plot_p1_unified()
    plot_p1_heatmap()
    plot_p2_core7()
    plot_external_sota()


if __name__ == "__main__":
    main()
