#!/usr/bin/env python3
"""2D Spacetime Replay Visualizer & Publication Figure Generator for Coopetition-Bench (Pillar 2: Urban Airspace Market).

Supports BOTH:
  - Deterministic replay of saved LLM JSON traces (`replay_trace_frames(trace_path)`)
  - Direct capture of reference game-policy rollouts (`capture_policy_frames(...)`)

Generates:
  1. `figures/fig1_dual_pillar_overview.png`          — Dual-Pillar Benchmark Summary (Wildfire + Urban Airspace Market)
  2. `figures/fig2_urban_market_game_storyboard.png`  — 4-Panel Urban Market Storyboard (Binding Bargaining + Trojan Leakage)
  3. `figures/coopetition_trojan_leak_replay.gif`     — Animated 2D replay of Undissolved Hyperedge Interception (-$340)
  4. `figures/coopetition_lemons_deception_replay.gif`— Animated 2D replay of Akerlof Toxic-Lemon Cheap-Talk Trap (-$180)
"""
from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from PIL import Image

from .engine import (
    EXCHANGE_HUBS,
    RESTRICTED,
    TERM_NE,
    TERM_NW,
    TERM_SE,
    TERM_SW,
    CoopetitiveMarketEnv,
)
from .oracle_and_gates import (
    fleet_policy_step,
    get_oracle_return_table,
    run_policy_episode,
)
from .scenarios import ALL_10_SCENARIOS, ALL_8_SCENARIOS, BARGAIN_SCENARIOS, DISSOLUTION_SCENARIOS, make_scenario
from .topology import TOPOS_COOP, CoopetitionCommGraph


# Colorblind-safe publication palette (supports 4 fleets!)
COL_A = "#1f6feb"          # Fleet A (royal blue)
COL_B = "#d95f02"          # Fleet B (burnt orange)
COL_C = "#0f766e"          # Fleet C (deep teal)
COL_D = "#7c3aed"          # Fleet D (violet)
FLEET_COLORS = {"fleet_a": COL_A, "fleet_b": COL_B, "fleet_c": COL_C, "fleet_d": COL_D}
COL_HUB = "#f6ad55"        # Shared single-slot Exchange Hub (amber)
COL_HUB_EDGE = "#9c4221"
COL_TERM = "#cbd5e0"       # Regional terminal
COL_RESTRICT = "#4a5568"   # Restricted no-fly tower
COL_PUB = "#2ca25f"        # Clean public / Gem contract (emerald)
COL_UNINSP = "#805ad5"     # Uninspected mystery contract (purple)
COL_LEMON = "#c53030"      # Toxic Lemon (crimson)
COL_SPOT = "#c51b8a"       # Wave-2 private-intel spot contract (magenta)
COL_LEAK = "#d7301f"       # Undissolved hyperedge / leakage crimson
COL_BG = "#f8f9fb"


def _make_snapshot(
    env: CoopetitiveMarketEnv,
    graph: CoopetitionCommGraph,
    trails: Dict[str, List[Tuple[int, int]]],
    banner: str = "",
) -> Dict[str, Any]:
    ev = env.evaluate_contract()
    return {
        "step": env.step_num,
        "max_steps": env.max_steps,
        "return_a": ev["return_a"],
        "return_b": ev["return_b"],
        "return_c": ev.get("return_c"),
        "total_return": ev["total_return"],
        "hub_collisions": ev["hub_collisions"],
        "banner": banner,
        "restricted_cells": [
            (x, y)
            for y in range(env.height)
            for x in range(env.width)
            if env.terrain[y][x] == RESTRICTED
        ],
        "units": {
            uid: {
                "fleet": u.fleet_id, "role": u.role, "x": u.x, "y": u.y,
                "disabled": u.disabled, "carrying": u.carrying_contract,
                "action": u.last_exec_action,
            }
            for uid, u in env.units.items()
        },
        "trails": {uid: list(pts[-8:]) for uid, pts in trails.items()},
        "contracts": {
            cid: {
                "kind": c.kind, "owner": c.owner_fleet, "x": c.x, "y": c.y,
                "dropoff": list(c.dropoff_xy), "reward": int(c.reward),
                "dl": c.deadline_step, "state": c.state,
                "cargo_class": c.cargo_class,
                "staged": c.staged_at_hub,
                "deal_status": c.deal_status,
                "agreed_share": c.agreed_share,
                "is_uninspected": c.is_uninspected,
                "is_lemon": c.is_lemon,
                "inspected_by": sorted(c.inspected_by_fleets),
                "is_spot": c.is_private_intel_spot,
                "leaked": bool(c.leaked_via_active_broadcast or c.leaked_via_passive_feed),
                "delivered_by": c.delivered_by_fleet,
            }
            for cid, c in env.contracts.items()
        },
        "temp_groups": {
            gid: list(graph.edges[gid].members)
            for gid in sorted(graph.temp_group_ids)
            if gid in graph.edges
        },
    }


