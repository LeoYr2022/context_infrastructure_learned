"""Generate a structured 8-slide PPTX deck summarizing Uber's AI Agent Skills lessons."""

from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.chart.data import CategoryChartData

# Color palette (Slate & Cobalt)
NAVY = RGBColor(0x0F, 0x17, 0x2A)       # #0F172A
SLATE_800 = RGBColor(0x1E, 0x29, 0x3B)  # #1E293B
SLATE_600 = RGBColor(0x47, 0x55, 0x69)  # #475569
SLATE_400 = RGBColor(0x94, 0xA3, 0xB8)  # #94A3B8
BG_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)   # #F8FAFC
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BORDER = RGBColor(0xE2, 0xE8, 0xF0)     # #E2E8F0

BLUE = RGBColor(0x25, 0x63, 0xEB)       # #2563EB
BLUE_SOFT = RGBColor(0xEF, 0xF6, 0xFF)  # #EFF6FF
EMERALD = RGBColor(0x10, 0xB9, 0x81)    # #10B981
EMERALD_SOFT = RGBColor(0xEC, 0xFD, 0xF5)
AMBER = RGBColor(0xD9, 0x77, 0x06)      # #D97706
AMBER_SOFT = RGBColor(0xFF, 0xFB, 0xEB)
RED = RGBColor(0xDC, 0x26, 0x26)        # #DC2626
RED_SOFT = RGBColor(0xFE, 0xF2, 0xF2)

FONT_CN = "Microsoft YaHei"


def set_bg(slide, color):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, left, top, width, height, fill_color, border_color=None, rounded=True):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    if border_color:
        shp.line.color.rgb = border_color
        shp.line.width = Pt(1)
    else:
        shp.line.fill.background()
    if rounded and len(shp.adjustments) > 0:
        shp.adjustments[0] = 0.04
    return shp


