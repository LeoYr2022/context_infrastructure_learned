# -*- coding: utf-8 -*-
"""Build a summary deck from the DFT article (WeChat, P老师)."""
import os
from lxml import etree
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.oxml.ns import qn

# ---------- design tokens ----------
W, H = 13.333, 7.5
INK      = RGBColor(0x0F, 0x17, 0x2A)
INK_SOFT = RGBColor(0x1E, 0x29, 0x3B)
INK2     = RGBColor(0x33, 0x41, 0x55)
MUTED    = RGBColor(0x64, 0x74, 0x8B)
LINE     = RGBColor(0xE2, 0xE8, 0xF0)
BG       = RGBColor(0xF6, 0xF7, 0xF9)
WHITE    = RGBColor(0xFF, 0xFF, 0xFF)
TEAL     = RGBColor(0x0E, 0x74, 0x90)
TEAL_LT  = RGBColor(0xE0, 0xF2, 0xF1)
AMBER    = RGBColor(0xB4, 0x53, 0x09)
AMBER_LT = RGBColor(0xFE, 0xF3, 0xC7)
RED      = RGBColor(0xB9, 0x1C, 0x1C)
DARK_BG  = RGBColor(0x0B, 0x12, 0x20)
FONT = "微软雅黑"
MONO = "Consolas"

TOTAL = 15


def set_font(run, size=12, bold=False, color=INK, font=FONT, italic=False):
    f = run.font
    f.size = Pt(size)
    f.bold = bold
    f.italic = italic
    f.name = font
    f.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn('a:ea'))
    if ea is None:
        ea = etree.SubElement(rPr, qn('a:ea'))
    ea.set('typeface', font)


def text(slide, x, y, w, h, content, size=12, bold=False, color=INK, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, spacing=1.25, margins=(0, 0, 0, 0), font=FONT, space_after=0):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left, tf.margin_right, tf.margin_top, tf.margin_bottom = [Inches(m) for m in margins]
    tf.vertical_anchor = anchor
    tf.auto_size = None
    lines = content.split("\n")
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        p.space_after = Pt(space_after)
        set_font(p.add_run(), size, bold, color, font)
        p.runs[0].text = ln
    return tb


def rect(slide, x, y, w, h, fill=WHITE, line=None, radius=None, shape=MSO_SHAPE.RECTANGLE):
    if radius is not None and shape == MSO_SHAPE.RECTANGLE:
        shape = MSO_SHAPE.ROUNDED_RECTANGLE
    shp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.shadow.inherit = False
    if radius is not None:
        shp.adjustments[0] = radius
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(0.75)
    shp.text_frame.text = ""
    return shp


def bg(slide, color=BG):
    rect(slide, 0, 0, W, H, fill=color)


def header(slide, kicker, title, lead=None, num=None, dark=False):
    tcol = WHITE if dark else INK
    mcol = RGBColor(0x94, 0xA3, 0xB8) if dark else MUTED
    rect(slide, 0.78, 0.55, 0.055, 0.78, fill=TEAL if not dark else RGBColor(0x2D, 0xD4, 0xBF))
    text(slide, 0.98, 0.46, 9.0, 0.25, kicker, 10, True, TEAL if not dark else RGBColor(0x5E, 0xEA, 0xD4))
    text(slide, 0.98, 0.70, 10.6, 0.62, title, 26, True, tcol, spacing=1.05)
    if lead:
        text(slide, 0.98, 1.36, 11.4, 0.35, lead, 12.5, False, mcol, spacing=1.2)
    if num:
        text(slide, 11.9, 0.5, 0.65, 0.35, num, 10, True, mcol, align=PP_ALIGN.RIGHT)


def footer(slide, num, dark=False):
    col = RGBColor(0x47, 0x55, 0x69) if dark else MUTED
    rect(slide, 0.78, 7.02, 11.77, 0.012, fill=RGBColor(0x22, 0x31, 0x47) if dark else LINE)
    text(slide, 0.78, 7.10, 8.0, 0.24, "DFT 可测性设计 · 文章提炼", 9, False, col)
    text(slide, 11.0, 7.10, 1.55, 0.24, f"{num:02d} / {TOTAL:02d}", 9, True, col, align=PP_ALIGN.RIGHT)