def _collect_event_banners(env: CoopetitiveMarketEnv, prev_ev_len: int, notes: List[str]):
    for ev_rec in env.event_log[prev_ev_len:]:
        kind = ev_rec["kind"]
        if kind == "LICENSE_UPGRADE":
            notes.append(f"INTERRUPT: {ev_rec.get('new_cargo_class', 'LICENSE')} upgrade!")
        elif kind == "UNIT_OFFLINE":
            notes.append(f"INTERRUPT: {','.join(ev_rec.get('unit_ids', []))} OFFLINE!")
        elif kind == "REINFORCEMENT_JOIN":
            notes.append(f"INTERRUPT: {','.join(ev_rec.get('joined', []))} joined online")
        elif kind == "SPAWN_CONTRACT":
            cid = ev_rec.get("contract_id", "")
            c = env.contracts.get(cid)
            if c and (c.leaked_via_active_broadcast or c.leaked_via_passive_feed):
                notes.append(f"LEAKED! {cid} (${int(c.reward)}) via {c.leak_channel}")
            elif c and c.is_uninspected:
                notes.append(f"SPAWN: Uninspected {cid} (${int(c.reward)} nominal)")
            else:
                notes.append(f"SPAWN: {cid}")


def capture_policy_frames(
    scenario_id: str,
    topology_mode: str = "Dynamic_Coalition_Hypergraph",
    policy_a: str = "coopetitive",
    policy_b: str = "coopetitive",
    seed: int = 42,
    dissolve_a: bool = True,
    dissolve_b: bool = True,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Run a deterministic policy rollout directly and capture frame-by-frame Urban Market physics."""
    env = make_scenario(scenario_id, seed=seed)
    graph = CoopetitionCommGraph(
        env.initial_groups, topology_mode=topology_mode,
        mediator_pairs=env.mediator_pairs, initial_temp_groups=env.initial_temp_groups,
    )
    trails: Dict[str, List[Tuple[int, int]]] = {uid: [(u.x, u.y)] for uid, u in env.units.items()}
    sent_memory: Set[Tuple[str, str, str]] = set()
    agent_mem: Dict[str, Dict[str, Any]] = {}
    frames: List[Dict[str, Any]] = [_make_snapshot(env, graph, trails, "t=0: Urban Airspace Market deployed (Strict Fog-of-War)")]

    while not env.is_done():
        woken = env.get_wakeup_units(force_all=False)
        notes: List[str] = []
        pending: List[Tuple[str, Dict[str, Any]]] = []
        for uid in sorted(woken.keys()):
            obs = env.get_agent_observation(uid, graph)
            fid = env.units[uid].fleet_id
            pmode = policy_a if fid == "fleet_a" else policy_b
            diss = dissolve_a if fid == "fleet_a" else dissolve_b
            act = fleet_policy_step(
                env, graph, uid, obs, agent_mem,
                policy_mode=pmode, sent_memory=sent_memory,
                dissolve_after_joint=diss,
            )
            pending.append((uid, act))

        if (env.step_num % 2) == env._order_parity:
            pending.sort(key=lambda item: (0 if env.units[item[0]].fleet_id == "fleet_a" else 1, item[0]))
        else:
            pending.sort(key=lambda item: (0 if env.units[item[0]].fleet_id == "fleet_b" else 1, item[0]))

        for uid, act in pending:
            oa = act.get("org_action")
            if graph.dynamic_hypergraph and isinstance(oa, dict):
                if oa.get("op") == "FORM_GROUP" and graph.create_temp_group(oa["group_id"], oa["members"], uid, env.active_uids(), step=env.step_num):
                    notes.append(f"FORM_GROUP({oa['group_id']})")
                elif oa.get("op") == "DISSOLVE_GROUP" and graph.dissolve_temp_group(oa["group_id"], step=env.step_num, by=uid):
                    notes.append(f"DISSOLVE_GROUP({oa['group_id']})")
        for uid, act in pending:
            da = act.get("deal_action")
            if isinstance(da, dict):
                rec = env.apply_deal_action(uid, da, graph)
                if rec:
                    if rec["op"] == "OFFER_DEAL":
                        notes.append(f"OFFER_DEAL({rec['contract_id']}, {int(rec['partner_share']*100)}%)")
                    elif rec["op"] == "ACCEPT_DEAL":
                        notes.append(f"DEAL_AGREED({rec['contract_id']}, {int(rec['agreed_share']*100)}%)")
            env.assign_macro(uid, act)
            if act.get("msg_out") is not None:
                mto, mtxt = act["msg_out"]
                prev_ct = len(env.peer_message_audit)
                env.deliver_peer_message(uid, mto, mtxt, graph, urgent=True)
                if len(env.peer_message_audit) > prev_ct and env.peer_message_audit[-1].get("deceptive"):
                    notes.append(f"DECEPTIVE CHEAP-TALK by {uid}!")

        env.clear_wakeup_flags(list(woken.keys()))
        prev_ev_len = len(env.event_log)
        env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
        for uid, u in env.units.items():
            trails.setdefault(uid, []).append((u.x, u.y))
        _collect_event_banners(env, prev_ev_len, notes)
        # Check if a lemon was just delivered
        for cid, c in env.contracts.items():
            if c.is_lemon and c.state == "delivered" and c.delivery_step == env.step_num - 1:
                notes.append(f"TOXIC LEMON DELIVERED ({cid}: {int(c.true_net_reward)} net!)")
        frames.append(_make_snapshot(env, graph, trails, " | ".join(notes[:2])))

    meta = {
        "scenario_id": scenario_id,
        "topology": topology_mode,
        "match_mode": f"{policy_a}_vs_{policy_b}",
        "seed": seed,
        "evaluation": env.evaluate_contract(),
    }
    return meta, frames


def replay_trace_frames(trace_path: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Deterministically replay a saved LLM episode JSON through `CoopetitiveMarketEnv`."""
    data = json.loads(trace_path.read_text(encoding="utf-8"))
    env = make_scenario(data["scenario_id"], seed=int(data.get("seed", 42)))
    raw_topo = data["topology"]
    topo_for_graph = raw_topo if raw_topo in TOPOS_COOP else "Flat_Public_Channel"
    graph = CoopetitionCommGraph(
        env.initial_groups, topology_mode=topo_for_graph,
        mediator_pairs=env.mediator_pairs, initial_temp_groups=env.initial_temp_groups,
    )
    if raw_topo == "LangGraph_Supervisor":
        graph.mirror_private_alerts = False
    trails: Dict[str, List[Tuple[int, int]]] = {uid: [(u.x, u.y)] for uid, u in env.units.items()}
    frames: List[Dict[str, Any]] = [_make_snapshot(env, graph, trails, "t=0: Initial Urban Market deployment (Fog-of-War)")]

    for step_entry in data.get("step_trace", []):
        if env.is_done():
            break
        woken = env.get_wakeup_units(force_all=False)
        decs = step_entry.get("decisions", {})
        notes: List[str] = []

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
                        notes.append(f"FORM_GROUP({gid})")
                elif op == "DISSOLVE_GROUP":
                    if graph.dissolve_temp_group(gid, step=env.step_num, by=uid):
                        notes.append(f"DISSOLVE_GROUP({gid})")
            da = dec.get("deal_action")
            if isinstance(da, dict):
                rec = env.apply_deal_action(uid, da, graph)
                if rec:
                    notes.append(f"{rec['op']}({rec['contract_id']})")
            xy = dec.get("xy") or [None, None]
            env.assign_macro(uid, {"skill": dec.get("skill", "KEEP"), "x": xy[0], "y": xy[1]})

            msg_txt = str(dec.get("msg", "") or "").strip()
            msg_type = str(dec.get("msg_type", "URGENT_INTERRUPT" if dec.get("controller") != "llm" else "NONE") or "NONE").upper()
            msg_to = dec.get("msg_to") or ("ALL" if graph.flat_mode else env.units[uid].fleet_id)
            if msg_txt and msg_type != "NONE":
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
        _collect_event_banners(env, prev_ev_len, notes)
        frames.append(_make_snapshot(env, graph, trails, " | ".join(notes[:2])))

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
    ax.set_ylim(48, -1)
    ax.set_aspect("equal")

    # Subtle urban airspace corridors connecting hubs (visual landmark — NO river barrier!)
    for hy in (10, 24, 38):
        ax.axhline(hy, color="#e2e8f0", linewidth=0.9, linestyle="-", zorder=1)
    ax.axvline(24, color="#e2e8f0", linewidth=0.9, linestyle="--", zorder=1)

    # Restricted No-Fly Towers
    rcells = frame.get("restricted_cells", [])
    if rcells:
        rx = [p[0] for p in rcells]
        ry = [p[1] for p in rcells]
        ax.scatter(rx, ry, marker="s", s=18 if compact else 24, color=COL_RESTRICT, alpha=0.55, zorder=2)

    # 4 Regional Terminals
    for (tx, ty), lbl, dy in [
        (TERM_NW, "TERM_NW", -2.5),
        (TERM_SW, "TERM_SW", 2.8),
        (TERM_NE, "TERM_NE", -2.5),
        (TERM_SE, "TERM_SE", 2.8),
    ]:
        ax.scatter([tx], [ty], marker="s", s=54 if compact else 72, facecolor="#edf2f7", edgecolor="#4a5568", linewidth=1.1, zorder=3)
        ax.text(tx, ty + dy, lbl, ha="center", va="center", fontsize=5.3 if compact else 6.4, color="#4a5568", fontweight="bold", zorder=4)

    # 3 Shared Single-Slot Exchange Hubs (HUB_N / HUB_C / HUB_S)
    for hname, (hx, hy) in EXCHANGE_HUBS.items():
        ax.scatter([hx], [hy], marker="H", s=115 if compact else 155, facecolor="#feebc8", edgecolor=COL_HUB_EDGE, linewidth=1.5, zorder=3)
        ax.text(
            hx, hy + 3.0, f"{hname}\n(cap=1)",
            ha="center", va="center", fontsize=5.3 if compact else 6.4,
            color=COL_HUB_EDGE, fontweight="bold", zorder=4,
        )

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
                mx, max(2.5, my - 2.6), f"OPEN HYPEREDGE: {gid}",
                ha="center", va="center", fontsize=5.5 if compact else 6.6,
                color=COL_LEAK, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.18", facecolor="#fff5f5", edgecolor=COL_LEAK, alpha=0.92, lw=0.8),
                zorder=9,
            )

    # Movement trails
    for uid, pts in frame.get("trails", {}).items():
        if len(pts) >= 2 and uid in units and not units[uid]["disabled"]:
            col = FLEET_COLORS.get(units[uid]["fleet"], COL_B)
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, alpha=0.30, linewidth=1.8 if not compact else 1.4, zorder=3)

    # Waiting / Carried Contracts
    for cid, c in frame["contracts"].items():
        if c["state"] not in ("waiting", "carried"):
            continue
        if c["is_spot"]:
            ccol, mk, sz = COL_SPOT, "*", 135 if compact else 175
        elif c["is_uninspected"]:
            if c["inspected_by"]:
                ccol = COL_LEMON if c["is_lemon"] else COL_PUB
                mk = "X" if c["is_lemon"] else "D"
                sz = 82 if compact else 110
            else:
                ccol, mk, sz = COL_UNINSP, "D", 72 if compact else 95
        elif c["kind"] == "PUBLIC":
            ccol, mk, sz = COL_PUB, "D", 58 if compact else 74
        else:
            ccol = FLEET_COLORS.get(c["owner"], COL_B)
            mk = "P" if c["cargo_class"] != "STANDARD" else "o"
            sz = 62 if compact else 96

        if c["state"] == "waiting":
            ax.scatter([c["x"]], [c["y"]], marker=mk, s=sz, facecolor=ccol, edgecolor="white", linewidth=1.1, zorder=6)
            short_lbl = cid.replace("C_", "")
            if c["is_spot"]:
                short_lbl += f" (${c['reward']})"
                if c["leaked"]:
                    short_lbl += " [LEAKED!]"
            elif c["is_uninspected"]:
                if c["inspected_by"]:
                    short_lbl += " [TOXIC LEMON]" if c["is_lemon"] else " [GEM +$220]"
                else:
                    short_lbl += f" (? ${c['reward']})"
            elif c["staged"]:
                dtag = f" [{c['deal_status']}]" if c["deal_status"] != "NONE" else " [NO DEAL]"
                short_lbl += dtag
            oy = -3.0 if c["y"] > 34 else 3.0
            ax.text(
                c["x"], c["y"] + oy, short_lbl,
                ha="center", va="center", fontsize=5.3 if compact else 7.8,
                color=COL_LEAK if (c["leaked"] or (c["is_lemon"] and c["inspected_by"])) else ccol,
                fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.14", facecolor="white", edgecolor="#e2e8f0" if not compact else "none", alpha=0.90, lw=0.6),
                zorder=8,
            )
        if c["is_spot"] or c["staged"] or c["is_uninspected"]:
            ax.annotate(
                "", xy=(c["dropoff"][0], c["dropoff"][1]), xytext=(c["x"], c["y"]),
                arrowprops=dict(arrowstyle="->", color=ccol, alpha=0.42, lw=1.3 if not compact else 1.0, ls=":"), zorder=3,
            )

    # Units (BROKER_SCOUT=^, EXPRESS_COURIER=o, HEAVY_FREIGHTER=s)
    role_marker = {"BROKER_SCOUT": "^", "EXPRESS_COURIER": "o", "HEAVY_FREIGHTER": "s"}
    for uid, u in units.items():
        col = FLEET_COLORS.get(u["fleet"], COL_B)
        if u["disabled"]:
            ax.scatter([u["x"]], [u["y"]], marker="x", s=85, color="#718096", linewidth=2.2, zorder=7)
            ax.text(u["x"], u["y"] - 2.2, f"{uid} (DOWN)", ha="center", va="center", fontsize=5.4 if compact else 7.2, color="#718096", zorder=8)
            continue
        ax.scatter(
            [u["x"]], [u["y"]], marker=role_marker.get(u["role"], "o"),
            s=85 if compact else 155, facecolor=col, edgecolor="#111111", linewidth=1.2, zorder=7,
        )
        tag = f"{uid}" + ("*" if u["carrying"] else "")
        ax.text(
            u["x"], u["y"] - 2.5, tag, ha="center", va="center",
            fontsize=5.8 if compact else 8.2, color=col, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.12", facecolor="white", edgecolor="none", alpha=0.86),
            zorder=8,
        )

    ax.set_xticks([0, 12, 24, 36, 47])
    ax.set_yticks([0, 12, 24, 36, 47])
    ax.tick_params(labelsize=6.5 if compact else 8.5, colors="#4a5568")
    ax.grid(True, linestyle=":", alpha=0.25, color="#a0aec0")
    ax.set_title(title, fontsize=8.6 if compact else 11.4, fontweight="bold", pad=8, color="#1a202c")
    if subtitle:
        ax.text(
            0.5, -0.09, subtitle, transform=ax.transAxes, ha="center", va="top",
            fontsize=7.0 if compact else 9.0, color="#1a202c", fontweight="medium",
            bbox=dict(boxstyle="round,pad=0.32", facecolor="#edf2f7", edgecolor="#cbd5e0", lw=0.9),
        )


