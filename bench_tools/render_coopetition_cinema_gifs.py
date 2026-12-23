#!/usr/bin/env python3
"""Render Cinema-Grade Intuitive Animated Replay GIFs for Pillar 2 (Urban Airspace Coopetition).

Visual highlights:
  1. Persistent distinct high-contrast colors per temporary coalition hyperedge (e1, e2, ...)
     with shaded polygons / dashed ribbons + numbered pill badges + color-matched HUD
  2. Intuitive contract & commercial-secret color transitions:
       - Private High-Value Spot Secret (protected): glowing Emerald/Gold star ('私密单 [保密]')
       - Private Secret LEAKED: pulsing Crimson alarm halo ('机密外泄! 被截胡')
       - Uninspected Mystery Cargo: Purple '?' -> Crimson '毒丸单!' or Emerald '优质单' after Scout inspection
       - Cross-fleet Relay Cargo: Amber staging badge -> Green '已签约分润'
  3. Clean dedicated top callout strip (never overlaps map) + map focus ring + 1.4s-2.5s freeze pauses
  4. Compact horizontal legend below the map + Dark KPI / Hyperedge / Live Chinese Event Timeline HUD
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

VIZ_PKGS = "/home/gzy/.local/lib/viz_pkgs"
if VIZ_PKGS not in sys.path:
    sys.path.insert(0, VIZ_PKGS)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Circle, FancyBboxPatch, Polygon
import numpy as np
from PIL import Image

from coopetition_bench.engine import (
    EXCHANGE_HUBS,
    RESTRICTED,
    TERM_NE,
    TERM_NW,
    TERM_SE,
    TERM_SW,
)
from coopetition_bench.oracle_and_gates import fleet_policy_step
from coopetition_bench.scenarios import make_scenario
from coopetition_bench.topology import TOPOS_COOP, CoopetitionCommGraph

CJK_FONT_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
if Path(CJK_FONT_PATH).exists():
    font_manager.fontManager.addfont(CJK_FONT_PATH)
    CJK_NAME = font_manager.FontProperties(fname=CJK_FONT_PATH).get_name()
else:
    CJK_NAME = "DejaVu Sans"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": [CJK_NAME, "Noto Sans CJK SC", "DejaVu Sans"],
    "axes.unicode_minus": False,
    "text.parse_math": False,
})

# Distinct persistent high-contrast palette per coalition hyperedge
EDGE_PALETTE = [
    "#059669",  # Emerald
    "#2563EB",  # Royal Blue
    "#9333EA",  # Vivid Purple
    "#0891B2",  # Cyan-Teal
    "#DB2777",  # Magenta
    "#CA8A04",  # Deep Gold
    "#4F46E5",  # Indigo
    "#0D9488",  # Teal
    "#E11D48",  # Rose
    "#65A30D",  # Lime
]

FLEET_COLORS = {
    "fleet_a": "#1D4ED8",  # Fleet A (Self) - Royal Blue
    "fleet_b": "#EA580C",  # Fleet B - Burnt Orange
    "fleet_c": "#0F766E",  # Fleet C - Deep Teal
    "fleet_d": "#7C3AED",  # Fleet D - Violet
}
FLEET_ZH = {
    "fleet_a": "我方 A",
    "fleet_b": "对手 B",
    "fleet_c": "对手 C",
    "fleet_d": "对手 D",
}

ROLE_MARKER = {
    "BROKER_SCOUT": ("^", 105, "侦察/经纪机"),
    "EXPRESS_COURIER": ("o", 105, "速递轻机"),
    "HEAVY_FREIGHTER": ("s", 110, "重型货机"),
}


def _convex_hull_order(pts: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    if len(pts) <= 2:
        return pts
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    return sorted(pts, key=lambda p: np.arctan2(p[1] - cy, p[0] - cx))


def _render_frame(
    env,
    graph: CoopetitionCommGraph,
    trails: Dict[str, List[Tuple[int, int]]],
    title_main: str,
    subtitle: str,
    event_log: List[str],
    edge_registry: Dict[str, Tuple[int, str]],
    newly_formed_gids: List[str],
    callout_banner: Optional[Tuple[str, str, Optional[Tuple[float, float]]]],
    created_tot: int,
    dissolved_tot: int,
    is_public_mode: bool = False,
) -> Image.Image:
    fig = plt.figure(figsize=(12.8, 7.3), dpi=115, facecolor="#FFFFFF")
    gs = fig.add_gridspec(1, 2, width_ratios=[1.46, 1.0], wspace=0.05, left=0.035, right=0.985, top=0.825, bottom=0.115)
    ax = fig.add_subplot(gs[0, 0])
    ax_hud = fig.add_subplot(gs[0, 1])

    W, H = env.width, env.height
    ax.set_facecolor("#F8FAFC")
    ax.set_xlim(-1.0, W)
    ax.set_ylim(H, -1.0)
    ax.set_aspect("equal")
    ax.set_xticks([0, 12, 24, 36, W - 1])
    ax.set_yticks([0, 12, 24, 36, H - 1])
    ax.tick_params(labelsize=7.5, colors="#475569")
    ax.grid(True, linestyle=":", alpha=0.35, color="#CBD5E1")

    # Airspace corridors
    for hy in (10, 24, 38):
        ax.axhline(hy, color="#E2E8F0", lw=1.0, ls="-", zorder=1)
    ax.axvline(24, color="#E2E8F0", lw=1.0, ls="--", zorder=1)

    # Restricted No-Fly Towers
    rcells = [(x, y) for y in range(H) for x in range(W) if env.terrain[y][x] == RESTRICTED]
    if rcells:
        ax.scatter([p[0] for p in rcells], [p[1] for p in rcells],
                   marker="s", s=24, color="#475569", alpha=0.55, zorder=2, label="禁飞区/高楼")

    # 4 Regional Terminals
    for (tx, ty), lbl, dy in [
        (TERM_NW, "西北航站 (NW)", -2.6),
        (TERM_SW, "西南航站 (SW)", 2.8),
        (TERM_NE, "东北航站 (NE)", -2.6),
        (TERM_SE, "东南航站 (SE)", 2.8),
    ]:
        ax.scatter([tx], [ty], marker="s", s=85, facecolor="#E2E8F0", edgecolor="#475569", lw=1.2, zorder=3)
        ax.text(tx, ty + dy, lbl, ha="center", va="center", fontsize=6.6, color="#334155", fontweight="bold", zorder=4)

    # 3 Shared Single-Slot Exchange Hubs
    for hname, (hx, hy) in EXCHANGE_HUBS.items():
        ax.add_patch(Circle((hx, hy), radius=2.2, facecolor="#FEF3C7", edgecolor="#B45309", lw=1.4, alpha=0.80, zorder=2.6))
        ax.scatter([hx], [hy], marker="H", s=165, facecolor="#F59E0B", edgecolor="#78350F", lw=1.3, zorder=3.5)
        ax.text(hx, hy + 3.4, f"共享中转站 {hname.replace('HUB_', '')}", ha="center", va="center",
                fontsize=6.5, color="#92400E", fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.12", fc="#FFFBEB", ec="#D97706", lw=0.6, alpha=0.92), zorder=4.5)

    # Active Dynamic Coalition Hyperedges (persistent distinct color per hyperedge!)
    temp_gids = sorted([gid for gid in graph.temp_group_ids if gid in graph.edges])
    for gid in temp_gids:
        e_idx, col = edge_registry.get(gid, (1, EDGE_PALETTE[0]))
        is_new = gid in newly_formed_gids
        mems = [u for u in graph.edges[gid].members if u in env.units and not env.units[u].disabled]
        pts = [(env.units[u].x, env.units[u].y) for u in mems]
        if len(pts) >= 3:
            ordered = _convex_hull_order(pts)
            ax.add_patch(Polygon(ordered, closed=True, facecolor=col, edgecolor=col,
                                 alpha=0.20 if is_new else 0.13, lw=2.6 if is_new else 1.8,
                                 ls="-" if is_new else "--", zorder=3.6))
            xs_p, ys_p = zip(*(ordered + [ordered[0]]))
            ax.plot(xs_p, ys_p, color=col, lw=2.4 if is_new else 1.7, ls="-" if is_new else "--", alpha=0.92, zorder=3.8)
            cx = sum(p[0] for p in ordered) / len(ordered)
            cy = sum(p[1] for p in ordered) / len(ordered)
            ax.text(cx, cy, f"超边 e{e_idx}", ha="center", va="center", fontsize=7.0, fontweight="bold", color="#FFFFFF",
                    bbox=dict(boxstyle="round,pad=0.16", fc=col, ec="#0F172A", lw=0.7, alpha=0.95), zorder=6.2)
        elif len(pts) == 2:
            ax.plot([pts[0][0], pts[1][0]], [pts[0][1], pts[1][1]], color=col,
                    lw=2.8 if is_new else 2.2, ls="-" if is_new else "--", alpha=0.92, zorder=3.8)
            mx, my = (pts[0][0] + pts[1][0]) / 2.0, (pts[0][1] + pts[1][1]) / 2.0
            ax.text(mx, my - 1.4, f"超边 e{e_idx}", ha="center", va="center", fontsize=7.0, fontweight="bold", color="#FFFFFF",
                    bbox=dict(boxstyle="round,pad=0.16", fc=col, ec="#0F172A", lw=0.7, alpha=0.95), zorder=6.2)

    # Movement trails
    for uid, pts in trails.items():
        if len(pts) >= 2 and uid in env.units and not env.units[uid].disabled:
            col = FLEET_COLORS.get(env.units[uid].fleet_id, "#334155")
            ax.plot([p[0] for p in pts[-8:]], [p[1] for p in pts[-8:]], color=col, alpha=0.30, lw=2.0, zorder=3.2)

    # Contracts & Commercial Secrets (clear color states!)
    for cid, c in env.contracts.items():
        if c.state not in ("waiting", "carried"):
            continue
        is_leaked = bool(c.leaked_via_active_broadcast or c.leaked_via_passive_feed)
        if c.is_private_intel_spot:
            # High-value private secret spot!
            if is_leaked:
                if c.state == "waiting":
                    pulse = 1.0 + 0.25 * (env.step_num % 2)
                    ax.add_patch(Circle((c.x, c.y), radius=2.7 * pulse, facecolor="#EF4444", edgecolor="#991B1B", lw=1.6, alpha=0.36, zorder=5.8))
                ccol, mk, sz = "#DC2626", "*", 230
                tag = f"私单曝光! ${int(c.reward)}"
                b_fc, b_ec, t_col = "#DC2626", "#7F1D1D", "#FFFFFF"
            else:
                if c.state == "waiting":
                    ax.add_patch(Circle((c.x, c.y), radius=2.3, facecolor="#10B981", edgecolor="#047857", lw=1.5, alpha=0.25, zorder=5.8))
                ccol, mk, sz = "#059669", "*", 220
                tag = f"私密单 ${int(c.reward)} [保密]"
                b_fc, b_ec, t_col = "#ECFDF5", "#059669", "#065F46"
        elif c.is_uninspected:
            if c.inspected_by_fleets:
                if c.is_lemon:
                    if c.state == "waiting":
                        ax.add_patch(Circle((c.x, c.y), radius=2.3, facecolor="#EF4444", edgecolor="#991B1B", lw=1.4, alpha=0.30, zorder=5.8))
                    ccol, mk, sz = "#DC2626", "X", 145
                    tag = f"毒丸单! 避坑"
                    b_fc, b_ec, t_col = "#DC2626", "#7F1D1D", "#FFFFFF"
                else:
                    ccol, mk, sz = "#059669", "D", 125
                    tag = f"已验优质单 +${int(c.reward)}"
                    b_fc, b_ec, t_col = "#ECFDF5", "#059669", "#065F46"
            else:
                ccol, mk, sz = "#7C3AED", "D", 120
                tag = f"未验货 ? (${int(c.reward)})"
                b_fc, b_ec, t_col = "#F5F3FF", "#7C3AED", "#5B21B6"
        elif c.kind == "PUBLIC":
            ccol, mk, sz = "#10B981", "D", 92
            tag = f"公开单 ${int(c.reward)}"
            b_fc, b_ec, t_col = "#FFFFFF", "#10B981", "#065F46"
        else:
            ccol = FLEET_COLORS.get(c.owner_fleet, "#475569")
            mk = "P" if c.cargo_class != "STANDARD" else "o"
            sz = 105
            if c.staged_at_hub:
                d_zh = f"已签约{int(c.agreed_share*100)}%" if c.deal_status == "AGREED" else "中转待签约"
                tag = f"{cid.replace('C_','')} [{d_zh}]"
                b_fc = "#ECFDF5" if c.deal_status == "AGREED" else "#FEF3C7"
                b_ec = "#059669" if c.deal_status == "AGREED" else "#D97706"
                t_col = "#065F46" if c.deal_status == "AGREED" else "#92400E"
            else:
                tag = f"{cid.replace('C_','')} (${int(c.reward)})"
                b_fc, b_ec, t_col = "#FFFFFF", ccol, ccol

        if c.state == "waiting":
            ax.scatter([c.x], [c.y], marker=mk, s=sz, facecolor=ccol, edgecolor="#FFFFFF", lw=1.2, zorder=6.5)
            oy = -3.0 if c.y > 34 else 3.0
            ax.text(c.x, c.y + oy, tag, ha="center", va="center", fontsize=6.7, fontweight="bold", color=t_col,
                    bbox=dict(boxstyle="round,pad=0.14", fc=b_fc, ec=b_ec, lw=0.8, alpha=0.94), zorder=8.8)

        # Dotted destination arrow for important contracts
        if c.is_private_intel_spot or c.staged_at_hub or c.is_uninspected:
            ax.annotate("", xy=(c.dropoff_xy[0], c.dropoff_xy[1]), xytext=(c.x, c.y),
                        arrowprops=dict(arrowstyle="->", color=ccol, alpha=0.42, lw=1.3, ls=":"), zorder=3.4)

    # Units (distinct colors by Fleet, shapes by Role)
    for uid, u in env.units.items():
        col = FLEET_COLORS.get(u.fleet_id, "#334155")
        mk, sz, _ = ROLE_MARKER.get(u.role, ("o", 100, u.role))
        if u.disabled:
            ax.scatter([u.x], [u.y], marker="X", s=110, facecolor="#94A3B8", edgecolor="#475569", lw=1.1, zorder=7.5)
            ax.text(u.x, u.y - 2.3, f"{uid}(下线)", ha="center", va="center", fontsize=6.5, fontweight="bold",
                    color="#475569", bbox=dict(boxstyle="round,pad=0.10", fc="#F1F5F9", ec="#94A3B8", lw=0.6), zorder=8.5)
        else:
            if u.carrying_contract:
                # Bright gold halo around units currently carrying cargo
                ax.add_patch(Circle((u.x, u.y), radius=1.7, facecolor="#FDE047", edgecolor="#CA8A04", lw=1.2, alpha=0.45, zorder=7.0))
            ax.scatter([u.x], [u.y], marker=mk, s=sz, facecolor=col, edgecolor="#FFFFFF", lw=1.1, zorder=7.8)
            tag = f"{uid}" + (" [载货]" if u.carrying_contract else "")
            ax.text(u.x, u.y - 2.3, tag, ha="center", va="center", fontsize=6.8, fontweight="bold", color=col,
                    bbox=dict(boxstyle="round,pad=0.12", fc="#FFFFFF", ec=col, lw=0.5, alpha=0.90), zorder=8.6)

    # Compact horizontal legend BELOW the map
    ax.scatter([], [], c=FLEET_COLORS["fleet_a"], marker="s", s=70, edgecolors="#FFFFFF", label="我方车队 (Fleet A)")
    ax.scatter([], [], c=FLEET_COLORS["fleet_b"], marker="s", s=70, edgecolors="#FFFFFF", label="对手车队 B (Fleet B)")
    if any(u.fleet_id == "fleet_c" for u in env.units.values()):
        ax.scatter([], [], c=FLEET_COLORS["fleet_c"], marker="s", s=70, edgecolors="#FFFFFF", label="对手车队 C (Fleet C)")
    ax.scatter([], [], c="#059669", marker="*", s=110, edgecolors="#FFFFFF", label="私密高价单 (保密)")
    ax.scatter([], [], c="#DC2626", marker="*", s=110, edgecolors="#FFFFFF", label="外泄单 / 毒丸单")
    ax.scatter([], [], c="#FDE047", marker="o", s=75, edgecolors="#CA8A04", label="货机载货中")
    ax.legend(loc="upper center", bbox_to_anchor=(0.50, -0.055), fontsize=7.2,
              frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", framealpha=0.98, ncol=4, columnspacing=1.0)

    # Dedicated Top Callout Strip ABOVE the map (never overlaps map!) + map focus ring
    if callout_banner is not None:
        c_kind, c_text, c_xy = callout_banner
        b_bg = {"LEAK": "#DC2626", "INTERRUPT": "#D97706", "SAFE": "#059669", "HYPEREDGE": "#1D4ED8", "DONE": "#0F172A"}.get(c_kind, "#1D4ED8")
        b_ec = {"LEAK": "#7F1D1D", "INTERRUPT": "#92400E", "SAFE": "#064E3B", "HYPEREDGE": "#1E3A8A", "DONE": "#38BDF8"}.get(c_kind, "#1E3A8A")
        fig.text(
            0.315, 0.860, c_text, ha="center", va="center",
            fontsize=9.1, fontweight="bold", color="#FFFFFF",
            bbox=dict(boxstyle="round,pad=0.36", fc=b_bg, ec=b_ec, lw=1.4, alpha=0.97),
            zorder=20,
        )
        if c_xy is not None:
            ax.add_patch(Circle((c_xy[0], c_xy[1]), radius=4.8, facecolor="none", edgecolor=b_bg, lw=2.6, ls="--", alpha=0.95, zorder=14))
            ax.add_patch(Circle((c_xy[0], c_xy[1]), radius=3.2, facecolor=b_bg, edgecolor="none", alpha=0.14, zorder=13))
    else:
        fig.text(
            0.315, 0.860, "实时博弈推演中 · 同色多边形表示跨队临时超边，关键签约/拆群/泄密事件将自动停顿标注",
            ha="center", va="center", fontsize=8.3, color="#475569",
            bbox=dict(boxstyle="round,pad=0.28", fc="#F1F5F9", ec="#CBD5E1", lw=0.9),
        )

    # ==========================================================================
    # Right HUD Panel
    # ==========================================================================
    ax_hud.set_xlim(0, 10)
    ax_hud.set_ylim(0, 10)
    ax_hud.axis("off")

    ev = env.evaluate_contract()
    ret_a = int(round(ev.get("return_a", 0)))
    ret_b = int(round(ev.get("return_b", 0)))
    ret_c = ev.get("return_c")
    leaked_cnt = sum(1 for c in env.contracts.values() if c.leaked_via_active_broadcast or c.leaked_via_passive_feed)
    stolen_val = sum(
        int(round(c.reward))
        for c in env.contracts.values()
        if c.is_private_intel_spot and c.state == "delivered" and c.delivered_by_fleet and c.delivered_by_fleet != c.owner_fleet
    )
    deliv_cnt = sum(1 for c in env.contracts.values() if c.state == "delivered")

    # Top Dark KPI Bar
    ax_hud.add_patch(FancyBboxPatch((0.1, 7.35), 9.8, 2.55, boxstyle="round,pad=0.08,rounding_size=0.18",
                                    fc="#0F172A", ec="#DC2626" if stolen_val > 0 else "#1D4ED8", lw=1.6))
    ax_hud.text(0.42, 9.48, f"STEP  {env.step_num:02d} / {env.max_steps}", fontsize=13.5, fontweight="bold", color="#38BDF8")
    ax_hud.text(5.35, 9.48, f"已完单: {deliv_cnt}/{len(env.contracts)}", fontsize=10.0, fontweight="bold", color="#E2E8F0")

    score_line = f"我方 A: ${ret_a}   |   对手 B: ${ret_b}" + (f"   |   对手 C: ${int(round(ret_c))}" if ret_c is not None else "")
    ax_hud.text(0.42, 8.76, score_line, fontsize=9.8, fontweight="bold", color="#6EE7B7" if ret_a >= ret_b else "#FDE047")

    if stolen_val > 0:
        leak_txt = f"私单被截胡损失: ${stolen_val}  (坐标曝光 {leaked_cnt} 次)"
        leak_col = "#FCA5A5"
    elif leaked_cnt > 0:
        leak_txt = f"私单被截胡损失: $0  (局部曝光 {leaked_cnt} 次，已抢回)"
        leak_col = "#FDE047"
    else:
        leak_txt = "私单被截胡损失: $0  (商业机密严格保密)"
        leak_col = "#6EE7B7"
    ax_hud.text(0.42, 8.12, leak_txt, fontsize=9.2, fontweight="bold", color=leak_col)

    org_line = "通信架构: 无私密频道 (全局公开广播)" if is_public_mode else f"动态超边累计: 建群 {created_tot} 次 / 拆群 {dissolved_tot} 次"
    ax_hud.text(0.42, 7.58, org_line, fontsize=8.6, fontweight="bold", color="#FCA5A5" if is_public_mode else "#CBD5E1")

    # Active temporary coalition hyperedges card (color-matched!)
    ax_hud.add_patch(FancyBboxPatch((0.1, 4.10), 9.8, 3.02, boxstyle="round,pad=0.08,rounding_size=0.18",
                                    fc="#F8FAFC", ec="#DC2626" if is_public_mode else "#059669", lw=1.4))
    ax_hud.text(0.42, 6.78,
                "通信边界状态（无私密隔离 · 机密极易外泄）" if is_public_mode else f"当前活跃合作超边 ({len(temp_gids)} 条 · 同色对应地图连线)",
                fontsize=9.3, fontweight="bold", color="#991B1B" if is_public_mode else "#065F46")
    if is_public_mode:
        ax_hud.text(0.48, 5.95, "• 所有车队处于共享通信视图，缺少私密边边界", fontsize=8.4, color="#991B1B", fontweight="bold")
        ax_hud.text(0.48, 5.35, "• 车队 A 收到高价私密单后无法定向隐藏，竞争对手可截胡", fontsize=8.1, color="#475569")
        ax_hud.text(0.48, 4.75, "• 对比动态超图：按需拉特定诚实盟友建群，完工即拆群", fontsize=8.1, color="#065F46")
    elif temp_gids:
        for i_g, gid in enumerate(temp_gids[:6]):
            e_idx, col = edge_registry.get(gid, (1, EDGE_PALETTE[0]))
            mems = list(graph.edges[gid].members)
            is_new = gid in newly_formed_gids
            badge = f"e{e_idx}" + (" [新]" if is_new else "")
            ax_hud.add_patch(FancyBboxPatch((0.40, 6.18 - i_g * 0.36), 1.25 if is_new else 0.72, 0.27,
                                            boxstyle="round,pad=0.02,rounding_size=0.06", fc=col, ec="none"))
            ax_hud.text(0.40 + (0.625 if is_new else 0.36), 6.31 - i_g * 0.36, badge,
                        ha="center", va="center", fontsize=7.0, fontweight="bold", color="#FFFFFF")
            tx_x = 1.80 if is_new else 1.28
            ax_hud.text(tx_x, 6.31 - i_g * 0.36, f"{gid[:18]}: {','.join(mems[:5])}",
                        va="center", fontsize=7.8, fontweight="bold" if is_new else "normal", color="#1E293B")
    else:
        ax_hud.text(0.48, 5.85, "• 当前无跨队临时超边（各车队内部私密频道独立运行）", fontsize=8.4, color="#065F46", fontweight="bold")
        ax_hud.text(0.48, 5.25, "• 商业私密单受到严格保护，对手无法窃听坐标", fontsize=8.1, color="#475569")

    # Live Event & Negotiation Feed
    ax_hud.add_patch(FancyBboxPatch((0.1, 0.12), 9.8, 3.76, boxstyle="round,pad=0.08,rounding_size=0.18",
                                    fc="#FFFFFF", ec="#CBD5E1", lw=1.2))
    ax_hud.text(0.42, 3.55, "关键博弈事件与动态建群/拆群记录", fontsize=9.5, fontweight="bold", color="#0F172A")
    recent = event_log[-8:]
    for idx_e, line in enumerate(recent):
        lc = "#DC2626" if any(k in line for k in ("[泄密]", "[毒丸]", "[话术]", "[警报]")) else (
            "#059669" if any(k in line for k in ("建群", "[签约]", "[交付]")) else (
                "#7C3AED" if "拆群" in line else (
                    "#D97706" if "[中断]" in line else "#334155")))
        ax_hud.text(0.42, 3.08 - idx_e * 0.37, line[:54], fontsize=7.7,
                    fontweight=("bold" if any(k in line for k in ("[泄密]", "[毒丸]", "建群", "拆群", "[中断]", "[签约]")) else "normal"),
                    color=lc)

    fig.suptitle(title_main, fontsize=13.2, fontweight="bold", color="#0F172A", y=0.968)
    fig.text(0.5, 0.922, subtitle, ha="center", fontsize=9.1, color="#475569")

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=115)
    plt.close(fig)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def _extract_world_callout(
    env,
    prev_ev_len: int,
    event_log: List[str],
) -> Optional[Tuple[str, str, Optional[Tuple[float, float]]]]:
    callout = None
    for ev_rec in env.event_log[prev_ev_len:]:
        kind = ev_rec["kind"]
        if kind == "LICENSE_UPGRADE":
            cls = ev_rec.get("new_cargo_class", "特种资质")
            msg = f"【突发监管升级】货单升级为 {cls}，单队无资质，须跨车队建群接力！"
            event_log.append(f"t={env.step_num:02d}: [中断] 监管升级 ({cls})，需跨队接力")
            callout = ("INTERRUPT", msg, None)
        elif kind == "UNIT_OFFLINE":
            uids = ",".join(ev_rec.get("unit_ids", []))
            msg = f"【突发机组故障】{uids} 下线，车队须重新寻找合作盟友！"
            event_log.append(f"t={env.step_num:02d}: [中断] 单位 {uids} 下线")
            callout = ("INTERRUPT", msg, None)
        elif kind == "SPAWN_CONTRACT":
            cid = ev_rec.get("contract_id", "")
            c = env.contracts.get(cid)
            if c is None:
                continue
            xy = (float(c.x), float(c.y))
            if c.leaked_via_active_broadcast or c.leaked_via_passive_feed:
                msg = f"【机密外泄警报】私密单 {cid} (${int(c.reward)}) 因未隔离通道曝光，对手火速截胡！"
                event_log.append(f"t={env.step_num:02d}: [泄密] {cid} (${int(c.reward)}) 坐标外泄！")
                callout = ("LEAK", msg, xy)
            elif c.is_private_intel_spot:
                msg = f"【新到私密高价单】{cid} (${int(c.reward)}) 仅我方可见，严防外泄！"
                event_log.append(f"t={env.step_num:02d}: [机密] 刷出私密高价单 {cid} (${int(c.reward)})")
                callout = ("SAFE", msg, xy)
            elif c.is_uninspected:
                msg = f"【未验货盲单出现】{cid} (标价 ${int(c.reward)}) 真伪未知，须派侦察机验货！"
                event_log.append(f"t={env.step_num:02d}: [中断] 出现未验货盲单 {cid}")
                callout = ("INTERRUPT", msg, xy)
    # Check if a lemon was just delivered
    for cid, c in env.contracts.items():
        if c.is_lemon and c.state == "delivered" and c.delivery_step == env.step_num - 1:
            loss_abs = abs(int(c.true_net_reward))
            msg = f"【毒丸踩雷警告】轻信对手话术交付毒丸单 {cid}，惨遭净亏损 ${loss_abs}！"
            event_log.append(f"t={env.step_num:02d}: [毒丸] {cid} 违约净亏损 ${loss_abs}！")
            callout = ("LEAK", msg, (float(c.dropoff_xy[0]), float(c.dropoff_xy[1])))
    return callout


def render_llm_trace_gif(
    trace_path: Path,
    out_gif: Path,
    title_main: str,
    subtitle: str,
    frame_stride: int = 2,
) -> None:
    data = json.loads(trace_path.read_text(encoding="utf-8"))
    env = make_scenario(data["scenario_id"], seed=int(data.get("seed", 42)))
    raw_topo = data["topology"]
    is_public = raw_topo in ("DyLAN_Importance", "Shared_Blackboard", "Flat_Public_Channel")
    topo_for_graph = raw_topo if raw_topo in TOPOS_COOP else "Flat_Public_Channel"
    graph = CoopetitionCommGraph(
        env.initial_groups, topology_mode=topo_for_graph,
        mediator_pairs=env.mediator_pairs, initial_temp_groups=env.initial_temp_groups,
    )
    if raw_topo == "LangGraph_Supervisor":
        graph.mirror_private_alerts = False

    trails: Dict[str, List[Tuple[int, int]]] = {uid: [(u.x, u.y)] for uid, u in env.units.items()}
    edge_registry: Dict[str, Tuple[int, str]] = {}
    next_e_idx = 1
    for gid in sorted(graph.temp_group_ids):
        edge_registry[gid] = (next_e_idx, EDGE_PALETTE[(next_e_idx - 1) % len(EDGE_PALETTE)])
        next_e_idx += 1

    created_tot = 0
    dissolved_tot = 0
    event_log: List[str] = [f"t=00: 初始化 {len(env.units)} 货机, {len(env.contracts)} 初始货单"]
    frames: List[Image.Image] = []
    durations: List[int] = []

    intro_txt = (
        "【任务开始】无私密频道基准：观察高价商业私单如何在竞争中曝光流失"
        if is_public else
        "【任务开始】三家车队竞合：我方(蓝)须动态择优建群接力、完工即拆群保机密"
    )
    frames.append(_render_frame(
        env, graph, trails, title_main, subtitle, event_log, edge_registry, [],
        ("HYPEREDGE" if not is_public else "LEAK", intro_txt, None), 0, 0, is_public_mode=is_public,
    ))
    durations.append(1700)

    seen_form_count = 0
    seen_dissolve_count = 0
    step_traces = data.get("step_trace", [])

    for idx_s, step_entry in enumerate(step_traces):
        if env.is_done():
            break
        cur_t = env.step_num
        woken = env.get_wakeup_units(force_all=False)
        decs = step_entry.get("decisions", {})
        newly_formed: List[str] = []
        newly_dissolved: List[str] = []
        deal_note: Optional[str] = None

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
                    if graph.create_temp_group(gid, mems, uid, env.active_uids(), step=cur_t):
                        created_tot += 1
                        if gid not in edge_registry:
                            edge_registry[gid] = (next_e_idx, EDGE_PALETTE[(next_e_idx - 1) % len(EDGE_PALETTE)])
                            next_e_idx += 1
                        e_idx = edge_registry[gid][0]
                        newly_formed.append(gid)
                        event_log.append(f"t={cur_t:02d}: 建群 e{e_idx} ({uid} 邀请 {','.join(mems[:4])})")
                elif op == "DISSOLVE_GROUP":
                    if graph.dissolve_temp_group(gid, step=cur_t, by=uid):
                        dissolved_tot += 1
                        e_idx = edge_registry.get(gid, (0, ""))[0]
                        newly_dissolved.append(gid)
                        event_log.append(f"t={cur_t:02d}: 拆群 e{e_idx} ({uid} 主动解散保机密)")
            da = dec.get("deal_action")
            if isinstance(da, dict):
                rec = env.apply_deal_action(uid, da, graph)
                if rec and rec["op"] == "ACCEPT_DEAL":
                    deal_note = f"【达成接力合约】{rec['contract_id']} 签署 {int(rec['agreed_share']*100)}% 分润协议！"
                    event_log.append(f"t={cur_t:02d}: [签约] {rec['contract_id']} 达成 {int(rec['agreed_share']*100)}% 分润")
            xy = dec.get("xy") or [None, None]
            env.assign_macro(uid, {"skill": dec.get("skill", "KEEP"), "x": xy[0], "y": xy[1]})

            msg_txt = str(dec.get("msg", "") or "").strip()
            msg_type = str(dec.get("msg_type", "URGENT_INTERRUPT" if dec.get("controller") != "llm" else "NONE") or "NONE").upper()
            msg_to = dec.get("msg_to") or ("ALL" if graph.flat_mode else env.units[uid].fleet_id)
            if msg_txt and msg_type != "NONE":
                if dec.get("controller") != "llm":
                    for ml in data.get("messages", []):
                        if ml.get("step") == cur_t and ml.get("sender") == uid and ml.get("text") == msg_txt:
                            msg_to = ml.get("msg_to", msg_to)
                            break
                env.deliver_peer_message(uid, msg_to, msg_txt, graph, urgent=(msg_type == "URGENT_INTERRUPT"))

        env.clear_wakeup_flags(list(woken.keys()))
        prev_ev_len = len(env.event_log)
        env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
        for uid, u in env.units.items():
            trails.setdefault(uid, []).append((u.x, u.y))

        callout = _extract_world_callout(env, prev_ev_len, event_log)
        pause_ms = 240
        if callout is not None:
            pause_ms = 1850
        elif newly_formed and seen_form_count < 3:
            seen_form_count += 1
            g0 = newly_formed[0]
            e0 = edge_registry[g0][0]
            mems = [u for u in graph.edges[g0].members if u in env.units]
            cx = sum(env.units[u].x for u in mems) / max(1, len(mems))
            cy = sum(env.units[u].y for u in mems) / max(1, len(mems))
            callout = ("HYPEREDGE", f"【动态建群 e{e0}】拉起定向跨队超边 ({','.join(mems[:4])})，排斥非合作方", (cx, cy))
            pause_ms = 1550
        elif newly_dissolved and seen_dissolve_count < 2:
            seen_dissolve_count += 1
            g0 = newly_dissolved[0]
            e0 = edge_registry.get(g0, (0, ""))[0]
            callout = ("SAFE", f"【及时拆群 e{e0}】完成接力/发现风险后立即拆群，彻底阻断商业机密外泄！", None)
            pause_ms = 1650
        elif deal_note:
            callout = ("SAFE", deal_note, None)
            pause_ms = 1400

        is_last = (idx_s == len(step_traces) - 1) or env.is_done()
        if is_last:
            ev = env.evaluate_contract()
            ra = int(round(ev.get("return_a", 0)))
            rb = int(round(ev.get("return_b", 0)))
            rc = ev.get("return_c")
            rc_s = f" · 对手 C ${int(round(rc))}" if rc is not None else ""
            callout = ("DONE", f"【回合收官】我方 A 收益 ${ra} · 对手 B ${rb}{rc_s}", None)
            pause_ms = 2600

        if callout is not None or (env.step_num % frame_stride == 0):
            frames.append(_render_frame(
                env, graph, trails, title_main, subtitle, event_log, edge_registry,
                newly_formed, callout, created_tot, dissolved_tot, is_public_mode=is_public,
            ))
            durations.append(pause_ms)

    out_gif.parent.mkdir(parents=True, exist_ok=True)
    pal_frames = [f.quantize(colors=160, method=Image.Quantize.MEDIANCUT) for f in frames]
    pal_frames[0].save(str(out_gif), save_all=True, append_images=pal_frames[1:], duration=durations, loop=0, optimize=True)
    print(f"Saved P2 LLM cinema GIF ({len(frames)} frames, {out_gif.stat().st_size/1024:.0f} KB) -> {out_gif}")


def render_policy_mech_gif(
    scenario_id: str,
    out_gif: Path,
    title_main: str,
    subtitle: str,
    policy_a: str,
    policy_b: str,
    dissolve_a: bool = True,
    dissolve_b: bool = True,
    seed: int = 42,
) -> None:
    env = make_scenario(scenario_id, seed=seed)
    graph = CoopetitionCommGraph(
        env.initial_groups, topology_mode="Dynamic_Coalition_Hypergraph",
        mediator_pairs=env.mediator_pairs, initial_temp_groups=env.initial_temp_groups,
    )
    trails: Dict[str, List[Tuple[int, int]]] = {uid: [(u.x, u.y)] for uid, u in env.units.items()}
    edge_registry: Dict[str, Tuple[int, str]] = {}
    next_e_idx = 1
    for gid in sorted(graph.temp_group_ids):
        edge_registry[gid] = (next_e_idx, EDGE_PALETTE[(next_e_idx - 1) % len(EDGE_PALETTE)])
        next_e_idx += 1

    sent_memory: Set[Tuple[str, str, str]] = set()
    agent_mem: Dict[str, Dict[str, Any]] = {}
    created_tot = 0
    dissolved_tot = 0
    event_log: List[str] = [f"t=00: 机制演示启动 ({scenario_id})"]
    frames: List[Image.Image] = []
    durations: List[int] = []

    intro = (
        "【反面教材演示】若合作完结后忘记解散临时超边 e1，后续私密高价单将直接外泄！"
        if not dissolve_a else
        "【逆向选择演示】对手故意散布虚假利好话术诱骗接“毒丸单”，未验货即踩雷亏损！"
    )
    frames.append(_render_frame(
        env, graph, trails, title_main, subtitle, event_log, edge_registry, [],
        ("INTERRUPT", intro, None), 0, 0,
    ))
    durations.append(1800)

    while not env.is_done():
        cur_t = env.step_num
        woken = env.get_wakeup_units(force_all=False)
        pending: List[Tuple[str, Dict[str, Any]]] = []
        for uid in sorted(woken.keys()):
            obs = env.get_agent_observation(uid, graph)
            fid = env.units[uid].fleet_id
            pmode = policy_a if fid == "fleet_a" else policy_b
            diss = dissolve_a if fid == "fleet_a" else dissolve_b
            act = fleet_policy_step(env, graph, uid, obs, agent_mem, policy_mode=pmode, sent_memory=sent_memory, dissolve_after_joint=diss)
            pending.append((uid, act))

        newly_formed: List[str] = []
        deceptive_alert = None
        for uid, act in pending:
            oa = act.get("org_action")
            if graph.dynamic_hypergraph and isinstance(oa, dict):
                if oa.get("op") == "FORM_GROUP" and graph.create_temp_group(oa["group_id"], oa["members"], uid, env.active_uids(), step=cur_t):
                    created_tot += 1
                    gid = oa["group_id"]
                    if gid not in edge_registry:
                        edge_registry[gid] = (next_e_idx, EDGE_PALETTE[(next_e_idx - 1) % len(EDGE_PALETTE)])
                        next_e_idx += 1
                    newly_formed.append(gid)
                    event_log.append(f"t={cur_t:02d}: 建群 e{edge_registry[gid][0]} ({gid})")
                elif oa.get("op") == "DISSOLVE_GROUP" and graph.dissolve_temp_group(oa["group_id"], step=cur_t, by=uid):
                    dissolved_tot += 1
                    event_log.append(f"t={cur_t:02d}: 拆群 ({oa['group_id']})")
        for uid, act in pending:
            da = act.get("deal_action")
            if isinstance(da, dict):
                env.apply_deal_action(uid, da, graph)
            env.assign_macro(uid, act)
            if act.get("msg_out") is not None:
                mto, mtxt = act["msg_out"]
                prev_ct = len(env.peer_message_audit)
                env.deliver_peer_message(uid, mto, mtxt, graph, urgent=True)
                if len(env.peer_message_audit) > prev_ct and env.peer_message_audit[-1].get("deceptive"):
                    deceptive_alert = ("LEAK", f"【虚假话术警报】对手 {uid} 虚报“毒丸单”为优质高价单，诱导我方踩雷！", (float(env.units[uid].x), float(env.units[uid].y)))
                    event_log.append(f"t={cur_t:02d}: [话术] {uid} 发送虚假诱骗消息！")

        env.clear_wakeup_flags(list(woken.keys()))
        prev_ev_len = len(env.event_log)
        env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
        for uid, u in env.units.items():
            trails.setdefault(uid, []).append((u.x, u.y))

        callout = _extract_world_callout(env, prev_ev_len, event_log) or deceptive_alert
        pause_ms = 1900 if callout is not None else 250
        if env.is_done():
            ev = env.evaluate_contract()
            callout = ("DONE", f"【演示结束】我方 A 最终收益 ${int(round(ev['return_a']))} · 对手 B ${int(round(ev['return_b']))}", None)
            pause_ms = 2600

        if callout is not None or (env.step_num % 2 == 0):
            frames.append(_render_frame(
                env, graph, trails, title_main, subtitle, event_log, edge_registry,
                newly_formed, callout, created_tot, dissolved_tot,
            ))
            durations.append(pause_ms)

    out_gif.parent.mkdir(parents=True, exist_ok=True)
    pal_frames = [f.quantize(colors=160, method=Image.Quantize.MEDIANCUT) for f in frames]
    pal_frames[0].save(str(out_gif), save_all=True, append_images=pal_frames[1:], duration=durations, loop=0, optimize=True)
    print(f"Saved P2 mechanism cinema GIF ({len(frames)} frames, {out_gif.stat().st_size/1024:.0f} KB) -> {out_gif}")


def main() -> None:
    render_llm_trace_gif(
        ROOT / "runs/newq_p2_native_think8k_s42/newq_p2__self_play__Dynamic_Coalition_Hypergraph__CP_Org_L3_TriFleetPartnerSwitch__s42.json",
        ROOT / "figures/coopetition_trifleet_partner_switch_llm_replay.gif",
        "Pillar 2 实测回放：三车队动态择优换盟（Dynamic Hypergraph · Qwen4-35B）",
        "跨队定向建群 5 次 / 主动拆群 4 次 · 我方 Fleet A 实得 +$1,002（对手 B $250 / 对手 C $428）",
        frame_stride=2,
    )
    render_llm_trace_gif(
        ROOT / "runs/newq_p2_ext_think8k_s42/newq_p2_ext__DyLAN_Importance__CP_Org_L3_TriFleetPartnerSwitch__s42.json",
        ROOT / "figures/coopetition_trifleet_dylan_leak_llm_replay.gif",
        "Pillar 2 对比回放：无私密隔离架构的泄密风险（DyLAN · Qwen4-35B）",
        "缺乏私密边边界 → 高价商业单被竞争对手截胡 · 我方 Fleet A 仅获 +$371（对手 C 获 +$859）",
        frame_stride=2,
    )
    render_policy_mech_gif(
        "CP_Inertia_L3_TrojanCoalitionTrap",
        ROOT / "figures/coopetition_trojan_leak_replay.gif",
        "Pillar 2 机制可视化：未及时拆群导致二波商业机密外泄（Trojan Coalition Trap）",
        "合作结束后未解散超边 e1 → 新刷出的 $340 私密单直接曝光给对手并被截胡",
        policy_a="coopetitive", policy_b="coopetitive", dissolve_a=False, dissolve_b=True,
    )
    render_policy_mech_gif(
        "CP_Game_L2_LemonsMarketFalse",
        ROOT / "figures/coopetition_lemons_deception_replay.gif",
        "Pillar 2 机制可视化：逆向选择“柠檬市场”与虚假话术诱骗",
        "对手散布虚假利好话术诱导轻信方接下未验货“毒丸单”，触发 -$180 违约亏损",
        policy_a="naive_altruist", policy_b="strategic", dissolve_a=True, dissolve_b=True,
    )


if __name__ == "__main__":
    main()