def card(slide, x, y, w, h, title, body, accent=TEAL, tsize=14, bsize=11.5,
         fill=WHITE, tcolor=INK, bcolor=INK2, bar="top"):
    shp = rect(slide, x, y, w, h, fill=fill, line=LINE, radius=0.04,
               shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    if bar == "top":
        rect(slide, x, y, w, 0.045, fill=accent)
    elif bar == "left":
        rect(slide, x, y, 0.05, h, fill=accent)
    text(slide, x + 0.24, y + 0.20, w - 0.48, 0.32, title, tsize, True, tcolor, spacing=1.1)
    text(slide, x + 0.24, y + 0.58, w - 0.48, h - 0.72, body, bsize, False, bcolor, spacing=1.3)
    return shp


def bullets(slide, x, y, w, h, items, size=12, color=INK2, marker="▪", mcolor=TEAL, gap=8):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.line_spacing = 1.3
        p.space_after = Pt(gap)
        m = p.add_run(); m.text = marker + "  "; set_font(m, size - 2, True, mcolor)
        if isinstance(item, tuple):
            lead, rest = item
            r1 = p.add_run(); r1.text = lead; set_font(r1, size, True, INK)
            r2 = p.add_run(); r2.text = rest; set_font(r2, size, False, color)
        else:
            r = p.add_run(); r.text = item; set_font(r, size, False, color)
    return tb


def table(slide, data, x, y, w, col_widths, row_heights=None, font=10, header_font=10.5,
          align=None, first_col_bold=True, header_fill=INK, band=RGBColor(0xF1, 0xF5, 0xF9),
          body_fill=WHITE, color=INK2, header_color=WHITE):
    rows, cols = len(data), len(data[0])
    total_h = sum(row_heights) if row_heights else 0.42 * rows
    gf = slide.shapes.add_table(rows, cols, Inches(x), Inches(y), Inches(w), Inches(total_h))
    tbl = gf.table
    tbl.first_row = False
    tbl.horz_banding = False
    for j, cw in enumerate(col_widths):
        tbl.columns[j].width = Inches(cw)
    if row_heights:
        for i, rh in enumerate(row_heights):
            tbl.rows[i].height = Inches(rh)
    for i, row in enumerate(data):
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = header_fill if i == 0 else (body_fill if i % 2 == 1 else band)
            cell.margin_left = Inches(0.12)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.045)
            cell.margin_bottom = Inches(0.045)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.line_spacing = 1.15
            if align:
                p.alignment = align[j]
            r = p.add_run(); r.text = str(val)
            if i == 0:
                set_font(r, header_font, True, header_color)
            else:
                set_font(r, font, first_col_bold and j == 0, color if j else INK)
    return tbl


def arrow(slide, x1, y1, x2, y2, color=TEAL, width=1.5):
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1),
                                      Inches(x2), Inches(y2))
    conn.line.color.rgb = color
    conn.line.width = Pt(width)
    ln = conn.line._get_or_add_ln()
    tail = etree.SubElement(ln, qn('a:tailEnd'))
    tail.set('type', 'triangle'); tail.set('w', 'med'); tail.set('len', 'med')
    return conn


