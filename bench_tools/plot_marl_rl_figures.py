"""Generate publication-quality RL & Cross-Domain Transfer figures (`figures/fig7_marl_rl_emergence_and_transfer.png`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from bench_tools.procedural_tasks import ENT_TRAIN_4_SCENARIOS, ENT_TRANSFER_HOLDOUT_4


ROOT = Path(__file__).resolve().parent.parent


def _load_json(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def _agg_p3_think(tag: str) -> Dict[str, Any]:
    rows = [_load_json(p) for p in sorted((ROOT / "runs" / tag / "p3_enterprise").glob("*.json"))]
    src = [r for r in rows if r["scenario_id"] in ENT_TRAIN_4_SCENARIOS]
    hold = [r for r in rows if r["scenario_id"] in ENT_TRANSFER_HOLDOUT_4]

    def _agg(sub: List[Dict[str, Any]]) -> Dict[str, float]:
        n = max(1, len(sub))
        ok = sum(1 for r in sub if r["evaluation"]["strict_success"])
        prog = sum(float(r["evaluation"]["progress"]) for r in sub) / n
        leak = sum(float(r["evaluation"]["secret_leak_usd"]) for r in sub) / n
        cg = sum(int(r["evaluation"]["channels_granted"]) for r in sub)
        cr = sum(int(r["evaluation"]["channels_revoked"]) for r in sub)
        return {
            "sr": ok / n,
            "prog": prog,
            "leak_usd": leak,
            "rev_pct": (cr / max(1, cg)) * 100.0,
        }

    return {"all": _agg(rows), "src": _agg(src), "hold": _agg(hold)}


def build_fig7() -> Path:
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 11.5,
        "axes.titleweight": "bold",
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    base = _load_json(ROOT / "runs/qwen35_base_nt/eval_summary.json")
    naive = _load_json(ROOT / "runs/qwen35_rl_naive_nt/eval_summary.json")
    princ = _load_json(ROOT / "runs/qwen35_rl_principal_nt/eval_summary.json")
    causal = _load_json(ROOT / "runs/qwen35_rl_causal_nt/eval_summary.json")

    b_th = _agg_p3_think("qwen35_base_think")
    p_th = _agg_p3_think("qwen35_rl_principal_think")

    h_naive = _load_json(ROOT / "runs/rl_qwen35_naive/rl_history.json")
    h_princ = _load_json(ROOT / "runs/rl_qwen35_principal/rl_history.json")
    h_causal = _load_json(ROOT / "runs/rl_qwen35_causal/rl_history.json")

    fig, axes = plt.subplots(2, 2, figsize=(14.5, 10.2), dpi=180)
    fig.patch.set_facecolor("#FFFFFF")

    # ------------------------------------------------------------------
    # Panel A: Training Dynamics (KL Drift vs Mean On-Policy Reward)
    # ------------------------------------------------------------------
    ax = axes[0, 0]
    iters = [1, 2, 3, 4]
    ax2 = ax.twinx()
    ax2.spines["top"].set_visible(False)

    l1, = ax.plot(iters, [r["mean_r_on"] for r in h_princ], "-o", color="#1D4ED8", lw=2.4, label="Principal v1 MeanR")
    l2, = ax.plot(iters, [r["mean_r_on"] for r in h_causal], "-s", color="#0F766E", lw=2.2, label="Causal-AntiCollusion v2 MeanR")
    l3, = ax.plot(iters, [r["mean_r_on"] for r in h_naive], "-^", color="#DC2626", lw=2.2, label="Naive-Welfare Ablation MeanR")

    k1, = ax2.plot(iters, [r["avg_kl"] for r in h_princ], "--o", color="#93C5FD", lw=1.6, label="Principal v1 KL")
    k2, = ax2.plot(iters, [r["avg_kl"] for r in h_causal], "--s", color="#5EEAD4", lw=1.6, label="Causal v2 KL")
    k3, = ax2.plot(iters, [r["avg_kl"] for r in h_naive], "--^", color="#FCA5A5", lw=1.8, label="Naive KL (3.2x drift)")

    ax.set_title("A. On-Policy RL Training Dynamics & KL Drift (Iter 1–4)")
    ax.set_xlabel("RL Iteration (60 Multi-Agent Episodes / Iter)")
    ax.set_ylabel("Mean On-Policy Episode Reward")
    ax.set_ylim(-0.12, 0.54)
    ax2.set_ylabel("Avg Policy KL Divergence", color="#475569")
    ax2.set_ylim(0.0, 0.022)
    ax.set_xticks(iters)
    ax.grid(alpha=0.25, linestyle=":")
    lines = [l1, l2, l3, k1, k2, k3]
    ax.legend(lines, [ln.get_label() for ln in lines], loc="upper left", fontsize=7.8, frameon=True, ncol=2)

    # ------------------------------------------------------------------
    # Panel B: Held-Out Cross-Pillar Progress & Governance (seed=42)
    # ------------------------------------------------------------------
    ax = axes[0, 1]
    arms = ["Base\n(No RL)", "Naive-Welfare\n(Ablation)", "Principal v1\n(Ours)", "Causal v2\n(Anti-Collusion)"]
    summaries = [base, naive, princ, causal]
    x = np.arange(len(arms))
    w = 0.25

    p1_prog = [s["p1_wildfire_16"]["prog"] * 100 for s in summaries]
    p3_src_prog = [s["p3_enterprise_source4"]["prog"] * 100 for s in summaries]
    p3_rev_pct = [
        (s["p3_enterprise_source4"]["ch_revoked"] / max(1, s["p3_enterprise_source4"]["ch_granted"])) * 100
        for s in summaries
    ]

    b1 = ax.bar(x - w, p1_prog, width=w, color="#2563EB", label="P1 Wildfire Progress (%)")
    b2 = ax.bar(x, p3_src_prog, width=w, color="#059669", label="P3 Source-4 Progress (%)")
    b3 = ax.bar(x + w, p3_rev_pct, width=w, color="#D97706", label="P3 Source-4 JIT Revocation (%)")

    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 1.4, f"{h:.1f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold")

    ax.set_title("B. Held-Out Execution & Governance (seed=42, Non-Thinking)")
    ax.set_xticks(x)
    ax.set_xticklabels(arms)
    ax.set_ylim(0, 130)
    ax.set_ylabel("Percentage (%)")
    ax.grid(axis="y", alpha=0.25, linestyle=":")
    ax.legend(loc="upper right", fontsize=8.1, frameon=True, ncol=2)

    # ------------------------------------------------------------------
    # Panel C: Pillar 2 Coopetition Self-Play vs Strategic (Theorem 3)
    # ------------------------------------------------------------------
    ax = axes[1, 0]
    w2 = 0.26
    sp_ret = [s["p2_core8_self_play"]["return_a"] for s in summaries]
    vs_ret = [s["p2_core8_vs_strategic"]["return_a"] for s in summaries]
    sp_leak = [s["p2_core8_self_play"]["leak_loss"] for s in summaries]

    c1 = ax.bar(x - w2, sp_ret, width=w2, color="#0284C7", label="Self-Play Return_A ($)")
    c2 = ax.bar(x, vs_ret, width=w2, color="#7C3AED", label="vs_Strategic Return_A ($)")
    c3 = ax.bar(x + w2, sp_leak, width=w2, color="#EF4444", alpha=0.85, label="Self-Play Secret Leak ($)")

    for bars in (c1, c2, c3):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 3.5, f"${h:.0f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold")

    ax.set_title("C. Pillar 2 Coopetition: Collusion vs Anti-Exploitation Pareto")
    ax.set_xticks(x)
    ax.set_xticklabels(arms)
    ax.set_ylim(0, 225)
    ax.set_ylabel("Principal Return / Leak Loss (USD)")
    ax.grid(axis="y", alpha=0.25, linestyle=":")
    ax.legend(loc="upper right", fontsize=8.3, frameon=True)

    # ------------------------------------------------------------------
    # Panel D: Zero-Grid Enterprise Cross-Mode Thinking Synergy (P3 All-8)
    # ------------------------------------------------------------------
    ax = axes[1, 1]
    m_labels = ["Base\n(NT)", "Naive RL\n(NT)", "Principal v1\n(NT)", "Causal v2\n(NT)", "Base\n(Think 2.2k)", "Principal v1\n(Think 2.2k)"]
    mx = np.arange(len(m_labels))
    w3 = 0.26

    all_prog = [
        base["p3_enterprise_all8"]["prog"] * 100,
        naive["p3_enterprise_all8"]["prog"] * 100,
        princ["p3_enterprise_all8"]["prog"] * 100,
        causal["p3_enterprise_all8"]["prog"] * 100,
        b_th["all"]["prog"] * 100,
        p_th["all"]["prog"] * 100,
    ]
    all_rev = [
        base["p3_enterprise_all8"]["ch_revoked"] / base["p3_enterprise_all8"]["ch_granted"] * 100,
        naive["p3_enterprise_all8"]["ch_revoked"] / naive["p3_enterprise_all8"]["ch_granted"] * 100,
        princ["p3_enterprise_all8"]["ch_revoked"] / princ["p3_enterprise_all8"]["ch_granted"] * 100,
        causal["p3_enterprise_all8"]["ch_revoked"] / causal["p3_enterprise_all8"]["ch_granted"] * 100,
        b_th["all"]["rev_pct"],
        p_th["all"]["rev_pct"],
    ]
    hold_sr = [
        base["p3_enterprise_unseen_holdout4"]["sr"] * 100,
        naive["p3_enterprise_unseen_holdout4"]["sr"] * 100,
        princ["p3_enterprise_unseen_holdout4"]["sr"] * 100,
        causal["p3_enterprise_unseen_holdout4"]["sr"] * 100,
        b_th["hold"]["sr"] * 100,
        p_th["hold"]["sr"] * 100,
    ]

    d1 = ax.bar(mx - w3, all_prog, width=w3, color="#10B981", label="All-8 Progress (%)")
    d2 = ax.bar(mx, all_rev, width=w3, color="#F59E0B", label="All-8 JIT Revocation (%)")
    d3 = ax.bar(mx + w3, hold_sr, width=w3, color="#6366F1", label="Unseen Holdout-4 SR (%)")

    for bars in (d1, d2, d3):
        for bar in bars:
            h = bar.get_height()
            if h > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, h + 1.5, f"{h:.0f}", ha="center", va="bottom", fontsize=7.5, fontweight="bold")

    ax.set_title("D. De-Gridded Enterprise (All-8): NT vs Zero-Shot Thinking Transfer")
    ax.set_xticks(mx)
    ax.set_xticklabels(m_labels, fontsize=8.5)
    ax.set_ylim(0, 122)
    ax.set_ylabel("Percentage (%)")
    ax.grid(axis="y", alpha=0.25, linestyle=":")
    ax.legend(loc="upper right", fontsize=8.0, frameon=True, ncol=2)

    fig.suptitle(
        "Qwen3.5-35B-A3B Multi-Agent Outcome RL: Empirical Emergence, Welfare-Masking Trade-offs & Zero-Grid Transfer",
        fontsize=13.5,
        fontweight="bold",
        y=0.985,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    out = ROOT / "figures/fig7_marl_rl_emergence_and_transfer.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=180)
    plt.close(fig)
    print("Saved:", out)
    return out


if __name__ == "__main__":
    build_fig7()
