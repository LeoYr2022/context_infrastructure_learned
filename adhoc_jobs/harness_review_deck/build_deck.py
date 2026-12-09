"""Generate a clean 16:9 PowerPoint deck for the Harness Engineering review."""

from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

# Palette
BG_DARK = RGBColor(0x0F, 0x17, 0x2A)      # Deep Slate Navy
BG_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)     # Crisp Off-White
CARD_BG = RGBColor(0xFF, 0xFF, 0xFF)      # Pure White
BORDER_COLOR = RGBColor(0xCB, 0xD5, 0xE1) # Soft Gray Border
TEXT_DARK = RGBColor(0x0F, 0x17, 0x2A)    # Primary Ink
TEXT_MUTED = RGBColor(0x47, 0x55, 0x69)   # Secondary Slate
TEXT_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)   # Light Ink
ACCENT_BLUE = RGBColor(0x02, 0x84, 0xC7)  # Primary Accent
ACCENT_SKY = RGBColor(0x38, 0xBD, 0xF8)   # Bright Sky (for dark bg)
ACCENT_TEAL = RGBColor(0x0D, 0x94, 0x88)  # Positive / Action
ACCENT_AMBER = RGBColor(0xD9, 0x77, 0x06) # Gap / Caution
SOFT_BLUE_BG = RGBColor(0xE0, 0xF2, 0xFE)
SOFT_TEAL_BG = RGBColor(0xCC, 0xFB, 0xF1)
SOFT_AMBER_BG = RGBColor(0xFE, 0xF3, 0xC7)

FONT_NAME = "Microsoft YaHei"


def set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, left, top, width, height, fill_color, border_color=None, rounded=False):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if border_color:
        shape.line.color.rgb = border_color
        shape.line.width = Pt(1)
    else:
        shape.line.fill.background()
    if rounded and shape.adjustments:
        shape.adjustments[0] = 0.04
    return shape


def add_textbox(
    slide,
    left,
    top,
    width,
    height,
    text="",
    font_size=16,
    bold=False,
    color=TEXT_DARK,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
):
    tb = slide.shapes.add_textbox(left, top, width, height)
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
    run.font.name = FONT_NAME
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def add_bullets(slide, left, top, width, height, items, font_size=14, color=TEXT_DARK, space_after=10):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.25
        if lead:
            r1 = p.add_run()
            r1.text = f"▪ {lead}："
            r1.font.name = FONT_NAME
            r1.font.size = Pt(font_size)
            r1.font.bold = True
            r1.font.color.rgb = color
        r2 = p.add_run()
        r2.text = body if lead else f"▪ {body}"
        r2.font.name = FONT_NAME
        r2.font.size = Pt(font_size)
        r2.font.color.rgb = TEXT_MUTED if lead else color
    return tb


def add_header(slide, section_tag, title, slide_num):
    set_bg(slide, BG_LIGHT)
    # Top accent bar
    add_rect(slide, Inches(0), Inches(0), Inches(13.333), Inches(0.08), ACCENT_BLUE)
    # Section tag
    add_textbox(
        slide, Inches(0.7), Inches(0.32), Inches(6), Inches(0.3),
        text=section_tag, font_size=12, bold=True, color=ACCENT_BLUE
    )
    # Slide title
    add_textbox(
        slide, Inches(0.7), Inches(0.62), Inches(11.5), Inches(0.55),
        text=title, font_size=26, bold=True, color=TEXT_DARK
    )
    # Divider line
    add_rect(slide, Inches(0.7), Inches(1.22), Inches(11.933), Inches(0.02), BORDER_COLOR)
    # Footer
    add_textbox(
        slide, Inches(0.7), Inches(7.05), Inches(8), Inches(0.3),
        text="《Harness Engineering 在讨论什么：三个 Scaling 维度的统一框架》点评与落地建议",
        font_size=10, color=TEXT_MUTED
    )
    add_textbox(
        slide, Inches(11.5), Inches(7.05), Inches(1.133), Inches(0.3),
        text=f"{slide_num} / 8", font_size=10, bold=True, color=TEXT_MUTED, align=PP_ALIGN.RIGHT
    )


