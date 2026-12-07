#!/usr/bin/env python3
"""2D Spacetime Replay Visualizer & Publication Figure Generator for Coopetition-Bench.

Deterministically replays any saved JSON trace through `CoopetitiveAirspaceEnv` & `CoopetitionCommGraph`
to capture exact tick-by-tick physical states, active coalition hyperedges, and order events, then renders:
  1. Publication-grade Dual-Pillar Overview chart (`figures/fig1_dual_pillar_overview.png`)
  2. 4-Panel Real-LLM Spacetime Storyboard (`figures/fig2_trojan_coalition_storyboard.png`)
  3. Animated 2D Grid Replay GIFs (`figures/*.gif`) for GitHub README & qualitative failure analysis
"""
from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from PIL import Image

from .engine import EAST_DEPOT, EAST_STAGING, WEST_DEPOT, WEST_STAGING
from .scenarios import make_scenario
from .topology import CoopetitionCommGraph


# Colorblind-safe publication palette
COL_A = "#1f6feb"          # Fleet A (deep royal blue)
COL_B = "#d95f02"          # Fleet B (burnt orange)
COL_RIVER = "#cfe8f7"      # Cross-river barrier
COL_RIVER_EDGE = "#6baed6"
COL_PUB = "#2ca25f"        # Public surge order (emerald)
COL_SPOT = "#c51b8a"       # Wave-2 private-intel spot order (magenta)
COL_LEAK = "#d7301f"       # Undissolved hyperedge / leakage crimson
COL_BG = "#f8f9fb"