def add_text(
    slide, left, top, width, height, text,
    size=14, bold=False, color=NAVY, align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP, font_name=FONT_CN
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font_name
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def add_bullets(slide, left, top, width, height, items, size=13.5, color=SLATE_800, space_after=8):
    """items: list of (bold_prefix, rest_text) or plain str"""
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.2
        if isinstance(item, tuple):
            prefix, body = item
            r1 = p.add_run()
            r1.text = prefix
            r1.font.name = FONT_CN
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = NAVY
            r2 = p.add_run()
            r2.text = body
            r2.font.name = FONT_CN
            r2.font.size = Pt(size)
            r2.font.color.rgb = color
        else:
            r = p.add_run()
            r.text = item
            r.font.name = FONT_CN
            r.font.size = Pt(size)
            r.font.color.rgb = color
    return tb


def add_header(slide, section_tag, title, page_num):
    set_bg(slide, BG_LIGHT)
    # Top accent bar
    add_rect(slide, 0, 0, 13.333, 0.08, BLUE, rounded=False)
    # Section pill
    add_text(slide, 0.65, 0.32, 4.0, 0.3, section_tag.upper(), size=11, bold=True, color=BLUE)
    # Main slide title
    add_text(slide, 0.65, 0.62, 11.5, 0.55, title, size=24, bold=True, color=NAVY)
    # Divider line
    add_rect(slide, 0.65, 1.25, 12.03, 0.02, BORDER, rounded=False)
    # Footer
    add_text(
        slide, 0.65, 7.05, 10.0, 0.3,
        "Uber 内部 AI 技能（单月 100 万+ 次调用）经验复盘 | 来源：yage.ai (2026-11-30)",
        size=10, color=SLATE_400
    )
    add_text(slide, 11.8, 7.05, 0.88, 0.3, f"{page_num} / 8", size=10, bold=True, color=SLATE_400, align=PP_ALIGN.RIGHT)


def build_deck(output_path: Path):
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # ---------------------------------------------------------
    # SLIDE 1: Cover
    # ---------------------------------------------------------
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, NAVY)
    add_rect(s1, 0, 0, 0.18, 7.5, BLUE, rounded=False)
    add_text(s1, 0.9, 1.15, 6.0, 0.4, "DEEP ANALYSIS  |  AI AGENT ENGINEERING", size=12, bold=True, color=EMERALD)
    add_text(s1, 0.9, 1.7, 11.2, 1.4, "Markdown 技能也会腐烂与折旧", size=40, bold=True, color=WHITE)
    add_text(
        s1, 0.9, 2.75, 10.8, 0.9,
        "Uber 跑出单月超 100 万次 AI 技能调用后，总结出的工程陷阱、成本账单与架构演进",
        size=20, color=SLATE_400
    )

    stats = [
        ("1 → 5,300+", "共享技能库 13 个月增长\n(2025.10 – 2026.11)"),
        ("100 万+ / 月", "跨客户端单月调用量\n(Claude Code / Codex / Cursor 等)"),
        ("2 大核心规律", "像软件一样腐烂\n随底座模型变强而折旧"),
    ]
    for i, (num, desc) in enumerate(stats):
        x = 0.9 + i * 3.95
        add_rect(s1, x, 4.35, 3.65, 1.75, SLATE_800, border_color=RGBColor(0x33, 0x41, 0x55))
        add_text(s1, x + 0.25, 4.55, 3.15, 0.55, num, size=26, bold=True, color=EMERALD if i == 1 else WHITE)
        add_text(s1, x + 0.25, 5.2, 3.15, 0.75, desc, size=13, color=SLATE_400)

    add_text(
        s1, 0.9, 6.75, 11.5, 0.35,
        "原文：yage.ai (2026-11-30) · 基于 Uber 工程团队 2026-11-23 公开实战记录",
        size=11, color=SLATE_400
    )

    # ---------------------------------------------------------
    # SLIDE 2: Executive Summary
    # ---------------------------------------------------------
    s2 = prs.slides.add_slide(blank)
    add_header(s2, "01 / 核心颠覆认知", "把工作流写成 SKILL.md，并不能消除软件维护成本", 2)

    add_rect(s2, 0.65, 1.48, 12.03, 0.78, BLUE_SOFT, border_color=BLUE)
    add_text(
        s2, 0.85, 1.58, 11.6, 0.58,
        "核心结论：写成 Markdown 看似“记笔记”，实则与写程序无异——不仅继承了环境依赖、并发踩踏与运行账单，还多了一层随模型增强而加速的“折旧”。",
        size=14.5, bold=True, color=NAVY, valign=MSO_ANCHOR.MIDDLE
    )

    cards = [
        (
            "01  会腐烂（Software Rot）", RED, RED_SOFT,
            [
                ("隐性本地依赖：", "只在作者本机路径、缓存或 CLI 下能跑。"),
                ("并发互相覆盖：", "多会话同时写同一共享临时文件。"),
                ("静默失败：", "参数单位错配、查不到键名不报错，用户糊弄过去导致作者不知情。"),
            ]
        ),
        (
            "02  会烧钱（Context Bloat）", AMBER, AMBER_SOFT,
            [
                ("启动即吃满：", "默认挂 100+ MCP 工具，未对话先耗 5–7 万 token。"),
                ("历史反复计费：", "技能说明、调用与大体积返回驻留主上下文。"),
                ("空转轮询：", "高消费 Top 20 会话中 1/3 花在通知与状态轮询。"),
            ]
        ),
        (
            "03  会折旧（Model Depreciation）", BLUE, BLUE_SOFT,
            [
                ("独有折旧曲线：", "CPU 变快不会让旧代码变慢，但强模型会让旧技能帮倒忙。"),
                ("微操变累赘：", "几百行防呆规矩捆住新模型手脚，反而多绕弯路。"),
                ("数据实证：", "11 个高频技能盲测中，4 个已被底座模型吸收。"),
            ]
        ),
    ]
    for i, (ctitle, accent, bg_soft, citems) in enumerate(cards):
        x = 0.65 + i * 4.1
        add_rect(s2, x, 2.52, 3.83, 4.25, WHITE, border_color=BORDER)
        add_rect(s2, x, 2.52, 3.83, 0.52, bg_soft, rounded=False)
        add_text(s2, x + 0.2, 2.6, 3.43, 0.36, ctitle, size=15, bold=True, color=accent)
        add_bullets(s2, x + 0.2, 3.22, 3.43, 3.35, citems, size=13.5, space_after=12)

    # ---------------------------------------------------------
    # SLIDE 3: Rot & Silent Failures
    # ---------------------------------------------------------
    s3 = prs.slides.add_slide(blank)
    add_header(s3, "02 / 环境腐烂与故障治理", "为什么“写清楚的步骤”会悄无声息地失效？", 3)

    # Left: Root causes & Evaluation
    add_rect(s3, 0.65, 1.5, 5.65, 3.9, WHITE, border_color=BORDER)
    add_text(s3, 0.85, 1.68, 5.25, 0.4, "两大根因与评测防线", size=16, bold=True, color=NAVY)
    add_bullets(s3, 0.85, 2.18, 5.25, 3.05, [
        ("“在我电脑上能跑”：", "员工本地测试通过即合并，后台或他人运行时因缺少本地路径、缓存文档或特定 CLI 而失败。"),
        ("普通用户的隐性掩盖：", "遇到卡壳常随手改提示词绕过，作者完全不知道技能已损坏。"),
        ("Uber 评测策略：", "搬进远端隔离环境；80% 评测题用真实提问，重点查工具调用顺序与出错恢复，而非只看最终答案。"),
    ], size=13.5, space_after=11)

    # Right: 4 Real failure cases
    add_text(s3, 6.6, 1.5, 6.0, 0.38, "log-papercut 捕获的真实故障样本", size=16, bold=True, color=NAVY)
    cases = [
        ("并发踩踏", "提 PR 技能把提交信息写进同一共享临时文件，两个并发会话互相改写对方 PR。"),
        ("参数单位漂移", "部署技能让智能体传秒级时间戳，底层接口实际要求毫秒级。"),
        ("静默错误兜底", "配置查询找不到键名时不报错，而是静默返回另一个属性。"),
        ("死等 404 超时", "在未配置 CI 的仓库里反复轮询检查，撞 404 直到超时。"),
    ]
    for idx, (ctitle, cdesc) in enumerate(cases):
        row = idx // 2
        col = idx % 2
        cx = 6.6 + col * 3.08
        cy = 1.98 + row * 1.74
        add_rect(s3, cx, cy, 2.95, 1.58, WHITE, border_color=BORDER)
        add_rect(s3, cx, cy, 2.95, 0.06, RED, rounded=False)
        add_text(s3, cx + 0.16, cy + 0.16, 2.63, 0.34, ctitle, size=14, bold=True, color=RED)
        add_text(s3, cx + 0.16, cy + 0.54, 2.63, 0.95, cdesc, size=12.5, color=SLATE_800)

    # Bottom bar: log-papercut result
    add_rect(s3, 0.65, 5.65, 12.03, 1.1, EMERALD_SOFT, border_color=EMERALD)
    add_text(
        s3, 0.85, 5.78, 11.6, 0.85,
        "核心机制：常驻摩擦记录技能 log-papercut\n一旦智能体撞上文档过期、命令失败却返回 0 或反复重试卡死，无需人提醒自动提交结构化故障单。\n上线 3 个月内智能体主动提交数千份报告，其中数百个隐藏问题已修复。",
        size=13, bold=False, color=NAVY
    )

    # ---------------------------------------------------------
    # SLIDE 4: Context Cost & Code Mode
    # ---------------------------------------------------------
    s4 = prs.slides.add_slide(blank)
    add_header(s4, "03 / 成本控制与代码模式", "禁用预载 MCP，单次宽表查询从 140 万降到 900 token", 4)

    # Left: Token reduction comparison
    add_rect(s4, 0.65, 1.5, 5.8, 5.25, WHITE, border_color=BORDER)
    add_text(s4, 0.85, 1.68, 5.4, 0.4, "MCP 退守网关，执行交还代码", size=16, bold=True, color=NAVY)
    add_text(
        s4, 0.85, 2.12, 5.4, 0.6,
        "客户端默认挂 100+ MCP 工具服务器，用户未打字前即消耗 5–7 万 token。Uber 全面禁用 .mcp.json，改用通用脚本包 + 工具网关写本地文件按需读取。",
        size=13, color=SLATE_600
    )

    # Visual bar comparison inside card
    add_text(s4, 0.85, 2.9, 5.4, 0.3, "50 行宽表查询单次上下文消耗对比", size=13, bold=True, color=NAVY)
    add_rect(s4, 0.85, 3.3, 5.3, 0.55, RED_SOFT, border_color=RED)
    add_text(s4, 1.0, 3.36, 5.0, 0.42, "传统工具服务器（全量描述+结果进上下文）：~1,400,000 token", size=12.5, bold=True, color=RED, valign=MSO_ANCHOR.MIDDLE)

    add_rect(s4, 0.85, 4.02, 0.5, 0.55, EMERALD, rounded=False)
    add_rect(s4, 1.35, 4.02, 4.8, 0.55, EMERALD_SOFT, border_color=EMERALD, rounded=False)
    add_text(s4, 1.5, 4.08, 4.5, 0.42, "代码模式（CLI 写本地文件按需读）：~900 token  (↓ 99.9%)", size=12.5, bold=True, color=EMERALD, valign=MSO_ANCHOR.MIDDLE)

    add_rect(s4, 0.85, 4.85, 5.3, 1.6, BG_LIGHT, border_color=BORDER)
    add_text(
        s4, 1.05, 4.98, 4.9, 1.35,
        "关键账单洞察：\n• 每次技能调用都会把说明与输出留在主对话，后续每轮都在为这段历史重复付费。\n• Top 20 高消费会话中，约 1/3 的钱花在通知与状态轮询上。",
        size=12.5, color=SLATE_800
    )

    # Right: 3 Cost optimization tactics
    add_text(s4, 6.75, 1.5, 5.9, 0.38, "压低累计账单的 3 项工程改动", size=16, bold=True, color=NAVY)
    tactics = [
        ("1. 大输出关进便宜子代理（需逐个实测）", BLUE,
         "只把压缩摘要带回主会话。链路追踪技能单次成本降 46%；但同一做法用于部署技能第一周成本一分没降——降本不能靠直觉一刀切。"),
        ("2. 加载时直接预跑轻量脚本", EMERALD,
         "把体积小、每次必用的结果在加载技能时直接塞进提示词。一个搜索技能因此从 4 轮对话减到 3 轮，平均成本降低 32%。"),
        ("3. 清理后台空转状态轮询", AMBER,
         "把 PR 状态监控等高频轮询工作从昂贵的主会话剥离，全部移交给使用便宜模型的后台智能体执行。"),
    ]
    for idx, (ttitle, tcolor, tdesc) in enumerate(tactics):
        ty = 1.98 + idx * 1.62
        add_rect(s4, 6.75, ty, 5.93, 1.45, WHITE, border_color=BORDER)
        add_rect(s4, 6.75, ty, 0.1, 1.45, tcolor, rounded=False)
        add_text(s4, 7.0, ty + 0.14, 5.5, 0.35, ttitle, size=14, bold=True, color=NAVY)
        add_text(s4, 7.0, ty + 0.52, 5.5, 0.85, tdesc, size=12.8, color=SLATE_800)

    # ---------------------------------------------------------
    # SLIDE 5: Model Depreciation & Ablation Chart
    # ---------------------------------------------------------
    s5 = prs.slides.add_slide(blank)
    add_header(s5, "04 / 模型折旧与消融盲测", "底座模型变强后，11 个高频技能中有 4 个失去稳定增益", 5)

    # Left: Native Bar Chart of 8 disclosed skills (4 effective, 4 absorbed)
    chart_data = CategoryChartData()
    chart_data.categories = [
        "工具发现 (吸收)",
        "代码搜索 (吸收)",
        "数据集元数据 (吸收)",
        "聊天读取 (吸收)",
        "数据仓库查询 (有效)",
        "上下文图谱查询 (有效)",
        "内网页面读取 (有效)",
        "文档下载 (有效)",
    ]
    chart_data.add_series("盲测胜率 (%)", (48, 49, 52, 60, 87, 87, 89, 91))
    chart_frame = s5.shapes.add_chart(
        XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.65), Inches(1.55), Inches(6.9), Inches(5.15), chart_data
    )
    chart = chart_frame.chart
    chart.has_legend = False
    chart.has_title = True
    chart.chart_title.text_frame.text = "Uber 公开高频技能盲测胜率（带技能 vs 无技能）"
    chart.chart_title.text_frame.paragraphs[0].font.size = Pt(13)
    chart.chart_title.text_frame.paragraphs[0].font.bold = True
    chart.chart_title.text_frame.paragraphs[0].font.name = FONT_CN

    plot = chart.plots[0]
    plot.has_data_labels = True
    data_labels = plot.data_labels
    data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    data_labels.font.size = Pt(10.5)
    data_labels.font.bold = True
    data_labels.number_format = '0"%"'

    series = plot.series[0]
    for i, pt in enumerate(series.points):
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = SLATE_400 if i < 4 else BLUE

    val_axis = chart.value_axis
    val_axis.minimum_scale = 0
    val_axis.maximum_scale = 105
    val_axis.tick_labels.font.size = Pt(10)
    cat_axis = chart.category_axis
    cat_axis.tick_labels.font.size = Pt(10.5)
    cat_axis.tick_labels.font.name = FONT_CN

    # Right: Interpretation cards
    add_rect(s5, 7.8, 1.55, 4.88, 2.45, EMERALD_SOFT, border_color=EMERALD)
    add_text(s5, 8.0, 1.72, 4.48, 0.35, "仍具高价值的 7 个有效技能特征", size=14.5, bold=True, color=EMERALD)
    add_bullets(s5, 8.0, 2.15, 4.48, 1.75, [
        ("补足内部可达性：", "文档下载(91%)、内网(89%)、图谱与数仓(87%)均在打通模型原本够不着的内部通道。"),
        ("数仓技能实测收益：", "去掉该技能后，工具调用多 13%、报错达 6 倍、耗时增 31%。"),
    ], size=12.8, space_after=8)

    add_rect(s5, 7.8, 4.2, 4.88, 2.5, WHITE, border_color=BORDER)
    add_text(s5, 8.0, 4.38, 4.48, 0.35, "已被底座模型吸收的 4 个技能", size=14.5, bold=True, color=NAVY)
    add_bullets(s5, 8.0, 4.8, 4.48, 1.8, [
        ("落入随机波动区间：", "聊天读取(60%)、元数据(52%)、代码搜索(49%)、工具发现(48%)已拉不开稳定差距。"),
        ("正式退休机制：", "技能完整生命周期必须走到“更强模型让它不再必要，于是正式退休”。"),
    ], size=12.8, space_after=8)

    # ---------------------------------------------------------
    # SLIDE 6: Architecture Evolution (3-Layer Stack)
    # ---------------------------------------------------------
    s6 = prs.slides.add_slide(blank)
    add_header(s6, "05 / 架构演进", "跨代保值的资产分层：SKILL.md 正在变成“编译产物”", 6)

    add_text(
        s6, 0.65, 1.45, 12.0, 0.5,
        "不同模型家族偏好的提示词长度和措辞各异，手写一份 SKILL.md 很难长期通吃。Uber 正转向“规格驱动编译”架构：",
        size=14, color=SLATE_600
    )

    layers = [
        ("顶层 · 意图规格文件 spec.md", "跨代保值资产", BLUE, BLUE_SOFT,
         "只固定记录业务意图与边界：要达到什么目标、输出什么结果、哪些工具动作必须做或禁止做，以及适配哪些智能体和模型。"),
        ("中层 · SKILL.md 与测试集", "当期模型编译产物", AMBER, AMBER_SOFT,
         "由内部工具从 spec.md 编译生成，并按不同模型家族分别编译不同版本。底层模型或框架升级时，随时重写、随时重新编译、随时丢弃。"),
        ("底层 · 通用脚本包与工具网关", "确定性执行底座", EMERALD, EMERALD_SOFT,
         "承担高确定性的查询、写入与格式转换；通过命令行调用网关，大体积数据落本地文件，把上下文留给推理。"),
    ]
    for idx, (ltitle, lbadge, lcolor, lbg, ldesc) in enumerate(layers):
        ly = 2.15 + idx * 1.58
        add_rect(s6, 0.65, ly, 12.03, 1.38, WHITE, border_color=lcolor)
        add_rect(s6, 0.65, ly, 3.6, 1.38, lbg, rounded=False)
        add_text(s6, 0.85, ly + 0.25, 3.2, 0.4, ltitle, size=15, bold=True, color=lcolor)
        add_text(s6, 0.85, ly + 0.72, 3.2, 0.35, f"[ {lbadge} ]", size=12.5, bold=True, color=NAVY)
        add_text(s6, 4.5, ly + 0.22, 7.9, 0.95, ldesc, size=13.5, color=SLATE_800, valign=MSO_ANCHOR.MIDDLE)

    # ---------------------------------------------------------
    # SLIDE 7: Practical Takeaways for Small Teams
    # ---------------------------------------------------------
    s7 = prs.slides.add_slide(blank)
    add_header(s7, "06 / 个人与中小团队落地指南", "不抄大厂的“组织税”，直接拿走这两个低成本习惯", 7)

    add_rect(s7, 0.65, 1.48, 12.03, 0.92, AMBER_SOFT, border_color=AMBER)
    add_text(
        s7, 0.85, 1.56, 11.6, 0.76,
        "先避坑：别盲目照搬 Uber 的三级治理、aifx 六层配置合并（仍常驻 100 个技能耗 1 万 token）与 12 项遥测看板。\n几人到几十人的团队，只需一个共享仓库 + 每人一份自己要加载的索引清单。",
        size=13.5, bold=False, color=NAVY, valign=MSO_ANCHOR.MIDDLE
    )

    # Two actionable columns
    add_rect(s7, 0.65, 2.65, 5.85, 4.15, WHITE, border_color=BORDER)
    add_rect(s7, 0.65, 2.65, 5.85, 0.55, BLUE, rounded=False)
    add_text(s7, 0.85, 2.74, 5.45, 0.38, "习惯一：极简摩擦日志（防环境腐烂）", size=15.5, bold=True, color=WHITE)
    add_bullets(s7, 0.85, 3.4, 5.45, 3.2, [
        ("全局规则加一条指令：", "智能体遇到脚本参数报错、文档与实际行为不符，或绕路超过 3 步才跑通某个工具时，自动追加写入本地摩擦日志。"),
        ("记录三要素：", "试了什么、报了什么错、最终怎么绕过去的。"),
        ("每周 10 分钟复盘：", "不需要工单系统，每周翻一遍就能发现平时糊弄过去、下次必踩的暗坑。"),
    ], size=13.5, space_after=12)

    add_rect(s7, 6.83, 2.65, 5.85, 4.15, WHITE, border_color=BORDER)
    add_rect(s7, 6.83, 2.65, 5.85, 0.55, EMERALD, rounded=False)
    add_text(s7, 7.03, 2.74, 5.45, 0.38, "习惯二：三层拆解 + 定期减法（防模型折旧）", size=15.5, bold=True, color=WHITE)
    add_bullets(s7, 7.03, 3.4, 5.45, 3.2, [
        ("写技能先拆三层：", "确定性动作写进脚本；成功标准/输出格式/禁区写最前；针对当前模型弱点的步骤单独放一块。"),
        ("模型升级必做减法：", "挑最常用的 5–10 个技能，用真实任务跑“带技能 vs 不带技能”对照，或删掉一半步骤字数再测。"),
        ("去留判断标准：", "补内部权限/私有接口/确定性脚本的留着加固；防旧模型犯傻的啰嗦步骤没拉开差距就果断删。"),
    ], size=13.5, space_after=12)

    # ---------------------------------------------------------
    # SLIDE 8: Unsolved Challenges & Action Plan
    # ---------------------------------------------------------
    s8 = prs.slides.add_slide(blank)
    add_header(s8, "07 / 边界与行动", "尚未解决的行业难题与立即可执行的 3 步闭环", 8)

    add_text(s8, 0.65, 1.48, 12.0, 0.35, "Uber 坦承仍未解完的两道题", size=15.5, bold=True, color=NAVY)
    unsolved = [
        ("低频、高影响工作流的评测难题", "执行频率低但后果严重、且难以客观判断对错的任务，至今很难建立自动化评测集。"),
        ("数千技能并存时的精准分发", "当共享库膨胀到数千个技能后，如何在不撑爆上下文的前提下精准路由给对应任务，仍在摸索。"),
    ]
    for i, (ut, ud) in enumerate(unsolved):
        ux = 0.65 + i * 6.15
        add_rect(s8, ux, 1.92, 5.88, 1.55, WHITE, border_color=BORDER)
        add_text(s8, ux + 0.2, 2.08, 5.48, 0.35, ut, size=14, bold=True, color=AMBER)
        add_text(s8, ux + 0.2, 2.5, 5.48, 0.85, ud, size=13, color=SLATE_800)

    add_text(s8, 0.65, 3.75, 12.0, 0.35, "今天就立起来的两个小闭环 + 一个工程习惯", size=15.5, bold=True, color=NAVY)
    actions = [
        ("01  会坏要自报", "在全局 AGENTS/Rules 中加入本地摩擦日志规则，让 Agent 遇错自动留痕。"),
        ("02  数据换代码", "将高频大体积查询从预载 MCP 迁回 CLI 脚本，结果落盘按需读取。"),
        ("03  过时就退场", "下次主力模型升级时，对 Top 5–10 常用技能做“减法消融测试”，无增益即退休。"),
    ]
    for i, (at, ad) in enumerate(actions):
        ax = 0.65 + i * 4.1
        add_rect(s8, ax, 4.2, 3.83, 2.45, NAVY)
        add_text(s8, ax + 0.22, 4.42, 3.39, 0.42, at, size=16, bold=True, color=EMERALD)
        add_text(s8, ax + 0.22, 4.98, 3.39, 1.45, ad, size=13.5, color=WHITE)

    prs.save(str(output_path))
    print(f"Saved presentation to {output_path}")


if __name__ == "__main__":
    out = Path(__file__).parent / "uber_agent_skills_rot_depreciation.pptx"
    build_deck(out)