def build_presentation(output_path: Path) -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # ---------------------------------------------------------
    # Slide 1: Cover
    # ---------------------------------------------------------
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, BG_DARK)
    add_rect(s1, Inches(0.8), Inches(1.6), Inches(1.1), Inches(0.08), ACCENT_SKY)
    add_textbox(
        s1, Inches(0.8), Inches(1.9), Inches(11.5), Inches(1.5),
        text="Harness Engineering 统一框架：\n文章分析与工程指导意见",
        font_size=40, bold=True, color=TEXT_LIGHT
    )
    add_textbox(
        s1, Inches(0.8), Inches(3.85), Inches(11.2), Inches(0.9),
        text="评《Harness Engineering 在讨论什么：三个 Scaling 维度的统一框架》\n框架亮点、逻辑缺口、行文微调与三步落地路径",
        font_size=20, color=ACCENT_SKY
    )
    add_rect(s1, Inches(0.8), Inches(5.85), Inches(11.7), Inches(0.02), RGBColor(0x33, 0x41, 0x55))
    add_textbox(
        s1, Inches(0.8), Inches(6.05), Inches(11.7), Inches(0.45),
        text="原文来源：yage.ai (2026-03-30)   |   分析日期：2026-11-29",
        font_size=13, color=RGBColor(0x94, 0xA3, 0xB8)
    )

    # ---------------------------------------------------------
    # Slide 2: 核心结论 (BLUF)
    # ---------------------------------------------------------
    s2 = prs.slides.add_slide(blank)
    add_header(s2, "01 / 核心结论", "概念拆解精准，但缺少经济账与落地收口", 2)

    # Top hero box
    add_rect(s2, Inches(0.7), Inches(1.5), Inches(11.933), Inches(1.35), SOFT_BLUE_BG, ACCENT_BLUE, rounded=True)
    add_textbox(
        s2, Inches(0.95), Inches(1.65), Inches(11.4), Inches(1.05),
        text="核心判断：文章将业界混为一谈的 Harness Engineering 拆成时间、空间、交互三个正交的 Scaling 维度，并提炼出四条共同地基，成功过滤了停留在「AI 虚拟团队」的二手噪音。但它目前更像一张概念地图，在算力/人工 ROI 边界、架构冲突解法与实操第一步上仍需补齐。",
        font_size=16, bold=True, color=TEXT_DARK, valign=MSO_ANCHOR.MIDDLE
    )

    # Left card: 最大价值
    add_rect(s2, Inches(0.7), Inches(3.15), Inches(5.75), Inches(3.6), CARD_BG, BORDER_COLOR, rounded=True)
    add_rect(s2, Inches(0.7), Inches(3.15), Inches(5.75), Inches(0.08), ACCENT_TEAL)
    add_textbox(s2, Inches(0.95), Inches(3.38), Inches(5.2), Inches(0.4), text="最大亮点", font_size=19, bold=True, color=ACCENT_TEAL)
    add_bullets(s2, Inches(0.95), Inches(3.9), Inches(5.2), Inches(2.6), [
        ("坐标系对齐", "把 OpenAI、Cursor、Anthropic 放进同一框架，厘清各自回答的不同工程问题。"),
        ("组件生命周期视角", "指出 Harness 是针对模型短板的临时脚手架，随模型升级应主动做减法。"),
        ("过滤二手噪音", "明确区分工程层面的工作机制与传统 multi-agent 角色扮演。"),
    ], font_size=14.5, space_after=12)

    # Right card: 关键短板
    add_rect(s2, Inches(6.88), Inches(3.15), Inches(5.75), Inches(3.6), CARD_BG, BORDER_COLOR, rounded=True)
    add_rect(s2, Inches(6.88), Inches(3.15), Inches(5.75), Inches(0.08), ACCENT_AMBER)
    add_textbox(s2, Inches(7.13), Inches(3.38), Inches(5.2), Inches(0.4), text="主要短板", font_size=19, bold=True, color=ACCENT_AMBER)
    add_bullets(s2, Inches(7.13), Inches(3.9), Inches(5.2), Inches(2.6), [
        ("缺少成本与 ROI 分析", "未对比三个维度的验证成本、失败恢复成本与团队规模适配度。"),
        ("架构互斥未解", "时间维度的硬门禁与空间维度的容错吞吐如何共存，停留在「尚无定论」。"),
        ("结尾发散与缺实操", "第 5 节并列过多概念，且缺少给普通团队的明天第一步切入指南。"),
    ], font_size=14.5, space_after=12)

    # ---------------------------------------------------------
    # Slide 3: 原文核心框架概览
    # ---------------------------------------------------------
    s3 = prs.slides.add_slide(blank)
    add_header(s3, "02 / 原文框架", "四条共识地基之上，三家分别解了一个 Scaling 维度", 3)

    # Foundation strip
    add_rect(s3, Inches(0.7), Inches(1.45), Inches(11.933), Inches(1.15), CARD_BG, BORDER_COLOR, rounded=True)
    add_textbox(s3, Inches(0.95), Inches(1.55), Inches(11.4), Inches(0.32), text="共同地基（四条无争议共识）", font_size=14, bold=True, color=ACCENT_BLUE)
    add_textbox(
        s3, Inches(0.95), Inches(1.92), Inches(11.4), Inches(0.55),
        text="1. 人类工作从写代码转向设计环境   |   2. 知识必须版本化并存在于 repo 中   |   3. 可执行约束比模糊指令有效   |   4. 纠错比等待便宜（拒绝完美主义阻塞）",
        font_size=13.5, bold=False, color=TEXT_DARK
    )

    dims = [
        (
            "时间 Scalability", "Anthropic · 运行时纠偏", ACCENT_BLUE,
            [
                ("核心难题", "长程运行出现方向漂移与自评失真。"),
                ("关键架构", "Planner + Generator + 独立 Evaluator（Playwright 实测）。"),
                ("方法论价值", "随 Sonnet 4.5 → Opus 4.6 演进，逐步淘汰多余脚手架（context reset / sprint 分解）。"),
            ]
        ),
        (
            "空间 Scalability", "Cursor · 协调架构", ACCENT_TEAL,
            [
                ("核心难题", "百级 Agent 并发如何实现线性吞吐扩展。"),
                ("关键架构", "递归 Planner-Worker + 独立 repo 副本无锁工作，信息严格向上流动。"),
                ("关键取舍", "砍掉集中式 Integrator 门禁，接受稳定错误率以换取 1000 commits/h 吞吐。"),
            ]
        ),
        (
            "交互 Scalability", "OpenAI / Symphony · 人类注意力", ACCENT_AMBER,
            [
                ("核心难题", "产出速度远超人类注意力时，如何低摩擦 steer 系统。"),
                ("关键架构", "Linear Ticket 驱动 Elixir 守护进程，自动拉起隔离会话并产出 Proof of Work。"),
                ("杠杆转移", "人类从纠偏单次产出转向持续迭代 Linter、观测栈与黄金原则。"),
            ]
        ),
    ]

    card_w = Inches(3.78)
    gap_w = Inches(0.3)
    for i, (t1, t2, bar_c, bullets) in enumerate(dims):
        x = Inches(0.7) + i * (card_w + gap_w)
        add_rect(s3, x, Inches(2.85), card_w, Inches(3.95), CARD_BG, BORDER_COLOR, rounded=True)
        add_rect(s3, x, Inches(2.85), card_w, Inches(0.1), bar_c)
        add_textbox(s3, x + Inches(0.22), Inches(3.08), card_w - Inches(0.44), Inches(0.4), text=t1, font_size=19, bold=True, color=TEXT_DARK)
        add_textbox(s3, x + Inches(0.22), Inches(3.48), card_w - Inches(0.44), Inches(0.32), text=t2, font_size=13, bold=True, color=bar_c)
        add_bullets(s3, x + Inches(0.22), Inches(3.95), card_w - Inches(0.44), Inches(2.7), bullets, font_size=13.5, space_after=10)

    # ---------------------------------------------------------
    # Slide 4: 逻辑缺口 1 — 成本与 ROI 视角
    # ---------------------------------------------------------
    s4 = prs.slides.add_slide(blank)
    add_header(s4, "03 / 深度点评 (1)", "缺少经济学视角：三个维度的成本曲线完全不同", 4)

    add_textbox(
        s4, Inches(0.7), Inches(1.42), Inches(11.9), Inches(0.55),
        text="原文只给了一组对比数据（Anthropic $124/4h vs $9/20min），但未将「验证成本」与「失败恢复成本」纳入三维框架的选型权衡：",
        font_size=15, color=TEXT_MUTED
    )

    cost_rows = [
        ("时间 Scaling", "持续 Token 换质量", "独立 Evaluator 与多轮对抗验证不断消耗推理预算，单任务成本成倍上升。", "核心路径、长链路功能交付；小团队可局部采用。"),
        ("空间 Scaling", "并发算力换协调", "放弃中央质检门禁，允许错误进入主干并由后续 Agent 修复，用算力冗余为错误率兜底。", "高并发探索、大型重构或实验性基础设施建设。"),
        ("交互 Scaling", "前期基建换复利", "需要重资产建设自定义 Linter、独立可观测性栈与调度守护进程，前期工程投入高。", "高频迭代团队，或单次运行已足够稳定的成熟项目。"),
    ]

    for i, (dim, mode, mech, fit) in enumerate(cost_rows):
        y = Inches(2.15) + i * Inches(1.52)
        add_rect(s4, Inches(0.7), y, Inches(11.933), Inches(1.32), CARD_BG, BORDER_COLOR, rounded=True)
        add_rect(s4, Inches(0.7), y, Inches(2.3), Inches(1.32), SOFT_BLUE_BG)
        add_textbox(s4, Inches(0.85), y + Inches(0.22), Inches(2.0), Inches(0.4), text=dim, font_size=17, bold=True, color=ACCENT_BLUE)
        add_textbox(s4, Inches(0.85), y + Inches(0.68), Inches(2.0), Inches(0.35), text=mode, font_size=13, bold=True, color=TEXT_DARK)

        add_textbox(s4, Inches(3.25), y + Inches(0.18), Inches(5.3), Inches(0.28), text="成本机制", font_size=12, bold=True, color=TEXT_MUTED)
        add_textbox(s4, Inches(3.25), y + Inches(0.48), Inches(5.3), Inches(0.75), text=mech, font_size=13.5, color=TEXT_DARK)

        add_textbox(s4, Inches(8.8), y + Inches(0.18), Inches(3.6), Inches(0.28), text="适用场景", font_size=12, bold=True, color=ACCENT_TEAL)
        add_textbox(s4, Inches(8.8), y + Inches(0.48), Inches(3.6), Inches(0.75), text=fit, font_size=13.5, color=TEXT_DARK)

    # ---------------------------------------------------------
    # Slide 5: 逻辑缺口 2 & 3 — 架构互斥与结尾发散
    # ---------------------------------------------------------
    s5 = prs.slides.add_slide(blank)
    add_header(s5, "04 / 深度点评 (2)", "时间与空间的架构张力未解，结尾收束略显发散", 5)

    # Left: Tension
    add_rect(s5, Inches(0.7), Inches(1.5), Inches(5.8), Inches(5.25), CARD_BG, BORDER_COLOR, rounded=True)
    add_rect(s5, Inches(0.7), Inches(1.5), Inches(5.8), Inches(0.1), ACCENT_AMBER)
    add_textbox(s5, Inches(0.95), Inches(1.78), Inches(5.3), Inches(0.45), text="缺口二：时间与空间的架构互斥性", font_size=19, bold=True, color=TEXT_DARK)
    add_bullets(s5, Inches(0.95), Inches(2.38), Inches(5.3), Inches(4.1), [
        ("现状", "文章只点出空间并行会放大漂移与自评失真，但对 Anthropic（严防死守）与 Cursor（容错收敛）的路线冲突止步于「尚无定论」。"),
        ("工程本质", "独立 Evaluator 需要状态隔离与串行卡点，与无锁高并发吞吐天然互斥。"),
        ("改进建议", "给出分层混合架构视角：在 Cursor 式并发分支中，仅对核心契约/关键路径施加 Anthropic 式独立验收，边缘模块保持容错后置修复。"),
    ], font_size=14, space_after=14)

    # Right: Ending
    add_rect(s5, Inches(6.83), Inches(1.5), Inches(5.8), Inches(5.25), CARD_BG, BORDER_COLOR, rounded=True)
    add_rect(s5, Inches(6.83), Inches(1.5), Inches(5.8), Inches(0.1), ACCENT_BLUE)
    add_textbox(s5, Inches(7.08), Inches(1.78), Inches(5.3), Inches(0.45), text="缺口三：第 5 节收尾结构发散", font_size=19, bold=True, color=TEXT_DARK)
    add_bullets(s5, Inches(7.08), Inches(2.38), Inches(5.3), Inches(4.1), [
        ("现状", "第 5 节同时塞入「甄别二手文章」「Context Infrastructure 互补」「Generative Kernel 边界」三个不同层面的话题，结尾偏像引流。"),
        ("结构问题", "Context 解决认知密度，Harness 解决执行协同，两者不是结尾才冒出的补充项。"),
        ("改进建议", "将 Context Infrastructure 前置并与四条地基对照；把 Generative Kernel 单独划为「何时不需要 Harness」的适用边界清单。"),
    ], font_size=14, space_after=14)

    # ---------------------------------------------------------
    # Slide 6: 表达与行文微调
    # ---------------------------------------------------------
    s6 = prs.slides.add_slide(blank)
    add_header(s6, "05 / 写作打磨", "信息密度高，去掉 AI 过渡句与冗余英文会更锐利", 6)

    add_rect(s6, Inches(0.7), Inches(1.55), Inches(5.8), Inches(5.1), CARD_BG, BORDER_COLOR, rounded=True)
    add_textbox(s6, Inches(0.95), Inches(1.8), Inches(5.3), Inches(0.45), text="1. 删掉过渡性元评论", font_size=19, bold=True, color=ACCENT_BLUE)
    add_bullets(s6, Inches(0.95), Inches(2.4), Inches(5.3), Inches(3.9), [
        ("典型痕迹", "「在展开三个维度之前，值得先看……」「回到开头的问题……」「还有一个容易被忽略的维度」「最后值得指出一个边界」。"),
        ("负面影响", "这类句首宣布动作的套话会暴露 AI 生成痕迹，拖慢长文节奏。"),
        ("修改动作", "直接删掉引导语，用结论句开段，让段落靠逻辑自然衔接。"),
    ], font_size=14, space_after=14)

    add_rect(s6, Inches(6.83), Inches(1.55), Inches(5.8), Inches(5.1), CARD_BG, BORDER_COLOR, rounded=True)
    add_textbox(s6, Inches(7.08), Inches(1.8), Inches(5.3), Inches(0.45), text="2. 收紧中英文混排", font_size=19, bold=True, color=ACCENT_TEAL)
    add_bullets(s6, Inches(7.08), Inches(2.4), Inches(5.3), Inches(3.9), [
        ("保留核心术语", "保留 Harness、Evaluator、Planner、Proof of Work 等无法精准直译的专有名词。"),
        ("替换为中文", "scalability → 扩展性；steer → 引导/调度；monolith → 单体架构；span → 链路追踪耗时。"),
        ("预期效果", "降低读者在双语切换上的认知摩擦，专业感来自判断深度而非英文词频。"),
    ], font_size=14, space_after=14)

    # ---------------------------------------------------------
    # Slide 7: 工程落地三步路径
    # ---------------------------------------------------------
    s7 = prs.slides.add_slide(blank)
    add_header(s7, "06 / 工程落地", "不建议一上来搭多 Agent 并发，按三步顺序投入产出比最高", 7)

    steps = [
        (
            "STEP 1", "先把环境变成可执行约束", "对应文章第 2 节", ACCENT_BLUE, SOFT_BLUE_BG,
            [
                ("知识入库", "把口头约定、群聊决策和架构规范全部写进 repo。"),
                ("机械化门禁", "用自定义 Linter 与自动化测试替代自然语言嘱咐。"),
                ("面向 Agent 报错", "把 lint/测试错误信息直接写成 Agent 可执行的修复指引。"),
            ]
        ),
        (
            "STEP 2", "解决单次运行的可靠性", "对应时间 Scaling", ACCENT_TEAL, SOFT_TEAL_BG,
            [
                ("生成与验收分离", "用独立 Review 进程或 Playwright 实测对抗模型自评失真。"),
                ("轻量先行", "不必一上来建复杂多角色框架，先确保单次长跑不漂移。"),
                ("定期做减法", "每次主力模型升级后逐一测试旧脚手架，淘汰冗余组件。"),
            ]
        ),
        (
            "STEP 3", "最后再上并发与异步调度", "对应空间与交互 Scaling", ACCENT_AMBER, SOFT_AMBER_BG,
            [
                ("前置条件", "单次无人干预通过率稳定后，再接入 Linear/Ticket 守护进程。"),
                ("仓库先解耦", "先把单体仓库拆成低耦合独立模块，减少编译与锁竞争。"),
                ("防人工救火", "避免在单点不可靠时盲目扩充并发，否则调度变救火。"),
            ]
        ),
    ]

    for i, (badge, title, sub, col, bg_c, bullets) in enumerate(steps):
        x = Inches(0.7) + i * Inches(4.08)
        w = Inches(3.78)
        add_rect(s7, x, Inches(1.55), w, Inches(5.2), CARD_BG, BORDER_COLOR, rounded=True)
        add_rect(s7, x + Inches(0.22), Inches(1.78), Inches(1.15), Inches(0.36), bg_c, rounded=True)
        add_textbox(s7, x + Inches(0.22), Inches(1.78), Inches(1.15), Inches(0.36), text=badge, font_size=12, bold=True, color=col, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_textbox(s7, x + Inches(0.22), Inches(2.28), w - Inches(0.44), Inches(0.45), text=title, font_size=18, bold=True, color=TEXT_DARK)
        add_textbox(s7, x + Inches(0.22), Inches(2.72), w - Inches(0.44), Inches(0.3), text=sub, font_size=12.5, bold=True, color=col)
        add_bullets(s7, x + Inches(0.22), Inches(3.2), w - Inches(0.44), Inches(3.3), bullets, font_size=13.5, space_after=12)

    # ---------------------------------------------------------
    # Slide 8: 延伸行动建议
    # ---------------------------------------------------------
    s8 = prs.slides.add_slide(blank)
    add_header(s8, "07 / 下一步", "两条可立即推进的延伸方向", 8)

    add_rect(s8, Inches(0.7), Inches(1.7), Inches(5.8), Inches(4.6), CARD_BG, BORDER_COLOR, rounded=True)
    add_rect(s8, Inches(0.7), Inches(1.7), Inches(5.8), Inches(0.1), ACCENT_BLUE)
    add_textbox(s8, Inches(0.95), Inches(2.0), Inches(5.3), Inches(0.45), text="方向 A：内容打磨与定稿发布", font_size=20, bold=True, color=ACCENT_BLUE)
    add_bullets(s8, Inches(0.95), Inches(2.65), Inches(5.3), Inches(3.4), [
        ("补齐第 4 节架构张力", "展开时间与空间维度的混合架构模式，给出明确的工程取舍标准。"),
        ("重排第 5 节收尾", "将 Context Infrastructure 前置对照，单列「何时不需要 Harness」边界清单。"),
        ("文风去噪", "清理过渡元评论与冗余英文术语，提升长文阅读流畅度。"),
    ], font_size=14.5, space_after=14)

    add_rect(s8, Inches(6.83), Inches(1.7), Inches(5.8), Inches(4.6), CARD_BG, BORDER_COLOR, rounded=True)
    add_rect(s8, Inches(6.83), Inches(1.7), Inches(5.8), Inches(0.1), ACCENT_TEAL)
    add_textbox(s8, Inches(7.08), Inches(2.0), Inches(5.3), Inches(0.45), text="方向 B：仓库内工程实践落地", font_size=20, bold=True, color=ACCENT_TEAL)
    add_bullets(s8, Inches(7.08), Inches(2.65), Inches(5.3), Inches(3.4), [
        ("盘点现有代码库", "识别最容易被 Agent 改坏的架构边界与隐含规范。"),
        ("构建第一批可执行约束", "编写带修复指引的 Linter / 校验脚本，替代纯文档约束。"),
        ("建立独立验收基线", "为关键任务接入独立 Review 或自动化测试，量化单次运行通过率。"),
    ], font_size=14.5, space_after=14)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))
    print(f"Saved presentation to: {output_path}")


if __name__ == "__main__":
    out = Path(r"D:\context-infrastructure\contexts\thought_review\harness_engineering_scalability_review.pptx")
    build_presentation(out)