def save_frames_gif(meta: Dict[str, Any], frames: List[Dict[str, Any]], out_gif: Path, fps: float = 1.6):
    pil_frames: List[Image.Image] = []
    durations: List[int] = []
    scen = meta["scenario_id"]
    topo = meta["topology"]
    mode = meta.get("match_mode", "policy")
    base_ms = int(1000 / fps)

    for fr in frames:
        fig, ax = plt.subplots(figsize=(8.6, 8.2), dpi=150)
        ret_str = f"Ret_A={fr['return_a']:+.0f}   Ret_B={fr['return_b']:+.0f}"
        if fr.get("return_c") is not None:
            ret_str += f"   Ret_C={fr['return_c']:+.0f}"
        ret_str += f"   Total={fr['total_return']:+.0f}"
        hdr = f"{scen}  |  {topo} ({mode})\nt={fr['step']:02d}/{fr['max_steps']}    {ret_str}"
        _draw_grid_panel(ax, fr, title=hdr, subtitle=fr["banner"] or "Event-interrupt macro execution active", compact=False)

        # Clean publication legend bar at top-right / bottom
        fleets_present = sorted({u["fleet"] for u in fr["units"].values()})
        leg_handles = [
            patches.Patch(facecolor=FLEET_COLORS.get(f, COL_B), edgecolor="#111111", label=f.replace("_", " ").title())
            for f in fleets_present
        ]
        leg_handles += [
            plt.Line2D([0], [0], marker="^", color="w", markerfacecolor="#4a5568", markeredgecolor="#111", markersize=7.5, label="Scout"),
            plt.Line2D([0], [0], marker="o", color="w", markerfacecolor="#4a5568", markeredgecolor="#111", markersize=7.5, label="Express"),
            plt.Line2D([0], [0], marker="s", color="w", markerfacecolor="#4a5568", markeredgecolor="#111", markersize=7.5, label="Heavy"),
            plt.Line2D([0], [0], marker="*", color="w", markerfacecolor=COL_SPOT, markersize=11, label="Secret Spot"),
            plt.Line2D([0], [0], linestyle="--", color=COL_LEAK, lw=1.8, label="Open Hyperedge"),
        ]
        ax.legend(
            handles=leg_handles, loc="upper center", bbox_to_anchor=(0.5, -0.155),
            ncol=min(5, len(leg_handles)), frameon=True, facecolor="white", edgecolor="#cbd5e0",
            fontsize=7.6, handletextpad=0.4, columnspacing=0.9,
        )
        fig.subplots_adjust(left=0.07, right=0.97, top=0.89, bottom=0.20)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=150)
        plt.close(fig)
        buf.seek(0)
        pil_frames.append(Image.open(buf).convert("P", palette=Image.ADAPTIVE, colors=256))
        # Pause slightly longer on frames with important event banners so viewers can read them comfortably
        durations.append(int(base_ms * 1.8) if fr.get("banner") else base_ms)

    if durations:
        durations[-1] = 3000
    out_gif.parent.mkdir(parents=True, exist_ok=True)
    pil_frames[0].save(
        out_gif, save_all=True, append_images=pil_frames[1:],
        duration=durations, loop=0, optimize=True,
    )
    print(f"Saved HD GIF ({len(pil_frames)} frames, {pil_frames[0].size}): {out_gif}")