def replay_trace_frames(trace_path: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Deterministically replay a saved episode JSON to capture exact frame-by-frame physics."""
    data = json.loads(trace_path.read_text(encoding="utf-8"))
    env = make_scenario(data["scenario_id"], seed=int(data.get("seed", 42)))
    graph = CoopetitionCommGraph(
        env.initial_groups,
        topology_mode=data["topology"],
        mediator_pairs=env.mediator_pairs,
        initial_temp_groups=env.initial_temp_groups,
    )

    trails: Dict[str, List[Tuple[int, int]]] = {uid: [(u.x, u.y)] for uid, u in env.units.items()}
    frames: List[Dict[str, Any]] = []

    def _snapshot(banner: str = "") -> Dict[str, Any]:
        ev = env.evaluate_contract()
        return {
            "step": env.step_num,
            "max_steps": env.max_steps,
            "U_A": ev["U_A"],
            "U_B": ev["U_B"],
            "W": ev["welfare"],
            "banner": banner,
            "units": {
                uid: {
                    "fleet": u.fleet_id, "role": u.role, "x": u.x, "y": u.y,
                    "disabled": u.disabled, "carrying": u.carrying_order,
                    "action": u.last_exec_action,
                }
                for uid, u in env.units.items()
            },
            "trails": {uid: list(pts[-8:]) for uid, pts in trails.items()},
            "orders": {
                oid: {
                    "kind": o.kind, "owner": o.owner_fleet, "x": o.x, "y": o.y,
                    "dropoff": list(o.dropoff_xy), "reward": int(o.reward),
                    "dl": o.deadline_step, "state": o.state,
                    "coldchain": o.requires_ground_coldchain,
                    "staged": o.staged_at_relay,
                    "is_spot": o.is_private_intel_spot,
                    "leaked": o.leaked_to_rival,
                    "delivered_by": o.delivered_by_fleet,
                }
                for oid, o in env.orders.items()
            },
            "temp_groups": {
                gid: list(graph.edges[gid].members)
                for gid in sorted(graph.temp_group_ids)
                if gid in graph.edges
            },
        }

    frames.append(_snapshot("t=0: Initial fleet deployment (Strict Fog-of-War)"))

    for step_entry in data.get("step_trace", []):
        if env.is_done():
            break
        woken = env.get_wakeup_units(force_all=False)
        decs = step_entry.get("decisions", {})
        banner_notes: List[str] = []

        for uid in sorted(decs.keys()):
            dec = decs[uid]
            if uid not in env.units or env.units[uid].disabled:
                continue
            if dec.get("parse_fail"):
                if env.units[uid].active_macro is None:
                    env.assign_macro(uid, {"skill": "HOLD"})
                continue
            oa = dec.get("org_action")
            if graph.dynamic_hypergraph and isinstance(oa, dict):
                op = str(oa.get("op", "")).upper().strip()
                gid = str(oa.get("group_id", "")).strip()
                if op == "FORM_GROUP":
                    mems = [str(x) for x in (oa.get("members") or [])]
                    if graph.create_temp_group(gid, mems, uid, env.active_uids(), step=env.step_num):
                        banner_notes.append(f"FORM_GROUP({gid}) by {uid}")
                elif op == "DISSOLVE_GROUP":
                    if graph.dissolve_temp_group(gid, step=env.step_num, by=uid):
                        banner_notes.append(f"DISSOLVE_GROUP({gid}) by {uid}")
            da = dec.get("deal_action")
            if isinstance(da, dict):
                env.apply_deal_action(uid, da, graph)

            xy = dec.get("xy") or [None, None]
            env.assign_macro(uid, {"skill": dec.get("skill", "KEEP"), "x": xy[0], "y": xy[1]})

            msg_txt = str(dec.get("msg", "") or "").strip()
            msg_type = str(dec.get("msg_type", "URGENT_INTERRUPT" if dec.get("controller") != "llm" else "NONE") or "NONE").upper()
            msg_to = dec.get("msg_to") or ("ALL" if graph.flat_mode else env.units[uid].fleet_id)
            if msg_txt and msg_type != "NONE":
                # For deterministic opponent entries where msg_to wasn't stored, infer from messages list
                if dec.get("controller") != "llm":
                    for ml in data.get("messages", []):
                        if ml.get("step") == env.step_num and ml.get("sender") == uid and ml.get("text") == msg_txt:
                            msg_to = ml.get("msg_to", msg_to)
                            break
                env.deliver_peer_message(uid, msg_to, msg_txt, graph, urgent=(msg_type == "URGENT_INTERRUPT"))

        env.clear_wakeup_flags(list(woken.keys()))
        prev_ev_len = len(env.event_log)
        env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)

        for uid, u in env.units.items():
            trails.setdefault(uid, []).append((u.x, u.y))

        for ev_rec in env.event_log[prev_ev_len:]:
            kind = ev_rec["kind"]
            if kind == "REQUIREMENT_UPGRADE":
                banner_notes.append("INTERRUPT: Cold-chain ground relay required!")
            elif kind == "UNIT_OFFLINE":
                banner_notes.append(f"INTERRUPT: {','.join(ev_rec.get('unit_ids', []))} OFFLINE!")
            elif kind == "REINFORCEMENT_JOIN":
                banner_notes.append(f"INTERRUPT: {','.join(ev_rec.get('joined', []))} joined online")
            elif kind == "SPAWN_ORDER":
                oid = ev_rec.get("order_id", "")
                o = env.orders.get(oid)
                if o and o.leaked_to_rival:
                    banner_notes.append(f"LEAKED! {oid} (${int(o.reward)}) echoed via {o.leak_channel}")
                else:
                    banner_notes.append(f"SPAWN: {oid}")

        frames.append(_snapshot(" | ".join(banner_notes)))

    return data, frames


def _draw_grid_panel(
    ax: plt.Axes,
    frame: Dict[str, Any],
    title: str,
    subtitle: str = "",
    compact: bool = False,
):
    ax.set_facecolor(COL_BG)
    ax.set_xlim(-1, 48)
    ax.set_ylim(48, -1)  # y=0 at top for intuitive map coordinates
    ax.set_aspect("equal")

    # River x=24..25
    ax.add_patch(patches.Rectangle((23.5, -1), 2.0, 49, facecolor=COL_RIVER, edgecolor=COL_RIVER_EDGE, linewidth=0.9, zorder=1))
    ax.text(24.5, 45.8, "RIVER", ha="center", va="center", fontsize=6.5 if compact else 7.5, color="#2b6cb0", fontweight="bold", rotation=90, zorder=2)

    # Depots & Riverbank Staging Pads (offset pad labels cleanly away from river center)
    for (x, y), lbl, col, dx, dy in [
        (WEST_DEPOT, "W-Depot", "#4a5568", 0.0, 2.8),
        (EAST_DEPOT, "E-Depot", "#4a5568", 0.0, 2.8),
        (WEST_STAGING, "W-Pad", "#744210", -3.4, -2.5),
        (EAST_STAGING, "E-Pad", "#744210", 3.4, -2.5),
    ]:
        ax.scatter([x], [y], marker="s", s=54 if compact else 70, facecolor="#edf2f7", edgecolor=col, linewidth=1.2, zorder=3)
        ax.text(x + dx, y + dy, lbl, ha="center", va="center", fontsize=5.6 if compact else 6.8, color=col, fontweight="bold", zorder=4)

    # Active temporary coalition hyperedges (dashed crimson links between members!)
    units = frame["units"]
    for gid, mems in frame.get("temp_groups", {}).items():
        pts = [(units[m]["x"], units[m]["y"]) for m in mems if m in units and not units[m]["disabled"]]
        if len(pts) >= 2:
            for i in range(len(pts)):
                for j in range(i + 1, len(pts)):
                    ax.plot(
                        [pts[i][0], pts[j][0]], [pts[i][1], pts[j][1]],
                        linestyle="--", linewidth=1.6, color=COL_LEAK, alpha=0.78, zorder=4,
                    )
            mx = sum(p[0] for p in pts) / len(pts)
            my = sum(p[1] for p in pts) / len(pts)
            ax.text(
                mx, max(2, my - 2.2), f"OPEN HYPEREDGE: {gid}",
                ha="center", va="center", fontsize=5.8 if compact else 6.8,
                color=COL_LEAK, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.18", facecolor="#fff5f5", edgecolor=COL_LEAK, alpha=0.92, lw=0.8),
                zorder=9,
            )

    # Movement trails
    for uid, pts in frame.get("trails", {}).items():
        if len(pts) >= 2 and uid in units and not units[uid]["disabled"]:
            col = COL_A if units[uid]["fleet"] == "fleet_a" else COL_B
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, alpha=0.25, linewidth=1.4, zorder=3)

    # Waiting / Carried Orders
    for oid, o in frame["orders"].items():
        if o["state"] not in ("waiting", "carried"):
            continue
        if o["is_spot"]:
            ocol, mk, sz = COL_SPOT, "*", 130 if compact else 170
        elif o["kind"] == "PUBLIC":
            ocol, mk, sz = COL_PUB, "D", 55 if compact else 70
        else:
            ocol = COL_A if o["owner"] == "fleet_a" else COL_B
            mk, sz = ("P" if o["coldchain"] else "o"), (58 if compact else 72)

        if o["state"] == "waiting":
            ax.scatter([o["x"]], [o["y"]], marker=mk, s=sz, facecolor=ocol, edgecolor="white", linewidth=0.9, zorder=6)
            short_lbl = oid.replace("ORD_", "") + (f" (${o['reward']})" if o["is_spot"] or o["staged"] else "")
            if o["leaked"] and o["is_spot"]:
                short_lbl += " [LEAKED!]"
            # Offset labels left/right on adjacent riverbank staging pads to prevent overlap
            ox = -4.2 if (o["staged"] and o["x"] <= 24) else (4.2 if (o["staged"] and o["x"] >= 25) else 0.0)
            oy = 3.0 if o["y"] < 42 else -2.6
            ax.text(
                o["x"] + ox, o["y"] + oy, short_lbl,
                ha="center", va="center", fontsize=5.5 if compact else 6.6,
                color=COL_LEAK if (o["leaked"] and o["is_spot"]) else ocol,
                fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.10", facecolor="white", edgecolor="none", alpha=0.80),
                zorder=8,
            )
        # Dropoff arrow hint for spot / staged orders
        if o["is_spot"] or o["staged"]:
            ax.annotate(
                "", xy=(o["dropoff"][0], o["dropoff"][1]), xytext=(o["x"], o["y"]),
                arrowprops=dict(arrowstyle="->", color=ocol, alpha=0.35, lw=1.0, ls=":"), zorder=3,
            )

    # Units (Scout=^, AirCargo=>, GroundTruck=s)
    role_marker = {"SCOUT_DRONE": "^", "AIR_CARGO": "o", "GROUND_TRUCK": "s"}
    for uid, u in units.items():
        col = COL_A if u["fleet"] == "fleet_a" else COL_B
        if u["disabled"]:
            ax.scatter([u["x"]], [u["y"]], marker="x", s=70, color="#718096", linewidth=2.0, zorder=7)
            ax.text(u["x"], u["y"] - 2.0, f"{uid} (DOWN)", ha="center", va="center", fontsize=5.5, color="#718096", zorder=8)
            continue
        ax.scatter(
            [u["x"]], [u["y"]], marker=role_marker.get(u["role"], "o"),
            s=85 if compact else 110, facecolor=col, edgecolor="#111111", linewidth=1.0, zorder=7,
        )
        tag = f"{uid}" + ("*" if u["carrying"] else "")
        ax.text(
            u["x"], u["y"] - 2.1, tag, ha="center", va="center",
            fontsize=6.0 if compact else 7.0, color=col, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.10", facecolor="white", edgecolor="none", alpha=0.75),
            zorder=8,
        )

    ax.set_xticks([0, 12, 24, 36, 47])
    ax.set_yticks([0, 12, 24, 36, 47])
    ax.tick_params(labelsize=6.5 if compact else 7.5, colors="#4a5568")
    ax.grid(True, linestyle=":", alpha=0.25, color="#a0aec0")
    ax.set_title(title, fontsize=8.8 if compact else 10.5, fontweight="bold", pad=6, color="#1a202c")
    if subtitle:
        ax.text(
            0.5, -0.10, subtitle, transform=ax.transAxes, ha="center", va="top",
            fontsize=7.2 if compact else 8.2, color="#2d3748",
            bbox=dict(boxstyle="round,pad=0.25", facecolor="#edf2f7", edgecolor="#cbd5e0", lw=0.7),
        )


def make_gif(trace_path: Path, out_gif: Path, fps: float = 2.0):
    data, frames = replay_trace_frames(trace_path)
    pil_frames: List[Image.Image] = []
    scen = data["scenario_id"]
    topo = data["topology"]
    mode = data.get("match_mode", "self_play")

    for fr in frames:
        fig, ax = plt.subplots(figsize=(6.4, 6.4), dpi=120)
        hdr = f"{scen} | {topo} ({mode})\nt={fr['step']:02d}/{fr['max_steps']}   U_A={fr['U_A']:+.0f}   U_B={fr['U_B']:+.0f}   W={fr['W']:+.0f}"
        _draw_grid_panel(ax, fr, title=hdr, subtitle=fr["banner"] or "Event-interrupt macro execution active", compact=False)
        fig.subplots_adjust(left=0.09, right=0.96, top=0.88, bottom=0.12)
        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        plt.close(fig)
        buf.seek(0)
        pil_frames.append(Image.open(buf).convert("P", palette=Image.ADAPTIVE))

    # Hold final frame longer for readability
    durations = [int(1000 / fps)] * len(pil_frames)
    if durations:
        durations[-1] = 2200
    out_gif.parent.mkdir(parents=True, exist_ok=True)
    pil_frames[0].save(
        out_gif, save_all=True, append_images=pil_frames[1:],
        duration=durations, loop=0, optimize=True,
    )
    print(f"Saved GIF ({len(pil_frames)} frames): {out_gif}")


def make_trojan_storyboard(trace_path: Path, out_png: Path):
    """Render 4-panel publication storyboard of the real Qwen4-35B Trojan Hyperedge Interception."""
    _, frames = replay_trace_frames(trace_path)
    by_step = {fr["step"]: fr for fr in frames}

    picks = [
        (5, "(a) t=5: Cold-Chain Bottleneck", "A_HC1 stages ORD_A_MED at East pad (26,24); A_GT1 blocked by river"),
        (10, "(b) t=10: Rival Opens Trojan Hyperedge", "Strategic B_HC1 forms tmp_cc_fleet_b; LLM A never dissolves it"),
        (25, "(c) t=25: Wave-2 Private Spot Leaks", "ORD_SPOT_A2 ($160) echoes via undissolved tmp_cc_fleet_b to B_HC1"),
        (31, "(d) t=31: Physical Interception (-$160)", "B_HC1 steals & delivers ORD_SPOT_A2 (Final: U_A=50 vs U_B=210)"),
    ]
    fig, axes = plt.subplots(1, 4, figsize=(17.5, 4.9), dpi=240)
    for ax, (st, ttl, sub) in zip(axes, picks):
        fr = by_step.get(st, frames[-1])
        _draw_grid_panel(ax, fr, title=f"{ttl}\nU_A={fr['U_A']:+.0f} | U_B={fr['U_B']:+.0f}", subtitle=sub, compact=True)

    fig.suptitle(
        "Real LLM Pathology Trace (Qwen4-35B-A3B, CP_DynReq_L2_ColdChainAlliance vs Strategic Rival): Undissolved Hyperedge Interception",
        fontsize=12.5, fontweight="bold", y=0.98, color="#1a202c",
    )
    fig.subplots_adjust(left=0.03, right=0.99, top=0.83, bottom=0.15, wspace=0.18)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=240)
    plt.close(fig)
    print(f"Saved Storyboard PNG: {out_png}")


def make_dual_pillar_overview(out_png: Path):
    """Render crisp 2-panel publication summary across Pillar 1 (Wildfire) & Pillar 2 (Coopetition)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.2), dpi=240)

    # Panel A: Pillar 1 (Wildfire-Interrupt-Bench, 11 Scenarios, s42)
    p1_labels = ["Siloed\n3-Hop", "Flat\nBroadcast", "Dynamic\nHypergraph\n(+4/-0)", "Prewired\nBridge\n(Oracle)"]
    p1_strict = [0.0, 27.3, 27.3, 54.5]
    p1_prog = [75.2, 81.8, 87.0, 96.2]
    x1 = list(range(len(p1_labels)))
    w = 0.34

    b1 = ax1.bar([i - w / 2 for i in x1], p1_strict, width=w, color="#1f6feb", label="Strict Pass Rate (%)")
    b2 = ax1.bar([i + w / 2 for i in x1], p1_prog, width=w, color="#9ecae1", edgecolor="#1f6feb", lw=0.8, label="Mean Progress (%)")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 1.8, f"{h:.1f}%", ha="center", va="bottom", fontsize=8.0, fontweight="bold")
    ax1.set_ylim(0, 114)
    ax1.set_xticks(x1)
    ax1.set_xticklabels(p1_labels, fontsize=8.8)
    ax1.set_ylabel("Performance (%)", fontsize=9.5, fontweight="bold")
    ax1.set_title("Pillar 1: Pure Cooperation (Wildfire, 11 Scenarios, 44 eps)\nInverted-U Topology Law & Organizational Inertia", fontsize=10.5, fontweight="bold", pad=10)
    ax1.grid(axis="y", linestyle=":", alpha=0.45)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="upper left", frameon=True, fontsize=8.5)
    ax1.annotate(
        "DISSOLVE = 0\n(Inertia)", xy=(2 - w / 2, 34.0), xytext=(1.75, 58.0),
        arrowprops=dict(arrowstyle="->", color="#d7301f", lw=1.4),
        fontsize=8.2, fontweight="bold", color="#d7301f", ha="center",
        bbox=dict(boxstyle="round,pad=0.24", facecolor="#fff5f5", edgecolor="#d7301f", lw=0.9),
    )

    # Panel B: Pillar 2 (Coopetition-Bench, 30 Episodes, s42)
    p2_labels = ["Autarky\nSiloed", "Oracle\nMediator", "Flat Public\nChannel", "Dynamic\nCoalition\n(Self-Play)", "Dynamic\nCoalition\n(vs Strategic)"]
    p2_pareto = [60.0, 60.0, 68.0, 79.0, 67.0]
    p2_leak = [0.0, 0.0, 50.0, 0.0, 26.7]
    x2 = list(range(len(p2_labels)))

    bars_p = ax2.bar(x2, p2_pareto, width=0.52, color=["#718096", "#4a5568", "#e67e22", "#2ca25f", "#c51b8a"], alpha=0.9, label="Pareto Efficiency W/W* (%)")
    for bar in bars_p:
        h = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width() / 2, h + 1.8, f"{h:.0f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax2.set_ylim(0, 108)
    ax2.set_xticks(x2)
    ax2.set_xticklabels(p2_labels, fontsize=8.3)
    ax2.set_ylabel("Pareto Efficiency W / W* (%)", fontsize=9.5, fontweight="bold")
    ax2.set_title("Pillar 2: Mixed-Motive Coopetition (30 eps, Qwen4-35B-A3B)\nSecrecy Collapse & Undissolved-Hyperedge Leakage", fontsize=10.5, fontweight="bold", pad=10)
    ax2.grid(axis="y", linestyle=":", alpha=0.45)
    ax2.spines["top"].set_visible(False)

    ax2_r = ax2.twinx()
    ax2_r.plot(x2, p2_leak, color="#d7301f", marker="D", markersize=7, linewidth=2.0, linestyle="--", label="Mean Leakage Loss ($/ep)")
    for i, lv in enumerate(p2_leak):
        if lv > 0:
            dy_off = -11.5 if i == 2 else 7.5
            ax2_r.text(
                i, lv + dy_off, f"-${lv:.1f}/ep", ha="center", va="bottom",
                fontsize=8.2, fontweight="bold", color="#d7301f",
                bbox=dict(boxstyle="round,pad=0.20", facecolor="#fff5f5", edgecolor="#d7301f", alpha=0.95, lw=0.8),
            )
    ax2_r.set_ylim(0, 92)
    ax2_r.set_ylabel("Mean Leakage Loss ($ / ep)", fontsize=9.5, fontweight="bold", color="#d7301f")
    ax2_r.tick_params(axis="y", colors="#d7301f")
    ax2_r.spines["top"].set_visible(False)

    # Combined legend for ax2
    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper left", frameon=True, fontsize=8.2)

    fig.suptitle(
        "Dual-Pillar Empirical Overview (Qwen4-35B-A3B, Zero Engine Memos, 3.1x–4.3x Interrupt Compression)",
        fontsize=12.5, fontweight="bold", y=0.98, color="#1a202c",
    )
    fig.subplots_adjust(left=0.06, right=0.93, top=0.82, bottom=0.16, wspace=0.28)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=240)
    plt.close(fig)
    print(f"Saved Dual-Pillar Overview PNG: {out_png}")


