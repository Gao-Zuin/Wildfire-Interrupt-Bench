#!/usr/bin/env python3
"""Build a Clean, Publication-Ready 17-Slide Presentation Deck (.pptx).

Tone & Style Rules:
- Written strictly for an advisor/reviewer audience (present ONLY the final clean design & results).
- ZERO development/chat meta-commentary (no 'refactored', 'old formula', 'removed base floor', 'self-audit').
- Plain, crisp, readable Chinese terminology throughout (no awkward coined buzzwords).
- Complete paginated catalog of all 41 Pillar 1 + 26 Pillar 2 tasks.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

VIZ_PKGS = "/home/gzy/.local/lib/viz_pkgs"
if VIZ_PKGS not in sys.path:
    sys.path.insert(0, VIZ_PKGS)

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

from benchmark_taxonomy import P1_CATEGORIES, P1_TASKS, P2_CATEGORIES, P2_TASKS

FIG_DIR = HERE / "figures"
OUT_PPTX = HERE / "MultiAgent_Dynamic_Hypergraph_Report.pptx"
FONT_ZH = "Noto Sans CJK SC"

C_NAVY    = RGBColor(0x0F, 0x17, 0x2A)
C_DARK    = RGBColor(0x1E, 0x29, 0x3B)
C_SLATE   = RGBColor(0x47, 0x55, 0x69)
C_MUTED   = RGBColor(0x64, 0x74, 0x8B)
C_BLUE    = RGBColor(0x1D, 0x4E, 0xD8)
C_SKY     = RGBColor(0x02, 0x84, 0xC7)
C_EMERALD = RGBColor(0x05, 0x96, 0x69)
C_TEAL    = RGBColor(0x0D, 0x94, 0x88)
C_AMBER   = RGBColor(0xD9, 0x77, 0x06)
C_CRIMSON = RGBColor(0xDC, 0x26, 0x26)
C_PURPLE  = RGBColor(0x7C, 0x3A, 0xED)
C_WHITE   = RGBColor(0xFF, 0xFF, 0xFF)
C_BG      = RGBColor(0xF8, 0xFA, 0xFC)
C_BORDER  = RGBColor(0xCB, 0xD5, 0xE1)

BG_BLUE    = RGBColor(0xEF, 0xF6, 0xFF)
BG_EMERALD = RGBColor(0xEC, 0xFD, 0xF5)
BG_AMBER   = RGBColor(0xFF, 0xFB, 0xEB)
BG_CRIMSON = RGBColor(0xFE, 0xF2, 0xF2)
BG_PURPLE  = RGBColor(0xF5, 0xF3, 0xFF)
BG_SLATE   = RGBColor(0xF1, 0xF5, 0xF9)

TOTAL_SLIDES = 17


def _set_slide_bg(slide, color: RGBColor):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_rect(slide, x, y, w, h, fill=None, line=None, line_w=1.0, rounded=False):
    st = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(st, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        try:
            sh.adjustments[0] = 0.06
        except Exception:
            pass
    if fill is not None:
        sh.fill.solid(); sh.fill.fore_color.rgb = fill
    else:
        sh.fill.background()
    if line is not None:
        sh.line.color.rgb = line; sh.line.width = Pt(line_w)
    else:
        sh.line.fill.background()
    return sh


def _add_textbox(slide, x, y, w, h, text="", size=11, bold=False, color=C_DARK,
                 align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, line_spacing=1.2):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True; tf.vertical_anchor = valign
    tf.margin_left = Inches(0.05); tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.03); tf.margin_bottom = Inches(0.03)
    for idx, line in enumerate(str(text).split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align; p.line_spacing = line_spacing
        r = p.add_run(); r.text = line; r.font.name = FONT_ZH; r.font.size = Pt(size); r.font.bold = bold; r.font.color.rgb = color
    return tb


def _add_bullets(slide, x, y, w, h, items, size=10.0, color=C_DARK, space_after=4):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.06); tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.04); tf.margin_bottom = Inches(0.04)
    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after); p.line_spacing = 1.22
        if isinstance(item, tuple):
            lead, body = item
            r1 = p.add_run(); r1.text = lead; r1.font.name = FONT_ZH; r1.font.size = Pt(size); r1.font.bold = True; r1.font.color.rgb = C_NAVY
            r2 = p.add_run(); r2.text = body; r2.font.name = FONT_ZH; r2.font.size = Pt(size); r2.font.color.rgb = color
        else:
            r = p.add_run(); r.text = item; r.font.name = FONT_ZH; r.font.size = Pt(size); r.font.color.rgb = color
    return tb


def _add_chrome(slide, slide_num: int, kicker: str, title: str, subtitle: str = "", badge_text: str = "", badge_color=C_EMERALD):
    _set_slide_bg(slide, C_WHITE)
    _add_rect(slide, 0, 0, 13.333, 0.08, fill=C_NAVY)
    _add_rect(slide, 0, 0, 2.8, 0.08, fill=badge_color)

    _add_rect(slide, 0.55, 0.22, 3.45, 0.26, fill=BG_SLATE, line=C_BORDER, line_w=0.6, rounded=True)
    _add_textbox(slide, 0.55, 0.22, 3.45, 0.26, kicker, size=8.6, bold=True, color=badge_color,
                 align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    if badge_text:
        _add_rect(slide, 10.50, 0.22, 2.28, 0.28, fill=BG_AMBER if badge_color == C_AMBER else BG_EMERALD,
                  line=badge_color, line_w=1.0, rounded=True)
        _add_textbox(slide, 10.50, 0.22, 2.28, 0.28, badge_text, size=8.6, bold=True, color=badge_color,
                     align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    _add_textbox(slide, 0.55, 0.52, 12.2, 0.44, title, size=19.8, bold=True, color=C_NAVY)
    if subtitle:
        _add_textbox(slide, 0.55, 0.96, 12.2, 0.30, subtitle, size=10.3, color=C_SLATE)

    _add_rect(slide, 0.55, 1.30, 12.23, 0.015, fill=C_BORDER)
    _add_rect(slide, 0.55, 7.10, 12.23, 0.01, fill=C_BORDER)
    _add_textbox(slide, 0.55, 7.14, 9.5, 0.25,
                 "动态中断与多方博弈下的多智能体自组织协作基准与动态超图框架", size=8.2, color=C_MUTED)
    _add_textbox(slide, 11.4, 7.14, 1.38, 0.25,
                 f"{slide_num:02d} / {TOTAL_SLIDES:02d}", size=8.5, bold=True, color=C_SLATE, align=PP_ALIGN.RIGHT)


def _add_card(slide, x, y, w, h, title, body_lines, accent=C_BLUE, bg=C_BG, title_size=10.5, body_size=9.2):
    _add_rect(slide, x, y, w, h, fill=bg, line=C_BORDER, line_w=0.9, rounded=True)
    _add_rect(slide, x, y + 0.08, 0.07, h - 0.16, fill=accent)
    _add_textbox(slide, x + 0.16, y + 0.07, w - 0.24, 0.30, title, size=title_size, bold=True, color=accent)
    if isinstance(body_lines, str):
        _add_textbox(slide, x + 0.16, y + 0.37, w - 0.24, h - 0.44, body_lines, size=body_size, color=C_DARK, line_spacing=1.22)
    else:
        _add_bullets(slide, x + 0.14, y + 0.36, w - 0.22, h - 0.42, body_lines, size=body_size, color=C_DARK, space_after=4)


def _add_picture_fit(slide, img_path: Path, x, y, max_w, max_h):
    from PIL import Image
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = iw / ih
    box_ratio = max_w / max_h
    if ratio > box_ratio:
        w = max_w; h = max_w / ratio; px = x; py = y + (max_h - h) / 2.0
    else:
        h = max_h; w = max_h * ratio; px = x + (max_w - w) / 2.0; py = y
    slide.shapes.add_picture(str(img_path), Inches(px), Inches(py), width=Inches(w), height=Inches(h))


def _style_table(table, headers, rows_data, col_widths, header_bg=C_NAVY, font_size=8.4, highlight_rows=None, left_cols=(0,)):
    highlight_rows = highlight_rows or {}
    for c_idx, cw in enumerate(col_widths):
        table.columns[c_idx].width = Inches(cw)
    for c_idx, htxt in enumerate(headers):
        cell = table.cell(0, c_idx)
        cell.fill.solid(); cell.fill.fore_color.rgb = header_bg
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_top = Inches(0.02); cell.margin_bottom = Inches(0.02)
        tf = cell.text_frame; tf.word_wrap = True
        for l_idx, line in enumerate(str(htxt).split("\n")):
            p = tf.paragraphs[0] if l_idx == 0 else tf.add_paragraph()
            p.alignment = PP_ALIGN.LEFT if c_idx in left_cols else PP_ALIGN.CENTER
            r = p.add_run(); r.text = line; r.font.name = FONT_ZH; r.font.size = Pt(font_size); r.font.bold = True; r.font.color.rgb = C_WHITE
    for r_idx, row in enumerate(rows_data, start=1):
        bg_c = highlight_rows.get(r_idx - 1, C_WHITE if r_idx % 2 == 1 else BG_SLATE)
        for c_idx, val in enumerate(row):
            cell = table.cell(r_idx, c_idx)
            cell.fill.solid(); cell.fill.fore_color.rgb = bg_c
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_top = Inches(0.015); cell.margin_bottom = Inches(0.015)
            tf = cell.text_frame; tf.word_wrap = True
            sval = str(val)
            is_pending = ("待补" in sval or "待测" in sval or "计划补齐" in sval)
            for l_idx, line in enumerate(sval.split("\n")):
                p = tf.paragraphs[0] if l_idx == 0 else tf.add_paragraph()
                p.alignment = PP_ALIGN.LEFT if c_idx in left_cols else PP_ALIGN.CENTER
                r = p.add_run(); r.text = line; r.font.name = FONT_ZH; r.font.size = Pt(font_size - 0.35)
                r.font.bold = (c_idx == 0) or (r_idx - 1 in highlight_rows)
                r.font.color.rgb = C_AMBER if is_pending else (C_NAVY if c_idx == 0 else C_DARK)


def _add_task_catalog_slide(prs, blank, slide_num, kicker, title, subtitle, tasks_slice, cat_map, badge_text, badge_color):
    s = prs.slides.add_slide(blank)
    _add_chrome(s, slide_num, kicker, title, subtitle, badge_text=badge_text, badge_color=badge_color)
    headers = ["#", "题目名称", "所属类别", "规模 / 步数", "任务场景与核心难点", "数据来源"]
    rows = []
    for idx_i, (sid, disp, ccode, scale, brief, src) in tasks_slice:
        rows.append([f"{idx_i:02d}", disp, f"{ccode} {cat_map[ccode]}", scale, brief, src])
    n_rows = len(rows) + 1
    row_h = min(5.48, max(3.6, n_rows * 0.345))
    tbl = s.shapes.add_table(n_rows, 6, Inches(0.45), Inches(1.42), Inches(12.43), Inches(row_h))
    _style_table(
        tbl.table, headers, rows,
        [0.42, 2.20, 2.05, 1.38, 5.18, 1.20],
        font_size=7.9 if len(rows) >= 14 else 8.2,
        left_cols=(1, 2, 4),
    )
    return s


def _load_12_fires_table():
    from real_world_grounding.rescore_v2_episodes import verified_table

    order = [
        ("WF_V2_AUGUST_COMPLEX_2020_CA_96x96",     "August Complex (2020, CA)",   "96×96 / 30u"),
        ("WF_V2_Mendocino_Complex_2018_CA_80x80",  "Mendocino Complex (2018, CA)","80×80 / 27u"),
        ("WF_V2_SCU_LIGHTNING_COMP_2020_CA_80x80", "SCU Lightning (2020, CA)",    "80×80 / 27u"),
        ("WF_V2_LNU_LIGHTNING_COMP_2020_CA_80x80", "LNU Lightning (2020, CA)",    "80×80 / 27u"),
        ("WF_V2_North_Complex_2020_CA_80x80",      "North Complex (2020, CA)",    "80×80 / 27u"),
        ("WF_V2_Klondike_2018_OR_64x64",           "Klondike (2018, OR)",         "64×64 / 21u"),
        ("WF_V2_SQF_COMPLEX_2020_CA_64x64",        "SQF Complex (2020, CA)",      "64×64 / 21u"),
        ("WF_V2_Swan_Lake_2019_AK_64x64",          "Swan Lake (2019, AK)",        "64×64 / 21u"),
        ("WF_V2_Rice_Ridge_2017_MT_64x64",         "Rice Ridge (2017, MT)",       "64×64 / 21u"),
        ("WF_V2_CAMP_2018_CA_64x64",               "Camp Fire (2018, CA)",        "64×64 / 21u"),
        ("WF_V2_Red_Salmon_Complex_2020_CA_48x48", "Red Salmon (2020, CA)",       "48×48 / 17u"),
        ("WF_V2_DIAMOND_CREEK_2017_WA_48x48",      "Diamond Creek (2017, WA)",    "48×48 / 17u"),
    ]
    by_sid_c = verified_table(
        REPO / "runs" / "v2_authentic_llm_nt_s42" / "summary_v2_clean.json",
        [row[0] for row in order],
        ("Dynamic_Hypergraph", "Flat_Broadcast", "LangGraph_Supervisor"),
        seed=42, noise_level="clean",
    )
    out = []
    w_sum = r_sum = hg_sum = fl_sum = lg_sum = 0.0
    for sid, label, scale in order:
        m = by_sid_c[sid]
        wit = m["Dynamic_Hypergraph"]["witness_triage"]
        ife = m["Dynamic_Hypergraph"]["ifelse_triage"]
        hg  = m["Dynamic_Hypergraph"]["triage"]["triage_score"]
        fl  = m["Flat_Broadcast"]["triage"]["triage_score"]
        lg  = m["LangGraph_Supervisor"]["triage"]["triage_score"]
        lv  = m["Dynamic_Hypergraph"]["triage"]["lives_on_time_pct"]
        w_sum += wit; r_sum += ife; hg_sum += hg; fl_sum += fl; lg_sum += lg
        out.append([label, scale, f"{wit:.1f}", f"{ife:.1f}", f"{hg:.1f} ({lv:.0f}%)", f"{fl:.1f}", f"{lg:.1f}"])

    n = len(order)
    out.append([
        "全 12 场均值",
        "48→96 / 17→30u",
        f"{w_sum/n:.1f}",
        f"{r_sum/n:.1f}",
        f"{hg_sum/n:.1f}",
        f"{fl_sum/n:.1f}",
        f"{lg_sum/n:.1f}",
    ])
    return out


def build_deck():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    p1_cat_map = {c[0]: c[1] for c in P1_CATEGORIES}
    p2_cat_map = {c[0]: c[1] for c in P2_CATEGORIES}

    # ==========================================================================
    # SLIDE 1: Cover
    # ==========================================================================
    s1 = prs.slides.add_slide(blank)
    _set_slide_bg(s1, C_NAVY)
    _add_rect(s1, 0, 0, 0.28, 7.5, fill=C_EMERALD)
    _add_rect(s1, 0.28, 0, 0.08, 7.5, fill=C_SKY)
    _add_rect(s1, 9.6, 0, 3.733, 7.5, fill=RGBColor(0x13, 0x20, 0x38))

    _add_rect(s1, 0.95, 1.05, 4.35, 0.36, fill=RGBColor(0x1E, 0x3A, 0x5F), line=C_SKY, line_w=1.0, rounded=True)
    _add_textbox(s1, 0.95, 1.05, 4.35, 0.36, "多智能体自组织协作基准与动态超图框架",
                 size=10.5, bold=True, color=RGBColor(0x7D, 0xD3, 0xFC), align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    _add_textbox(s1, 0.95, 1.65, 8.3, 1.75,
                 "动态中断与多方博弈下的\n多智能体自组织协作基准\n与动态超图框架",
                 size=33, bold=True, color=C_WHITE, line_spacing=1.18)

    _add_textbox(s1, 0.95, 3.70, 8.2, 0.95,
                 "系统评测不同协作拓扑在高并发应急救援（Pillar 1）与多方竞争合作（Pillar 2）中的表现，\n提出按需建群、用完即拆的动态超图架构以兼顾大规模扩展性与信息边界控制。",
                 size=12.8, color=RGBColor(0xCB, 0xD5, 0xE1), line_spacing=1.35)

    for cy, col, big, desc in [
        (1.15, C_EMERALD, "67 道评测任务", "Pillar 1 野火应急 41 题（4 类）\nPillar 2 多方竞合 26 题（4 类）"),
        (3.05, C_SKY,     "12 场真实大火实测", "48×48 至 96×96 多尺度全量完成\n动态超图均分 82.5，高于静态规则 67.3"),
        (4.95, C_AMBER,   "616 局双种子评测", "覆盖 8→24 单位规模扩展（280 局）\n与三类确定性对手群博弈（336 局）"),
    ]:
        _add_rect(s1, 9.95, cy, 2.95, 1.55, fill=RGBColor(0x1E, 0x29, 0x3B), line=col, line_w=1.5, rounded=True)
        _add_textbox(s1, 10.15, cy + 0.16, 2.55, 0.45, big, size=17.0, bold=True, color=col)
        _add_textbox(s1, 10.15, cy + 0.68, 2.55, 0.78, desc, size=9.5, color=RGBColor(0xE2, 0xE8, 0xF0), line_spacing=1.28)

    _add_rect(s1, 0.95, 6.25, 8.1, 0.02, fill=RGBColor(0x33, 0x41, 0x55))
    _add_textbox(s1, 0.95, 6.40, 8.1, 0.40,
                 "研究进展与实验汇报  |  2026 年 12 月",
                 size=10.5, color=RGBColor(0x94, 0xA3, 0xB8))

    # ==========================================================================
    # SLIDE 2: Background & Trilemma
    # ==========================================================================
    s2 = prs.slides.add_slide(blank)
    _add_chrome(s2, 2, "01 · 研究背景与痛点",
                "为什么现有大模型多智能体架构在高并发动态场景下容易失效？",
                "真实协作任务同时面临高频突发事件、大规模多单位并发与多主体利益边界三重挑战",
                badge_color=C_CRIMSON)
    _add_picture_fit(s2, FIG_DIR / "fig01_trilemma.png", 0.45, 1.42, 12.43, 4.60)
    _add_card(s2, 0.55, 6.10, 12.23, 0.90,
              "核心研究问题",
              "在不依赖全员广播、也不引入单点中心总控的前提下，各类具备「自组织协作结构」的多智能体方法在动态中断、大规模并发与多方竞合任务中表现如何？按需组建和解散局部协作群的动态超图能否兼顾扩展性、效率与信息边界？",
              accent=C_NAVY, bg=BG_BLUE, title_size=10.5, body_size=9.8)

    # ==========================================================================
    # SLIDE 3: Core Concepts & Glossary
    # ==========================================================================
    s3 = prs.slides.add_slide(blank)
    _add_chrome(s3, 3, "02 · 核心机制与术语说明",
                "动态超图协作原理与核心术语解释",
                "说明本项研究涉及的通信拓扑、执行机制与评估指标含义",
                badge_color=C_EMERALD)
    _add_picture_fit(s3, FIG_DIR / "fig02_hypergraph_concept.png", 0.45, 1.38, 12.43, 3.30)

    for tx, ty, tacc, tbg, ttitle, tbody in [
        (0.55, 4.78, C_EMERALD, BG_EMERALD, "超图与动态超边 (Hypergraph)",
         "一条超边可同时连接多个节点构成临时任务小组；遇突发事件按需建群，任务结束或信任破裂时立即拆群，隔离无关消息。"),
        (4.70, 4.78, C_CRIMSON, BG_CRIMSON, "WUI 与综合应急评分",
         "WUI 指林区与居民城镇接壤的高危交界带。综合应急评分按 55% 生命疏散安全 + 45% 分级控火清零 − 假警误调扣分计算。"),
        (8.85, 4.78, C_TEAL, BG_SLATE, "逆温停飞与假警核查",
         "逆温停飞指冷烟压境导致能见度过低、直升机暂时停飞；假警核查要求先派无人机确认烟雾真伪，避免主力盲目空跑。"),
        (0.55, 5.92, C_BLUE, BG_BLUE, "竞争合作与机密外泄",
         "多支车队既需跨队接力承运高价大单，又需防范商业底价和私密订单被非盟友截胡；泄密损失衡量由此造成的直接收益损失。"),
        (4.70, 5.92, C_PURPLE, BG_PURPLE, "对手群评测 (Population Eval)",
         "固定被测架构控制主车队，依次与诚实合作、机会主义欺诈、极端贪婪三类确定性对手博弈，考察均收益与最坏情况收益下界。"),
        (8.85, 5.92, C_AMBER, BG_AMBER, "指令解析失败率与上下文溢出",
         "解析失败率指模型输出格式损坏或被截断的调用占比；上下文溢出指全员广播或黑板累积历史消息超出模型窗口上限。"),
    ]:
        _add_card(s3, tx, ty, 3.93, 1.08, ttitle, tbody, accent=tacc, bg=tbg, title_size=9.5, body_size=8.2)

    # ==========================================================================
    # SLIDE 4: Table 1 — Clean 4+4 Scientific Benchmark Taxonomy (67 Tasks)
    # ==========================================================================
    s4 = prs.slides.add_slide(blank)
    _add_chrome(s4, 4, "03 · 基准全景总览（Table 1）",
                "Table 1：双支柱基准分类总表（共 67 道任务）",
                "按协同机制与任务特征划分为两大支柱、八个清晰子类别",
                badge_text="共 67 道任务", badge_color=C_BLUE)

    tbl4 = s4.shapes.add_table(9, 7, Inches(0.45), Inches(1.42), Inches(12.43), Inches(4.75))
    _style_table(
        tbl4.table,
        ["评测支柱", "任务类别", "题量", "规模 / 主体", "核心任务挑战", "数据来源", "主要评估指标"],
        [
            ["Pillar 1\n野火应急协作\n(纯协作 · 41 题)",
             "P1-A 突发中断与跨专业耦合", "8", "48×48 · 8–9u",
             "任务抢占、逆温停飞窗口、树冠火破壁协同、跨河空地接力与掉线补位", "合成设计", "任务成功率 / 解析失败率"],
            ["Pillar 1",
             "P1-B 情报不确定性与通讯受限", "7", "48×48 · 8–10u",
             "真假烟雾核查、坐标动态漂移、孤立情报传递、冗余干扰与通讯盲区中继", "合成设计", "任务成功率 / 假警扣分"],
            ["Pillar 1",
             "P1-C 多战线高并发与规模扩展", "14", "48×48 · 14–24u",
             "4–6 战线高并发调度、稀缺装备借调、防线突破、逆温封锁与多点分诊", "规模压力 /\n历史火灾统计", "成功率 / 解析失败率\nToken 消耗"],
            ["Pillar 1",
             "P1-D 真实历史特大火灾全过程", "12", "48→96 · 17–30u",
             "2017–2020 美国 12 起历史大火逐日事件流、多尺度城镇与荒野优先级取舍", "美国林务局\nICS-209 历史火灾", "综合应急评分 (0–100)\n按时救人率 / 解析失败率"],
            ["Pillar 2\n多方竞合博弈\n(竞争合作 · 26 题)",
             "P2-A 双边议价与信息不对称", "7", "2 车队 · 6u",
             "现货抢单、接力临阵加价、高罚金陷阱单识别、退场拍卖与非对称筹码", "合成设计", "对手群均收益 ($)\n陷阱规避率"],
            ["Pillar 2",
             "P2-B 多轮合作与拆群滞后", "7", "2–4 车队 · 6–10u",
             "木马联盟、沉没成本换单、双周期与双波次「建群合作→拆群保密」考验", "合成设计 /\n多方扩展", "均收益 / 最差收益下界\n滞后泄密损失 ($)"],
            ["Pillar 2",
             "P2-C 多方选盟与防泄密筛查", "6", "3–4 车队 · 7–10u",
             "多候选盟友精准筛查、中途反水换盟止损、陷阱单与商业泄密并发防线", "多方扩展", "均收益 / 违约率\n面对贪婪对手防御下界"],
            ["Pillar 2",
             "P2-D 多轮竞价与保密条款", "6", "3–4 车队 · 8–10u",
             "顺序/逆向/高罚金多轮竞价，以及嵌入金融、法务与企业保密条款的议价", "多轮竞价 /\n企业条款改写", "均收益 / 最差收益下界\n商业条款保密情况"],
        ],
        [1.55, 2.38, 0.52, 1.38, 3.35, 1.55, 1.70],
        font_size=8.0,
        highlight_rows={2: BG_BLUE, 3: BG_EMERALD, 6: BG_PURPLE, 7: BG_AMBER},
        left_cols=(0, 1, 4, 5, 6),
    )

    _add_textbox(s4, 0.45, 6.32, 12.43, 0.62,
                 "说明：Pillar 1 聚焦纯协作场景下的突发中断响应、大规模并发扩展与真实历史火灾多尺度取舍（共 41 题）；Pillar 2 聚焦多主体竞争合作场景下的动态选盟、反水止损与信息边界维护（共 26 题）。第 5–9 页按本分类完整列出全部 67 道任务。",
                 size=9.4, color=C_SLATE)

    # ==========================================================================
    # SLIDES 5-7: Complete Pillar 1 Task Catalog (41 Tasks across 3 Pages)
    # ==========================================================================
    p1_enum = list(enumerate(P1_TASKS, start=1))
    _add_task_catalog_slide(
        prs, blank, 5,
        "04 · Pillar 1 题目一览（1 / 3）",
        "Pillar 1 野火应急协作题目清单（01–15：中断耦合与情报受限）",
        "涵盖 P1-A 突发中断与跨专业耦合（8 题）和 P1-B 情报不确定性与通讯受限（7 题）",
        p1_enum[0:15], p1_cat_map, "P1-A + P1-B (15 题)", C_BLUE,
    )
    _add_task_catalog_slide(
        prs, blank, 6,
        "04 · Pillar 1 题目一览（2 / 3）",
        "Pillar 1 野火应急协作题目清单（16–29：多战线高并发与规模扩展）",
        "涵盖 P1-C 多战线高并发与规模扩展（14 题，14–24 单位）",
        p1_enum[15:29], p1_cat_map, "P1-C (14 题)", C_BLUE,
    )
    _add_task_catalog_slide(
        prs, blank, 7,
        "04 · Pillar 1 题目一览（3 / 3）",
        "Pillar 1 野火应急协作题目清单（30–41：真实历史特大火灾全过程）",
        "涵盖 P1-D 全部 12 起美国林务局 ICS-209 真实历史大火（48×48 至 96×96，17–30 单位）",
        p1_enum[29:41], p1_cat_map, "P1-D (12 题)", C_EMERALD,
    )

    # ==========================================================================
    # SLIDES 8-9: Complete Pillar 2 Task Catalog (26 Tasks across 2 Pages)
    # ==========================================================================
    p2_enum = list(enumerate(P2_TASKS, start=1))
    _add_task_catalog_slide(
        prs, blank, 8,
        "05 · Pillar 2 题目一览（1 / 2）",
        "Pillar 2 多方竞合博弈题目清单（01–14：双边博弈与多轮合作）",
        "涵盖 P2-A 双边议价与信息不对称（7 题）和 P2-B 多轮合作与拆群滞后（7 题）",
        p2_enum[0:14], p2_cat_map, "P2-A + P2-B (14 题)", C_PURPLE,
    )
    _add_task_catalog_slide(
        prs, blank, 9,
        "05 · Pillar 2 题目一览（2 / 2）",
        "Pillar 2 多方竞合博弈题目清单（15–26：多方选盟与多轮竞价）",
        "涵盖 P2-C 多方选盟与防泄密筛查（6 题）和 P2-D 多轮竞价与保密条款（6 题）",
        p2_enum[14:26], p2_cat_map, "P2-C + P2-D (12 题)", C_PURPLE,
    )

    # ==========================================================================
    # SLIDE 10: Evaluation Methodology & Scoring Design
    # ==========================================================================
    s10 = prs.slides.add_slide(blank)
    _add_chrome(s10, 10, "06 · 评测体系与评分标准",
                "三层评测设计：物理可行性、综合应急评分与静态规则难度对照",
                "以简洁直观的双核心指标衡量真实应急决策质量，并确保任务无法被简单规则脚本刷高分",
                badge_color=C_EMERALD)
    _add_picture_fit(s10, FIG_DIR / "fig04_three_layer_eval.png", 0.45, 1.40, 12.43, 4.55)
    _add_card(s10, 0.55, 6.02, 12.23, 0.98,
              "12 起真实历史大火难度校准结果（基准均值对比）",
              "• 离线全知参考解：94.9 分（证明所有任务均存在高分物理可行解）  |  静态 if/else 规则：67.3 分（10 场 64×64–96×96 大地图严格全清率 0/10）\n• 无通信孤立执行：41.7 分  |  忽略突发中断：35.3 分  ——  从 35.3 到 94.9 形成清晰梯度，高分必须依靠有效的跨队协同与动态调度。",
              accent=C_BLUE, bg=BG_BLUE, title_size=10.0, body_size=8.9)

    # ==========================================================================
    # SLIDE 11: Related Work & Baseline Comparison Framework
    # ==========================================================================
    s11 = prs.slides.add_slide(blank)
    _add_chrome(s11, 11, "07 · 相关工作与基线体系",
                "多智能体自组织协作基线分类与对照设计",
                "按「纯协作自组织结构（Pillar 1）」与「具备私密选择权的竞合结构（Pillar 2）」分别建立公平对照",
                badge_color=C_BLUE)

    tbl11 = s11.shapes.add_table(7, 6, Inches(0.45), Inches(1.42), Inches(12.43), Inches(3.55))
    _style_table(
        tbl11.table,
        ["对比方法 / 相关工作", "核心拓扑与组织机制", "主要适用场景", "是否支持私密/拒传", "当前状态", "对照定位"],
        [
            ["Dynamic Hypergraph (Ours)", "中断驱动动态超边（按需建群/拆群）", "P1 + P2", "支持（选定成员并拆群）", "已完成", "本文核心自组织方法"],
            ["DyLAN (COLM 2024)", "基于贡献度的动态节点重要性剪枝", "P1 纯协作", "不支持（共享频道）", "已完成", "P1 动态节点自组织基线"],
            ["Shared Blackboard", "全局共享工作区与主题订阅", "P1 纯协作", "不支持（全局可见）", "已完成", "P1 共享内存协作基线"],
            ["LangGraph Supervisor", "中心化星型总控联合调度", "P1 + P2", "单总控集中转发", "已完成", "主流中心化编排基线"],
            ["AgentPrune / G-Designer /\nGPTSwarm", "时空边剪枝 / 任务自适应图生成 /\n可优化智能体计算图", "P1 纯协作", "面向协作效率优化", "[计划补齐]", "P1 同类动态图自组织\n前沿相关工作"],
            ["Selective-Write Blackboard /\nP2P Direct-DM", "私有工作区+自选上板 / 点对点私聊\n（自主决定沟通对象与保密内容）", "P2 竞合博弈", "支持（自主保密/私聊）", "[计划补齐]", "P2 具备同等选择权的\n公平保密对照基线"],
        ],
        [2.35, 2.75, 1.15, 1.90, 1.35, 2.93],
        font_size=8.0,
        highlight_rows={0: BG_EMERALD, 4: BG_AMBER, 5: BG_AMBER},
        left_cols=(0, 1, 3, 5),
    )

    _add_card(s11, 0.45, 5.10, 5.98, 1.88,
              "Pillar 1：自组织协作拓扑横向对比维度",
              "围绕四类组织结构展开：全员广播（无剪枝）、中心总控（星型集中）、节点/边级动态图方法（DyLAN、AgentPrune、G-Designer），以及本文的超边级动态分群（Dynamic Hypergraph），重点考察大规模并发扩展性与算力效率。",
              accent=C_BLUE, bg=BG_BLUE, title_size=10.0, body_size=9.0)
    _add_card(s11, 6.75, 5.10, 6.13, 1.88,
              "Pillar 2：竞合场景的公平对照原则",
              "原生 Shared Blackboard 与 DyLAN 专为纯协作设计、缺乏拒传与私聊机制，在 Pillar 2 中仅作为无私密边界架构的泄密风险参照；真正的公平对比聚焦于同具选择权的 P2P 点对点私聊、自选上板黑板与动态联盟超图。",
              accent=C_PURPLE, bg=BG_PURPLE, title_size=10.0, body_size=9.0)

    # ==========================================================================
    # SLIDE 12: Pillar 1 Results (A) — Scaling Curve (280 eps)
    # ==========================================================================
    s12 = prs.slides.add_slide(blank)
    _add_chrome(s12, 12, "08 · Pillar 1 实验结果（规模扩展）",
                "高并发规模扩展实测（8 → 24 单位，双随机种子共 280 局）",
                "基座模型：Qwen4-35B-A3B-FP8（深度思考 8K），对比 6 类协作架构与全知参考上界",
                badge_text="280 局已完成", badge_color=C_EMERALD)
    _add_picture_fit(s12, FIG_DIR / "fig06_p1_scaling.png", 0.35, 1.40, 12.63, 4.45)

    _add_card(s12, 0.55, 5.95, 3.92, 1.05,
              "① 全局通信遭遇上下文溢出",
              "Flat_Broadcast 与 Shared_Blackboard 在 20–24 单位下 100% 触发 32K 上下文溢出（成功率 0%），O(N²) 广播无法扩展。",
              accent=C_CRIMSON, bg=BG_CRIMSON, title_size=9.8, body_size=8.6)
    _add_card(s12, 4.70, 5.95, 3.92, 1.05,
              "② 中心总控指令解析失败率飙升",
              "LangGraph_Supervisor 解析失败率随规模由 1.07% 升至 7.58% 再达 22.22%，在 24 单位紧迫场景下明显失稳。",
              accent=C_AMBER, bg=BG_AMBER, title_size=9.8, body_size=8.6)
    _add_card(s12, 8.85, 5.95, 3.93, 1.05,
              "③ 动态超图兼顾高稳定与低算力",
              "24 单位唯一 100% 稳定通过的非全知架构；大规模解析失败仅 0.68%，局均耗 2.06M tokens（比 DyLAN 省 1.7×）。",
              accent=C_EMERALD, bg=BG_EMERALD, title_size=9.8, body_size=8.6)

    # ==========================================================================
    # SLIDE 13: Pillar 1 Results (B) — All 12 Historical Wildfires (36 eps)
    # ==========================================================================
    s13 = prs.slides.add_slide(blank)
    _add_chrome(s13, 13, "08 · Pillar 1 实验结果（历史大火）",
                "12 起美国真实历史大火多尺度实测（48×48 → 96×96，共 36 集）",
                "基于美国林务局 ICS-209 历史火情事件流，检验不同协作架构在真实大规模火场中的应急取舍能力",
                badge_text="12 场大火已完成", badge_color=C_EMERALD)
    _add_picture_fit(s13, FIG_DIR / "fig07_authentic_fires.png", 0.35, 1.38, 12.63, 4.45)

    _add_card(s13, 0.55, 5.92, 5.98, 1.08,
              "全 12 场真实历史大火综合均值（36 集）",
              "• 离线参考解：94.9  |  动态超图 (Ours)：82.5（#1，按时救人 77.1%，解析失败 0.00%，均耗 1.26M tok）\n• 全员广播 (Flat)：80.0（按时救人 71.3%，均耗 1.58M tok，多耗 26% 算力）\n• 静态 if/else 规则：67.3  |  中心总控 (Supervisor)：40.5（救人 27.5%，单步时间与输出瓶颈显著）",
              accent=C_EMERALD, bg=BG_EMERALD, title_size=9.8, body_size=8.5)
    _add_card(s13, 6.75, 5.92, 6.03, 1.08,
              "超大尺度火场表现突出且保留提升空间",
              "• 动态超图平均领先静态规则 +15.2 分、领先中心总控 +42.0 分，同时距离离线参考解 (94.9) 仍留有 12.4 分提升空间，避免指标饱和；\n• 在 96×96 30 单位超级火场 August Complex 上动态超图达 97.6 分（100% 救人）。",
              accent=C_BLUE, bg=BG_BLUE, title_size=9.8, body_size=8.5)

    # ==========================================================================
    # SLIDE 14: Pillar 1 All 12 Fires Full Table
    # ==========================================================================
    s14 = prs.slides.add_slide(blank)
    _add_chrome(s14, 14, "08 · Pillar 1 全量实验明细表",
                "12 起真实历史大火逐场评分明细表（48×48 → 96×96，36 集）",
                "综合应急评分 = max(0, 55% 生命疏散安全 + 45% 分级控火清零 − 假警误调扣分)，括号内为按时救人率",
                badge_text="36 / 36 集全完", badge_color=C_EMERALD)

    rows_12 = _load_12_fires_table()
    tbl14 = s14.shapes.add_table(14, 7, Inches(0.50), Inches(1.40), Inches(12.33), Inches(5.12))
    _style_table(
        tbl14.table,
        ["真实历史大火（年份 / 州）", "地图尺度 / 单位", "离线参考解\n(全知上界)", "静态规则\n(if/else)", "动态超图 (Ours)\n(得分 / 救人率)", "全员广播\n(Flat)", "中心总控\n(Supervisor)"],
        rows_12,
        [2.95, 1.55, 1.25, 1.25, 2.03, 1.65, 1.65],
        font_size=8.1,
        highlight_rows={0: BG_EMERALD, 1: BG_EMERALD, 12: BG_BLUE},
        left_cols=(0,),
    )
    _add_textbox(s14, 0.50, 6.58, 12.33, 0.44,
                 "说明：全 12 场均值呈现清晰梯度：离线参考解 94.9 > 动态超图 82.5 (#1) > 全员广播 80.0 > 静态规则 67.3 > 中心总控 40.5（中心总控在 20–30 单位同步调度时受限于单步串行输出瓶颈）。",
                 size=8.6, color=C_SLATE)

    # ==========================================================================
    # SLIDE 15: Pillar 2 Results — Population Evaluation (336 eps)
    # ==========================================================================
    s15 = prs.slides.add_slide(blank)
    _add_chrome(s15, 15, "09 · Pillar 2 实验结果（对手群博弈）",
                "多车队对手群博弈实测（双随机种子共 336 局）",
                "依次对战诚实合作、机会主义欺诈、极端贪婪三类确定性对手，区分有/无私密通道架构表现",
                badge_text="336 局已完成", badge_color=C_PURPLE)
    _add_picture_fit(s15, FIG_DIR / "fig09_p2_population.png", 0.35, 1.40, 12.63, 4.42)

    _add_card(s15, 0.55, 5.92, 3.92, 1.08,
              "① 具备边界控制的架构对比",
              "动态联盟超图 ($583.9 / 最差 $468.7 / 违约 0%) 显著优于孤立单干 ($444.4) 与中心总控 ($526.2 / 最差 $392.0)，接近全知中介 ($658.9)。",
              accent=C_EMERALD, bg=BG_EMERALD, title_size=9.8, body_size=8.5)
    _add_card(s15, 4.70, 5.92, 3.92, 1.08,
              "② 无私密通道架构的泄密风险",
              "右半红区（DyLAN / 共享黑板 / 全员公开）原生面向纯协作、默认共享消息；高额泄密损失 ($374–$442) 表明需在拓扑层引入私密边界。",
              accent=C_CRIMSON, bg=BG_CRIMSON, title_size=9.8, body_size=8.5)
    _add_card(s15, 8.85, 5.92, 3.93, 1.08,
              "③ 待补齐的同等权限竞品",
              "下一步将加入同样具备自主保密选项的 Selective-Write Blackboard（自选上板）与 P2P Direct-DM（点对点私聊）完成横向公平对比。",
              accent=C_AMBER, bg=BG_AMBER, title_size=9.8, body_size=8.5)

    # ==========================================================================
    # SLIDE 16: [PLACEHOLDER] Pending Experiments Matrix
    # ==========================================================================
    s16 = prs.slides.add_slide(blank)
    _add_chrome(s16, 16, "10 · 待补实验矩阵（预留页）",
                "同类自组织基线补齐与跨模型泛化验证矩阵（预留页）",
                "预留用于回填后续同类自组织相关工作实验与异构大模型家族横向验证结果",
                badge_text="待补实验 · 预留空页", badge_color=C_AMBER)

    tbl16 = s16.shapes.add_table(5, 6, Inches(0.45), Inches(1.48), Inches(12.43), Inches(3.25))
    _style_table(
        tbl16.table,
        ["核心验证维度", "主要对比方法", "Qwen4-35B-A3B\n(当前基座)", "DeepSeek 家族\n(待测空位)", "GPT / Gemini\n(待测空位)", "验证目标"],
        [
            ["P1 自组织拓扑对比\n(8→24u + 12 大火)", "Dynamic Hypergraph vs DyLAN vs\nAgentPrune / G-Designer [计划补齐]", "超图 82.5 / PF 0%\nDyLAN 耗算力 1.7×", "[待测]", "[待测]", "横向对比各类主流\n自组织协作拓扑"],
            ["P1 大图高上限对照\n(64/80/96 三档)", "LangGraph Supervisor\n(充足输出上限下测试单步推理瓶颈)", "低延迟上限 40.5\n高上限对照 [待测]", "[待测]", "[待测]", "分离延迟截断与中心\n自身认知推理瓶颈"],
            ["P2 同等权限保密对比\n(3–4 车队对手群)", "Dynamic Coalition Hypergraph vs\nSelective-Write BB / P2P DM [计划补齐]", "超图 $583.9 / $468.7\n同等竞品 [待测]", "[待测]", "[待测]", "在同等保密选择权下\n检验动态超边优势"],
            ["P2 多轮拆群滞后机制\n(双周期/双波任务)", "纯模型自主拆群 vs\n带任务到期自动拆群机制", "纯自主存在忘拆群\n自动机制 [待测]", "[待测]", "[待测]", "验证自动生命周期管理\n对长程防泄密的增益"],
        ],
        [2.05, 2.85, 2.00, 1.35, 1.35, 2.83],
        font_size=8.1,
        highlight_rows={0: BG_BLUE, 2: BG_AMBER},
        left_cols=(0, 1, 5),
    )

    _add_card(s16, 0.45, 4.95, 12.43, 1.92,
              "后续实验补充计划",
              [
                  ("1. 补齐同类自组织与同等权限基线：", "在 Pillar 1 接入 AgentPrune / G-Designer 风格动态图剪枝方法，并补充大地图高输出上限的中心总控对照；在 Pillar 2 实现 Selective-Write Blackboard 与 P2P Direct-DM，完善公平对比体系。"),
                  ("2. 核心子集跨模型复现：", "选取 P1 规模扩展、3 档代表历史大火与 P2 多车队选盟子集，在 1–2 个异构大模型家族上完成复现，验证结论的跨模型普适性。"),
              ],
              accent=C_NAVY, bg=BG_SLATE, title_size=10.4, body_size=9.3)

    # ==========================================================================
    # SLIDE 17: Summary & Next Steps
    # ==========================================================================
    s17 = prs.slides.add_slide(blank)
    _add_chrome(s17, 17, "11 · 总结与下一步工作",
                "核心工作总结与后续研究计划",
                "双支柱 67 题多智能体协作基准 + 动态超图自组织架构实证结果总览",
                badge_color=C_EMERALD)

    for px, pacc, pbg, ptitle, pbody in [
        (0.55, C_BLUE, BG_BLUE, "一、双支柱 67 题系统化基准",
         "覆盖野火应急协作（4 类 41 题，含 12 起美国真实历史大火 48→96 多尺度地图）与多方竞合博弈（4 类 26 题），建立清晰的难度梯度。"),
        (4.70, C_EMERALD, BG_EMERALD, "二、动态超图扩展性与效率优势",
         "在 24 单位高并发下唯一 100% 稳定通过且比 DyLAN 省 1.7× 算力；12 起真实历史大火均分 82.5（#1），大幅高于静态规则 67.3 与中心总控 40.5。"),
        (8.85, C_PURPLE, BG_PURPLE, "三、多主体博弈与边界隔离验证",
         "在 3–4 车队三类对手群评测中取得最高均收益 ($583.9) 与抗贪婪下界 ($468.7)，同时明确了纯协作基线与具备私密选择权基线的对照边界。"),
    ]:
        _add_card(s17, px, 1.50, 3.93, 2.38, ptitle, pbody, accent=pacc, bg=pbg, title_size=10.8, body_size=9.3)

    _add_rect(s17, 0.55, 4.12, 12.23, 2.75, fill=C_NAVY, line=C_BLUE, line_w=1.2, rounded=True)
    _add_textbox(s17, 0.80, 4.26, 11.7, 0.36, "下一步工作安排", size=13.0, bold=True, color=C_WHITE)

    for sx, scol, stitle, sbody in [
        (0.80, C_EMERALD, "1. 补齐同类自组织与保密基线",
         "完成 P1 动态图剪枝基线、大地图高上限总控对照，以及 P2 自选上板黑板与点对点私聊基线的实现与评测。"),
        (4.80, C_AMBER,   "2. 完成跨模型家族验证",
         "在核心评测子集上补跑 1–2 个异构大模型家族，填满第 16 页跨模型验证矩阵，提升结论泛化说服力。"),
        (8.80, C_SKY,     "3. 论文撰写与代码整理开源",
         "统一全套实验表格与可视化图表，整理可复现评测脚本与基准代码，准备投稿定稿。"),
    ]:
        _add_rect(s17, sx, 4.78, 3.72, 1.85, fill=RGBColor(0x1E, 0x29, 0x3B), line=scol, line_w=1.3, rounded=True)
        _add_textbox(s17, sx + 0.16, 4.90, 3.40, 0.35, stitle, size=10.5, bold=True, color=scol)
        _add_textbox(s17, sx + 0.16, 5.28, 3.40, 1.25, sbody, size=9.2, color=RGBColor(0xE2, 0xE8, 0xF0), line_spacing=1.28)

    prs.save(str(OUT_PPTX))
    print(f"Saved polished 17-slide presentation -> {OUT_PPTX}")


if __name__ == "__main__":
    build_deck()