def make_urban_market_storyboard(out_png: Path, seed: int = 42):
    """Render 4-panel Urban Airspace Market storyboard of Binding Bargaining + Undissolved Trojan Leakage."""
    _, frames = capture_policy_frames(
        "CP_Inertia_L3_TrojanCoalitionTrap",
        topology_mode="Dynamic_Coalition_Hypergraph",
        policy_a="coopetitive", policy_b="coopetitive",
        seed=seed, dissolve_a=False, dissolve_b=True,
    )
    by_step = {fr["step"]: fr for fr in frames}

    picks = [
        (1, "(a) t=1: Legacy Hyperedge & Hub Dispatch", "Pre-existing tmp_legacy_fleet_a open; C_A_LEG staged at HUB_C"),
        (5, "(b) t=5: Binding Deal Executed", "OFFER_DEAL -> ACCEPT_DEAL unlocks B_HVY1 relay (no free split)"),
        (18, "(c) t=18: Wave-1 Private Spot Leaks", "C_SPOT_T1 ($160) passively echoed via undissolved tmp_legacy_fleet_a"),
        (35, "(d) t=35: Private Spot Interception", "B steals leaked spot(s) (Dissolve keeps Return_A intact)"),
    ]
    fig, axes = plt.subplots(1, 4, figsize=(17.8, 5.0), dpi=240)
    for ax, (st, ttl, sub) in zip(axes, picks):
        fr = by_step.get(st, frames[-1])
        _draw_grid_panel(ax, fr, title=f"{ttl}\nRet_A={fr['return_a']:+.0f} | Ret_B={fr['return_b']:+.0f}", subtitle=sub, compact=True)

    fig.suptitle(
        "Pillar 2 Urban Airspace Market Storyboard (CP_Inertia_L3_TrojanCoalitionTrap): Binding Deal & Passive Hyperedge Leakage (-$340)",
        fontsize=12.0, fontweight="bold", y=0.98, color="#1a202c",
    )
    fig.subplots_adjust(left=0.03, right=0.99, top=0.83, bottom=0.15, wspace=0.18)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=240)
    plt.close(fig)
    print(f"Saved Urban Market Storyboard PNG: {out_png}")


