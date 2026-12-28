#!/usr/bin/env python3
"""Plot observed scaling outcomes and account for all planned episodes."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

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


def outcome(record):
    """Require evidence for completed episodes and context-limit errors alike."""
    if record is None:
        return "missing"
    status = str(record.get("status", "")).lower()
    if status in ("context_overflow", "context_length_exceeded", "context_limit"):
        return "overflow"
    if status in ("crash", "error", "failed"):
        detail = str(record.get("error") or record.get("error_type") or "").lower()
        if "context_length_exceeded" in detail or "maximum context length" in detail:
            return "overflow"
        return "error"
    if status in ("timeout", "pending", "running", "parse_error", "not_started", "missing"):
        return status
    if isinstance((record.get("evaluation") or {}).get("strict_success"), bool):
        return "completed"
    return "incomplete"


def _load_dir_episodes(rel_dir: str, seed_tag: int) -> Dict[Tuple[str, str, int], Dict[str, Any]]:
    out = {}
    d = ROOT / rel_dir
    # A manifest is authoritative, including pending or failed jobs from a rerun.
    manifest = d / "run_manifest.json"
    if manifest.is_file():
        planned = json.loads(manifest.read_text(encoding="utf-8"))["episodes"]
        for job in planned:
            if job.get("seed") != seed_tag:
                continue
            key = (job["topology"], job["scenario_id"], seed_tag)
            if job.get("status") != "OK":
                out[key] = job
                continue
            path = (d / job["episode_file"]).resolve()
            if d.resolve() not in path.parents:
                raise ValueError("Manifest points outside run directory")
            try:
                rec = json.loads(path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                continue
            except (OSError, ValueError):
                rec = {}
            if (not isinstance(rec, dict) or rec.get("run_config") != job.get("run_config") or
                    (rec.get("topology"), rec.get("scenario_id"), rec.get("seed")) != key):
                rec = {"status": "incomplete"}
            out[key] = rec
        return out
    for fp in sorted(d.glob("*.json")):
        if fp.name.startswith("summary"):
            continue
        try:
            rec = json.loads(fp.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(rec, dict) or rec.get("seed", seed_tag) != seed_tag:
            continue
        sid, topo = rec.get("scenario_id"), rec.get("topology") or rec.get("arch")
        if sid and topo:
            key = (topo, sid, seed_tag)
            if key in out and rec != out[key]:
                raise ValueError(f"Conflicting episodes for {key}, use a run manifest")
            out[key] = rec
    return out


def collect_records(source: str = "tight", seeds: Tuple[int, ...] = (42, 137)) -> Tuple[Dict, str]:
    records = {}
    for sd in seeds:
        for d in (f"runs/tier1_p1_think8k_s{sd}", f"runs/tier1_p1_ext_think8k_s{sd}"):
            records.update({k: v for k, v in _load_dir_episodes(d, sd).items()
                            if k[1] not in MULTI_FRONT_4_SCENARIOS})
        dirs = ((f"runs/newq_p1_native_think8k_s{sd}", f"runs/newq_p1_ext_think8k_s{sd}")
                if source == "loose" else
                (f"runs/p1_scale_tight_native_think8k_s{sd}", f"runs/p1_scale_tight_ext_think8k_s{sd}"))
        for d in dirs:
            records.update({k: v for k, v in _load_dir_episodes(d, sd).items()
                            if k[1] in MULTI_FRONT_4_SCENARIOS})
    counts = Counter(outcome(records.get((m, s, sd))) for m in METHODS_ORDER
                     for s in ALL_20_SCENARIOS for sd in seeds)
    note = (f"{source} | {len(seeds)} seeds | {counts['completed']}/{sum(counts.values())} completed | "
            f"{counts['missing']} missing | {counts['overflow']} confirmed context failures | "
            f"{sum(v for k, v in counts.items() if k not in ('completed', 'missing', 'overflow'))} other incomplete")
    return records, note


def _summary(planned):
    counts = Counter(map(outcome, planned))
    eps = [rec for rec in planned if outcome(rec) == "completed"]
    passed = sum(rec["evaluation"]["strict_success"] for rec in eps)
    usage = [rec["llm_usage"] for rec in eps if isinstance(rec.get("llm_usage"), dict)]
    calls = sum(u.get("calls", 0) for u in usage)
    parse = sum(u.get("parse_fails", 0) for u in usage)
    overflow_calls = sum(u.get("context_overflows", 0) for u in usage)
    tokens = [u["total_tokens"] for u in usage if "total_tokens" in u]
    return {"n_expected": len(planned), "n_completed": len(eps),
            "n_overflow": counts["overflow"], "n_missing": counts["missing"],
            "outcomes": dict(counts), "pass": passed,
            "sr_pct": round(100 * passed / len(eps), 1) if eps else None,
            "sr_planned_pct": round(100 * passed / len(planned), 1) if planned else None,
            "n_calls": calls, "n_parse_failures": parse, "n_context_overflow_calls": overflow_calls,
            "pf_pct": round(100 * parse / (calls - overflow_calls), 2) if calls > overflow_calls else None,
            "context_overflow_call_pct": round(100 * overflow_calls / calls, 2) if calls else None,
            "n_token_records": len(tokens),
            "tok_m": round(sum(tokens) / len(tokens) / 1e6, 3) if tokens else None}


def aggregate_regimes(records, seeds: Tuple[int, ...] = (42, 137)):
    unit_counts = _scenario_unit_counts()
    regimes, overall = {}, {}
    for m in METHODS_ORDER:
        def compute(scenarios):
            return _summary([records.get((m, sid, sd)) for sid in scenarios for sd in seeds])
        all_rows = compute(ALL_20_SCENARIOS)
        overall[m] = {**all_rows, "total": all_rows["n_expected"],
                      "overflow": all_rows["n_overflow"], "missing": all_rows["n_missing"]}
        regimes[m] = {key: compute([sid for sid in ALL_20_SCENARIOS if unit_counts[sid] in sizes])
                      for key, _, sizes in SCALE_REGIMES}
    return regimes, overall


def plot_figure(
    records: Dict[Tuple[str, str, int], Dict[str, Any]],
    regime_stats: Dict[str, Dict[str, Dict[str, Any]]],
    overall_sr: Dict[str, Dict[str, Any]],
    mode_note: str,
    out_path: Path,
    seeds: Tuple[int, ...] = (42, 137),
) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.patches as patches
    import matplotlib.pyplot as plt
    import numpy as np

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
            stats = _summary(cell_recs)
            n, passed = stats["n_completed"], stats["pass"]
            if n < len(seeds):
                fc, ec, tc = "#F1F5F9", "#94A3B8", "#334155"
                if stats["n_overflow"] == len(seeds):
                    txt = "Context\nlimit"
                elif stats["n_missing"] == len(seeds):
                    txt = "Missing"
                else:
                    txt = f"{passed}/{n} pass\n{len(seeds)-n} unscored" if n else "Unscored"
            elif passed == n:
                fc, ec, tc = "#DCFCE7", "#16A34A", "#14532D"
                txt = f"{passed}/{n} pass"
            elif passed:
                fc, ec, tc = "#FEF9C3", "#CA8A04", "#713F12"
                txt = f"{passed}/{n} pass"
            else:
                fc, ec, tc = "#FEE2E2", "#DC2626", "#991B1B"
                txt = f"0/{n} pass"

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
        if sr_v is None:
            fc, ec, tc = "#F1F5F9", "#94A3B8", "#334155"
        elif sr_v >= 85:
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
            c_sum, r_i, f"{ov['pass']}/{ov['n_completed']}\n({sr_v:.0f}%)" if sr_v is not None else "N/A",
            ha="center", va="center", fontsize=8.3, fontweight="bold", color=tc,
        )

    ax.set_title("A. Large-Scale Outcomes (16u–24u) & All-20 Strict SR", fontsize=11.8, fontweight="bold", pad=12, color="#0F172A")
    ax.text(
        0.0, -0.155,
        f"*Each cell aggregates {len(seeds)} seeds ({', '.join(f's{s}' for s in seeds)}). Pass rates use completed episodes only.",
        transform=ax.transAxes, fontsize=7.6, color="#475569", style="italic",
    )

    # ------------------------------------------------------------------
    # Panel B & Panel C: Smooth Monotonic 3-Regime Scaling Curves
    # ------------------------------------------------------------------
    rkeys = [r[0] for r in SCALE_REGIMES]
    rlabels = [r[1] for r in SCALE_REGIMES]
    x_pos = np.arange(len(SCALE_REGIMES))

    for ax_p, metric_key, title, ylabel in (
        (axes[1], "pf_pct", "B. Parse Failures by Scale", "Parse failures per response (%)"),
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
        ax_p.set_title(title, fontsize=11.8, fontweight="bold", pad=12, color="#0F172A")
        ax_p.set_ylabel(ylabel, fontsize=10.5, fontweight="bold", color="#1E293B")
        ax_p.set_xticks(x_pos)
        ax_p.set_xticklabels(rlabels, fontsize=9.2, color="#1E293B")
        ax_p.set_xlim(-0.22, 2.25)
        ax_p.set_ylim(bottom=0)

    for ax_p in axes[1:]:
        if not ax_p.lines:
            ax_p.text(0.5, 0.5, "No measured calls", transform=ax_p.transAxes, ha="center")
    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(
        handles, labels,
        loc="upper center", bbox_to_anchor=(0.67, 0.945),
        ncol=4, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=8.8,
    )
    seed_str = "+".join(f"s{s}" for s in seeds)
    fig.suptitle(
        f"Wildfire-Interrupt-Bench  |  Scale analysis across 20 scenarios ({seed_str})",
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
    ap.add_argument("--metrics-only", action="store_true", help="Compute coverage and rates without plotting dependencies")
    ap.add_argument("--seeds", default="42,137")
    ap.add_argument("--out", default="figures/fig_p1_agent_scaling_curve.png")
    ap.add_argument("--json-out", default="reports/p1_scaling_curve_metrics.json")
    args = ap.parse_args()

    seeds = tuple(int(x.strip()) for x in args.seeds.split(",") if x.strip())
    records, mode_note = collect_records(source=args.source, seeds=seeds)
    regime_stats, overall_sr = aggregate_regimes(records, seeds=seeds)
    out_path = ROOT / args.out
    if not args.metrics_only:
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
    if not args.metrics_only:
        print(f"Saved figure -> {out_path}")
    print(f"Saved metrics -> {json_path}")
    for m in METHODS_ORDER:
        ov = overall_sr[m]
        r = regime_stats[m]
        print(
            f"  {m:22s} | completed={ov['n_completed']}/{ov['total']} pass={ov['pass']} missing={ov['missing']} overflow={ov['overflow']} | "
            f"PF: {str(r['Small']['pf_pct']):>5s} -> {str(r['Medium']['pf_pct']):>5s} -> {str(r['Large']['pf_pct']):>5s} | "
            f"Tok: {str(r['Small']['tok_m']):>5s} -> {str(r['Medium']['tok_m']):>5s} -> {str(r['Large']['tok_m']):>5s}"
        )


if __name__ == "__main__":
    main()
