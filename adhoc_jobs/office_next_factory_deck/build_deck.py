"""Generate a clean 16:9 PowerPoint deck summarizing and analyzing 'Office Is the Next Factory'."""

from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

# Palette
BG_DARK = RGBColor(0x0F, 0x17, 0x2A)       # Deep Slate Navy
BG_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)      # Crisp Off-White
CARD_BG = RGBColor(0xFF, 0xFF, 0xFF)       # Pure White
BORDER_COLOR = RGBColor(0xCB, 0xD5, 0xE1)  # Soft Gray Border
TEXT_DARK = RGBColor(0x0F, 0x17, 0x2A)     # Primary Ink
TEXT_MUTED = RGBColor(0x47, 0x55, 0x69)    # Secondary Slate
TEXT_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)    # Light Ink
ACCENT_BLUE = RGBColor(0x02, 0x84, 0xC7)   # Primary Accent
ACCENT_SKY = RGBColor(0x38, 0xBD, 0xF8)    # Bright Sky (for dark bg)
ACCENT_TEAL = RGBColor(0x0D, 0x94, 0x88)   # Positive / Insight
ACCENT_AMBER = RGBColor(0xD9, 0x77, 0x06)  # Caution / Gap
ACCENT_ROSE = RGBColor(0xE1, 0x1D, 0x48)   # Highlight / Risk
SOFT_BLUE_BG = RGBColor(0xE0, 0xF2, 0xFE)
SOFT_TEAL_BG = RGBColor(0xCC, 0xFB, 0xF1)
SOFT_AMBER_BG = RGBColor(0xFE, 0xF3, 0xC7)