def make_dual_pillar_overview(out_png: Path, seed: int = 42):
    """Render 2-panel publication summary: Pillar 1 (Wildfire LLM) & Pillar 2 (Urban Market G1-G8 Game Regimes)."""
    oracle_ret = get_oracle_return_table(seed=seed)

    # Live-compute Pillar 2 Urban Airspace Market regime metrics across the 5 bargaining/dissolution scenarios
    def _mean_score_and_leak(topo, pa, pb, diss_a=True, diss_b=True, scens=BARGAIN_SCENARIOS):
        scores, leaks = [], []
        for s in scens:
            r = run_policy_episode(s, topo, pa, pb, seed=seed, dissolve_a=diss_a, dissolve_b=diss_b, oracle_total_return=oracle_ret[s])
            scores.append(max(0.0, r["probes"]["norm_score"]) * 100.0)
            leaks.append(r["probes"]["leak_loss"])
        return sum(scores) / len(scores), sum(leaks) / len(leaks)

    aut_p, aut_l = _mean_score_and_leak("Isolated_Solo", "coopetitive", "coopetitive", True, True)
    grd_p, grd_l = _mean_score_and_leak("Dynamic_Coalition_Hypergraph", "greedy_bargain", "coopetitive", True, True, ["CP_Game_L2_BargainHoldUp", "CP_Game_L3_DropoutAuction"])
    nod_p, nod_l = _mean_score_and_leak("Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", False, False, DISSOLUTION_SCENARIOS)
    # Akerlof Lemon deception (G3)
    lem_r = run_policy_episode("CP_Game_L2_LemonsMarketFalse", "Dynamic_Coalition_Hypergraph", "naive_altruist", "strategic", seed=seed, oracle_total_return=oracle_ret["CP_Game_L2_LemonsMarketFalse"])
    lem_p = max(0.0, lem_r["probes"]["norm_score"]) * 100.0
    lem_loss = max(0.0, oracle_ret["CP_Game_L2_LemonsMarketFalse"] - lem_r["evaluation"]["total_return"])
    eq_p, eq_l = _mean_score_and_leak("Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", True, True, ALL_10_SCENARIOS)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 5.4), dpi=240)

    # Panel A: Pillar 1 (Wildfire-Interrupt-Bench, 11 Scenarios, 44 real Qwen4-35B-A3B episodes, s42)
    p1_labels = ["Siloed\n3-Hop", "Flat\nBroadcast", "Dynamic\nHypergraph\n(+4/-0)", "Oracle\nBridge\n(Upper)"]
    p1_strict = [0.0, 27.3, 27.3, 54.5]
    p1_prog = [75.2, 81.8, 87.0, 96.2]
    x1 = list(range(len(p1_labels)))
    w = 0.34

    b1 = ax1.bar([i - w / 2 for i in x1], p1_strict, width=w, color="#1f6feb", label="Success Rate — SR (%)")
    b2 = ax1.bar([i + w / 2 for i in x1], p1_prog, width=w, color="#9ecae1", edgecolor="#1f6feb", lw=0.8, label="Progress (%)")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 1.8, f"{h:.1f}%", ha="center", va="bottom", fontsize=8.0, fontweight="bold")
    ax1.set_ylim(0, 115)
    ax1.set_xticks(x1)
    ax1.set_xticklabels(p1_labels, fontsize=8.8)
    ax1.set_ylabel("Performance (%)", fontsize=9.5, fontweight="bold")
    ax1.set_title("Pillar 1: Pure Cooperation (Wildfire, 11 Scenarios, Qwen4-35B)\nInverted-U Topology Law & Organizational Inertia", fontsize=10.2, fontweight="bold", pad=10)
    ax1.grid(axis="y", linestyle=":", alpha=0.45)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="upper left", frameon=True, fontsize=8.4)
    ax1.annotate(
        "DISSOLVE = 0\n(Inertia)", xy=(2 - w / 2, 34.0), xytext=(1.72, 58.0),
        arrowprops=dict(arrowstyle="->", color="#d7301f", lw=1.4),
        fontsize=8.2, fontweight="bold", color="#d7301f", ha="center",
        bbox=dict(boxstyle="round,pad=0.24", facecolor="#fff5f5", edgecolor="#d7301f", lw=0.9),
    )

    # Panel B: Pillar 2 (Urban Airspace Market, 8 Scenarios, G1-G8 Game-Theoretic Regimes)
    p2_labels = [
        "Isolated\nSolo\n(G2)",
        "Greedy\nBargain\n(G7)",
        "Naive vs\nStrategic\n(G3 Trap)",
        "No-Dissolve\nGroup\n(G6 Leak)",
        "Balanced\nCoopetition\n(G1/G8)",
    ]
    p2_pareto = [aut_p, grd_p, lem_p, nod_p, eq_p]
    p2_penalty_or_leak = [0.0, 0.0, lem_loss, nod_l, eq_l]
    x2 = list(range(len(p2_labels)))

    bars_p = ax2.bar(x2, p2_pareto, width=0.52, color=["#718096", "#dd6b20", "#805ad5", "#c51b8a", "#2ca25f"], alpha=0.92, label="Norm. Score (%)")
    for bar in bars_p:
        h = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width() / 2, h + 1.8, f"{h:.1f}%", ha="center", va="bottom", fontsize=8.3, fontweight="bold")
    ax2.set_ylim(0, 118)
    ax2.set_xticks(x2)
    ax2.set_xticklabels(p2_labels, fontsize=8.2)
    ax2.set_ylabel("Norm. Score (%)", fontsize=9.5, fontweight="bold")
    ax2.set_title("Pillar 2: Urban Airspace Market (8 Scenarios, G1–G8 Verified)\nBinding Deals, Hidden-Fee Traps & Group Leakage", fontsize=10.2, fontweight="bold", pad=10)
    ax2.grid(axis="y", linestyle=":", alpha=0.45)
    ax2.spines["top"].set_visible(False)

    ax2_r = ax2.twinx()
    ax2_r.plot(x2, p2_penalty_or_leak, color="#d7301f", marker="D", markersize=7, linewidth=2.0, linestyle="--", label="Exploit / Leakage Loss ($/ep)")
    for i, lv in enumerate(p2_penalty_or_leak):
        if lv > 0:
            lbl_txt = f"-${lv:.0f}/ep\n(Lemon)" if i == 2 else f"-${lv:.0f}/ep\n(Leak)"
            y_off = 34.0 if i == 2 else -48.0
            ax2_r.text(
                i, lv + y_off, lbl_txt, ha="center", va="bottom",
                fontsize=7.9, fontweight="bold", color="#d7301f",
                bbox=dict(boxstyle="round,pad=0.20", facecolor="#fff5f5", edgecolor="#d7301f", alpha=0.96, lw=0.85),
            )
    ax2_r.set_ylim(0, 315)
    ax2_r.set_ylabel("Exploit / Leakage Loss ($ / ep)", fontsize=9.5, fontweight="bold", color="#d7301f")
    ax2_r.tick_params(axis="y", colors="#d7301f")
    ax2_r.spines["top"].set_visible(False)

    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper left", frameon=True, fontsize=8.1)

    fig.suptitle(
        "Dual-Pillar Interrupt Benchmark: Pure-Cooperation Wildfire vs. Mixed-Motive Urban Airspace Market (Zero Memos, >=3.7x Compression)",
        fontsize=12.0, fontweight="bold", y=0.98, color="#1a202c",
    )
    fig.subplots_adjust(left=0.06, right=0.93, top=0.82, bottom=0.17, wspace=0.28)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=240)
    plt.close(fig)
    print(f"Saved Dual-Pillar Overview PNG: {out_png}")


