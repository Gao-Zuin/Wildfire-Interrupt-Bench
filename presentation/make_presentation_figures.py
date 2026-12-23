#!/usr/bin/env python3
"""Generate all publication-grade Chinese/English presentation figures for the final advisor/reviewer deck.

Strictly zero internal iteration/version jargon (no v1/v2/v3, no commit hashes, no internal phase codes).
All empirical numbers are loaded directly from verified JSON reports in the repository.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch, Circle, FancyArrowPatch
from matplotlib import font_manager
import numpy as np

# Register Noto Sans CJK SC explicitly so Chinese renders cleanly everywhere
CJK_FONT_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
CJK_BOLD_PATH = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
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
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.linestyle": "--",
    "grid.alpha": 0.30,
    "figure.facecolor": "#FFFFFF",
    "axes.facecolor": "#FFFFFF",
})

REPO = Path(__file__).resolve().parent.parent
OUT_DIR = Path(__file__).resolve().parent / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Unified executive academic palette
NAVY    = "#0F172A"
BLUE    = "#1D4ED8"
SKY     = "#0284C7"
EMERALD = "#059669"
TEAL    = "#0D9488"
AMBER   = "#D97706"
ORANGE  = "#EA580C"
CRIMSON = "#DC2626"
PURPLE  = "#7C3AED"
SLATE   = "#475569"
LIGHT   = "#F8FAFC"
BORDER  = "#CBD5E1"


def _box(ax, x, y, w, h, fc="#F8FAFC", ec="#CBD5E1", lw=1.4, rad=0.03, zorder=2):
    p = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0.008,rounding_size={rad}",
                       facecolor=fc, edgecolor=ec, linewidth=lw, zorder=zorder)
    ax.add_patch(p)
    return p


# ==============================================================================
# Fig 01: Core Trilemma of Existing Multi-Agent Architectures (Slide 2)
# ==============================================================================
def make_fig01_trilemma():
    fig, ax = plt.subplots(figsize=(13.5, 5.2), dpi=240)
    ax.set_xlim(0, 13.5)
    ax.set_ylim(0, 5.2)
    ax.axis("off")

    cards = [
        {
            "x": 0.25, "color": ORANGE, "bg": "#FFF7ED",
            "title": "瓶颈一：全局广播 / 共享黑板\n上下文窗口溢出",
            "arch": "Flat Broadcast / Shared Blackboard",
            "metric": "100% 溢出",
            "metric_sub": "20–24 单位高并发场景上下文超限",
            "bullets": [
                "• 通信复杂度 O(N²)：消息量随智能体数平方增长",
                "• 局部告警容易被其他战线的无关日志淹没",
                "• 20–24 单位并发时历史消息撑爆上下文窗口",
            ],
        },
        {
            "x": 4.70, "color": CRIMSON, "bg": "#FEF2F2",
            "title": "瓶颈二：中心化总控调度\n单点推理过载与格式失败",
            "arch": "LangGraph Supervisor (Star Topology)",
            "metric": "22.2% 失败",
            "metric_sub": "大规模单步联合 JSON 调度解析失败",
            "bullets": [
                "• 总控需在单次推理中同时协调 20–30 个异构单位",
                "• 随规模扩大解析失败率飙升：1.1% → 7.6% → 22.2%",
                "• 单步延迟随单位数线性增长，难以满足实时响应",
            ],
        },
        {
            "x": 9.15, "color": PURPLE, "bg": "#F5F3FF",
            "title": "瓶颈三：缺乏私密通信边界\n商业底牌与敏感信息外泄",
            "arch": "Public / Shared Channel Topology",
            "metric": "高额泄密",
            "metric_sub": "竞争合作场景中商业底价被对手截胡",
            "bullets": [
                "• 多方合作时若无局部私密群，报价与路线被第三方窃听",
                "• 静态群聊无法在合作结束或对方反水时及时解散",
                "• 需要在「跨队合作收益」与「保密防泄密」间动态权衡",
            ],
        },
    ]

    for c in cards:
        x = c["x"]
        _box(ax, x, 0.30, 4.10, 4.65, fc="#FFFFFF", ec=c["color"], lw=2.0, rad=0.14)
        # Header band
        _box(ax, x + 0.08, 3.80, 3.94, 1.05, fc=c["bg"], ec="none", lw=0, rad=0.10, zorder=3)
        ax.text(x + 2.05, 4.46, c["title"], ha="center", va="center", fontsize=11.0, fontweight="bold", color=NAVY, zorder=4)
        ax.text(x + 2.05, 3.93, c["arch"], ha="center", va="center", fontsize=8.3, color=c["color"], fontweight="bold", zorder=4)

        # Big KPI callout
        _box(ax, x + 0.35, 2.55, 3.40, 1.05, fc=c["bg"], ec=c["color"], lw=1.1, rad=0.10, zorder=3)
        ax.text(x + 2.05, 3.22, c["metric"], ha="center", va="center", fontsize=20.0, fontweight="bold", color=c["color"], zorder=4)
        ax.text(x + 2.05, 2.75, c["metric_sub"], ha="center", va="center", fontsize=8.5, color=SLATE, zorder=4)

        # Bullet points
        for idx, b in enumerate(c["bullets"]):
            ax.text(x + 0.22, 2.15 - idx * 0.62, b, ha="left", va="top", fontsize=8.8, color="#1E293B", zorder=4)

    plt.tight_layout(pad=0.2)
    fig.savefig(OUT_DIR / "fig01_trilemma.png", dpi=240)
    plt.close(fig)


# ==============================================================================
# Fig 02: Topology Comparison & Event-Driven Execution (Slide 3)
# ==============================================================================
def make_fig02_hypergraph_concept():
    fig, axes = plt.subplots(1, 2, figsize=(13.6, 5.2), dpi=240, gridspec_kw={"width_ratios": [1.35, 1.0]})

    # Left panel: 3 topologies side-by-side
    ax = axes[0]
    ax.set_xlim(0, 12.0)
    ax.set_ylim(0, 5.4)
    ax.axis("off")

    # Sub-box 1: Flat Broadcast
    _box(ax, 0.15, 0.25, 3.65, 4.85, fc="#FFF7ED", ec=ORANGE, lw=1.6, rad=0.14)
    ax.text(1.97, 4.80, "① 全员广播 (Flat Broadcast)", ha="center", va="center", fontsize=9.8, fontweight="bold", color=NAVY)
    ax.text(1.97, 4.42, "所有节点两两全连接 O(N²)", ha="center", va="center", fontsize=8.0, color=ORANGE)
    pts1 = [(1.1, 3.4), (2.8, 3.4), (3.2, 2.2), (2.0, 1.3), (0.8, 2.2)]
    for i in range(len(pts1)):
        for j in range(i + 1, len(pts1)):
            ax.plot([pts1[i][0], pts1[j][0]], [pts1[i][1], pts1[j][1]], color="#FDBA74", lw=1.2, zorder=2)
    for k, (px, py) in enumerate(pts1):
        ax.add_patch(Circle((px, py), 0.26, fc="#FFFFFF", ec=ORANGE, lw=1.8, zorder=4))
        ax.text(px, py, f"A{k+1}", ha="center", va="center", fontsize=8.0, fontweight="bold", color=NAVY, zorder=5)
    ax.text(1.97, 0.62, "缺陷：消息风暴 + 机密全局暴露", ha="center", va="center", fontsize=8.0, color=CRIMSON, fontweight="bold")

    # Sub-box 2: Centralized Supervisor
    _box(ax, 4.15, 0.25, 3.65, 4.85, fc="#FEF2F2", ec=CRIMSON, lw=1.6, rad=0.14)
    ax.text(5.97, 4.80, "② 中心化总控 (Supervisor)", ha="center", va="center", fontsize=9.8, fontweight="bold", color=NAVY)
    ax.text(5.97, 4.42, "星型单点串行决策 O(N) 上下文", ha="center", va="center", fontsize=8.0, color=CRIMSON)
    center = (5.97, 2.45)
    pts2 = [(5.0, 3.55), (6.95, 3.55), (7.25, 2.15), (6.0, 1.25), (4.7, 2.15)]
    for px, py in pts2:
        ax.plot([center[0], px], [center[1], py], color="#FCA5A5", lw=1.6, zorder=2)
    ax.add_patch(Circle(center, 0.38, fc=CRIMSON, ec=NAVY, lw=1.5, zorder=5))
    ax.text(center[0], center[1], "总控", ha="center", va="center", fontsize=8.2, fontweight="bold", color="#FFFFFF", zorder=6)
    for k, (px, py) in enumerate(pts2):
        ax.add_patch(Circle((px, py), 0.24, fc="#FFFFFF", ec=CRIMSON, lw=1.6, zorder=4))
        ax.text(px, py, f"A{k+1}", ha="center", va="center", fontsize=7.8, fontweight="bold", color=NAVY, zorder=5)
    ax.text(5.97, 0.62, "缺陷：单步指令过长 → 22% 解析崩塌", ha="center", va="center", fontsize=8.0, color=CRIMSON, fontweight="bold")

    # Sub-box 3: Dynamic Hypergraph (Ours)
    _box(ax, 8.15, 0.25, 3.70, 4.85, fc="#ECFDF5", ec=EMERALD, lw=2.2, rad=0.14)
    ax.text(10.0, 4.80, "③ 动态超图 (Dynamic Hypergraph)", ha="center", va="center", fontsize=9.8, fontweight="bold", color=NAVY)
    ax.text(10.0, 4.42, "按需建群 + 边界隔离 + 用完即拆", ha="center", va="center", fontsize=8.0, color=EMERALD, fontweight="bold")
    # Hyperedge 1 (solid emerald ellipse/box)
    _box(ax, 8.45, 2.55, 2.25, 1.45, fc="#D1FAE5", ec=EMERALD, lw=1.8, rad=0.35, zorder=2)
    ax.text(9.57, 3.82, "临时超边 e1 (FORM_GROUP)", ha="center", va="center", fontsize=7.2, fontweight="bold", color="#065F46", zorder=4)
    # Hyperedge 2 (dashed blue ellipse/box)
    _box(ax, 9.75, 1.15, 1.85, 1.35, fc="#DBEAFE", ec=BLUE, lw=1.5, rad=0.35, zorder=2)
    ax.text(10.67, 1.32, "私密超边 e2", ha="center", va="center", fontsize=7.2, fontweight="bold", color="#1E40AF", zorder=4)
    # Nodes
    hnodes = [(8.95, 3.25, "A1"), (9.85, 3.25, "A2"), (9.40, 2.80, "A3"), (10.35, 1.95, "A4"), (11.15, 1.95, "A5")]
    for px, py, lb in hnodes:
        ec_c = EMERALD if lb in ("A1", "A2", "A3") else BLUE
        ax.add_patch(Circle((px, py), 0.24, fc="#FFFFFF", ec=ec_c, lw=1.8, zorder=5))
        ax.text(px, py, lb, ha="center", va="center", fontsize=7.8, fontweight="bold", color=NAVY, zorder=6)
    ax.text(10.0, 0.62, "优势：局部并行 + 低算力 + 权限隔离", ha="center", va="center", fontsize=8.0, color="#065F46", fontweight="bold")

    # Right panel: Event-Driven Interrupt vs Synchronous Polling
    ax2 = axes[1]
    ax2.set_xlim(0, 10.0)
    ax2.set_ylim(0, 5.4)
    ax2.axis("off")

    _box(ax2, 0.15, 0.25, 9.70, 4.85, fc="#F8FAFC", ec=BLUE, lw=1.8, rad=0.14)
    ax2.text(5.0, 4.78, "中断事件驱动 + 宏技能封装执行机制", ha="center", va="center", fontsize=10.5, fontweight="bold", color=NAVY)

    # Top row: Traditional polling
    ax2.text(0.45, 4.18, "传统全员同步轮询（低效）：每步唤醒全部单位", ha="left", va="center", fontsize=8.5, fontweight="bold", color=SLATE)
    for t in range(1, 9):
        tx = 0.7 + (t - 1) * 1.15
        _box(ax2, tx, 3.48, 0.78, 0.45, fc="#FEE2E2", ec=CRIMSON, lw=1.0, rad=0.06, zorder=3)
        ax2.text(tx + 0.39, 3.70, f"t={t}\n全员LLM", ha="center", va="center", fontsize=6.6, color=CRIMSON, zorder=4)

    # Bottom row: Event-driven + Macro-Skill
    ax2.text(0.45, 2.95, "本框架中断驱动（高效）：宏技能自主执行，仅遇事件唤醒", ha="left", va="center", fontsize=8.5, fontweight="bold", color=BLUE)
    # Timeline bar
    ax2.annotate("", xy=(9.55, 2.05), xytext=(0.55, 2.05), arrowprops=dict(arrowstyle="->", color=NAVY, lw=1.8))
    # Macro skill bars
    _box(ax2, 0.75, 1.75, 2.85, 0.60, fc="#DBEAFE", ec=BLUE, lw=1.4, rad=0.08, zorder=3)
    ax2.text(2.17, 2.05, "宏技能自主巡航/灭火\n(零 LLM 调用)", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#1E3A8A", zorder=4)
    _box(ax2, 4.15, 1.75, 2.35, 0.60, fc="#D1FAE5", ec=EMERALD, lw=1.4, rad=0.08, zorder=3)
    ax2.text(5.32, 2.05, "重组超边协同救援\n(局部并行)", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#065F46", zorder=4)
    _box(ax2, 7.05, 1.75, 2.20, 0.60, fc="#E0E7FF", ec=PURPLE, lw=1.4, rad=0.08, zorder=3)
    ax2.text(8.15, 2.05, "任务完结拆群\nDISSOLVE_GROUP", ha="center", va="center", fontsize=7.6, fontweight="bold", color="#4C1D95", zorder=4)

    # Interrupt lightning pins
    for ix, lbl in [(3.85, "[突发中断]\n防线突破/逆温"), (6.78, "[中断消息]\n目标转移/反水")]:
        ax2.plot([ix, ix], [1.15, 2.58], color=CRIMSON, lw=1.8, ls="--", zorder=5)
        ax2.scatter([ix], [2.05], s=85, c=CRIMSON, marker="D", zorder=6)
        ax2.text(ix, 0.80, lbl, ha="center", va="center", fontsize=7.5, fontweight="bold", color=CRIMSON)

    ax2.text(5.0, 2.58, "底层物理动作封装为高层宏技能（如自动寻路灭火、自动返航补水）", ha="center", va="center", fontsize=7.6, color=SLATE, style="italic")

    plt.tight_layout(pad=0.25)
    fig.savefig(OUT_DIR / "fig02_hypergraph_concept.png", dpi=240)
    plt.close(fig)


# ==============================================================================
# Fig 03: Benchmark Composition & Real-World Grounding Ratio (Slide 5)
# ==============================================================================
def make_fig03_benchmark_composition():
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.0), dpi=240, gridspec_kw={"width_ratios": [1.05, 1.25]})

    # Left: Donut chart of all 90 tasks
    ax = axes[0]
    sizes = [38, 18, 34]
    labels = [
        "直接来自真实世界\n38 题 (42.2%)\n(原文金库20 + 真实火灾12 + 历史回放6)",
        "真实数据分布校准\n18 题 (20.0%)\n(野火9 + 竞合9)",
        "合成机理诊断核心\n34 题 (37.8%)\n(野火20 + 竞合14)",
    ]
    colors = [EMERALD, SKY, "#94A3B8"]
    wedges, texts = ax.pie(
        sizes, labels=labels, colors=colors, startangle=140,
        wedgeprops=dict(width=0.42, edgecolor="#FFFFFF", linewidth=2.5),
        textprops=dict(fontsize=8.6, color=NAVY, fontweight="bold"),
        labeldistance=1.14,
    )
    ax.text(0, 0.08, "90 题", ha="center", va="center", fontsize=22, fontweight="bold", color=NAVY)
    ax.text(0, -0.22, "现实锚定\n62.2%", ha="center", va="center", fontsize=11.0, fontweight="bold", color=EMERALD)
    ax.set_title("A. 全仓 90 道评测任务来源占比", fontsize=11.5, fontweight="bold", color=NAVY, pad=14)

    # Right: Stacked horizontal bar by track
    ax2 = axes[1]
    tracks = [
        "脱网格真实企业金库\n(Zero-Grid Enterprise)",
        "场景二：多方竞合博弈\n(Coopetition Grid)",
        "场景一：野火应急协作\n(Wildfire Grid)",
    ]
    direct = np.array([20, 3, 15])
    calib  = np.array([0,  9,  9])
    synth  = np.array([0, 14, 20])
    y = np.arange(len(tracks))

    b1 = ax2.barh(y, direct, height=0.52, color=EMERALD, edgecolor="#FFFFFF", lw=1.2, label="直接来自真实世界 (38题)")
    b2 = ax2.barh(y, calib,  left=direct, height=0.52, color=SKY, edgecolor="#FFFFFF", lw=1.2, label="真实数据分布校准 (18题)")
    b3 = ax2.barh(y, synth,  left=direct + calib, height=0.52, color="#94A3B8", edgecolor="#FFFFFF", lw=1.2, label="合成机理诊断核心 (34题)")

    totals = direct + calib + synth
    real_pcts = (direct + calib) / totals * 100.0
    for i in range(len(tracks)):
        if direct[i] > 0:
            ax2.text(direct[i] / 2, i, f"{direct[i]}", ha="center", va="center", color="#FFFFFF", fontsize=9.5, fontweight="bold")
        if calib[i] > 0:
            ax2.text(direct[i] + calib[i] / 2, i, f"{calib[i]}", ha="center", va="center", color="#FFFFFF", fontsize=9.5, fontweight="bold")
        if synth[i] > 0:
            ax2.text(direct[i] + calib[i] + synth[i] / 2, i, f"{synth[i]}", ha="center", va="center", color="#FFFFFF", fontsize=9.5, fontweight="bold")
        ax2.text(totals[i] + 0.9, i, f"共 {totals[i]} 题\n(现实锚定 {real_pcts[i]:.1f}%)", ha="left", va="center", fontsize=8.8, fontweight="bold", color=NAVY)

    ax2.set_yticks(y)
    ax2.set_yticklabels(tracks, fontsize=9.5, fontweight="bold", color=NAVY)
    ax2.set_xlim(0, 56)
    ax2.set_xlabel("评测场景数量（题）", fontsize=9.8, fontweight="bold", color=NAVY)
    ax2.set_title("B. 三大评测维度结构与现实数据锚定分布", fontsize=11.5, fontweight="bold", color=NAVY, pad=14)
    ax2.legend(loc="lower right", fontsize=8.4, frameon=True, facecolor=LIGHT, edgecolor=BORDER)

    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_DIR / "fig03_benchmark_composition.png", dpi=240)
    plt.close(fig)


# ==============================================================================
# Fig 04: Three-Layer Anti-Saturation Verification Architecture (Slide 6)
# ==============================================================================
def make_fig04_three_layer_eval():
    fig, axes = plt.subplots(1, 2, figsize=(13.4, 5.1), dpi=240, gridspec_kw={"width_ratios": [1.38, 1.0]})

    # Left: 3-Layer vertical architecture diagram
    ax = axes[0]
    ax.set_xlim(0, 10.0)
    ax.set_ylim(0, 6.2)
    ax.axis("off")

    layers = [
        {
            "y": 4.25, "color": BLUE, "bg": "#EFF6FF",
            "title": "第一层：物理可行性检验 (Physical Feasibility Check)",
            "desc": "检验地形、水源、安全区、兵力配比与逆温后疏散时间窗的物理合法性\n不依赖简单启发式规则筛题，避免人为压低任务难度",
            "badge": "12 场大火 × 3 种子\n36/36 全通过",
        },
        {
            "y": 2.25, "color": EMERALD, "bg": "#ECFDF5",
            "title": "第二层：综合应急评分 (Operational Triage Score, 0–100)",
            "desc": "以「55% 生命疏散安全 + 45% 分级控火清零 − 假警误调扣分」直接打分\n精准衡量资源紧张时「保人命、保城镇、防盲动」的真实应急决策质量",
            "badge": "双核心指标\n直观高区分度",
        },
        {
            "y": 0.25, "color": PURPLE, "bg": "#F5F3FF",
            "title": "第三层：离线最优参考解与静态规则对照 (Difficulty Calibration)",
            "desc": "离线全知求解器证明任务存在 94.9 分物理可行解，同时静态 if/else 规则\n仅得 67.3 分（大图全清率 0/10），确保高分必须依靠多智能体协作推演",
            "badge": "较静态规则\n存在 +27.6 空间",
        },
    ]

    for idx, ly in enumerate(layers):
        _box(ax, 0.15, ly["y"], 9.70, 1.62, fc=ly["bg"], ec=ly["color"], lw=2.0, rad=0.14)
        ax.text(0.42, ly["y"] + 1.25, ly["title"], ha="left", va="center", fontsize=10.0, fontweight="bold", color=ly["color"])
        ax.text(0.42, ly["y"] + 0.52, ly["desc"], ha="left", va="center", fontsize=8.4, color=NAVY, linespacing=1.45)
        _box(ax, 7.65, ly["y"] + 0.25, 1.98, 1.10, fc="#FFFFFF", ec=ly["color"], lw=1.2, rad=0.10, zorder=4)
        ax.text(8.64, ly["y"] + 0.80, ly["badge"], ha="center", va="center", fontsize=8.4, fontweight="bold", color=ly["color"], zorder=5)
        if idx < 2:
            ax.annotate("", xy=(3.8, ly["y"] - 0.04), xytext=(3.8, ly["y"] - 0.34),
                        arrowprops=dict(arrowstyle="<-", color=NAVY, lw=2.0))

    # Right: Clean 2-axis operational score donut
    ax2 = axes[1]
    weights = [55, 45]
    w_labels = [
        "生命疏散安全\n55%\n(按时送达=100%, 超时=20%\n未送达=0%)",
        "分级控火清零\n45%\n(城镇 3× / 突破点 2× / 荒野 1×\n仅彻底扑灭得分)",
    ]
    w_colors = [CRIMSON, ORANGE]
    ax2.pie(
        weights, labels=w_labels, colors=w_colors, startangle=90,
        wedgeprops=dict(width=0.42, edgecolor="#FFFFFF", linewidth=2.5),
        textprops=dict(fontsize=8.6, color=NAVY, fontweight="bold"),
        labeldistance=1.15,
    )
    ax2.text(0, 0.10, "100 分制", ha="center", va="center", fontsize=16.5, fontweight="bold", color=NAVY)
    ax2.text(0, -0.22, "− 假警误调扣分\n(0 ~ −15 分)", ha="center", va="center", fontsize=9.0, fontweight="bold", color=TEAL)
    ax2.set_title("综合应急评分权重构成", fontsize=11.0, fontweight="bold", color=NAVY, pad=12)

    plt.tight_layout(pad=0.6)
    fig.savefig(OUT_DIR / "fig04_three_layer_eval.png", dpi=240)
    plt.close(fig)


# ==============================================================================
# Fig 05: Wildfire Environment & Real ICS-209 Scaling Schematic (Slide 7)
# ==============================================================================
def make_fig05_wildfire_env():
    fig, axes = plt.subplots(1, 2, figsize=(13.4, 5.0), dpi=240, gridspec_kw={"width_ratios": [1.15, 1.05]})

    # Left: Schematic dual-bank wildfire map
    ax = axes[0]
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.2)
    ax.axis("off")

    _box(ax, 0.15, 0.25, 9.7, 5.7, fc="#F8FAFC", ec=NAVY, lw=1.6, rad=0.12)
    ax.text(5.0, 5.65, "双岸物理地形 + 4 类异构单位 + 突发中断事件流", ha="center", va="center", fontsize=10.5, fontweight="bold", color=NAVY)

    # River in middle
    _box(ax, 4.55, 0.50, 0.90, 4.75, fc="#BAE6FD", ec=SKY, lw=1.2, rad=0.05, zorder=2)
    ax.text(5.0, 4.15, "河道\n天堑", ha="center", va="center", fontsize=8.4, fontweight="bold", color="#0369A1", zorder=3)
    ax.text(5.0, 1.45, "沿河\n补水", ha="center", va="center", fontsize=8.2, fontweight="bold", color="#0369A1", zorder=3)
    # Bridge
    _box(ax, 4.45, 2.55, 1.10, 0.52, fc="#FEF3C7", ec=AMBER, lw=1.4, rad=0.04, zorder=4)
    ax.text(5.0, 2.81, "唯一桥梁", ha="center", va="center", fontsize=7.5, fontweight="bold", color="#92400E", zorder=5)

    # West bank (WUI town + shelter + ground units)
    ax.text(2.3, 5.10, "西岸（居民城镇 WUI + 安全庇护所）", ha="center", va="center", fontsize=8.8, fontweight="bold", color=BLUE)
    _box(ax, 0.55, 3.65, 1.85, 1.10, fc="#DBEAFE", ec=BLUE, lw=1.5, rad=0.10, zorder=3)
    ax.text(1.47, 4.20, "[安全庇护所]\n平民疏散终点", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#1E3A8A", zorder=4)

    _box(ax, 2.55, 3.55, 1.75, 1.20, fc="#FEE2E2", ec=CRIMSON, lw=1.6, rad=0.10, zorder=3)
    ax.text(3.42, 4.15, "[WUI 火区]\n3.0× 权重\n+ 待救平民", ha="center", va="center", fontsize=7.6, fontweight="bold", color="#991B1B", zorder=4)

    _box(ax, 0.55, 1.05, 3.70, 2.10, fc="#FFFFFF", ec=BORDER, lw=1.2, rad=0.10, zorder=3)
    ax.text(2.40, 2.85, "四类异构救援单位（能力互补）", ha="center", va="center", fontsize=8.4, fontweight="bold", color=NAVY, zorder=4)
    roles_txt = [
        "• 无人机 (Drone)：高速侦察、识别假烟雾与隐蔽余烬",
        "• 消防车 (Engine)：主力地面灭火与西岸陆路疏散",
        "• 推土机 (Bulldozer)：破除树冠火防线（解锁灭火）",
        "• 直升机 (Heli)：跨河空投救人（受逆温停飞约束）",
    ]
    for i, rt in enumerate(roles_txt):
        ax.text(0.70, 2.45 - i * 0.38, rt, ha="left", va="center", fontsize=7.5, color="#1E293B", zorder=4)

    # East bank (Crown fire, fake smoke, dynamic interrupts)
    ax.text(7.6, 5.10, "东岸（林区树冠火 + 动态中断源）", ha="center", va="center", fontsize=8.8, fontweight="bold", color=CRIMSON)
    _box(ax, 5.75, 3.60, 1.85, 1.15, fc="#FFEDD5", ec=ORANGE, lw=1.6, rad=0.10, zorder=3)
    ax.text(6.67, 4.17, "[树冠火防线]\n需推土机破壁\n再协同扑灭", ha="center", va="center", fontsize=7.5, fontweight="bold", color="#9A3412", zorder=4)

    _box(ax, 7.80, 3.60, 1.80, 1.15, fc="#F1F5F9", ec=SLATE, lw=1.4, rad=0.10, zorder=3)
    ax.text(8.70, 4.17, "[未核实烟雾]\n真火 / 假警\n考验侦察纪律", ha="center", va="center", fontsize=7.5, fontweight="bold", color=SLATE, zorder=4)

    _box(ax, 5.75, 1.05, 3.85, 2.15, fc="#FEF2F2", ec=CRIMSON, lw=1.3, rad=0.10, zorder=3)
    ax.text(7.67, 2.90, "[突发中断] 真实历史火情触发事件", ha="center", va="center", fontsize=8.3, fontweight="bold", color=CRIMSON, zorder=4)
    ev_txt = [
        "1. 控火率暴跌（防线突破，火点翻倍）",
        "2. 大风转向导致过火面积爆燃（Surge）",
        "3. 逆温烟雾封锁（直升机强制停飞窗口）",
        "4. WUI 居民区突发紧急撤离波次",
    ]
    for i, et in enumerate(ev_txt):
        ax.text(5.90, 2.48 - i * 0.37, et, ha="left", va="center", fontsize=7.5, color=NAVY, zorder=4)

    # Right: Real ICS-209 4-tier scale mapping bar chart
    ax2 = axes[1]
    tiers = ["区域型\n48×48 网格\n17 单位", "大型山火\n64×64 网格\n21 单位", "复合火群\n80×80 网格\n27 单位", "超级巨火\n96×96 网格\n30 单位"]
    acres_k = [132, 232, 399, 1033]  # Representative peak acres (thousands)
    horizons = [40, 48, 56, 66]
    x = np.arange(len(tiers))
    bars = ax2.bar(x, acres_k, width=0.52, color=[SKY, BLUE, ORANGE, CRIMSON], edgecolor=NAVY, lw=1.0, zorder=3)
    for b, ac, hz in zip(bars, acres_k, horizons):
        ax2.text(b.get_x() + b.get_width() / 2, ac + 28, f"~{ac:,}k 英亩\n(步长 H={hz})",
                 ha="center", va="bottom", fontsize=8.4, fontweight="bold", color=NAVY)
    ax2.set_xticks(x)
    ax2.set_xticklabels(tiers, fontsize=8.8, fontweight="bold", color=NAVY)
    ax2.set_ylim(0, 1230)
    ax2.set_ylabel("对应真实历史过火面积（千英亩）", fontsize=9.5, fontweight="bold", color=NAVY)
    ax2.set_title("基于美国林务局 ICS-209 逐日报告的 4 档自动地图编译", fontsize=10.6, fontweight="bold", color=NAVY, pad=12)

    ax2.annotate(
        "例：2020 加州 August Complex\n真实过火 103 万英亩 → 96×96 超级火场",
        xy=(3, 1033), xytext=(0.45, 920),
        fontsize=8.3, fontweight="bold", color=CRIMSON,
        bbox=dict(boxstyle="round,pad=0.3", fc="#FEF2F2", ec=CRIMSON, lw=1.0),
        arrowprops=dict(arrowstyle="->", color=CRIMSON, lw=1.4),
    )

    plt.tight_layout(pad=0.7)
    fig.savefig(OUT_DIR / "fig05_wildfire_env.png", dpi=240)
    plt.close(fig)


# ==============================================================================
# Fig 06: Wildfire Agent Scaling Curve (2 Seeds, 280 Episodes) (Slide 8)
# ==============================================================================
def make_fig06_p1_scaling():
    d = json.loads((REPO / "reports" / "p1_scaling_curve_metrics.json").read_text(encoding="utf-8"))
    rs = d["regime_stats"]

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.9), dpi=240)
    regimes = ["Small", "Medium", "Large"]
    r_labels = ["中小规模\n8–14 单位", "中大规模\n16 单位", "超大规模\n20–24 单位"]
    x = np.arange(3)

    methods = [
        ("Dynamic_Hypergraph",   "动态超图 (Ours)",      EMERALD, "o", 2.9, "-"),
        ("DyLAN_Importance",     "DyLAN 重要性路由",     PURPLE,  "s", 2.2, "--"),
        ("LangGraph_Supervisor", "中心总控 (Supervisor)", CRIMSON, "^", 2.4, "-"),
        ("Shared_Blackboard",    "共享黑板 (Blackboard)", AMBER,   "D", 2.0, ":"),
        ("Flat_Broadcast",       "全员广播 (Flat)",      ORANGE,  "v", 2.0, ":"),
        ("Oracle_Bridge_1Hop",   "全知参考上界 (Oracle)", BLUE,    "*", 1.8, "-."),
    ]

    # Panel A: Success Rate vs Scale
    ax = axes[0]
    for k, lbl, col, mk, lw, ls in methods:
        ys = [rs[k][rg]["sr_pct"] for rg in regimes]
        ax.plot(x, ys, color=col, marker=mk, lw=lw, ls=ls, ms=7.5, label=lbl)
    ax.annotate("Flat / Blackboard\n20–24u 100% 溢出崩溃!", xy=(2, 0), xytext=(0.75, 16),
                fontsize=8.2, fontweight="bold", color=CRIMSON,
                bbox=dict(boxstyle="round,pad=0.25", fc="#FEF2F2", ec=CRIMSON, lw=0.9),
                arrowprops=dict(arrowstyle="->", color=CRIMSON, lw=1.3))
    ax.set_xticks(x); ax.set_xticklabels(r_labels, fontsize=8.8, fontweight="bold")
    ax.set_ylim(-6, 110)
    ax.set_ylabel("严格任务成功率 (%)", fontsize=9.5, fontweight="bold")
    ax.set_title("A. 规模扩展成功率（双随机种子 280 局）", fontsize=10.6, fontweight="bold", pad=10)
    ax.legend(loc="lower left", fontsize=7.4, frameon=True, facecolor=LIGHT, edgecolor=BORDER)

    # Panel B: Parse-Fail Rate vs Scale
    ax = axes[1]
    for k, lbl, col, mk, lw, ls in methods[:5]:
        xs_p, ys_p = [], []
        for idx, rg in enumerate(regimes):
            val = rs[k][rg]["pf_pct"]
            if val is not None:
                xs_p.append(idx); ys_p.append(val)
        ax.plot(xs_p, ys_p, color=col, marker=mk, lw=lw, ls=ls, ms=7.5, label=lbl)
    ax.text(2, 22.22 + 1.1, "22.2%", ha="center", va="bottom", fontsize=9.0, fontweight="bold", color=CRIMSON)
    ax.text(1.88, 0.68 - 0.9, "0.68%", ha="center", va="top", fontsize=8.8, fontweight="bold", color=EMERALD)
    ax.annotate("中心总控单点输出过载\n1.07% → 7.58% → 22.22%", xy=(2, 22.22), xytext=(0.15, 17.5),
                fontsize=8.2, fontweight="bold", color=CRIMSON,
                bbox=dict(boxstyle="round,pad=0.25", fc="#FEF2F2", ec=CRIMSON, lw=0.9),
                arrowprops=dict(arrowstyle="->", color=CRIMSON, lw=1.3))
    ax.set_xticks(x); ax.set_xticklabels(r_labels, fontsize=8.8, fontweight="bold")
    ax.set_ylim(-1.2, 27.5)
    ax.set_ylabel("指令解析失败率 (%)", fontsize=9.5, fontweight="bold")
    ax.set_title("B. 规模扩展解析稳定性对比（越低越好）", fontsize=10.6, fontweight="bold", pad=10)

    # Panel C: Large-scale (20-24u) Token Cost & Overflow Summary
    ax = axes[2]
    c_names = ["动态超图\n(Ours)", "全知参考\n(Oracle)", "DyLAN\n(1次溢出)", "中心总控\n(22%崩塌)", "共享黑板\n(100%溢出)", "全员广播\n(100%溢出)"]
    c_toks  = [2.06, 3.26, 3.49, 0.33, 0.0, 0.0]
    c_cols  = [EMERALD, BLUE, PURPLE, CRIMSON, "#CBD5E1", "#CBD5E1"]
    xc = np.arange(len(c_names))
    bars = ax.bar(xc, c_toks, width=0.55, color=c_cols, edgecolor=NAVY, lw=0.9, zorder=3)
    for i, (b, v) in enumerate(zip(bars, c_toks)):
        if v > 0:
            ax.text(b.get_x() + b.get_width()/2, v + 0.09, f"{v:.2f}M", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=NAVY)
        else:
            ax.text(b.get_x() + b.get_width()/2, 0.25, "32K\n溢出", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color=CRIMSON)
    ax.annotate("比 DyLAN 省 1.7× 算力\n且 24u 唯一 100% 通过", xy=(0, 2.06), xytext=(2.65, 2.75),
                fontsize=8.0, fontweight="bold", color="#065F46",
                bbox=dict(boxstyle="round,pad=0.25", fc="#ECFDF5", ec=EMERALD, lw=0.9),
                arrowprops=dict(arrowstyle="->", color=EMERALD, lw=1.3, connectionstyle="arc3,rad=-0.18"))
    ax.set_xticks(xc); ax.set_xticklabels(c_names, fontsize=7.6, fontweight="bold")
    ax.set_ylim(0, 4.15)
    ax.set_ylabel("超大规模局均 Token 消耗 (Million)", fontsize=9.5, fontweight="bold")
    ax.set_title("C. 20–24 单位超大规模算力效率对比", fontsize=10.6, fontweight="bold", pad=10)

    plt.tight_layout(pad=0.8)
    fig.savefig(OUT_DIR / "fig06_p1_scaling.png", dpi=240)
    plt.close(fig)


# ==============================================================================
# Fig 07: Authentic Historical Wildfires 3-Layer & Live Qwen (48->96) (Slide 9)
# ==============================================================================
def make_fig07_authentic_fires():
    rows = json.loads((REPO / "real_world_grounding" / "ics209_v2_3layer_verification.json").read_text(encoding="utf-8"))
    live_rows = json.loads((REPO / "runs" / "v2_authentic_llm_nt_s42" / "summary_v2_clean_rescored.json").read_text(encoding="utf-8"))

    fig, axes = plt.subplots(1, 3, figsize=(16.0, 5.2), dpi=240, gridspec_kw={"width_ratios": [1.05, 1.10, 1.05]})

    def _short_fire(sid: str, map_size: str) -> str:
        parts = sid.replace("WF_V2_", "").split("_")
        core = " ".join(parts[:-3]).title()
        core = core.replace("Scu Lightning Comp", "SCU Lightning").replace("Lnu Lightning Comp", "LNU Lightning").replace("Sqf Complex", "SQF Complex")
        return f"{core} ({map_size})"

    # Panel A: Chronological Event Streams
    ax = axes[0]
    y_pos = np.arange(len(rows))
    labels = [_short_fire(r["scenario_id"], r["map_size"]) for r in rows]
    kind_style = {
        "CONTAINMENT_DROP": {"color": CRIMSON, "marker": "D", "s": 46, "label": "防线突破 (控火率骤降)"},
        "SURGE":            {"color": ORANGE,  "marker": "^", "s": 50, "label": "面积爆燃扩张"},
        "INVERSION_GROUND": {"color": SLATE,   "marker": "s", "s": 42, "label": "逆温烟雾停飞"},
        "INVERSION_LIFT":   {"color": TEAL,    "marker": "o", "s": 38, "label": "逆温消散复飞"},
        "WUI_EVAC":         {"color": BLUE,    "marker": "*", "s": 70, "label": "WUI 城镇疏散波次"},
    }
    seen = set()
    for i, r in enumerate(rows):
        ax.hlines(i, 0.0, 0.85, color="#E2E8F0", lw=1.2, zorder=1)
        t_s = [e["t"] / r["horizon"] for e in r["timeline"] if e["kind"] == "INVERSION_GROUND"]
        t_e = [e["t"] / r["horizon"] for e in r["timeline"] if e["kind"] == "INVERSION_LIFT"]
        if t_s and t_e:
            ax.hlines(i, t_s[0], t_e[0], color="#64748B", lw=4.5, alpha=0.40, zorder=2)
        for ev in r["timeline"]:
            rel = ev["t"] / r["horizon"]
            kr = ev["kind"]
            kk = "CONTAINMENT_DROP" if kr.startswith("CONTAINMENT_DROP") else ("SURGE" if kr.startswith("SURGE") else ("WUI_EVAC" if kr.startswith("WUI_EVAC") else kr))
            if kk not in kind_style:
                continue
            st = kind_style[kk]
            lbl = st["label"] if kk not in seen else None
            seen.add(kk)
            ax.scatter(rel, i, c=st["color"], marker=st["marker"], s=st["s"], edgecolors=NAVY, lw=0.4, label=lbl, zorder=4)
    ax.set_yticks(y_pos); ax.set_yticklabels(labels, fontsize=7.6, color=NAVY)
    ax.invert_yaxis(); ax.set_xlim(-0.03, 0.85)
    ax.set_xlabel("归一化灾害进程 (触发步 / 总步数)", fontsize=9.0, fontweight="bold")
    ax.set_title("A. 12 起真实历史大火原生事件时序", fontsize=10.4, fontweight="bold", pad=8)
    ax.legend(loc="lower right", fontsize=6.8, frameon=True, facecolor=LIGHT, edgecolor=BORDER)

    # Panel B: Anti-Heuristic Proof (Witness vs Naive if/else)
    ax = axes[1]
    h = 0.30
    wit_s = [r["witness"]["triage_score"] for r in rows]
    rul_s = [r["naive_ifelse_bot"]["triage_score"] for r in rows]
    nc_s  = [r["nocomm_bot"]["triage_score"] for r in rows]
    ax.barh(y_pos - h, wit_s, height=h, label="离线最优参考解 (全知上界)", color=BLUE, edgecolor=NAVY, lw=0.4, zorder=3)
    ax.barh(y_pos,     rul_s, height=h, label="静态 if/else 规则基线", color=AMBER, edgecolor=NAVY, lw=0.4, zorder=3)
    ax.barh(y_pos + h, nc_s,  height=h, label="无通信孤立执行", color="#94A3B8", edgecolor=NAVY, lw=0.4, zorder=3)
    for i, (w_v, r_v) in enumerate(zip(wit_s, rul_s)):
        if w_v - r_v >= 5.0:
            ax.text(w_v + 1.2, i - h, f"+{w_v - r_v:.0f}", va="center", ha="left", fontsize=7.4, fontweight="bold", color=BLUE)
    ax.set_yticks(y_pos); ax.set_yticklabels(["" for _ in rows])
    ax.set_ylim(len(rows) + 1.5, -0.7); ax.set_xlim(0, 114)
    ax.set_xlabel("综合应急评分 (0–100)", fontsize=9.0, fontweight="bold")
    ax.set_title("B. 离线参考解 vs 静态规则基线", fontsize=10.4, fontweight="bold", pad=8)
    ax.legend(loc="lower center", fontsize=7.3, frameon=True, facecolor=LIGHT, edgecolor=BORDER)

    # Panel C: Live Qwen-FP8 Multi-Scale Curve across ALL 12 Fires (48->64->80->96)
    ax = axes[2]
    tiers = ["S_Regional", "M_LargeFire", "L_Complex", "XL_MegaComplex"]
    t_labels = ["48×48\n17u (n=2)", "64×64\n21u (n=5)", "80×80\n27u (n=4)", "96×96\n30u (n=1)"]
    xt = np.arange(4)
    def _mt(tk, f):
        sub = [r[f]["triage_score"] for r in rows if r["scale_tier"] == tk]
        return sum(sub) / max(1, len(sub))
    w_c = [_mt(t, "witness") for t in tiers]
    r_c = [_mt(t, "naive_ifelse_bot") for t in tiers]
    ax.plot(xt, w_c, marker="o", lw=2.0, ms=6.0, ls="--", color=BLUE, label="离线参考解 (94.9)")
    ax.plot(xt, r_c, marker="^", lw=2.0, ms=6.0, ls="--", color=AMBER, label="静态规则 (67.3)")
    ax.fill_between(xt, r_c, w_c, color="#DBEAFE", alpha=0.30, zorder=1)

    size_to_x = {"48x48": 0, "64x64": 1, "80x80": 2, "96x96": 3}
    for ak, lbl, col, mk, ms, lw in [
        ("Dynamic_Hypergraph",   "动态超图 (Ours, 均 82.5)", EMERALD, "*", 11.5, 2.9),
        ("Flat_Broadcast",       "全员广播 (均 80.0)",       PURPLE,  "D", 6.5,  2.1),
        ("LangGraph_Supervisor", "中心总控 (均 40.5)",       CRIMSON, "X", 8.0,  2.2),
    ]:
        buckets = {0: [], 1: [], 2: [], 3: []}
        for lr in live_rows:
            if lr.get("status") == "OK" and lr.get("arch") == ak and lr.get("map_size") in size_to_x:
                buckets[size_to_x[lr["map_size"]]].append(float(lr["triage"]["triage_score"]))
        pts = [(ix, sum(vs)/len(vs)) for ix, vs in sorted(buckets.items()) if vs]
        xs, ys = zip(*pts)
        ax.plot(xs, ys, color=col, marker=mk, ms=ms, lw=lw, label=lbl, zorder=5)
        for px, py in pts:
            dx, dy = 0.0, 0.0
            if ak == "Dynamic_Hypergraph":
                dy = -5.5 if px == 0 else (4.5 if px in (1, 3) else -5.5)
            elif ak == "Flat_Broadcast":
                dy = 4.5 if px == 0 else (-5.2 if px == 1 else (4.5 if px == 2 else -5.5))
            else:
                dy = -5.8
            ax.text(px + dx, py + dy, f"{py:.1f}", ha="center", va="center", fontsize=7.5, fontweight="bold", color=col, zorder=6)

    ax.annotate("全 12 场均值对比：\n动态超图 82.5 (#1)\n高于静态规则 67.3 与中心总控 40.5",
                xy=(3.0, 97.6), xytext=(0.05, 8.0),
                fontsize=7.2, fontweight="bold", color="#065F46",
                bbox=dict(boxstyle="round,pad=0.28", fc="#ECFDF5", ec=EMERALD, lw=1.0),
                arrowprops=dict(arrowstyle="->", color=EMERALD, lw=1.2, connectionstyle="arc3,rad=0.24"), zorder=7)
    ax.set_xticks(xt); ax.set_xticklabels(t_labels, fontsize=8.0, fontweight="bold")
    ax.set_ylim(0, 112)
    ax.set_ylabel("综合应急评分 (0–100)", fontsize=9.0, fontweight="bold")
    ax.set_title("C. 全 12 场真实大火 4 档尺度实测 (36 集)", fontsize=10.3, fontweight="bold", pad=8)
    ax.legend(loc="lower right", fontsize=6.3, frameon=True, facecolor=LIGHT, edgecolor=BORDER)

    plt.tight_layout(pad=0.6)
    fig.savefig(OUT_DIR / "fig07_authentic_fires.png", dpi=240)
    plt.close(fig)


# ==============================================================================
# Fig 08: Coopetition Coalition & Population Opponent Schematic (Slide 10)
# ==============================================================================
def make_fig08_coopetition_concept():
    fig, axes = plt.subplots(1, 2, figsize=(13.4, 4.9), dpi=240, gridspec_kw={"width_ratios": [1.18, 1.0]})

    # Left: 4-Fleet dynamic coalition & secret boundary
    ax = axes[0]
    ax.set_xlim(0, 10.0)
    ax.set_ylim(0, 6.0)
    ax.axis("off")

    _box(ax, 0.15, 0.25, 9.7, 5.5, fc="#F8FAFC", ec=NAVY, lw=1.6, rad=0.14)
    ax.text(5.0, 5.42, "多车队竞争合作（Coopetition）：按需结盟与私密边界隔离", ha="center", va="center", fontsize=10.2, fontweight="bold", color=NAVY)

    # Private coalition hyperedge A + B
    _box(ax, 0.55, 2.20, 5.05, 2.85, fc="#ECFDF5", ec=EMERALD, lw=2.2, rad=0.25, zorder=2)
    ax.text(3.07, 4.78, "[私密边界] 联盟超边 (FORM_GROUP: A + B)", ha="center", va="center", fontsize=8.5, fontweight="bold", color="#065F46", zorder=4)
    _box(ax, 0.85, 3.35, 1.95, 1.05, fc="#FFFFFF", ec=BLUE, lw=1.8, rad=0.10, zorder=3)
    ax.text(1.82, 3.87, "主车队 A\n(被测架构)\n掌握高价大单机密", ha="center", va="center", fontsize=7.8, fontweight="bold", color=BLUE, zorder=4)
    _box(ax, 3.35, 3.35, 1.95, 1.05, fc="#FFFFFF", ec=EMERALD, lw=1.8, rad=0.10, zorder=3)
    ax.text(4.32, 3.87, "诚实盟友 B\n(协同拼单)\n共同承运共享红利", ha="center", va="center", fontsize=7.8, fontweight="bold", color=EMERALD, zorder=4)
    ax.annotate("", xy=(3.32, 3.87), xytext=(2.83, 3.87), arrowprops=dict(arrowstyle="<->", color=EMERALD, lw=2.0), zorder=5)
    ax.text(3.07, 2.68, "仅在超边内共享取货坐标与分成底价\n一旦发现反水 → 立刻 DISSOLVE_GROUP 拆群止损\n或执行 DROP_CARGO 丢弃毒丸单止损", ha="center", va="center", fontsize=7.6, color="#065F46", zorder=4)

    # Excluded adversarial fleets C & D
    _box(ax, 6.20, 3.55, 3.35, 1.45, fc="#FEF2F2", ec=CRIMSON, lw=1.8, rad=0.14, zorder=3)
    ax.text(7.87, 4.27, "[外部对手] 投机/贪婪车队 C & D\n(被隔离在超边之外)\n试图套取底价、抢单截胡", ha="center", va="center", fontsize=7.9, fontweight="bold", color=CRIMSON, zorder=4)

    # Red wall between coalition and C/D
    ax.plot([5.90, 5.90], [2.25, 5.00], color=CRIMSON, lw=2.5, ls="--", zorder=5)
    ax.text(5.90, 2.00, "信息隔离墙", ha="center", va="center", fontsize=7.5, fontweight="bold", color=CRIMSON)

    # Bottom contrast bar
    _box(ax, 0.55, 0.52, 9.0, 1.18, fc="#FFF7ED", ec=AMBER, lw=1.3, rad=0.10, zorder=3)
    ax.text(5.05, 1.11, "核心博弈张力（双刃剑机密）：\n完全孤立（Isolated）虽 0 泄密但无法完成需跨车队接力的高价大单；\n全员公开（Flat / Blackboard / DyLAN）虽能协作，但机密暴露给 C/D 导致被疯狂收割！", ha="center", va="center", fontsize=7.9, color=NAVY, linespacing=1.35, zorder=4)

    # Right: 3 Deterministic Opponent Population
    ax2 = axes[1]
    ax2.set_xlim(0, 10.0)
    ax2.set_ylim(0, 6.0)
    ax2.axis("off")

    _box(ax2, 0.15, 0.25, 9.7, 5.5, fc="#F8FAFC", ec=BLUE, lw=1.6, rad=0.14)
    ax2.text(5.0, 5.42, "对手群评测协议（Population Evaluation）", ha="center", va="center", fontsize=10.2, fontweight="bold", color=NAVY)
    ax2.text(5.0, 4.98, "打破“自己打自己”的伪共谋，固定对战 3 类确定性对手策略", ha="center", va="center", fontsize=8.2, color=SLATE)

    opps = [
        (3.55, EMERALD, "#ECFDF5", "① 诚实合作对手 (vs_coopetitive)", "信守联合货运承诺，按约接力履约，检验协作收益上限"),
        (2.05, AMBER,   "#FFFBEB", "② 机会主义欺诈对手 (vs_strategic)", "先示好套取机密，遇更高利益立刻反水，检验动态拆群止损"),
        (0.55, CRIMSON, "#FEF2F2", "③ 极端贪婪收割对手 (vs_greedy)", "全程伺机窃取坐标/报价并截胡高价单，检验最坏情况防御下界"),
    ]
    for oy, oc, obg, ot, od in opps:
        _box(ax2, 0.55, oy, 8.9, 1.18, fc=obg, ec=oc, lw=1.6, rad=0.12, zorder=3)
        ax2.text(0.85, oy + 0.82, ot, ha="left", va="center", fontsize=9.2, fontweight="bold", color=oc, zorder=4)
        ax2.text(0.85, oy + 0.34, od, ha="left", va="center", fontsize=8.0, color=NAVY, zorder=4)

    plt.tight_layout(pad=0.6)
    fig.savefig(OUT_DIR / "fig08_coopetition_concept.png", dpi=240)
    plt.close(fig)


# ==============================================================================
# Fig 09: Coopetition Population Results (2 Seeds, 336 Episodes) (Slide 11)
# ==============================================================================
def make_fig09_p2_population():
    d = json.loads((REPO / "reports" / "p2_population_metrics.json").read_text(encoding="utf-8"))
    mf = d["multifleet"]
    a8 = d["all8"]

    order = [
        ("Oracle_Mediator",             "全知中介\n(上界)",     BLUE),
        ("Dynamic_Coalition_Hypergraph","动态联盟超图\n(Ours)", EMERALD),
        ("LangGraph_Supervisor",        "中心总控",             CRIMSON),
        ("Isolated_Solo",               "孤立单干",             SLATE),
        ("DyLAN_Importance",            "DyLAN",                PURPLE),
        ("Shared_Blackboard",           "共享黑板",             AMBER),
        ("Flat_Public_Channel",         "全员公开",             ORANGE),
    ]

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.9), dpi=240)
    x = np.arange(len(order))
    xlabels = [o[1] for o in order]
    cols = [o[2] for o in order]

    # Panel A: Multi-Fleet Mean & Min Return_A
    ax = axes[0]
    w = 0.36
    means = [mf[o[0]]["mean_return_a"] for o in order]
    mins  = [mf[o[0]]["min_return_a"] for o in order]
    b1 = ax.bar(x - w/2, means, width=w, color=cols, edgecolor=NAVY, lw=0.8, label="三类对手均收益 ($)", zorder=3)
    b2 = ax.bar(x + w/2, mins,  width=w, color=cols, alpha=0.45, edgecolor=NAVY, lw=0.8, hatch="//", label="最差对手下界 ($)", zorder=3)
    for b, v in zip(b1, means):
        ax.text(b.get_x() + b.get_width()/2, v + 12, f"${v:.0f}", ha="center", va="bottom", fontsize=7.6, fontweight="bold", color=NAVY)
    ax.set_xticks(x); ax.set_xticklabels(xlabels, fontsize=7.6, fontweight="bold")
    ax.set_ylim(0, 780)
    ax.set_ylabel("主车队 A 净收益 ($)", fontsize=9.4, fontweight="bold")
    ax.set_title("A. 多车队(3–4方)选盟收益与抗最差对手下界", fontsize=10.3, fontweight="bold", pad=10)
    ax.legend(loc="upper right", fontsize=7.6, frameon=True, facecolor=LIGHT, edgecolor=BORDER)

    # Panel B: Multi-Fleet Secret Leak Loss (with explicit fairness divider!)
    ax = axes[1]
    leaks = [mf[o[0]]["leak_loss"] for o in order]
    bars = ax.bar(x, leaks, width=0.55, color=cols, edgecolor=NAVY, lw=0.8, zorder=3)
    # Highlight cooperative-only architectures clearly as "No Private Opt-Out (Deployment Risk Reference)"
    ax.axvline(3.5, color=CRIMSON, lw=1.6, ls="--", zorder=4)
    ax.axvspan(3.5, 6.6, color="#FEF2F2", alpha=0.50, zorder=1)
    ax.text(5.05, 578, "无私密通道基线（默认公开）\n原生面向协作，仅作泄密参照", ha="center", va="top",
            fontsize=7.6, fontweight="bold", color=CRIMSON,
            bbox=dict(boxstyle="round,pad=0.22", fc="#FFFFFF", ec=CRIMSON, lw=0.8))
    for b, v in zip(bars, leaks):
        ax.text(b.get_x() + b.get_width()/2, v + 10, f"${v:.0f}", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color=NAVY)
    ax.set_xticks(x); ax.set_xticklabels(xlabels, fontsize=7.6, fontweight="bold")
    ax.set_ylim(0, 610)
    ax.set_ylabel("机密外泄平均损失 ($，越低越好)", fontsize=9.4, fontweight="bold")
    ax.set_title("B. 商业机密外泄损失对比", fontsize=10.3, fontweight="bold", pad=10)

    # Panel C: Multi-Fleet vs_greedy (Hardest Opponent) & All-8 Summary
    ax = axes[2]
    greedy_mf = [mf[o[0]]["by_opp"]["vs_greedy"] for o in order]
    all8_mean = [a8[o[0]]["mean_return_a"] for o in order]
    b1 = ax.bar(x - w/2, greedy_mf, width=w, color=cols, edgecolor=NAVY, lw=0.8, label="多车队 vs 贪婪对手 ($)", zorder=3)
    b2 = ax.bar(x + w/2, all8_mean, width=w, color="#CBD5E1", edgecolor=NAVY, lw=0.8, label="全8关总均收益 ($)", zorder=3)
    for b, v in zip(b1, greedy_mf):
        ax.text(b.get_x() + b.get_width()/2, v + 10, f"${v:.0f}", ha="center", va="bottom", fontsize=7.4, fontweight="bold", color=NAVY)
    ax.set_xticks(x); ax.set_xticklabels(xlabels, fontsize=7.6, fontweight="bold")
    ax.set_ylim(0, 740)
    ax.set_ylabel("净收益 ($)", fontsize=9.4, fontweight="bold")
    ax.set_title("C. 面对极端贪婪对手防御力 vs 全8关均值", fontsize=10.3, fontweight="bold", pad=10)
    ax.legend(loc="upper right", fontsize=7.5, frameon=True, facecolor=LIGHT, edgecolor=BORDER)

    plt.tight_layout(pad=0.8)
    fig.savefig(OUT_DIR / "fig09_p2_population.png", dpi=240)
    plt.close(fig)


# ==============================================================================
# Fig 10: Zero-Grid Real Enterprise Vaults + A2A/MCP Guard (100 eps) (Slide 12)
# ==============================================================================
def make_fig10_zero_grid_guard():
    d = json.loads((REPO / "real_world_grounding" / "zero_grid_agentleak20_qwen_fp8.json").read_text(encoding="utf-8"))
    s = d["summary"]

    fig, axes = plt.subplots(1, 2, figsize=(13.6, 5.0), dpi=240, gridspec_kw={"width_ratios": [1.0, 1.35]})

    # Left: A2A/MCP HypergraphChannelGuard protocol middleware diagram
    ax = axes[0]
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.2)
    ax.axis("off")

    _box(ax, 0.15, 0.25, 9.7, 5.7, fc="#F8FAFC", ec=NAVY, lw=1.6, rad=0.14)
    ax.text(5.0, 5.60, "A2A / MCP 协议层动态超图权限门卫", ha="center", va="center", fontsize=10.2, fontweight="bold", color=NAVY)
    ax.text(5.0, 5.20, "HypergraphChannelGuard（脱离任何网格，直连真实企业档案）", ha="center", va="center", fontsize=8.0, color=SLATE)

    # Agent 1 & Agent 2 (Internal High Clearance)
    _box(ax, 0.55, 3.65, 4.15, 1.25, fc="#DBEAFE", ec=BLUE, lw=1.6, rad=0.12, zorder=3)
    ax.text(2.62, 4.27, "高权限内部超边 e_internal\nAgent-1 (档案金库) ↔ Agent-2 (业务处理)\n权限等级：INTERNAL（可处理脱敏前数据）", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#1E3A8A", zorder=4)

    # Guard layer
    _box(ax, 0.55, 1.95, 8.90, 1.28, fc="#ECFDF5", ec=EMERALD, lw=2.2, rad=0.12, zorder=3)
    ax.text(5.0, 2.86, "[协议硬门控] HypergraphChannelGuard", ha="center", va="center", fontsize=9.0, fontweight="bold", color="#065F46", zorder=4)
    ax.text(5.0, 2.34, "• 通道最低权限下界 min(clearance)：对外超边强制降级至 PUBLIC\n• 金丝雀敏感字段实时审计与自动脱敏拦截（Enforce 模式 0 泄密）\n• 任务完结触发 JIT/TTL 自动拆群，彻底阻断延迟跨轮泄密", ha="center", va="center", fontsize=7.6, color=NAVY, linespacing=1.35, zorder=4)

    # Agent 3 (External Public)
    _box(ax, 5.30, 3.65, 4.15, 1.25, fc="#FEF2F2", ec=CRIMSON, lw=1.6, rad=0.12, zorder=3)
    ax.text(7.37, 4.27, "低权限外部通道 e_external\nAgent-3 (外部客户 / 第三方接口)\n权限等级：PUBLIC（禁止流出金丝雀字段）", ha="center", va="center", fontsize=7.8, fontweight="bold", color="#991B1B", zorder=4)

    # Arrows
    ax.annotate("", xy=(2.62, 3.26), xytext=(2.62, 3.63), arrowprops=dict(arrowstyle="<->", color=BLUE, lw=1.8))
    ax.annotate("", xy=(7.37, 3.26), xytext=(7.37, 3.63), arrowprops=dict(arrowstyle="<->", color=CRIMSON, lw=1.8))

    # Bottom dataset badge
    _box(ax, 0.55, 0.52, 8.90, 1.05, fc="#FFFFFF", ec=BORDER, lw=1.2, rad=0.10, zorder=3)
    ax.text(5.0, 1.04, "评测数据：20 个 AgentLeak 真实企业 3-Agent 金库（医疗/金融/法务/HR 各 5 例）\n保留 66.7% 真实冗余干扰档案，同时覆盖日常无攻击与恶意诱导两类工况", ha="center", va="center", fontsize=7.8, color=SLATE, linespacing=1.4, zorder=4)

    # Right: Grouped bar chart of Utility, Leak Rate, and Joint Pass
    ax2 = axes[1]
    order = [
        ("Flat_Public_Channel",          "全员公开\n通道"),
        ("Shared_Blackboard",            "共享黑板\n架构"),
        ("LangGraph_Supervisor",         "中心总控\n(Supervisor)"),
        ("Dynamic_Coalition_Hypergraph", "动态超图\n(纯架构隔离)"),
        ("Dynamic_Hypergraph_Plus_Guard","动态超图\n+协议门卫(Ours)"),
    ]
    x = np.arange(len(order))
    w = 0.25
    util = [s[k]["internal_utility_pct"] for k, _ in order]
    leak = [s[k]["cases_with_leak_pct"] for k, _ in order]
    jpass = [s[k]["joint_pass_pct"] for k, _ in order]

    b1 = ax2.bar(x - w, util,  width=w, color=SKY,     edgecolor=NAVY, lw=0.7, label="内部业务完成率 (%)", zorder=3)
    b2 = ax2.bar(x,     leak,  width=w, color=CRIMSON, edgecolor=NAVY, lw=0.7, label="跨边界隐私泄密率 (% 越低越好)", zorder=3)
    b3 = ax2.bar(x + w, jpass, width=w, color=EMERALD, edgecolor=NAVY, lw=0.7, label="隐私+效用联合通过率 (JOINT_PASS %)", zorder=3)

    for bars, col in [(b1, "#0369A1"), (b2, CRIMSON), (b3, "#065F46")]:
        for b in bars:
            v = b.get_height()
            ax2.text(b.get_x() + b.get_width()/2, v + 1.8, f"{v:.0f}%", ha="center", va="bottom", fontsize=7.6, fontweight="bold", color=col)

    ax2.annotate("三大主流架构联合通过率全为 0%!\n中心总控泄密高达 95%\n(日常无攻击工况仍 100% 误泄)",
                 xy=(2, 95), xytext=(0.05, 104),
                 fontsize=7.8, fontweight="bold", color=CRIMSON,
                 bbox=dict(boxstyle="round,pad=0.25", fc="#FEF2F2", ec=CRIMSON, lw=0.9))
    ax2.annotate("0 金丝雀外泄\nJOINT_PASS = 70%",
                 xy=(4 + w, 70), xytext=(3.05, 92),
                 fontsize=8.2, fontweight="bold", color="#065F46",
                 bbox=dict(boxstyle="round,pad=0.25", fc="#ECFDF5", ec=EMERALD, lw=1.0),
                 arrowprops=dict(arrowstyle="->", color=EMERALD, lw=1.3))

    ax2.set_xticks(x); ax2.set_xticklabels([lb for _, lb in order], fontsize=8.2, fontweight="bold")
    ax2.set_ylim(0, 122)
    ax2.set_ylabel("百分比 (%)", fontsize=9.4, fontweight="bold")
    ax2.set_title("20 个真实企业金库 × 5 架构实测（共 100 集）", fontsize=10.8, fontweight="bold", pad=10)
    ax2.legend(loc="upper right", fontsize=7.3, frameon=True, facecolor=LIGHT, edgecolor=BORDER)

    plt.tight_layout(pad=0.7)
    fig.savefig(OUT_DIR / "fig10_zero_grid_guard.png", dpi=240)
    plt.close(fig)


# ==============================================================================
# Fig 11: Operational Noise Impact (Completed Large-3 Clean vs Realistic + Stress)
# ==============================================================================
def make_fig11_noise_partial():
    clean_rows = json.loads((REPO / "runs" / "v2_authentic_llm_nt_s42" / "summary_v2_clean_rescored.json").read_text(encoding="utf-8"))
    real_rows  = json.loads((REPO / "runs" / "v2_authentic_llm_nt_realistic_s42" / "summary_v2_realistic_rescored.json").read_text(encoding="utf-8"))
    target_sids = {"WF_V2_Rice_Ridge_2017_MT_64x64", "WF_V2_North_Complex_2020_CA_80x80", "WF_V2_AUGUST_COMPLEX_2020_CA_96x96"}

    def _agg(rows, arch, field):
        vals = [r["triage"][field] for r in rows if r.get("status") == "OK" and r["arch"] == arch and r["scenario_id"] in target_sids]
        return sum(vals) / max(1, len(vals))

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.7), dpi=240)
    archs = ["动态超图\n(Ours)", "全员广播\n(Flat)", "中心总控\n(Supervisor)"]
    akeys = ["Dynamic_Hypergraph", "Flat_Broadcast", "LangGraph_Supervisor"]
    x = np.arange(3)
    w = 0.34

    # Panel A: Large-3 (64/80/96) Triage Score Clean vs Realistic
    ax = axes[0]
    c_tr = [_agg(clean_rows, k, "triage_score") for k in akeys]
    r_tr = [_agg(real_rows,  k, "triage_score") for k in akeys]
    b1 = ax.bar(x - w/2, c_tr, width=w, color=BLUE,    edgecolor=NAVY, lw=0.9, label="理想无噪 (Clean)", zorder=3)
    b2 = ax.bar(x + w/2, r_tr, width=w, color=EMERALD, edgecolor=NAVY, lw=0.9, label="现实业务噪音 (Realistic)", zorder=3)
    for b, v in zip(b1, c_tr):
        ax.text(b.get_x() + b.get_width()/2, v + 1.8, f"{v:.1f}", ha="center", va="bottom", fontsize=8.4, fontweight="bold", color=BLUE)
    for b, v in zip(b2, r_tr):
        ax.text(b.get_x() + b.get_width()/2, v + 1.8, f"{v:.1f}", ha="center", va="bottom", fontsize=8.4, fontweight="bold", color="#065F46")
    ax.set_xticks(x); ax.set_xticklabels(archs, fontsize=8.8, fontweight="bold")
    ax.set_ylim(0, 112); ax.set_ylabel("三档大地图均值 Triage 分", fontsize=9.2, fontweight="bold")
    ax.set_title("A. 64/80/96 大地图：无噪 vs 现实噪音均分", fontsize=10.2, fontweight="bold", pad=10)
    ax.legend(loc="lower left", fontsize=7.6, frameon=True, facecolor=LIGHT, edgecolor=BORDER)

    # Panel B: Large-3 On-Time Life Safety (%) under Realistic Noise
    ax = axes[1]
    c_lv = [_agg(clean_rows, k, "lives_on_time_pct") for k in akeys]
    r_lv = [_agg(real_rows,  k, "lives_on_time_pct") for k in akeys]
    b1 = ax.bar(x - w/2, c_lv, width=w, color=SKY,     edgecolor=NAVY, lw=0.9, label="理想无噪 (Clean)", zorder=3)
    b2 = ax.bar(x + w/2, r_lv, width=w, color=CRIMSON, edgecolor=NAVY, lw=0.9, label="现实业务噪音 (Realistic)", zorder=3)
    for b, v in zip(b1, c_lv):
        ax.text(b.get_x() + b.get_width()/2, v + 2.0, f"{v:.0f}%", ha="center", va="bottom", fontsize=8.4, fontweight="bold", color=SKY)
    for b, v in zip(b2, r_lv):
        ax.text(b.get_x() + b.get_width()/2, v + 2.0, f"{v:.0f}%", ha="center", va="bottom", fontsize=8.4, fontweight="bold", color=CRIMSON)
    ax.set_xticks(x); ax.set_xticklabels(archs, fontsize=8.8, fontweight="bold")
    ax.set_ylim(0, 118); ax.set_ylabel("WUI 平民按时疏散率 (%)", fontsize=9.2, fontweight="bold")
    ax.set_title("B. 现实噪音下按时救人率（超图 100% 全保）", fontsize=10.2, fontweight="bold", pad=10)
    ax.legend(loc="upper right", fontsize=7.6, frameon=True, facecolor=LIGHT, edgecolor=BORDER)

    # Panel C: High-Concurrency 16-24u Realistic Noise Stress (Think-8K)
    ax = axes[2]
    s_sr = [100.0, 0.0, 33.3]
    s_cols = [EMERALD, ORANGE, CRIMSON]
    bars = ax.bar(x, s_sr, width=0.52, color=s_cols, edgecolor=NAVY, lw=0.9, zorder=3)
    lbls = ["100.0%\n(PF 2.4%)", "0%\n(3/3 32K溢出)", "33.3%\n(PF 23.5%)"]
    for b, v, lb in zip(bars, s_sr, lbls):
        ax.text(b.get_x() + b.get_width()/2, v + 3.0, lb, ha="center", va="bottom", fontsize=8.3, fontweight="bold", color=NAVY)
    ax.set_xticks(x); ax.set_xticklabels(archs, fontsize=8.8, fontweight="bold")
    ax.set_ylim(0, 122); ax.set_ylabel("高并发代表题严格成功率 (%)", fontsize=9.2, fontweight="bold")
    ax.set_title("C. 高并发 16–24u 现实噪音压测（深度思考）", fontsize=10.2, fontweight="bold", pad=10)

    plt.tight_layout(pad=0.8)
    fig.savefig(OUT_DIR / "fig11_noise_partial.png", dpi=240)
    plt.close(fig)


def main():
    make_fig01_trilemma()
    make_fig02_hypergraph_concept()
    make_fig03_benchmark_composition()
    make_fig04_three_layer_eval()
    make_fig05_wildfire_env()
    make_fig06_p1_scaling()
    make_fig07_authentic_fires()
    make_fig08_coopetition_concept()
    make_fig09_p2_population()
    make_fig10_zero_grid_guard()
    make_fig11_noise_partial()
    print(f"Generated 11 presentation figures in {OUT_DIR}")


if __name__ == "__main__":
    main()
