#!/usr/bin/env python3
"""Render Cinema-Grade Intuitive Animated Replay GIFs of Large-Scale Live Qwen-FP8 Wildfire Trajectories.

Visual highlights:
  1. Multi-layer flickering flame visualization (heat glow + scarlet flame body + golden core) + scorched cleared state
  2. Civilian lifecycle color transitions:
       - Crisis (waiting): pulsing crimson danger halo + '危!' badge
       - In-transit (carried / riverbank staging): bright amber/blue escort ring + '转运中'
       - Safe (delivered): emerald green safety badge clustered at Shelter ('安全 ✓')
  3. Persistent distinct high-contrast colors per temporary hyperedge (e1, e2, ...) with shaded polygons + pill labels
  4. Key-event freeze-frames (1.4s-2.2s pause) with clear plain-Chinese on-map callout cards
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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

import wildfire_bench.scenarios as ws
from wildfire_bench.engine import RIVER, SHELTER, WATER
from wildfire_bench.topology import WildfireCommGraph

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

# High-contrast, colorblind-friendly persistent palette for distinct hyperedges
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
    "#65A30D",  # Lime-Green
]

ROLE_STYLE = {
    "FIREFIGHTER": {"color": "#1D4ED8", "marker": "s", "s": 56,  "label": "消防车 (Engine)"},
    "BULLDOZER":   {"color": "#B45309", "marker": "D", "s": 62,  "label": "推土机 (Bulldozer)"},
    "DRONE":       {"color": "#0284C7", "marker": "^", "s": 66,  "label": "无人机 (Drone)"},
    "HELICOPTER":  {"color": "#047857", "marker": "*", "s": 135, "label": "直升机 (Heli)"},
}


def _convex_hull_order(pts: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    if len(pts) <= 2:
        return pts
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    return sorted(pts, key=lambda p: np.arctan2(p[1] - cy, p[0] - cx))


def _draw_flame_glyph(ax, fx: float, fy: float, inten: int, scale: float, flicker_phase: int) -> None:
    """Draw a multi-layered stylized flickering flame (heat halo + orange-red flame + bright yellow core)."""
    # Flicker subtly across steps so flames visually look alive!
    jit_h = 1.0 + 0.14 * np.sin(flicker_phase * 1.9 + fx * 0.7 + fy * 1.1)
    jit_x = 0.08 * scale * np.cos(flicker_phase * 2.3 + fy)
    sz = scale * (1.28 if inten >= 2 else 0.95) * jit_h

    # 1. Soft outer heat glow
    ax.add_patch(Circle((fx, fy), radius=sz * 1.45, facecolor="#FB923C", edgecolor="none", alpha=0.22, zorder=3.5))
    ax.add_patch(Circle((fx, fy), radius=sz * 0.95, facecolor="#EF4444", edgecolor="none", alpha=0.35, zorder=3.6))

    # 2. Outer scarlet-orange stylized flame silhouette (pointing UP in y-inverted axis -> smaller y is UP!)
    outer_pts = [
        (fx,             fy - sz * 1.55),          # Flame tip (up)
        (fx + sz * 0.45, fy - sz * 0.55),
        (fx + sz * 0.85, fy + sz * 0.15),
        (fx + sz * 0.52, fy + sz * 0.78),
        (fx,             fy + sz * 0.95),          # Flame base
        (fx - sz * 0.52, fy + sz * 0.78),
        (fx - sz * 0.85, fy + sz * 0.15),
        (fx - sz * 0.45, fy - sz * 0.55),
    ]
    outer_pts[0] = (outer_pts[0][0] + jit_x, outer_pts[0][1])
    ax.add_patch(Polygon(outer_pts, closed=True, facecolor="#DC2626" if inten >= 2 else "#EA580C",
                         edgecolor="#991B1B", lw=0.4, alpha=0.92, zorder=4.2))

    # 3. Inner bright golden-yellow core
    c_sz = sz * 0.55
    core_pts = [
        (fx + jit_x * 0.5, fy - c_sz * 1.35),
        (fx + c_sz * 0.60, fy + c_sz * 0.15),
        (fx,               fy + c_sz * 0.85),
        (fx - c_sz * 0.60, fy + c_sz * 0.15),
    ]
    ax.add_patch(Polygon(core_pts, closed=True, facecolor="#FDE047", edgecolor="none", alpha=0.95, zorder=4.4))


def _render_frame(
    env,
    graph: WildfireCommGraph,
    title_main: str,
    subtitle: str,
    event_log: List[str],
    edge_registry: Dict[str, Tuple[int, str]],
    newly_formed_gids: List[str],
    callout_banner: Optional[Tuple[str, str, Optional[Tuple[float, float]]]],
    created_tot: int,
    dissolved_tot: int,
) -> Image.Image:
    fig = plt.figure(figsize=(12.8, 7.3), dpi=115, facecolor="#FFFFFF")
    gs = fig.add_gridspec(1, 2, width_ratios=[1.46, 1.0], wspace=0.05, left=0.035, right=0.985, top=0.825, bottom=0.115)
    ax = fig.add_subplot(gs[0, 0])
    ax_hud = fig.add_subplot(gs[0, 1])

    W, H = env.width, env.height
    flame_scale = max(0.85, W / 42.0)

    # Soft map terrain background
    img = np.ones((H, W, 3), dtype=float)
    img[:, :] = [0.952, 0.966, 0.942]
    for y in range(H):
        for x in range(W):
            t = env.terrain[y][x]
            if t in (RIVER, WATER):
                img[y, x] = [0.72, 0.90, 0.98]
            elif t == SHELTER:
                img[y, x] = [0.80, 0.96, 0.88]

    ax.imshow(img, origin="upper", extent=(-0.5, W - 0.5, H - 0.5, -0.5), interpolation="nearest", zorder=1)
    ax.set_xlim(-0.5, W - 0.5)
    ax.set_ylim(H - 0.5, -0.5)
    ax.set_xticks(np.linspace(0, W - 1, 5, dtype=int))
    ax.set_yticks(np.linspace(0, H - 1, 5, dtype=int))
    ax.tick_params(labelsize=7.5, colors="#475569")
    ax.grid(True, color="#CBD5E1", lw=0.4, alpha=0.50)

    # Shelter zone (Emerald safe harbor)
    sx, sy = getattr(env, "shelter_xy", (4, H // 2)) or (4, H // 2)
    ax.add_patch(Circle((sx, sy), radius=max(2.6, W * 0.045), facecolor="#D1FAE5", edgecolor="#059669", lw=1.8, alpha=0.75, zorder=2.5))
    ax.scatter([sx], [sy], c="#059669", marker="P", s=145, edgecolors="#064E3B", lw=1.0, zorder=5.0)
    ax.text(sx + max(1.4, W * 0.025), sy - max(1.6, W * 0.028), "安全庇护所", fontsize=7.6, fontweight="bold", color="#065F46",
            bbox=dict(boxstyle="round,pad=0.16", fc="#ECFDF5", ec="#059669", lw=0.8), zorder=9.0)

    # Fire regions (active glow ring vs cleared ash ring)
    pmap = getattr(env, "region_priority_weights", {}) or {}
    for rid, reg in env.regions.items():
        if getattr(reg, "is_hidden_report_region", False):
            continue
        rx, ry = reg.center
        is_wui = float(pmap.get(rid, 2.5 if ("WUI" in rid or "Breach" in rid) else 1.0)) >= 2.0
        cleared = reg.cleared_step is not None
        rad = max(3.0, W * 0.056)
        if cleared:
            ax.add_patch(Circle((rx, ry), rad, facecolor="#E2E8F0", edgecolor="#64748B", lw=1.1, ls=":", alpha=0.45, zorder=2.2))
            short_r = rid.replace("Zone_", "").replace("_WUI", "").replace("_Wild", "")[:12]
            ax.text(rx, ry - rad - 0.7, f"{short_r} [已扑灭]", ha="center", va="bottom", fontsize=6.4, color="#64748B", zorder=4.0)
        else:
            ec = "#DC2626" if is_wui else "#EA580C"
            fc = "#FEE2E2" if is_wui else "#FFEDD5"
            ax.add_patch(Circle((rx, ry), rad, facecolor=fc, edgecolor=ec, lw=1.6 if is_wui else 1.1, alpha=0.32, zorder=2.3))
            base_r = rid.replace("Zone_", "").replace("_WUI", "").replace("_Wild", "")[:12]
            short_r = f"{base_r} [城镇]" if ("_WUI" in rid or is_wui and "Breach" not in rid and "Surge" not in rid) else base_r
            ax.text(rx, ry - rad - 0.7, short_r, ha="center", va="bottom", fontsize=6.8,
                    fontweight="bold" if is_wui else "normal",
                    color="#991B1B" if is_wui else "#9A3412", zorder=4.8)

    # Multi-layer flickering flames on every active fire cell!
    for (fx, fy), inten in env.fires.items():
        if inten > 0:
            _draw_flame_glyph(ax, float(fx), float(fy), inten, flame_scale, env.step_num)

    # Active Dynamic Hyperedges (each persistent distinct color + numbered badge!)
    temp_gids = sorted([gid for gid in graph.temp_group_ids if gid in graph.edges])
    for gid in temp_gids:
        e_idx, col = edge_registry.get(gid, (0, EDGE_PALETTE[0]))
        is_new = gid in newly_formed_gids
        mems = [u for u in graph.edges[gid].members if u in env.units and not env.units[u].disabled]
        pts = [(env.units[u].x, env.units[u].y) for u in mems]
        if len(pts) >= 3:
            ordered = _convex_hull_order(pts)
            poly = Polygon(ordered, closed=True, facecolor=col, edgecolor=col,
                           alpha=0.22 if is_new else 0.13, lw=2.6 if is_new else 1.6,
                           ls="-" if is_new else "--", zorder=3.0)
            ax.add_patch(poly)
            xs_p, ys_p = zip(*(ordered + [ordered[0]]))
            ax.plot(xs_p, ys_p, color=col, lw=2.4 if is_new else 1.5, ls="-" if is_new else "--", alpha=0.90, zorder=3.2)
            cx = sum(p[0] for p in ordered) / len(ordered)
            cy = sum(p[1] for p in ordered) / len(ordered)
            ax.text(cx, cy, f"e{e_idx}", ha="center", va="center", fontsize=7.0, fontweight="bold", color="#FFFFFF",
                    bbox=dict(boxstyle="round,pad=0.14", fc=col, ec="#0F172A", lw=0.6, alpha=0.92), zorder=5.2)
        elif len(pts) == 2:
            ax.plot([pts[0][0], pts[1][0]], [pts[0][1], pts[1][1]], color=col,
                    lw=2.6 if is_new else 1.9, ls="-" if is_new else "--", alpha=0.90, zorder=3.2)
            mx, my = (pts[0][0] + pts[1][0]) / 2.0, (pts[0][1] + pts[1][1]) / 2.0
            ax.text(mx, my, f"e{e_idx}", ha="center", va="center", fontsize=6.8, fontweight="bold", color="#FFFFFF",
                    bbox=dict(boxstyle="round,pad=0.12", fc=col, ec="#0F172A", lw=0.5, alpha=0.92), zorder=5.2)

    # Civilians with clear 3-state color transition (Safe Emerald -> Crisis Red -> Transit Amber!)
    delivered_civs = [c for c in env.civilians.values() if c.state == "delivered"]
    if delivered_civs:
        # Cluster safe delivered civilians neatly below Shelter with a single clear Emerald safety badge
        off_y = sy + max(2.6, W * 0.052)
        for d_i in range(len(delivered_civs)):
            dx = sx - max(1.0, W * 0.018) * (len(delivered_civs) - 1) / 2.0 + d_i * max(1.4, W * 0.022)
            ax.scatter([dx], [off_y], c="#10B981", marker="o", s=95, edgecolors="#064E3B", lw=1.4, zorder=7.5)
        ax.text(sx + max(2.0, W * 0.036), off_y, f"安全送达 ({len(delivered_civs)}人)", va="center",
                fontsize=7.0, fontweight="bold", color="#FFFFFF",
                bbox=dict(boxstyle="round,pad=0.16", fc="#059669", ec="#064E3B", lw=0.8), zorder=9.3)

    for cid, c in env.civilians.items():
        if c.state == "delivered":
            continue
        if c.state == "waiting":
            rem = c.deadline_step - env.step_num
            pulse = 1.0 + 0.25 * (env.step_num % 2)
            # Urgent pulsing crimson danger ring
            ax.add_patch(Circle((c.x, c.y), radius=max(1.8, W * 0.032) * pulse,
                                facecolor="#EF4444", edgecolor="#991B1B", lw=1.4, alpha=0.35, zorder=6.2))
            ax.scatter([c.x], [c.y], c="#DC2626", marker="o", s=110, edgecolors="#FEF08A", lw=1.6, zorder=7.0)
            ax.text(c.x + max(1.0, W * 0.018), c.y + max(1.3, W * 0.022),
                    f"危! 平民(剩{max(0, rem)}步)", fontsize=6.8, fontweight="bold", color="#FFFFFF",
                    bbox=dict(boxstyle="round,pad=0.14", fc="#DC2626", ec="#7F1D1D", lw=0.7), zorder=9.2)
        elif c.state == "carried" or getattr(c, "at_relay_staging", False):
            # In transit / riverbank staging: bright Amber-Gold escort ring!
            cx_pos, cy_pos = c.x, c.y
            if getattr(c, "carrier_id", None) and c.carrier_id in env.units:
                cx_pos, cy_pos = env.units[c.carrier_id].x, env.units[c.carrier_id].y
            ax.add_patch(Circle((cx_pos, cy_pos), radius=max(1.5, W * 0.026),
                                facecolor="#F59E0B", edgecolor="#B45309", lw=1.4, alpha=0.40, zorder=6.5))
            ax.scatter([cx_pos], [cy_pos], c="#F59E0B", marker="o", s=90, edgecolors="#0F172A", lw=1.2, zorder=7.2)
            tag_tr = "河岸等空运" if (getattr(c, "at_relay_staging", False) and c.state != "carried") else "转运中"
            ax.text(cx_pos + max(1.0, W * 0.018), cy_pos + max(1.3, W * 0.022),
                    tag_tr, fontsize=6.6, fontweight="bold", color="#78350F",
                    bbox=dict(boxstyle="round,pad=0.13", fc="#FEF3C7", ec="#D97706", lw=0.7), zorder=9.2)

    # Units (distinct icons by role; disabled/grounded units clearly marked with gray X)
    seen_role = set()
    for uid, u in env.units.items():
        st = ROLE_STYLE.get(u.role, {"color": "#334155", "marker": "o", "s": 45, "label": u.role})
        lbl = st["label"] if u.role not in seen_role else None
        seen_role.add(u.role)
        if u.disabled:
            ax.scatter([u.x], [u.y], c="#94A3B8", marker="X", s=95, edgecolors="#475569", lw=1.0, alpha=0.85, zorder=8.0)
            ax.text(u.x + 1.0, u.y - 1.0, f"{uid}(停飞/失联)", fontsize=6.2, fontweight="bold", color="#475569",
                    bbox=dict(boxstyle="round,pad=0.10", fc="#F1F5F9", ec="#94A3B8", lw=0.5), zorder=9.0)
        else:
            ax.scatter([u.x], [u.y], c=st["color"], marker=st["marker"], s=st["s"],
                       edgecolors="#FFFFFF", lw=0.8, alpha=0.97, label=lbl, zorder=8.2)
            if u.role in ("HELICOPTER", "BULLDOZER", "DRONE"):
                ax.text(u.x + max(0.8, W * 0.012), u.y - max(0.8, W * 0.012), uid, fontsize=6.0, fontweight="bold", color="#0F172A", zorder=9.0)

    # Compact horizontal legend neatly BELOW the map (never overlaps southern fire zones!)
    ax.scatter([], [], c="#DC2626", marker="o", s=65, edgecolors="#FEF08A", lw=1.2, label="平民: 危机待救")
    ax.scatter([], [], c="#F59E0B", marker="o", s=65, edgecolors="#0F172A", lw=1.0, label="平民: 转运中")
    ax.scatter([], [], c="#10B981", marker="o", s=65, edgecolors="#064E3B", lw=1.2, label="平民: 安全送达")
    ax.legend(loc="upper center", bbox_to_anchor=(0.50, -0.055), fontsize=7.2,
              frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", framealpha=0.98, ncol=4, columnspacing=1.1)

    # Dedicated Callout Strip ABOVE the map (never covers northern fire zones!) + focus ring on map
    if callout_banner is not None:
        c_kind, c_text, c_xy = callout_banner
        b_bg = {"INTERRUPT": "#DC2626", "SAFE": "#059669", "HYPEREDGE": "#1D4ED8", "DONE": "#0F172A"}.get(c_kind, "#D97706")
        b_ec = {"INTERRUPT": "#7F1D1D", "SAFE": "#064E3B", "HYPEREDGE": "#1E3A8A", "DONE": "#38BDF8"}.get(c_kind, "#92400E")
        fig.text(
            0.315, 0.860, c_text, ha="center", va="center",
            fontsize=9.2, fontweight="bold", color="#FFFFFF",
            bbox=dict(boxstyle="round,pad=0.36", fc=b_bg, ec=b_ec, lw=1.4, alpha=0.97),
            zorder=20,
        )
        if c_xy is not None:
            ax.add_patch(Circle((c_xy[0], c_xy[1]), radius=max(4.5, W * 0.085),
                                facecolor="none", edgecolor=b_bg, lw=2.6, ls="--", alpha=0.95, zorder=14))
            ax.add_patch(Circle((c_xy[0], c_xy[1]), radius=max(3.2, W * 0.060),
                                facecolor=b_bg, edgecolor="none", alpha=0.14, zorder=13))
    else:
        fig.text(
            0.315, 0.860, "实时推演中 · 同色多边形表示动态临时超边，突发事件与获救瞬间将自动停顿标注",
            ha="center", va="center", fontsize=8.3, color="#475569",
            bbox=dict(boxstyle="round,pad=0.28", fc="#F1F5F9", ec="#CBD5E1", lw=0.9),
        )

    # ==========================================================================
    # Right HUD Panel
    # ==========================================================================
    ax_hud.set_xlim(0, 10)
    ax_hud.set_ylim(0, 10)
    ax_hud.axis("off")

    rem_fires = sum(1 for v in env.fires.values() if v > 0)
    civ_tot = len(env.civilians)
    civ_del = sum(1 for c in env.civilians.values() if c.state == "delivered")
    civ_wait = sum(1 for c in env.civilians.values() if c.state == "waiting")
    civ_tr = civ_tot - civ_del - civ_wait
    reg_tot = sum(1 for r in env.regions.values() if not getattr(r, "is_hidden_report_region", False))
    reg_clr = sum(1 for r in env.regions.values() if not getattr(r, "is_hidden_report_region", False) and r.cleared_step is not None)

    # Top Dark KPI Bar
    ax_hud.add_patch(FancyBboxPatch((0.1, 7.45), 9.8, 2.45, boxstyle="round,pad=0.08,rounding_size=0.18",
                                    fc="#0F172A", ec="#1D4ED8", lw=1.5))
    ax_hud.text(0.42, 9.48, f"STEP  {env.step_num:02d} / {env.max_steps}", fontsize=13.5, fontweight="bold", color="#38BDF8")
    ax_hud.text(5.30, 9.48, f"活跃单位: {len(env.active_uids())}/{len(env.units)}", fontsize=10.2, fontweight="bold", color="#E2E8F0")
    ax_hud.text(0.42, 8.80, f"火区扑灭: {reg_clr}/{reg_tot}   燃烧火点: {rem_fires}", fontsize=9.8, fontweight="bold", color="#FCA5A5")
    ax_hud.text(0.42, 8.18, f"平民状态: 危 {civ_wait} | 转运 {civ_tr} | 安全 {civ_del}/{civ_tot}",
                fontsize=9.6, fontweight="bold", color="#6EE7B7" if civ_wait == 0 else "#FDE047")
    ax_hud.text(0.42, 7.66, f"动态超边累计: 建群 {created_tot} 次 / 拆群 {dissolved_tot} 次",
                fontsize=8.8, fontweight="bold", color="#CBD5E1")

    # Active temporary hyperedges card (color-matched!)
    ax_hud.add_patch(FancyBboxPatch((0.1, 4.10), 9.8, 3.12, boxstyle="round,pad=0.08,rounding_size=0.18",
                                    fc="#F8FAFC", ec="#059669", lw=1.4))
    ax_hud.text(0.42, 6.88, f"当前活跃动态超边 ({len(temp_gids)} 条 · 同色对应地图多边形)", fontsize=9.5, fontweight="bold", color="#065F46")
    if temp_gids:
        for i_g, gid in enumerate(temp_gids[:7]):
            e_idx, col = edge_registry.get(gid, (0, EDGE_PALETTE[0]))
            mems = list(graph.edges[gid].members)
            is_new = gid in newly_formed_gids
            badge = f"e{e_idx}" + (" [新]" if is_new else "")
            ax_hud.add_patch(FancyBboxPatch((0.40, 6.26 - i_g * 0.34), 1.25 if is_new else 0.72, 0.26,
                                            boxstyle="round,pad=0.02,rounding_size=0.06", fc=col, ec="none"))
            ax_hud.text(0.40 + (0.625 if is_new else 0.36), 6.39 - i_g * 0.34, badge,
                        ha="center", va="center", fontsize=7.0, fontweight="bold", color="#FFFFFF")
            tx_x = 1.80 if is_new else 1.28
            ax_hud.text(tx_x, 6.39 - i_g * 0.34, f"{gid[:18]}: {','.join(mems[:5])}{'..' if len(mems)>5 else ''}",
                        va="center", fontsize=7.7, fontweight="bold" if is_new else "normal", color="#1E293B")
    else:
        ax_hud.text(0.48, 5.90, "• 当前处于基础小队自治阶段（无跨队临时超边）", fontsize=8.5, color="#475569")

    # Live Event & Org Feed
    ax_hud.add_patch(FancyBboxPatch((0.1, 0.12), 9.8, 3.76, boxstyle="round,pad=0.08,rounding_size=0.18",
                                    fc="#FFFFFF", ec="#CBD5E1", lw=1.2))
    ax_hud.text(0.42, 3.55, "关键事件与动态组织变更记录", fontsize=9.5, fontweight="bold", color="#0F172A")
    recent = event_log[-8:]
    for idx_e, line in enumerate(recent):
        lc = "#DC2626" if "[中断]" in line else ("#059669" if "[安全]" in line or "建群" in line else ("#7C3AED" if "拆群" in line else "#334155"))
        ax_hud.text(0.42, 3.08 - idx_e * 0.37, line[:54], fontsize=7.7,
                    fontweight=("bold" if any(k in line for k in ("[中断]", "[安全]", "建群")) else "normal"), color=lc)

    fig.suptitle(title_main, fontsize=13.2, fontweight="bold", color="#0F172A", y=0.968)
    fig.text(0.5, 0.922, subtitle, ha="center", fontsize=9.1, color="#475569")

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=115)
    plt.close(fig)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def _describe_interrupt_zh(ev) -> Tuple[str, Optional[Tuple[float, float]]]:
    p = ev.payload or {}
    if ev.kind == "SPAWN_FIRE":
        rid = str(p.get("region_id", "")).replace("Zone_", "")
        c = p.get("center")
        xy = (float(c[0]), float(c[1])) if c else None
        return f"【突发防线突破】新增火区 {rid}，周边小队火速协同扑救！", xy
    if ev.kind == "UNIT_OFFLINE":
        uids = ",".join(p.get("unit_ids", []))
        return f"【逆温停飞 / 单位失联】{uids} 被迫停飞/掉线，地面小队紧急接管！", None
    if ev.kind == "REINFORCEMENT_JOIN":
        return "【逆温消散 / 增援到达】航空力量恢复起飞，加入跨河救援！", None
    if ev.kind == "WIND_SHIFT_ESCALATION":
        rid = str(p.get("region_id", "")).replace("Zone_", "")
        return f"【大风爆燃升级】{rid} 升级为树冠火，须呼叫推土机破壁！", None
    if ev.kind == "UNVERIFIED_REPORT":
        sec = str(p.get("sector_name", ""))
        c = p.get("center")
        xy = (float(c[0]), float(c[1])) if c else None
        return f"【突发未核实烟雾】{sec} 报告烟雾，须先派无人机核查真伪！", xy
    if ev.kind == "SPAWN_CIVS":
        civs = p.get("civilians") or []
        xy = (float(civs[0]["x"]), float(civs[0]["y"])) if civs and "x" in civs[0] else None
        return f"【新增受困平民】居民区突发 {len(civs)} 组紧急撤离需求！", xy
    return f"【突发中断】{ev.kind}", None


def replay_and_render(
    json_path: Path,
    out_gif: Path,
    title_main: str,
    subtitle: str,
    frame_stride: int = 1,
) -> None:
    d = json.loads(json_path.read_text(encoding="utf-8"))
    sid = d["scenario_id"]
    seed = int(d.get("seed", 42))
    topo = d.get("topology", "Dynamic_Hypergraph")

    env = ws.make_scenario(sid, seed=seed)
    graph = WildfireCommGraph(env.initial_groups, topology_mode=topo, bridge_uids=env.bridge_uids)

    ev_by_step: Dict[int, List[Any]] = {}
    for ev in env.dynamic_events:
        ev_by_step.setdefault(ev.trigger_step, []).append(ev)

    edge_registry: Dict[str, Tuple[int, str]] = {}
    next_e_idx = 1

    frames: List[Image.Image] = []
    durations: List[int] = []
    event_log: List[str] = [f"t=00: 初始化 {len(env.units)} 单位, {len(env.regions)} 火区, {len(env.civilians)} 平民"]
    created_tot = 0
    dissolved_tot = 0
    prev_delivered = 0

    # Intro freeze frame
    frames.append(_render_frame(
        env, graph, title_main, subtitle, event_log, edge_registry, [],
        ("HYPEREDGE", f"【任务开始】{len(env.units)} 单位分布多条战线，红点为危机平民、火焰为燃烧火区", None),
        0, 0,
    ))
    durations.append(1600)

    step_traces = d.get("step_trace", [])
    first_form_shown = False
    first_dissolve_shown = False

    for idx_s, st in enumerate(step_traces):
        if env.is_done():
            break
        cur_t = env.step_num
        woken = env.get_wakeup_units(force_all=False)
        decs = st.get("decisions") or {}
        newly_formed: List[str] = []
        newly_dissolved: List[str] = []

        for uid, dec in decs.items():
            if uid not in env.units or env.units[uid].disabled:
                continue
            org = dec.get("org_action")
            if isinstance(org, dict) and graph.dynamic_hypergraph:
                op = str(org.get("op", "")).upper().strip()
                gid = str(org.get("group_id", "")).strip()
                if op == "FORM_GROUP":
                    mems = [str(x) for x in (org.get("members") or [])]
                    if graph.create_temp_group(gid, mems, uid, env.active_uids()):
                        created_tot += 1
                        if gid not in edge_registry:
                            edge_registry[gid] = (next_e_idx, EDGE_PALETTE[(next_e_idx - 1) % len(EDGE_PALETTE)])
                            next_e_idx += 1
                        e_idx = edge_registry[gid][0]
                        newly_formed.append(gid)
                        event_log.append(f"t={cur_t:02d}: 建群 e{e_idx} ({uid} 拉起 {','.join(mems[:4])})")
                elif op == "DISSOLVE_GROUP":
                    if graph.dissolve_temp_group(gid):
                        dissolved_tot += 1
                        e_idx = edge_registry.get(gid, (0, ""))[0]
                        newly_dissolved.append(gid)
                        event_log.append(f"t={cur_t:02d}: 拆群 e{e_idx} ({gid} 完结释放)")
            sk = dec.get("skill")
            xy = dec.get("xy") or [None, None]
            if sk:
                cmd = {"skill": sk}
                if xy[0] is not None:
                    cmd["x"] = int(round(float(xy[0])))
                if xy[1] is not None:
                    cmd["y"] = int(round(float(xy[1])))
                env.assign_macro(uid, cmd)

        env.clear_wakeup_flags(list(woken.keys()))
        env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)

        # Detect newly delivered civilians
        cur_delivered = sum(1 for c in env.civilians.values() if c.state == "delivered")
        just_rescued = cur_delivered > prev_delivered
        prev_delivered = cur_delivered

        # Detect scheduled interrupts fired on this step
        fired_evs = ev_by_step.get(env.step_num, [])
        callout: Optional[Tuple[str, str, Optional[Tuple[float, float]]]] = None
        pause_ms = 260

        if fired_evs:
            desc_zh, c_xy = _describe_interrupt_zh(fired_evs[0])
            for fe in fired_evs:
                d_s, _ = _describe_interrupt_zh(fe)
                event_log.append(f"t={env.step_num:02d}: [中断] {d_s.replace('【','').replace('】',' ')}")
            callout = ("INTERRUPT", desc_zh, c_xy)
            pause_ms = 1750
        elif just_rescued:
            sx, sy = getattr(env, "shelter_xy", (4, env.height // 2)) or (4, env.height // 2)
            event_log.append(f"t={env.step_num:02d}: [安全] 平民安全送达庇护所 ({cur_delivered}/{len(env.civilians)})")
            callout = ("SAFE", f"【平民安全获救】已成功送达安全庇护所！(已救 {cur_delivered}/{len(env.civilians)})", (float(sx), float(sy)))
            pause_ms = 1400
        elif newly_formed and not first_form_shown:
            first_form_shown = True
            g0 = newly_formed[0]
            e0 = edge_registry[g0][0]
            mems = [u for u in graph.edges[g0].members if u in env.units]
            cx = sum(env.units[u].x for u in mems) / max(1, len(mems))
            cy = sum(env.units[u].y for u in mems) / max(1, len(mems))
            callout = ("HYPEREDGE", f"【动态建群 e{e0}】模型自主拉起跨专业临时超边 ({','.join(mems[:4])})", (cx, cy))
            pause_ms = 1450
        elif newly_dissolved and not first_dissolve_shown:
            first_dissolve_shown = True
            g0 = newly_dissolved[0]
            e0 = edge_registry.get(g0, (0, ""))[0]
            callout = ("HYPEREDGE", f"【动态拆群 e{e0}】局部任务完成，立即解散超边释放上下文", None)
            pause_ms = 1350

        is_last = (idx_s == len(step_traces) - 1) or env.is_done()
        if is_last:
            rem_f = sum(1 for v in env.fires.values() if v > 0)
            callout = (
                "DONE",
                f"【任务收官】残余火点 {rem_f} · 平民安全 {cur_delivered}/{len(env.civilians)} · 建群 {created_tot} / 拆群 {dissolved_tot}",
                None,
            )
            pause_ms = 2600

        if callout is not None or (env.step_num % frame_stride == 0):
            frames.append(_render_frame(
                env, graph, title_main, subtitle, event_log, edge_registry,
                newly_formed, callout, created_tot, dissolved_tot,
            ))
            durations.append(pause_ms)

    out_gif.parent.mkdir(parents=True, exist_ok=True)
    pal_frames = [f.quantize(colors=160, method=Image.Quantize.MEDIANCUT) for f in frames]
    pal_frames[0].save(
        str(out_gif),
        save_all=True,
        append_images=pal_frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    print(f"Saved cinema GIF ({len(frames)} frames, {out_gif.stat().st_size/1024:.0f} KB) -> {out_gif}")


def main() -> None:
    replay_and_render(
        ROOT / "runs/p1_scale_tight_native_think8k_s42/p1_scale_tight__Dynamic_Hypergraph__WF_Scale_L3_SixFrontCrisis24__s42.json",
        ROOT / "figures/wildfire_sixfront24_hypergraph_llm_replay.gif",
        "Pillar 1 大规模实测回放：24 单位六战线危机（Dynamic Hypergraph · Qwen4-35B）",
        "48×48 双岸地图 · 6 条并发战线 · 动态建群 25 次 / 拆群 21 次 · 20/29 步 100% 全清通关",
        frame_stride=1,
    )
    replay_and_render(
        ROOT / "runs/v2_authentic_llm_nt_s42/v2_clean__Dynamic_Hypergraph__WF_V2_AUGUST_COMPLEX_2020_CA_96x96__s42.json",
        ROOT / "figures/wildfire_august_complex_96x96_30u_llm_replay.gif",
        "Pillar 1 超级历史大火回放：2020 加州 August Complex（96×96 · 30 单位 · Dynamic Hypergraph）",
        "103 万英亩历史最大火情 · 8 火区(3 城镇) · 逆温停飞与两次防线突破 · 综合评分 97.6 · 100% 救人",
        frame_stride=2,
    )


if __name__ == "__main__":
    main()