FONT_NAME = "Microsoft YaHei"
TOTAL_SLIDES = 8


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
    p.line_spacing = 1.25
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
    add_rect(slide, Inches(0), Inches(0), Inches(13.333), Inches(0.08), ACCENT_BLUE)
    add_textbox(
        slide, Inches(0.7), Inches(0.32), Inches(6), Inches(0.3),
        text=section_tag, font_size=12, bold=True, color=ACCENT_BLUE
    )
    add_textbox(
        slide, Inches(0.7), Inches(0.62), Inches(11.8), Inches(0.55),
        text=title, font_size=25, bold=True, color=TEXT_DARK
    )
    add_rect(slide, Inches(0.7), Inches(1.22), Inches(11.933), Inches(0.02), BORDER_COLOR)
    add_textbox(
        slide, Inches(0.7), Inches(7.05), Inches(9), Inches(0.3),
        text="《写字楼是下一个工厂：AI拿走的，是人最薄的那层智能》分析与小结",
        font_size=10, color=TEXT_MUTED
    )
    add_textbox(
        slide, Inches(11.5), Inches(7.05), Inches(1.133), Inches(0.3),
        text=f"{slide_num} / {TOTAL_SLIDES}", font_size=10, bold=True, color=TEXT_MUTED, align=PP_ALIGN.RIGHT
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
    add_rect(s1, Inches(0.8), Inches(1.55), Inches(1.1), Inches(0.08), ACCENT_SKY)
    add_textbox(
        s1, Inches(0.8), Inches(1.85), Inches(11.5), Inches(1.6),
        text="写字楼是下一个工厂：\nAI 拿走的，是人最薄的那层智能",
        font_size=40, bold=True, color=TEXT_LIGHT
    )
    add_textbox(
        s1, Inches(0.8), Inches(3.85), Inches(11.2), Inches(0.9),
        text="Superlinear Academy 文章深度拆解、批判性审视与行动小结\n回应冯骥《后AI时代最重要的问题》",
        font_size=20, color=ACCENT_SKY
    )
    add_rect(s1, Inches(0.8), Inches(5.85), Inches(11.7), Inches(0.02), RGBColor(0x33, 0x41, 0x55))
    add_textbox(
        s1, Inches(0.8), Inches(6.05), Inches(11.7), Inches(0.45),
        text="原文链接：superlinear.academy/c/ai-resources/office-next-factory   |   整理日期：2026-11-30",
        font_size=13, color=RGBColor(0x94, 0xA3, 0xB8)
    )

    # ---------------------------------------------------------
    # Slide 2: 核心结论 (BLUF)
    # ---------------------------------------------------------
    s2 = prs.slides.add_slide(blank)
    add_header(s2, "01 / 核心结论 (BLUF)", "写字楼不是高地，真正的风险是这一代的恩格斯停顿", 2)

    add_rect(s2, Inches(0.7), Inches(1.48), Inches(11.933), Inches(1.38), SOFT_BLUE_BG, ACCENT_BLUE, rounded=True)
    add_textbox(
        s2, Inches(0.95), Inches(1.6), Inches(11.4), Inches(1.15),
        text="核心判断：文章将「AI 取代白领」从恐慌叙事重构为「文字智能的祛魅」。写字楼只是跨国企业时代短暂的信息中转站；AI 拿走的是最容易被考试和 KPI 打分的那薄薄一层智能。未来不必悲观，但这一代人必须跨过产出爆发与工资停滞并存的「恩格斯停顿」。",
        font_size=15.5, bold=True, color=TEXT_DARK, valign=MSO_ANCHOR.MIDDLE
    )

    add_rect(s2, Inches(0.7), Inches(3.15), Inches(5.75), Inches(3.6), CARD_BG, BORDER_COLOR, rounded=True)
    add_rect(s2, Inches(0.7), Inches(3.15), Inches(5.75), Inches(0.08), ACCENT_TEAL)
    add_textbox(s2, Inches(0.95), Inches(3.38), Inches(5.2), Inches(0.4), text="文章最锋利的洞察", font_size=19, bold=True, color=ACCENT_TEAL)
    add_bullets(s2, Inches(0.95), Inches(3.9), Inches(5.2), Inches(2.6), [
        ("可打分性制造幻觉", "社会把文字智能当成全部，只因学校和公司只能给写得下来的东西打分。"),
        ("水面在动态上升", "任何经验一旦被写下来、录下来，就会成为下一代模型的训练数据。"),
        ("拒绝 UBI 幻觉", "用历史说明宏观产出增长不等于个体福祉，不能坐等再分配兜底。"),
    ], font_size=14.5, space_after=12)

    add_rect(s2, Inches(6.88), Inches(3.15), Inches(5.75), Inches(3.6), CARD_BG, BORDER_COLOR, rounded=True)
    add_rect(s2, Inches(6.88), Inches(3.15), Inches(5.75), Inches(0.08), ACCENT_AMBER)
    add_textbox(s2, Inches(7.13), Inches(3.38), Inches(5.2), Inches(0.4), text="值得追问的逻辑盲区", font_size=19, bold=True, color=ACCENT_AMBER)
    add_bullets(s2, Inches(7.13), Inches(3.9), Inches(5.2), Inches(2.6), [
        ("消费购买力悖论", "智力劳动价格趋零时，谁来为未来看好的「心力劳动」付费？"),
        ("新教育如何规模化", "若核心能力全在水面下，如何避免教育退回高成本的传统师徒制？"),
        ("转场幸存者偏差", "高管转创业/销售依赖资源缓冲，普通白领缺少低风险过渡抓手。"),
    ], font_size=14.5, space_after=12)

    # ---------------------------------------------------------
    # Slide 3: 历史坐标与技术底座
    # ---------------------------------------------------------
    s3 = prs.slides.add_slide(blank)
    add_header(s3, "02 / 历史与技术坐标", "白领不到百年历史，AI 将智力分发边际成本降为零", 3)

    # Top timeline cards
    stages = [
        ("过去一万年", "农业社会 · 农民", "以体力顺应自然节律，绝大多数人口从事粮食生产。", TEXT_MUTED),
        ("两百年前起", "工业社会 · 工人", "人从农田搬进车间，成为标准化流水线上的节点。", ACCENT_BLUE),
        ("不到一百年", "大型企业 · 白领", "跨州跨国协作催生信息中转需求：收集、整理、分发。", ACCENT_TEAL),
        ("AI 时代", "后写字楼时代", "信息中转与文本处理由 AI 接管，写字楼成为下一个工厂。", ACCENT_AMBER),
    ]
    cw = Inches(2.8)
    gap = Inches(0.244)
    for i, (era, role, desc, col) in enumerate(stages):
        x = Inches(0.7) + i * (cw + gap)
        add_rect(s3, x, Inches(1.55), cw, Inches(2.25), CARD_BG, BORDER_COLOR, rounded=True)
        add_rect(s3, x, Inches(1.55), cw, Inches(0.08), col)
        add_textbox(s3, x + Inches(0.2), Inches(1.78), cw - Inches(0.4), Inches(0.32), text=era, font_size=13, bold=True, color=col)
        add_textbox(s3, x + Inches(0.2), Inches(2.12), cw - Inches(0.4), Inches(0.4), text=role, font_size=17, bold=True, color=TEXT_DARK)
        add_textbox(s3, x + Inches(0.2), Inches(2.6), cw - Inches(0.4), Inches(1.0), text=desc, font_size=13, color=TEXT_MUTED)

    # Bottom technical certainty box
    add_rect(s3, Inches(0.7), Inches(4.15), Inches(11.933), Inches(2.6), CARD_BG, BORDER_COLOR, rounded=True)
    add_rect(s3, Inches(0.7), Inches(4.15), Inches(0.1), Inches(2.6), ACCENT_BLUE)
    add_textbox(s3, Inches(1.0), Inches(4.32), Inches(11.3), Inches(0.4), text="三次边际成本归零跃迁（从 2019 GPT-2 起已成定局）", font_size=18, bold=True, color=TEXT_DARK)
    add_bullets(s3, Inches(1.0), Inches(4.82), Inches(11.3), Inches(1.8), [
        ("软件时代", "让工具分发的边际成本降为零。"),
        ("互联网时代", "让信息与内容分发的边际成本降为零。"),
        ("大模型时代（Altman 2021 / 作者 2023）", "让智力分发的边际成本降为零；只要能放进数字世界、能被语言描述的任务，AI 均可直接生成。"),
    ], font_size=14.5, space_after=10)

    # ---------------------------------------------------------
    # Slide 4: 脑科学视角与可打分性错觉
    # ---------------------------------------------------------
    s4 = prs.slides.add_slide(blank)
    add_header(s4, "03 / 能力边界", "为什么被拿走的，只是人身上最薄的那层「文字智能」", 4)

    # Left: Brain science metrics
    add_rect(s4, Inches(0.7), Inches(1.55), Inches(5.75), Inches(5.2), CARD_BG, BORDER_COLOR, rounded=True)
    add_rect(s4, Inches(0.7), Inches(1.55), Inches(5.75), Inches(0.08), ACCENT_BLUE)
    add_textbox(s4, Inches(0.95), Inches(1.8), Inches(5.2), Inches(0.4), text="脑科学与演化尺度（引述清华刘嘉教授）", font_size=18, bold=True, color=ACCENT_BLUE)

    metrics = [
        ("700 亿 / 860 亿", "人脑神经元近八成在小脑，负责运动与无需思考的生存本能；推理与语言仅占大脑皮层一小部分。"),
        ("6,000 年 vs 38 亿年", "人类拥有书写文字仅六千年，会说话最多八十万年，而生命为生存已演化三十八亿年。"),
        ("反直觉的机器优势", "352×768 心算被视为聪明，计算器一秒解决；咖啡拉花人类两天学会，最先进的灵巧手仍做不到。"),
    ]
    for idx, (stat, detail) in enumerate(metrics):
        y = Inches(2.38) + idx * Inches(1.42)
        add_rect(s4, Inches(0.95), y, Inches(5.25), Inches(1.22), SOFT_BLUE_BG, None, rounded=True)
        add_textbox(s4, Inches(1.15), y + Inches(0.1), Inches(4.85), Inches(0.35), text=stat, font_size=16, bold=True, color=ACCENT_BLUE)
        add_textbox(s4, Inches(1.15), y + Inches(0.46), Inches(4.85), Inches(0.7), text=detail, font_size=13, color=TEXT_DARK)

    # Right: Scoring illusion
    add_rect(s4, Inches(6.88), Inches(1.55), Inches(5.75), Inches(5.2), CARD_BG, BORDER_COLOR, rounded=True)
    add_rect(s4, Inches(6.88), Inches(1.55), Inches(5.75), Inches(0.08), ACCENT_ROSE)
    add_textbox(s4, Inches(7.13), Inches(1.8), Inches(5.2), Inches(0.4), text="「文字智能」被高估的制度原因", font_size=18, bold=True, color=ACCENT_ROSE)
    add_bullets(s4, Inches(7.13), Inches(2.4), Inches(5.2), Inches(4.1), [
        ("考卷与学历的筛选逻辑", "学校和公司只能度量写得下来的东西：试卷分数、学历标签、KPI 文档。"),
        ("评估工具绑架认知", "打分打得久了，社会误把「可被文本评估的部分」当成了一个人的全部价值。"),
        ("写字楼的本质动作", "读、写、算、汇报，全部运行在大模型最擅长吞吐的「文字智能」薄层之上。"),
        ("祛魅的真正含义", "AI 不是碾压了人类全部智能，而是让这一薄层变得廉价，迫使人直面水下能力。"),
    ], font_size=14.5, space_after=14)

    # ---------------------------------------------------------
    # Slide 5: 冰山模型与动态水面
    # ---------------------------------------------------------
    s5 = prs.slides.add_slide(blank)
    add_header(s5, "04 / 冰山模型", "AI 拿走水面上的文本，人的大头一直在水面下", 5)

    # Above water
    add_rect(s5, Inches(0.7), Inches(1.55), Inches(11.933), Inches(1.65), SOFT_AMBER_BG, ACCENT_AMBER, rounded=True)
    add_textbox(s5, Inches(0.95), Inches(1.7), Inches(11.4), Inches(0.38), text="水面之上：可文本化、可复制、正在被商品化（文字智能）", font_size=17, bold=True, color=ACCENT_AMBER)
    add_textbox(
        s5, Inches(0.95), Inches(2.15), Inches(11.4), Inches(0.85),
        text="▪ 提示词模板、工具操作教程、标准报告撰写、常规代码与信息摘要 —— 人人都抄得走。\n▪ 关键机制（动态水位线）：水面位置不是固定的！任何经验一旦被写下来、录下来，就进入水面，下一代模型就能直接学会。",
        font_size=14.5, color=TEXT_DARK
    )

    # Below water: 3 pillars
    pillars = [
        ("1. 躬行换来的判断力", "AI 可以听一万个专家说做 A 得 B，但不在真实世界动手实验，就无法从底层确认真假。绝知此事要躬行，是判断力的根基。", ACCENT_BLUE),
        ("2. 未被记录的人性理解", "文本知识里包含大量人性总结，但真正打动人的偏好、分寸与情绪共鸣，很大一部分从未被准确写进文字里。", ACCENT_TEAL),
        ("3. 技术/产品直觉与 Craft", "知道 AI 容易在哪里出错、知道什么值得做、一动手就知道结果好不好。脱离数字世界后，人依然拥有烤面包般的真实生活能力。", ACCENT_DARK := TEXT_DARK),
    ]
    pw = Inches(3.78)
    pgap = Inches(0.3)
    for i, (ptitle, pbody, pcol) in enumerate(pillars):
        x = Inches(0.7) + i * (pw + pgap)
        add_rect(s5, x, Inches(3.55), pw, Inches(3.2), CARD_BG, BORDER_COLOR, rounded=True)
        add_rect(s5, x, Inches(3.55), pw, Inches(0.1), pcol)
        add_textbox(s5, x + Inches(0.22), Inches(3.82), pw - Inches(0.44), Inches(0.42), text=ptitle, font_size=17, bold=True, color=pcol)
        add_textbox(s5, x + Inches(0.22), Inches(4.35), pw - Inches(0.44), Inches(2.2), text=pbody, font_size=14, color=TEXT_MUTED)

    # ---------------------------------------------------------
    # Slide 6: 代际分化
    # ---------------------------------------------------------
    s6 = prs.slides.add_slide(blank)
    add_header(s6, "05 / 代际分化", "下一代迎来第二次文艺复兴，难的是转场期的我们这一代", 6)

    # Left: Next gen
    add_rect(s6, Inches(0.7), Inches(1.55), Inches(5.75), Inches(5.2), CARD_BG, BORDER_COLOR, rounded=True)
    add_rect(s6, Inches(0.7), Inches(1.55), Inches(5.75), Inches(0.08), ACCENT_TEAL)
    add_textbox(s6, Inches(0.95), Inches(1.8), Inches(5.2), Inches(0.4), text="下一代：不进写字楼的新世界", font_size=19, bold=True, color=ACCENT_TEAL)
    add_bullets(s6, Inches(0.95), Inches(2.35), Inches(5.2), Inches(4.2), [
        ("新产业的诞生规律", "农业时代娱乐是贵族特权，工业时代才长出电影与报纸；AI 之后可能长出「心力劳动」（身心灵与体验）。"),
        ("GDP 与生存需求分离", "现代多数工作本就不是造桥或种粮，消失后不影响生存，只会重塑需求结构。"),
        ("第二次文艺复兴", "站在工业革命物质基础上，反抗流程化对人的异化，让人从「工具」回归「目的」。"),
        ("前提条件", "摆脱按第一次工业革命建造的学校体系，建立顺应天性与 Mastery 的新教育哲学。"),
    ], font_size=14, space_after=12)

    # Right: Current gen
    add_rect(s6, Inches(6.88), Inches(1.55), Inches(5.75), Inches(5.2), CARD_BG, BORDER_COLOR, rounded=True)
    add_rect(s6, Inches(6.88), Inches(1.55), Inches(5.75), Inches(0.08), ACCENT_ROSE)
    add_textbox(s6, Inches(7.13), Inches(1.8), Inches(5.2), Inches(0.4), text="这一代：跨越「恩格斯停顿」", font_size=19, bold=True, color=ACCENT_ROSE)
    add_bullets(s6, Inches(7.13), Inches(2.35), Inches(5.2), Inches(4.2), [
        ("历史警示（1780-1840）", "英国工业革命早期，工人产出增长约 46%，实际工资仅涨约 12%；手织工群体在技术替代中收入崩塌。"),
        ("专家的 Unlearn 困境", "经验里既有真能力，也裹挟着过去不得不接受、如今仍在自动执行的思维限制。"),
        ("作者的主动转场样本", "2023 年看清技术岗位将被替代后，从腾讯数据科学副总监转向创业、IC、销售并回美。"),
        ("社区的定位", "大洪水时教人游泳造船，文艺复兴时建城，提供共同转型的环境。"),
    ], font_size=14, space_after=12)

    # ---------------------------------------------------------
    # Slide 7: 对话冯骥 & 批判性审视
    # ---------------------------------------------------------
    s7 = prs.slides.add_slide(blank)
    add_header(s7, "06 / 观点交锋与盲区审视", "与冯骥《后AI时代最重要的问题》的异同及三个未解问题", 7)

    # Top comparison bar
    add_rect(s7, Inches(0.7), Inches(1.48), Inches(11.933), Inches(1.8), CARD_BG, BORDER_COLOR, rounded=True)
    add_rect(s7, Inches(0.7), Inches(1.48), Inches(11.933), Inches(0.08), ACCENT_BLUE)
    add_textbox(s7, Inches(0.95), Inches(1.66), Inches(11.4), Inches(0.35), text="与冯骥长文的核心共识与分歧", font_size=16, bold=True, color=ACCENT_BLUE)
    add_bullets(s7, Inches(0.95), Inches(2.05), Inches(11.4), Inches(1.15), [
        ("共识", "智力首次脱离人体、电费可直接购买智力；人对优绩主义祛魅，人应从生产工具重新成为生产目的。"),
        ("分歧", "冯骥感叹「迁徙的高地没了」并寄望财富按人头分红；本文认为写字楼本非高地，且等不来 UBI，不能坐着等。"),
    ], font_size=13.5, space_after=6)

    # Bottom 3 critiques
    critiques = [
        ("盲区 1：新消费的购买力闭环", "工业时代娱乐业繁荣的前提，是工人拿到工资并拥有闲暇。若处于恩格斯停顿期且否定坐等 UBI，大众拿什么为「心力劳动」付费？"),
        ("盲区 2：水下能力的规模化传递", "现有学校靠文本打分降低筛选成本。若核心竞争力全在「写不下来」的直觉与手艺，新教育如何避免退回低效率的师徒制？"),
        ("盲区 3：个人转场的资源门槛", "从大厂高管转往创业、IC 与销售，需要较高的财务缓冲与跨界资本。对容错率低的普通白领，文章缺少可落地的过渡路径。"),
    ]
    for i, (ct, cb) in enumerate(critiques):
        x = Inches(0.7) + i * (pw + pgap)
        add_rect(s7, x, Inches(3.55), pw, Inches(3.2), SOFT_AMBER_BG, ACCENT_AMBER, rounded=True)
        add_textbox(s7, x + Inches(0.22), Inches(3.75), pw - Inches(0.44), Inches(0.45), text=ct, font_size=16, bold=True, color=ACCENT_AMBER)
        add_textbox(s7, x + Inches(0.22), Inches(4.32), pw - Inches(0.44), Inches(2.2), text=cb, font_size=13.5, color=TEXT_DARK)

    # ---------------------------------------------------------
    # Slide 8: 小结与行动启示
    # ---------------------------------------------------------
    s8 = prs.slides.add_slide(blank)
    add_header(s8, "07 / 小结与行动启示", "放弃文本护城河幻觉，在真实反馈中重建不可替代性", 8)

    add_rect(s8, Inches(0.7), Inches(1.52), Inches(11.933), Inches(1.45), BG_DARK, None, rounded=True)
    add_textbox(
        s8, Inches(1.0), Inches(1.68), Inches(11.3), Inches(1.15),
        text="一句话小结：写字楼不是人类智能的终点站，而是不到百年的信息中介站。AI 拿走的是能被写下来打分的「文字智能」；人真正的价值藏在躬行判断、人性理解与手艺之中。跨过这一代的恩格斯停顿，靠的不是等待再分配，而是主动 unlearn 并向真实世界迁移。",
        font_size=15.5, bold=True, color=TEXT_LIGHT, valign=MSO_ANCHOR.MIDDLE
    )

    actions = [
        ("动作一：停止押注静态文本能力", "不要把护城河建在 Prompt 话术、信息整理或标准文档输出上。只要能被写下来的套路，下一代模型都会原生自带。", ACCENT_BLUE),
        ("动作二：积攒水下资产与真实反馈", "多做必须在物理世界或真实人际中验证的「实验」。把重心移向问题定义、产品/技术直觉、品味与跨界整合。", ACCENT_TEAL),
        ("动作三：有意识地进行职业 Unlearn", "识别自己经验中「过去有效、现在只是自动执行」的惯性限制，小步试错切换生态位，不把希望寄托在外部兜底。", ACCENT_AMBER),
    ]
    for i, (at, ab, acol) in enumerate(actions):
        x = Inches(0.7) + i * (pw + pgap)
        add_rect(s8, x, Inches(3.32), pw, Inches(3.4), CARD_BG, BORDER_COLOR, rounded=True)
        add_rect(s8, x, Inches(3.32), pw, Inches(0.1), acol)
        add_textbox(s8, x + Inches(0.22), Inches(3.6), pw - Inches(0.44), Inches(0.48), text=at, font_size=16.5, bold=True, color=acol)
        add_textbox(s8, x + Inches(0.22), Inches(4.2), pw - Inches(0.44), Inches(2.3), text=ab, font_size=14, color=TEXT_MUTED)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))
    print(f"Saved presentation to {output_path}")


if __name__ == "__main__":
    out = Path(r"D:\context-infrastructure\adhoc_jobs\office_next_factory_deck\office_next_factory_deck.pptx")
    build_presentation(out)