def chip(slide, x, y, w, h, label, fill=TEAL_LT, color=TEAL, size=10.5, bold=True):
    rect(slide, x, y, w, h, fill=fill, line=None, radius=0.18)
    text(slide, x, y, w, h, label, size, bold, color, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


def notes(slide, txt):
    slide.notes_slide.notes_text_frame.text = txt


prs = Presentation()
prs.slide_width = Inches(W)
prs.slide_height = Inches(H)
BLANK = prs.slide_layouts[6]


def new(dark=False):
    s = prs.slides.add_slide(BLANK)
    bg(s, DARK_BG if dark else BG)
    return s


# =====================================================================
# 01 cover
# =====================================================================
s = new(dark=True)
# faint typographic mark
text(s, 8.3, 2.05, 4.6, 3.2, "DFT", 170, True, RGBColor(0x14, 0x1F, 0x33), align=PP_ALIGN.RIGHT)
# scan-chain motif
mx, my, n = 1.1, 5.95, 13
for i in range(n):
    cx = mx + i * 0.46
    rect(s, cx, my, 0.15, 0.15, fill=RGBColor(0x1B, 0x3B, 0x45), line=None)
    if i < n - 1:
        rect(s, cx + 0.15, my + 0.071, 0.31, 0.008, fill=RGBColor(0x1B, 0x3B, 0x45))
for i in range(0, n, 4):
    cx = mx + i * 0.46
    rect(s, cx, my, 0.15, 0.15, fill=RGBColor(0x2D, 0xD4, 0xBF), line=None)

rect(s, 1.08, 1.85, 0.07, 2.05, fill=RGBColor(0x2D, 0xD4, 0xBF))
text(s, 1.42, 1.72, 8.8, 0.3, "技术文章提炼 · 全栈芯片工程师", 11, True, RGBColor(0x5E, 0xEA, 0xD4))
text(s, 1.42, 2.08, 8.6, 1.75, "DFT 可测性设计\n从跑通工具到覆盖率专家", 40, True, WHITE, spacing=1.12)
text(s, 1.42, 4.18, 8.6, 0.4, "扫描链 · ATPG · BIST/MBIST · JTAG：一套可落地的实战框架", 14, False,
     RGBColor(0xCB, 0xD5, 0xE1))
text(s, 1.1, 6.55, 8.8, 0.3, "原文《DFT可测性设计方向，怎样才能成为大牛？》  |  整理 2026.12", 9.5, False,
     RGBColor(0x64, 0x74, 0x8B))
notes(s, "主题：把一篇实战向长文压缩成一条可执行的技术主线。")

# =====================================================================
# 02 core thesis
# =====================================================================
s = new()
header(s, "00 / 一页看懂", "覆盖率不是 KPI，是芯片质量的生命线", num="02")
panel = rect(s, 0.78, 1.85, 5.05, 4.95, fill=INK, radius=0.03, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 1.06, 2.12, 4.4, 0.3, "核心结论", 10.5, True, RGBColor(0x5E, 0xEA, 0xD4))
text(s, 1.06, 2.55, 4.5, 2.6, "覆盖率不是数字游戏，\n而是连接芯片质量\n与商业成败的生命线。", 24, True, WHITE,
     spacing=1.35)
text(s, 1.06, 5.55, 4.4, 0.9, "漂亮的覆盖率报告，意味着更少的报废、更低的测试成本、更高的客户满意度。", 11.5,
     False, RGBColor(0x94, 0xA3, 0xB8), spacing=1.35)

right = [
    ("设计期投入，量产期回收", "预插测试结构带来 5–20% 面积开销，整体测试成本最高下降 70%。", TEAL),
    ("两条底层指标", "可控性：给内部节点施加激励；可观测性：从输出端看到内部状态。", AMBER),
    ("四层技术栈", "扫描链 → ATPG → BIST/MBIST → JTAG，层层依赖，不能跳级。", RGBColor(0x7C, 0x3A, 0xED)),
]
cy = 1.85
for title, body, accent in right:
    card(s, 6.15, cy, 6.4, 1.45, title, body, accent=accent, tsize=14, bsize=11.5, bar="left")
    cy += 1.67
notes(s, "先把文章的核心判断立住：覆盖率是商业指标，不是工具报表上的数字。")

# =====================================================================
# 03 why DFT
# =====================================================================
s = new()
header(s, "01 / 为什么", "芯片造出来就是黑盒，只能靠 DFT 把它打开", num="03")
text(s, 0.8, 1.8, 5.9, 0.85, "封装之后的芯片无法打开看内部电路，只能从外部输入输出推断对错。DFT 的做法是在设计阶段"
     "预先插入测试结构，让深埋的节点变得可控、可观测。", 13, False, INK2, spacing=1.45)
bullets(s, 0.8, 2.78, 5.9, 2.0, [
    ("面积换成本：", "5–20% 面积开销，换取最高 70% 的测试成本下降。"),
    ("前置投入：", "测试结构必须在流片前插入，流片后无法补救。"),
    ("量产杠杆：", "测试时间、良率、报废率，最终都落在财务报表上。"),
], size=12.5)

stat_y = 5.35
rect(s, 0.8, stat_y, 2.8, 1.35, fill=WHITE, line=LINE, radius=0.05, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 1.02, stat_y + 0.18, 2.4, 0.5, "5–20%", 26, True, TEAL)
text(s, 1.02, stat_y + 0.83, 2.4, 0.3, "芯片面积开销", 10.5, False, MUTED)
rect(s, 3.75, stat_y, 2.8, 1.35, fill=WHITE, line=LINE, radius=0.05, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 3.97, stat_y + 0.18, 2.5, 0.5, "≤70%", 26, True, AMBER)
text(s, 3.97, stat_y + 0.83, 2.5, 0.3, "整体测试成本下降", 10.5, False, MUTED)

# right: controllability / observability
for i, (t, d, ex) in enumerate([
    ("可控性 Controllability", "精确设置内部节点逻辑值的能力。没有它，就无法给被测电路施加正确激励。",
     "缺可控性 → 激励进不去"),
    ("可观测性 Observability", "通过主输出端验证内部状态的能力。没有它，电路内部出了问题也看不到。",
     "缺可观测性 → 结果出不来"),
]):
    yy = 1.85 + i * 2.45
    rect(s, 7.0, yy, 5.55, 2.2, fill=WHITE, line=LINE, radius=0.04, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 7.25, yy + 0.18, 0.8, 0.55, f"0{i+1}", 24, True, TEAL_LT if False else RGBColor(0xCB, 0xE6, 0xE9))
    text(s, 7.95, yy + 0.22, 4.4, 0.32, t, 14.5, True, INK)
    text(s, 7.25, yy + 0.72, 5.05, 0.9, d, 11.5, False, INK2, spacing=1.35)
    text(s, 7.25, yy + 1.62, 5.05, 0.3, ex, 10, True, AMBER)
notes(s, "可控性与可观测性是所有 DFT 技术的评价底座。")

# =====================================================================
# 04 scan chain
# =====================================================================
s = new()
header(s, "02 / 扫描链", "把内部时序单元变成可读写的接口", num="04")
text(s, 0.8, 1.8, 11.8, 0.4, "把普通触发器替换为带 2:1 MUX 的扫描触发器，测试模式下串成移位寄存器链。", 12.5, False, INK2)

# diagram
dy = 2.45
rect(s, 0.8, dy, 1.05, 0.55, fill=WHITE, line=LINE, radius=0.12, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 0.8, dy, 1.05, 0.55, "D", 12, True, INK, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
rect(s, 0.8, dy + 0.95, 1.05, 0.55, fill=WHITE, line=LINE, radius=0.12, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 0.8, dy + 0.95, 1.05, 0.55, "SI", 12, True, TEAL, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

rect(s, 2.35, dy + 0.30, 1.15, 0.95, fill=TEAL_LT, line=None, radius=0.06, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 2.35, dy + 0.30, 1.15, 0.95, "2:1 MUX", 11.5, True, TEAL, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

rect(s, 4.0, dy + 0.30, 1.35, 0.95, fill=WHITE, line=INK, radius=0.05, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 4.0, dy + 0.42, 1.35, 0.35, "Scan FF", 12, True, INK, align=PP_ALIGN.CENTER)
text(s, 4.0, dy + 0.78, 1.35, 0.3, "D  Q", 9.5, False, MUTED, align=PP_ALIGN.CENTER)

rect(s, 5.85, dy, 1.15, 0.55, fill=WHITE, line=LINE, radius=0.12, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 5.85, dy, 1.15, 0.55, "Q", 12, True, INK, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
rect(s, 5.85, dy + 0.95, 1.15, 0.55, fill=WHITE, line=LINE, radius=0.12, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 5.85, dy + 0.95, 1.15, 0.55, "SO", 12, True, TEAL, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

arrow(s, 1.85, dy + 0.28, 2.35, dy + 0.45)
arrow(s, 1.85, dy + 1.22, 2.35, dy + 1.05)
arrow(s, 3.5, dy + 0.78, 4.0, dy + 0.78)
arrow(s, 5.35, dy + 0.62, 5.85, dy + 0.34)
arrow(s, 5.35, dy + 0.92, 5.85, dy + 1.18)
text(s, 2.35, dy + 1.38, 1.2, 0.28, "SE 控制", 9.5, True, AMBER, align=PP_ALIGN.CENTER)

# right explanation
text(s, 7.45, 2.42, 5.0, 0.32, "两种工作模式", 12.5, True, INK)
text(s, 7.45, 2.82, 4.9, 0.62, "SE = 0  功能模式：D → Q，与普通触发器无异。", 11.5, False, INK2)
text(s, 7.45, 3.36, 4.9, 0.62, "SE = 1  移位模式：SI → SO，触发器串成移位寄存器。", 11.5, False, INK2)
rect(s, 7.45, 4.12, 4.9, 0.9, fill=TEAL_LT, line=None, radius=0.05, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 7.62, 4.22, 4.6, 0.7, "原本深藏内部的时序单元，变成了可以直接读写的外部接口。", 10.5, True, TEAL, spacing=1.3)

# phases
phases = [
    ("Scan-In", "加载激励", "沿扫描链移入测试向量"),
    ("Capture", "捕获响应", "一拍功能时钟抓组合逻辑结果"),
    ("Scan-Out", "移出比对", "移出响应，与期望值比较"),
]
px = 0.8
for i, (t, sub, d) in enumerate(phases):
    rect(s, px, 5.35, 3.82, 1.28, fill=WHITE, line=LINE, radius=0.04, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    rect(s, px, 5.35, 3.82, 0.04, fill=TEAL)
    text(s, px + 0.2, 5.48, 1.4, 0.3, t, 11.5, True, TEAL)
    text(s, px + 1.55, 5.48, 2.05, 0.3, sub, 11.5, True, INK, align=PP_ALIGN.RIGHT)
    text(s, px + 0.2, 5.85, 3.45, 0.6, d, 10, False, MUTED)
    px += 3.99
notes(s, "扫描链是把时序单元变成外部可访问接口的基础设施。")

# =====================================================================
# 05 full vs partial
# =====================================================================
s = new()
header(s, "02 / 选型", "全扫描还是部分扫描：先看覆盖率天花板", num="05")
data = [
    ["扫描类型", "实现方式", "覆盖率", "面积开销", "适用场景"],
    ["全扫描 Full Scan", "所有时序单元替换为扫描触发器", "极高（通常 >99%）", "约 10–15%", "覆盖率优先的数字逻辑"],
    ["部分扫描 Partial Scan", "选择性替换关键路径触发器", "中等（约 90–95%）", "约 5–8%", "面积敏感、时序紧张的设计"],
]
table(s, data, 0.8, 1.95, 11.75, [2.1, 3.3, 2.2, 1.65, 2.5],
      row_heights=[0.6, 0.95, 0.95], font=11, header_font=11,
      align=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.LEFT])

rect(s, 0.8, 5.15, 11.75, 1.4, fill=WHITE, line=LINE, radius=0.04, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
rect(s, 0.8, 5.15, 0.06, 1.4, fill=AMBER)
text(s, 1.1, 5.3, 11.2, 0.35, "默认选全扫描。", 14, True, INK)
text(s, 1.1, 5.68, 11.2, 0.7, "部分扫描省下几个点的面积，但覆盖率天花板后期补不回来。除非面积确实紧到无法妥协，"
     "否则不要为了省面积牺牲测试质量。", 11.5, False, INK2, spacing=1.35)
notes(s, "作者明确建议：项目中默认全扫描。")

# =====================================================================
# 06 three principles
# =====================================================================
s = new()
header(s, "02 / 设计原则", "扫描链不是串起来就行：三条硬原则", num="06")
cards = [
    ("01", "按时钟域划分", "不同时钟域的触发器必须进独立扫描链。混链导致时序混乱，测试数据不可靠。多时钟域设计下这条没有例外。", TEAL),
    ("02", "按物理位置分区", "物理位置相近的触发器分到同一条链，减少布线拥塞和时序问题，也方便后端收敛。", RGBColor(0x7C, 0x3A, 0xED)),
    ("03", "保持扫描链平衡", "单链建议不超过 500 个触发器。链太长会增加移位时间和功耗；大规模设计用 EDT 压缩。", AMBER),
]
cx = 0.8
for num, t, d, accent in cards:
    rect(s, cx, 1.9, 3.79, 3.45, fill=WHITE, line=LINE, radius=0.04, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, cx + 0.25, 2.08, 1.0, 0.55, num, 26, True, RGBColor(0xCB, 0xE6, 0xE9))
    text(s, cx + 0.25, 2.72, 3.3, 0.4, t, 15, True, INK)
    rect(s, cx + 0.25, 3.14, 0.45, 0.035, fill=accent)
    text(s, cx + 0.25, 3.32, 3.3, 1.85, d, 11.5, False, INK2, spacing=1.42)
    cx += 3.98

rect(s, 0.8, 5.62, 11.75, 1.05, fill=INK, radius=0.03, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 1.05, 5.76, 1.3, 0.3, "实测案例", 10, True, RGBColor(0x5E, 0xEA, 0xD4))
text(s, 1.05, 5.99, 11.2, 0.5, "28nm 项目按模块物理位置分区扫描链：ATPG 覆盖率 +12%，测试时间 −35%。", 13, True, WHITE)
notes(s, "分区不是形式要求，直接影响覆盖率和测试时间。")

# =====================================================================
# 07 fault models
# =====================================================================
s = new()
header(s, "03 / 故障模型", "ATPG 打的是预设的假想敌，不是漫无目的地测", num="07")
faults = [
    ("Stuck-At", "固定型故障", "节点永久卡在 0 或 1，模拟断线、短路到电源/地。最经典的模型。", "≥ 99%", RED, 0.8, 1.9),
    ("Transition", "转换故障", "节点无法完成 0→1 或 1→0 翻转，模拟延迟缺陷。先进工艺越来越重要。", "≥ 95%", AMBER, 6.55, 1.9),
    ("Path Delay", "路径延迟故障", "特定路径延迟超限，模拟工艺波动导致的时序劣化。难测，但高性能芯片必需。", "难以覆盖", RGBColor(0x7C, 0x3A, 0xED), 0.8, 4.1),
    ("Bridging", "桥接故障", "相邻线路意外短路，模拟光刻缺陷或金属残留。深亚微米工艺发生率上升。", "持续上升", TEAL, 6.55, 4.1),
]
for en, cn, d, req, accent, x, y in faults:
    rect(s, x, y, 5.55, 1.95, fill=WHITE, line=LINE, radius=0.04, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    rect(s, x, y, 0.055, 1.95, fill=accent)
    text(s, x + 0.3, y + 0.18, 3.0, 0.3, en, 13, True, accent)
    text(s, x + 0.3, y + 0.5, 2.2, 0.3, cn, 11, False, MUTED)
    text(s, x + 0.3, y + 0.88, 4.1, 0.85, d, 10.8, False, INK2, spacing=1.3)
    chip(s, x + 4.2, y + 0.2, 1.05, 0.34, req, fill=AMBER_LT, color=AMBER, size=9)
text(s, 0.8, 6.25, 11.75, 0.35, "只报 Stuck-At 99% 的覆盖率是虚高：产线漏检往往来自根本没测的故障类型。", 11.5, True, RED)
notes(s, "四种故障模型对应不同的缺陷机理，覆盖率要求也不同。")

# =====================================================================
# 08 ATPG flow
# =====================================================================
s = new()
header(s, "03 / 流程", "ATPG 六步：DRC 不通过，后面全部停摆", num="08")
steps = ["读入网表", "建立模型", "DRC 检查", "生成故障列表", "生成测试向量", "覆盖率验证"]
sx, sw = 0.8, 2.03
for i, st in enumerate(steps):
    shp = s.shapes.add_shape(MSO_SHAPE.CHEVRON, Inches(sx + i * (sw - 0.12)), Inches(2.0),
                             Inches(sw), Inches(1.25))
    shp.shadow.inherit = False
    shp.fill.solid()
    shp.fill.fore_color.rgb = INK if i != 2 else TEAL
    shp.line.fill.background()
    tf = shp.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.18); tf.margin_right = Inches(0.1)
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = st; set_font(r, 10.5, True, WHITE)

text(s, 0.8, 3.44, 11.75, 0.32, "每一步都有明确的输入与输出，DRC 是唯一的一票否决。", 10.5, False, MUTED)
card(s, 0.8, 3.98, 5.7, 1.65, "DRC 是硬门槛",
     "扫描链连接、时钟控制、三态总线必须符合测试规则。DRC 不过，后续流程无法进行。", accent=TEAL, tsize=14, bsize=11.2)
card(s, 6.85, 3.98, 5.7, 1.65, "求解器只负责搜索",
     "工具用 PODEM、FAN 等算法求解能激活并传播故障的输入组合；问题定义和结果判断仍靠工程师。", accent=AMBER, tsize=14, bsize=11.2)
rect(s, 0.8, 5.9, 11.75, 0.62, fill=TEAL_LT, line=None, radius=0.06, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 1.05, 5.98, 11.2, 0.45, "覆盖率验证必须用生成的向量回仿真，统计“检测到的故障 / 总故障”，而不是工具预估。", 11.5, True, TEAL)
notes(s, "流程本身不难，难在 DRC 和覆盖率缺口诊断。")

# =====================================================================
# 09 coverage tactics A
# =====================================================================
s = new()
header(s, "04 / 覆盖率提升 A", "先诊断缺口，再决定往哪里加结构", num="09")

text(s, 0.8, 1.82, 5.5, 0.35, "扫描链平衡的三个维度", 12.5, True, INK)
bal = [
    ["维度", "操作要点", "预期效果"],
    ["物理平衡", "按模块位置分组", "减少拥塞，+5–10%"],
    ["时序平衡", "关键路径触发器分散", "避免单链瓶颈"],
    ["功耗平衡", "避免同时大量翻转", "降低 IR Drop"],
]
table(s, bal, 0.8, 2.22, 5.55, [1.35, 2.25, 1.95], row_heights=[0.45, 0.55, 0.55, 0.55],
      font=9.5, header_font=9.5, align=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT])

rect(s, 0.8, 4.72, 5.55, 1.9, fill=WHITE, line=LINE, radius=0.04, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
rect(s, 0.8, 4.72, 0.05, 1.9, fill=AMBER)
text(s, 1.1, 4.86, 4.9, 0.32, "ICG 是常见的测试盲区", 12.5, True, INK)
bullets(s, 1.1, 5.24, 4.95, 1.25, [
    "TE 端是否接入 scan chain？",
    "shift 阶段 TE 能否强制打开 ICG？",
    "capture 阶段是否恢复功能控制？",
], size=10, gap=3, marker="·")

card(s, 6.65, 1.82, 5.9, 2.3, "ICG 踩坑代价",
     "某项目忽略 TE 控制，覆盖率直接掉 8%，花两周才定位到根因。关键路径上的 ICG 要加 test point 或专用控制逻辑。",
     accent=RED, tsize=14, bsize=11.2)
card(s, 6.65, 4.3, 5.9, 2.32, "TP / OP：先跑一轮再插",
     "先跑 ATPG 看缺口，再按 1% / 2% / 3% 资源占比迭代 insert_test_point；用 fault 诊断定位重灾区，必要时补 Observation Point。",
     accent=TEAL, tsize=14, bsize=11.2)
notes(s, "这一页是覆盖率提升的第一组手段：结构层面的平衡与可测性补救。")

# =====================================================================
# 10 coverage tactics B
# =====================================================================
s = new()
header(s, "04 / 覆盖率提升 B", "补 non-scan 缺口，读懂报告里的每一个 fault 类别", num="10")

text(s, 0.8, 1.82, 5.5, 0.35, "Sequential Pattern", 12.5, True, INK)
text(s, 0.8, 2.18, 5.4, 0.72, "用多拍时钟序列激活和观测 non-scan cell。先进工艺下单个 cell 可能吃掉 5–10% 覆盖率。",
     10.8, False, INK2, spacing=1.3)

code = ("# Tessent: 保留基础扫描，同时开时序模式\n"
        "set_atpg_mode fullspeed\n"
        "set_pattern_type -basic on -sequential on\n"
        "set_atpg_sequential_depth 4\n"
        "report_sequential_fault_depth")
rect(s, 0.8, 3.02, 5.45, 1.85, fill=INK, radius=0.04, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
tb = s.shapes.add_textbox(Inches(1.0), Inches(3.14), Inches(5.05), Inches(1.65))
tf = tb.text_frame; tf.word_wrap = True
tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
for i, ln in enumerate(code.split("\n")):
    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    p.line_spacing = 1.35
    r = p.add_run(); r.text = ln
    set_font(r, 9, False, RGBColor(0x64, 0x74, 0x8B) if ln.startswith("#") else RGBColor(0xE2, 0xE8, 0xF0), MONO)
text(s, 0.8, 5.0, 5.4, 0.3, "depth 通常取 4–8，按设计复杂度调整。", 9.8, False, MUTED)

rect(s, 0.8, 5.52, 5.45, 1.1, fill=WHITE, line=LINE, radius=0.04, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 1.02, 5.64, 5.0, 0.3, "多次 Pattern 生成", 11.5, True, INK)
text(s, 1.02, 5.95, 5.0, 0.6, "多轮 create_pattern 取最优；EAB 类 fault 对向量顺序敏感。", 9.8, False, INK2, spacing=1.25)

text(s, 6.6, 1.82, 5.9, 0.35, "覆盖率报告：按 fault 类别定位", 12.5, True, INK)
rep = [
    ["类别", "含义", "处理方向"],
    ["AU", "自动不可控", "查扫描链、时钟/复位"],
    ["AN", "自动不可观测", "查输出连接、加 OP"],
    ["UC", "不可控", "查端口约束、blackbox"],
    ["UO", "不可观测", "查输出与链完整性"],
    ["EAB", "编码容量不足", "加 EDT channel、调 abort"],
    ["TC", "时序关键无法测", "功能向量补充"],
]
table(s, rep, 6.6, 2.22, 5.9, [0.8, 2.15, 2.95], row_heights=[0.42, 0.44, 0.44, 0.44, 0.44, 0.44, 0.44],
      font=9.3, header_font=9.3, align=[PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.LEFT])
text(s, 6.6, 5.6, 5.9, 0.75, "AU 是信号进不去，AN 是信号出不来。定位思路完全不同，不要混为一谈。", 10.8, True, AMBER,
     spacing=1.3)
notes(s, "Sequential pattern 和报告诊断是覆盖率冲刺阶段的两把刀。")

# =====================================================================
# 11 BIST
# =====================================================================
s = new()
header(s, "05 / 自测试", "BIST：把测试机的一部分搬进芯片", num="11")
boxes = [
    ("TPG", "LFSR 生成伪随机激励", 0.8),
    ("CUT", "被测功能逻辑", 4.35),
    ("ORA", "MISR 压缩成签名", 7.9),
]
for t, d, x in boxes:
    rect(s, x, 1.88, 2.55, 1.05, fill=WHITE, line=INK, radius=0.05, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, x + 0.2, 1.98, 2.15, 0.32, t, 13, True, TEAL)
    text(s, x + 0.2, 2.34, 2.15, 0.45, d, 9.5, False, MUTED)
arrow(s, 3.35, 2.4, 4.35, 2.4)
arrow(s, 6.9, 2.4, 7.9, 2.4)
rect(s, 10.6, 1.88, 1.9, 1.05, fill=TEAL_LT, line=None, radius=0.05, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 10.6, 1.88, 1.9, 1.05, "Pass / Fail", 11, True, TEAL, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
arrow(s, 10.45, 2.4, 10.6, 2.4)

text(s, 0.8, 3.2, 5.7, 0.32, "MBIST 关键指示信号", 12, True, INK)
sigs = [
    ("RUN", "Controller 与下属 Memory 进入测试状态"),
    ("GO", "=1 开始输出向量；=0 表示比较器报 Fail"),
    ("DONE", "测试结束，结合 GO 判定最终结果"),
]
sy = 3.62
for name, d in sigs:
    chip(s, 0.8, sy, 0.95, 0.34, name, fill=TEAL_LT, color=TEAL, size=9.5)
    text(s, 1.92, sy + 0.03, 4.5, 0.55, d, 10, False, INK2, spacing=1.2)
    sy += 0.62

# chart
cd = CategoryChartData()
cd.categories = ["March C-", "March C+", "March LR", "Checkerboard"]
cd.add_series("操作数（N 的倍数）", (10, 14, 22, 4))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(6.7), Inches(3.0),
                        Inches(5.85), Inches(2.9), cd)
ch = gf.chart
ch.has_title = True
ch.chart_title.text_frame.text = "March 算法复杂度"
for p in ch.chart_title.text_frame.paragraphs:
    p.font.size = Pt(11); p.font.bold = True; p.font.color.rgb = INK; p.font.name = FONT
ch.has_legend = False
ch.font.size = Pt(9); ch.font.name = FONT; ch.font.color.rgb = MUTED
plot = ch.plots[0]
plot.gap_width = 65
plot.has_data_labels = True
plot.data_labels.font.size = Pt(9)
plot.data_labels.font.bold = True
plot.data_labels.font.color.rgb = INK2
ser = plot.series[0]
ser.format.fill.solid(); ser.format.fill.fore_color.rgb = TEAL
ser.format.line.fill.background()
va = ch.value_axis
va.maximum_scale = 25
va.minimum_scale = 0
va.has_major_gridlines = True
va.major_gridlines.format.line.color.rgb = LINE
va.format.line.color.rgb = LINE
va.tick_labels.font.size = Pt(8.5)
va.tick_labels.font.color.rgb = MUTED
ch.category_axis.format.line.color.rgb = LINE
ch.category_axis.tick_labels.font.size = Pt(8.5)
ch.category_axis.tick_labels.font.color.rgb = MUTED

rect(s, 0.8, 6.12, 5.9, 0.55, fill=AMBER_LT, line=None, radius=0.06, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 1.0, 6.19, 5.55, 0.4, "车规等安全关键场景：MBIST 修复率要求 99.99%", 10.5, True, AMBER)
notes(s, "BIST 解决的是外部 ATE 成本问题；MBIST 针对 SRAM 良率。")

# =====================================================================
# 12 JTAG
# =====================================================================
s = new()
header(s, "06 / 板级测试", "JTAG：5 根引脚撬动整块板子的可观测性", num="12")
pins = [("TCK", "时钟"), ("TMS", "状态选择"), ("TDI", "数据输入"), ("TDO", "数据输出"), ("TRST", "复位")]
px = 0.8
for name, d in pins:
    rect(s, px, 1.9, 1.15, 0.8, fill=WHITE, line=LINE, radius=0.06, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, px, 1.98, 1.15, 0.3, name, 11, True, TEAL, align=PP_ALIGN.CENTER)
    text(s, px, 2.28, 1.15, 0.3, d, 8.5, False, MUTED, align=PP_ALIGN.CENTER)
    px += 1.22

text(s, 0.8, 2.95, 5.9, 0.3, "TAP 控制器：16 状态机，由 TMS 驱动", 12, True, INK)
text(s, 0.8, 3.3, 5.9, 0.6, "实际使用中最常走两条路径：加载指令，再移位数据。", 10.5, False, INK2)
for i, (t, d) in enumerate([
    ("Shift-IR → Update-IR", "加载指令，选择测试模式"),
    ("Shift-DR → Update-DR", "移位数据，执行测试操作"),
]):
    yy = 3.92 + i * 0.95
    rect(s, 0.8, yy, 5.9, 0.78, fill=WHITE, line=LINE, radius=0.05, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    rect(s, 0.8, yy, 0.05, 0.78, fill=TEAL)
    text(s, 1.05, yy + 0.1, 3.2, 0.3, t, 11, True, INK)
    text(s, 1.05, yy + 0.42, 5.4, 0.3, d, 9.5, False, MUTED)

text(s, 6.95, 1.9, 5.6, 0.32, "常用指令", 12, True, INK)
jtag = [
    ["指令", "功能", "典型用途"],
    ["EXTEST", "测引脚与 PCB 走线", "板级互连"],
    ["INTEST", "测芯片内部逻辑", "配合扫描链"],
    ["BYPASS", "旁路当前芯片", "串联多芯片"],
    ["IDCODE", "读芯片唯一 ID", "版本管理"],
    ["USERCODE", "用户自定义", "启动 MBIST 等"],
]
table(s, jtag, 6.95, 2.28, 5.55, [1.35, 2.25, 1.95], row_heights=[0.42, 0.5, 0.5, 0.5, 0.5, 0.5],
      font=9.5, header_font=9.5, align=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT])
notes(s, "JTAG 是板级互连测试与芯片调试的通用入口。")

# =====================================================================
# 13 pitfalls
# =====================================================================
s = new()
header(s, "07 / 陷阱", "五个反复出现的坑，症状和根因要分开看", num="13")
pit = [
    ["陷阱", "典型症状", "根因", "修复"],
    ["扫描链断裂", "大量 AU / UC，覆盖率异常低", "触发器未正确连接，scan_enable 未穿透层次", "report_scan_chain 逐链检查"],
    ["三态总线竞争", "测试模式发热异常甚至损坏", "控制端浮空，多个驱动器同时导通", "scan_mode 下用 MUX 固定电平"],
    ["异步复位不可控", "触发器状态随机翻转", "reset_n 在测试模式未约束", "scan_mode 下置为非有效"],
    ["测试功耗超标", "功耗达功能模式 3 倍以上", "所有触发器同时翻转，瞬态电流过大", "移位期时钟门控 + 低功耗压缩"],
    ["覆盖率虚高", "报 99%，产线仍漏检", "只看 Stuck-At，忽略其他故障模型", "建立多模型综合评估"],
]
table(s, pit, 0.8, 1.88, 11.75, [1.95, 3.1, 3.55, 3.15],
      row_heights=[0.5, 0.78, 0.78, 0.78, 0.78, 0.78], font=9.5, header_font=9.5,
      align=[PP_ALIGN.LEFT] * 4)
text(s, 0.8, 6.35, 11.75, 0.35, "排查顺序：先看链完整性，再看控制信号约束，最后才怀疑工具和向量。", 10.8, True, MUTED)
notes(s, "陷阱页适合作为项目 checklist。")

# =====================================================================
# 14 career path
# =====================================================================
s = new()
header(s, "08 / 成长", "DFT 岗位少，但资深工程师非常抢手", num="14")
stages = [
    ("初级", "0–2 年", "掌握扫描链插入、ATPG 流程", "跑通工具 flow、生成向量", "入门期", TEAL),
    ("中级", "3–5 年", "覆盖率优化、故障诊断、跨团队协作", "解决复杂覆盖率问题、优化测试时间", "成长期", RGBColor(0x0F, 0x76, 0x6E)),
    ("高级", "5–8 年", "架构设计、测试策略、工具二次开发", "制定项目 DFT 方案、写自动化脚本", "成熟期", AMBER),
    ("专家", "8 年+", "前沿跟踪、团队培养、标准参与", "AI 辅助测试、IEEE 标准制定", "领军期", RGBColor(0x7C, 0x3A, 0xED)),
]
sx = 0.8
for name, yrs, cap, task, period, accent in stages:
    rect(s, sx, 1.9, 2.85, 3.4, fill=WHITE, line=LINE, radius=0.04, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    rect(s, sx, 1.9, 2.85, 0.05, fill=accent)
    text(s, sx + 0.2, 2.05, 1.5, 0.35, name, 15, True, INK)
    chip(s, sx + 1.7, 2.08, 0.95, 0.28, yrs, fill=RGBColor(0xF1, 0xF5, 0xF9), color=MUTED, size=8.5)
    text(s, sx + 0.2, 2.55, 2.45, 0.3, "能力要求", 8.5, True, accent)
    text(s, sx + 0.2, 2.86, 2.45, 0.95, cap, 10, False, INK2, spacing=1.3)
    text(s, sx + 0.2, 3.86, 2.45, 0.3, "典型任务", 8.5, True, accent)
    text(s, sx + 0.2, 4.17, 2.45, 0.85, task, 10, False, INK2, spacing=1.3)
    text(s, sx + 0.2, 5.03, 2.45, 0.25, period, 8.5, True, MUTED)
    sx += 2.97

rect(s, 0.8, 5.6, 11.75, 1.05, fill=INK, radius=0.03, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 1.05, 5.72, 11.2, 0.32, "别停在“跑通工具”", 11.5, True, RGBColor(0x5E, 0xEA, 0xD4))
text(s, 1.05, 6.05, 11.2, 0.45, "理解电路结构、系统掌握故障模型、能从报告定位根因，再往前端设计和产线测试两边多走一步。", 11.5,
     False, WHITE)
notes(s, "成长路径按能力而不是头衔划分。")

# =====================================================================
# 15 closing
# =====================================================================
s = new(dark=True)
text(s, 8.6, 1.35, 4.2, 2.7, "99%", 120, True, RGBColor(0x14, 0x1F, 0x33), align=PP_ALIGN.RIGHT)
text(s, 0.85, 1.05, 8.0, 0.3, "写在最后", 10.5, True, RGBColor(0x5E, 0xEA, 0xD4))
text(s, 0.85, 1.5, 6.0, 1.9, "每一个百分点的覆盖率，\n背后都是 debug、分析\n和优化的积累。", 28, True, WHITE, spacing=1.3)
text(s, 0.85, 3.85, 5.7, 1.1, "覆盖率数字连接的是芯片良品率和财务报表上的成本节约。芯片测试没有捷径，但好方法能让你少踩坑。",
     12, False, RGBColor(0x94, 0xA3, 0xB8), spacing=1.5)

text(s, 7.1, 3.55, 5.4, 0.3, "三个可以马上做的事", 10.5, True, RGBColor(0x5E, 0xEA, 0xD4))
acts = [
    "建立全扫描 + 多故障模型的评估基线，别只盯 Stuck-At。",
    "用报告里的 AU / AN / UC / UO / EAB 定位缺口，再针对性插 TP / OP。",
    "把 ICG、三态、异步复位、测试功耗写进 sign-off checklist。",
]
ay = 3.98
for i, a in enumerate(acts):
    text(s, 7.1, ay, 0.45, 0.4, f"0{i+1}", 12, True, RGBColor(0x2D, 0xD4, 0xBF))
    text(s, 7.55, ay - 0.02, 4.95, 0.6, a, 11, False, RGBColor(0xCB, 0xD5, 0xE1), spacing=1.35)
    ay += 0.82

rect(s, 0.85, 6.35, 11.6, 0.012, fill=RGBColor(0x22, 0x31, 0x47))
text(s, 0.85, 6.48, 8.0, 0.3, "原文作者：P老师 · 全栈芯片工程师  |  本页为学习整理", 9, False,
     RGBColor(0x64, 0x74, 0x8B))
text(s, 11.0, 6.48, 1.55, 0.3, f"{TOTAL:02d} / {TOTAL:02d}", 9, True, RGBColor(0x64, 0x74, 0x8B),
     align=PP_ALIGN.RIGHT)
notes(s, "收尾回到商业价值，并给出三条行动项。")

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dft_可测性设计_文章提炼.pptx")
prs.save(out)
print("saved:", out)