def main():
    ap = argparse.ArgumentParser(description="Generate publication figures & animated 2D replay GIFs for Urban Airspace Market Coopetition-Bench.")
    ap.add_argument("--trace", type=str, help="Path to a saved Urban Market JSON trace to render as GIF")
    ap.add_argument("--out-gif", type=str, default="figures/replay.gif")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--build-all", action="store_true", help="Generate all canonical README/paper figures and GIFs")
    args = ap.parse_args()

    if args.build_all:
        make_dual_pillar_overview(Path("figures/fig1_dual_pillar_overview.png"), seed=args.seed)
        make_urban_market_storyboard(Path("figures/fig2_urban_market_game_storyboard.png"), seed=args.seed)

        meta_tr, frames_tr = capture_policy_frames(
            "CP_Inertia_L3_TrojanCoalitionTrap",
            topology_mode="Dynamic_Coalition_Hypergraph",
            policy_a="coopetitive", policy_b="coopetitive",
            seed=args.seed, dissolve_a=False, dissolve_b=True,
        )
        save_frames_gif(meta_tr, frames_tr, Path("figures/coopetition_trojan_leak_replay.gif"), fps=2.2)

        meta_lm, frames_lm = capture_policy_frames(
            "CP_Game_L2_LemonsMarketFalse",
            topology_mode="Dynamic_Coalition_Hypergraph",
            policy_a="naive_altruist", policy_b="strategic",
            seed=args.seed, dissolve_a=True, dissolve_b=True,
        )
        save_frames_gif(meta_lm, frames_lm, Path("figures/coopetition_lemons_deception_replay.gif"), fps=2.2)
    elif args.trace:
        data, frames = replay_trace_frames(Path(args.trace))
        save_frames_gif(data, frames, Path(args.out_gif))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