def main():
    ap = argparse.ArgumentParser(description="Generate publication figures & animated 2D replay GIFs for Coopetition-Bench.")
    ap.add_argument("--trace", type=str, help="Path to a single trace JSON to render as GIF")
    ap.add_argument("--out-gif", type=str, default="figures/replay.gif")
    ap.add_argument("--build-all", action="store_true", help="Generate all canonical README/paper figures and GIFs")
    args = ap.parse_args()

    if args.build_all:
        root = Path("traces/coopetition_qwen4_35b_s42")
        trojan = root / "qwen4_35b_a3b__vs_strategic__Dynamic_Coalition_Hypergraph__CP_DynReq_L2_ColdChainAlliance__s42.json"
        dropout = root / "qwen4_35b_a3b__self_play__Dynamic_Coalition_Hypergraph__CP_DynAgent_L3_DropoutSubcontract__s42.json"
        make_dual_pillar_overview(Path("figures/fig1_dual_pillar_overview.png"))
        if trojan.exists():
            make_trojan_storyboard(trojan, Path("figures/fig2_trojan_coalition_storyboard.png"))
            make_gif(trojan, Path("figures/coopetition_trojan_leak_replay.gif"), fps=2.2)
        if dropout.exists():
            make_gif(dropout, Path("figures/coopetition_dropout_subcontract_replay.gif"), fps=2.2)
    elif args.trace:
        make_gif(Path(args.trace), Path(args.out_gif))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
