# -*- coding: utf-8 -*-
"""
Generate a PPTX deck from the WeChat article:
《DFT可测性设计方向，怎样才能成为大牛？》(全栈芯片工程师 / P老师)
Output: dft_testability_guide.pptx (16:9)
"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn

# ---------- palette ----------
NAVY = RGBColor(0x0F, 0x2A, 0x43)      # deep navy
ACCENT = RGBColor(0x0E, 0x7C, 0x86)    # teal
ACCENT2 = RGBColor(0xE8, 0x7D, 0x3E)   # orange highlight
DARK = RGBColor(0x22, 0x2B, 0x33)
GRAY = RGBColor(0x5A, 0x66, 0x70)
LIGHT_BG = RGBColor(0xF2, 0xF6, 0xF8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
TABLE_HDR = NAVY
TABLE_ALT = RGBColor(0xE9, 0xF1, 0xF4)

FONT = "Microsoft YaHei"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def set_run(run, text=None, size=18, bold=False, color=DARK, italic=False):
    if text is not None:
        run.text = text
    f = run.font
    f.size = Pt(size)
    f.bold = bold
    f.italic = italic
    f.color.rgb = color
    f.name = FONT
    # east asian font
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn('a:ea'))
    if ea is None:
        ea = rPr.makeelement(qn('a:ea'), {})
        rPr.append(ea)
    ea.set('typeface', FONT)


def add_rect(slide, x, y, w, h, fill, line=False):
    from pptx.enum.shapes import MSO_SHAPE
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if line:
        sh.line.color.rgb = fill
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False
    return sh


def add_text(slide, x, y, w, h, lines, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
             space_after=6):
    """lines: list of (text, size, bold, color) or list of lists of run tuples."""
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        runs = line if isinstance(line, list) else [line]
        for rt in runs:
            text, size, bold, color = rt
            set_run(p.add_run(), text, size, bold, color)
    return tb


def content_slide(title, subtitle=None):
    s = prs.slides.add_slide(BLANK)
    # top band
    add_rect(s, 0, 0, prs.slide_width, Inches(0.16), ACCENT)
    add_text(s, Inches(0.6), Inches(0.32), Inches(12.1), Inches(0.8),
             [(title, 28, True, NAVY)])
    if subtitle:
        add_text(s, Inches(0.62), Inches(0.98), Inches(12.0), Inches(0.4),
                 [(subtitle, 14, False, GRAY)])
    # footer
    add_text(s, Inches(0.6), Inches(7.05), Inches(12.1), Inches(0.35),
             [("DFT 可测性设计实战 · 整理自公众号「全栈芯片工程师」", 10, False, GRAY)])
    return s


def add_bullets(slide, x, y, w, h, items, size=15, gap=8, marker_color=ACCENT):
    """items: list of (head, body) or plain string."""
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    first = True
    for item in items:
        if isinstance(item, tuple):
            head, body = item
        else:
            head, body = item, None
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.space_after = Pt(gap)
        set_run(p.add_run(), "▸ ", size, True, marker_color)
        if body:
            set_run(p.add_run(), head, size, True, DARK)
            set_run(p.add_run(), body, size, False, DARK)
        else:
            set_run(p.add_run(), head, size, False, DARK)
    return tb


def add_table(slide, x, y, w, rows_data, col_widths=None, header_size=13,
              body_size=12, row_h=0.34):
    n_rows = len(rows_data)
    n_cols = len(rows_data[0])
    tbl_shape = slide.shapes.add_table(n_rows, n_cols, x, y, w,
                                       Inches(row_h * n_rows))
    tbl = tbl_shape.table
    if col_widths:
        total = sum(col_widths)
        for i, cw in enumerate(col_widths):
            tbl.columns[i].width = Emu(int(w * cw / total))
    for r, row in enumerate(rows_data):
        for c, val in enumerate(row):
            cell = tbl.cell(r, c)
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.02)
            cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            if r == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = TABLE_HDR
                set_run(p.add_run(), val, header_size, True, WHITE)
            else:
                cell.fill.solid()
                cell.fill.fore_color.rgb = WHITE if r % 2 else TABLE_ALT
                set_run(p.add_run(), val, body_size, c == 0, DARK)
    return tbl


def add_card(slide, x, y, w, h, title, body, accent=ACCENT, tsize=15, bsize=12.5):
    add_rect(slide, x, y, w, h, LIGHT_BG)
    add_rect(slide, x, y, Inches(0.07), h, accent)
    add_text(slide, x + Inches(0.2), y + Inches(0.12), w - Inches(0.35),
             h - Inches(0.2),
             [[(title, tsize, True, NAVY)], [(body, bsize, False, DARK)]],
             space_after=4)


# ================= slide 1: title =================
s = prs.slides.add_slide(BLANK)
add_rect(s, 0, 0, prs.slide_width, prs.slide_height, NAVY)
add_rect(s, 0, Inches(5.9), prs.slide_width, Inches(0.06), ACCENT2)
add_text(s, Inches(0.9), Inches(2.0), Inches(11.5), Inches(2.0),
         [("DFT 可测性设计实战指南", 48, True, WHITE),
          ("从扫描链、ATPG 到覆盖率提升的系统方法论", 24, False, RGBColor(0xBF, 0xD7, 0xDE))],
         space_after=16)
add_text(s, Inches(0.9), Inches(6.15), Inches(11.5), Inches(0.9),
         [("整理自微信公众号「全栈芯片工程师」 · 作者：P老师", 14, False, RGBColor(0x9F, 0xB4, 0xC0)),
          ("关键词：扫描链 · ATPG · BIST/MBIST · JTAG · 故障覆盖率 · Tessent", 14, False, RGBColor(0x9F, 0xB4, 0xC0))],
         space_after=6)

# ================= slide 2: agenda =================
s = content_slide("内容大纲")
items = [
    ("01  为什么 DFT 是必修课", "可控性与可观测性，测试成本经济学"),
    ("02  扫描链 Scan Chain", "DFT 的基础设施：原理、全扫描 vs 部分扫描、三大设计原则"),
    ("03  ATPG 自动测试向量生成", "故障模型与工具工作流程"),
    ("04  覆盖率提升实战技巧", "扫描链平衡、Clock Gating、Test Point、Sequential Pattern"),
    ("05  BIST 与 MBIST", "芯片自检系统与存储器测试算法"),
    ("06  JTAG 边界扫描", "板级测试的通用接口"),
    ("07  常见陷阱与规避", "扫描链断裂、三态竞争、覆盖率虚高等"),
    ("08  工程师成长路径", "从初级到专家的能力阶梯"),
]
add_bullets(s, Inches(0.9), Inches(1.45), Inches(11.6), Inches(5.4),
            items, size=16, gap=13)

# ================= slide 3: why DFT =================
s = content_slide("一、为什么 DFT 是芯片设计的必修课？",
                  "数十亿晶体管的芯片无法打开检查，只能从外部输入→输出测试")
add_card(s, Inches(0.7), Inches(1.55), Inches(5.9), Inches(1.5),
         "核心理念",
         "在设计阶段预先插入测试结构，让深藏芯片内部的节点变得可控、可观测。",
         ACCENT)
add_card(s, Inches(6.85), Inches(1.55), Inches(5.75), Inches(1.5),
         "经济效益",
         "面积开销增加 5%–20%，但整体测试成本可降低高达 70%，量产阶段价值巨大。",
         ACCENT2)
add_card(s, Inches(0.7), Inches(3.35), Inches(5.9), Inches(1.9),
         "可控性 Controllability",
         "精确设置内部节点逻辑值的能力。没有可控性，就无法给被测电路施加正确的激励。",
         ACCENT)
add_card(s, Inches(6.85), Inches(3.35), Inches(5.75), Inches(1.9),
         "可观测性 Observability",
         "通过主输出端验证内部状态的能力。没有可观测性，内部出问题也看不到。",
         ACCENT)
add_text(s, Inches(0.7), Inches(5.6), Inches(11.9), Inches(1.0),
         [[("一句话总结：", 15, True, ACCENT2),
           ("DFT 把不可测试的芯片变成可测试的芯片，覆盖率不是数字游戏，而是连接芯片质量与商业成败的生命线。",
            15, False, DARK)]])

# ================= slide 4: scan chain =================
s = content_slide("二、扫描链：DFT 的基础设施",
                  "普通触发器 → 带 MUX 的扫描触发器，测试模式下串成移位寄存器链")
add_card(s, Inches(0.7), Inches(1.5), Inches(3.85), Inches(2.1),
         "正常模式 SE = 0",
         "数据从 D 端输入、Q 端输出，与普通触发器无异。",
         ACCENT)
add_card(s, Inches(4.75), Inches(1.5), Inches(3.85), Inches(2.1),
         "移位模式 SE = 1",
         "数据从 SI（Scan-In）输入、SO（Scan-Out）输出，触发器作为移位寄存器工作。",
         ACCENT)
add_card(s, Inches(8.8), Inches(1.5), Inches(3.8), Inches(2.1),
         "测试三阶段",
         "Scan-In 加载激励 → Capture 捕获组合逻辑响应 → Scan-Out 移出比对。",
         ACCENT2)
add_text(s, Inches(0.7), Inches(3.85), Inches(12.0), Inches(0.5),
         [("扫描链设计三个关键原则", 18, True, NAVY)])
add_bullets(s, Inches(0.75), Inches(4.35), Inches(11.9), Inches(2.4), [
    ("原则一：按时钟域划分。", "不同时钟域的触发器必须分配到独立扫描链，混用会导致时序混乱、数据不可靠。"),
    ("原则二：按物理位置分区。", "物理相近的触发器划入同一条链。某 28nm 项目实测：覆盖率提升 12%，测试时间减少 35%。"),
    ("原则三：保持扫描链平衡。", "单链建议控制在 500 个触发器以内；大规模设计采用 EDT 压缩是标准做法。"),
], size=14.5, gap=10)

# ================= slide 5: full vs partial scan =================
s = content_slide("全扫描 vs 部分扫描")
add_table(s, Inches(0.7), Inches(1.5), Inches(11.9), [
    ["扫描类型", "实现方式", "覆盖率", "面积开销", "适用场景"],
    ["全扫描 Full Scan", "所有时序单元替换为扫描触发器", "极高（通常 >99%）", "较大（约 10–15%）", "对覆盖率要求高的数字逻辑"],
    ["部分扫描 Partial Scan", "选择性替换关键路径触发器", "中等（约 90–95%）", "较小（约 5–8%）", "面积敏感、时序紧张的设计"],
], col_widths=[2.0, 2.8, 1.8, 1.8, 2.6], row_h=0.55)
add_text(s, Inches(0.7), Inches(3.35), Inches(11.9), Inches(0.9),
         [[("实战建议：", 15, True, ACCENT2),
           ("通常推荐全扫描。部分扫描省面积，但覆盖率天花板就在那里，后期想补都补不上；除非面积确实无法妥协，否则不要轻易选择。",
            15, False, DARK)]])
add_text(s, Inches(0.7), Inches(4.35), Inches(12.0), Inches(0.5),
         [("扫描链平衡优化技术", 18, True, NAVY)])
add_table(s, Inches(0.7), Inches(4.85), Inches(11.9), [
    ["平衡技术", "适用场景", "操作要点", "预期效果"],
    ["物理平衡", "模块化设计", "按模块物理位置分组", "减少布线拥塞，覆盖率 +5–10%"],
    ["时序平衡", "时序紧张设计", "关键路径触发器分散到多条链", "避免单条链时序瓶颈"],
    ["功耗平衡", "低功耗设计", "避免同一时刻大量触发器翻转", "降低测试模式 IR Drop"],
], col_widths=[1.6, 1.8, 3.2, 3.0], row_h=0.42)

# ================= slide 6: ATPG fault models =================
s = content_slide("三、ATPG：自动测试向量生成",
                  "像体检预设常见疾病做对应项目，ATPG 针对预设故障模型生成向量")
cards = [
    ("Stuck-At 固定型故障", "节点永久卡在 0/1，模拟导线断裂、短路到电源/地。最经典模型，覆盖率通常要求 ≥99%。", ACCENT2),
    ("Transition 转换故障", "节点无法完成 0→1 或 1→0 翻转，模拟延迟缺陷。先进工艺中越来越重要，要求 ≥95%。", ACCENT),
    ("Path Delay 路径延迟故障", "特定路径延迟超限，模拟工艺波动导致的时序劣化。检测难度大，对高性能芯片至关重要。", ACCENT),
    ("Bridging 桥接故障", "相邻线路意外短路，模拟光刻缺陷或金属残留。深亚微米工艺中发生率上升。", ACCENT),
]
positions = [(0.7, 1.5), (6.85, 1.5), (0.7, 3.6), (6.85, 3.6)]
for (t, b, a), (x, y) in zip(cards, positions):
    add_card(s, Inches(x), Inches(y), Inches(5.75), Inches(1.85), t, b, a)
add_text(s, Inches(0.7), Inches(5.75), Inches(11.9), Inches(0.9),
         [[("注意：", 15, True, ACCENT2),
           ("先进工艺下单一故障模型不够用，需要建立多故障模型覆盖率的综合评估体系。",
            15, False, DARK)]])

# ================= slide 7: ATPG flow =================
s = content_slide("ATPG 工具工作流程（以 Tessent 为例）")
steps = [
    ("1. 读取网表", "获取综合后的门级网表、ATPG 库文件和 DRC 规则"),
    ("2. 建立模型", "解析网表，构建内部电路拓扑，识别所有可测节点"),
    ("3. DRC 检查", "扫描链连接、时钟控制、三态总线合规性检查，不通过则无法继续"),
    ("4. 生成故障列表", "根据选定的故障模型枚举所有可能的故障点"),
    ("5. 生成测试向量", "通过 PODEM、FAN 等算法自动求解能激活并传播故障的输入组合"),
    ("6. 覆盖率验证", "用生成的向量仿真，统计检测故障数与总故障数的比例"),
]
y = 1.55
for i, (t, b) in enumerate(steps):
    x = 0.7 + (i % 2) * 6.15
    if i % 2 == 0 and i > 0:
        y += 1.75
    add_card(s, Inches(x), Inches(y), Inches(5.75), Inches(1.5), t, b,
             ACCENT if i % 2 == 0 else ACCENT2, tsize=14.5, bsize=12)

# ================= slide 8: coverage tips 1 =================
s = content_slide("四、覆盖率提升实战（上）",
                  "覆盖率提升是结合电路特性、工具参数和团队协作的系统工程")
add_text(s, Inches(0.7), Inches(1.45), Inches(12.0), Inches(0.5),
         [("Clock Gating 结构的测试支持 —— 项目里踩过的大坑", 18, True, NAVY)])
add_bullets(s, Inches(0.75), Inches(2.0), Inches(11.9), Inches(1.6), [
    "复杂 SoC 广泛使用 ICG（Integrated Clock Gating）降功耗，但其使能逻辑可能成为测试盲区",
    ("关键检查点：", "ICG 的 TE（Test Enable）端是否接入扫描链？shift 阶段 TE 能否强制打开 ICG？capture 阶段是否恢复功能逻辑控制？"),
    ("推荐做法：", "对关键路径上的 ICG 添加 test point 或专用控制逻辑。某项目忽略这一点，覆盖率直接掉 8%，花两周才定位根因。"),
], size=14.5, gap=9)
add_text(s, Inches(0.7), Inches(3.9), Inches(12.0), Inches(0.5),
         [("主动引入 Test Point / Observation Point", 18, True, NAVY)])
add_bullets(s, Inches(0.75), Inches(4.45), Inches(11.9), Inches(2.2), [
    ("使用方法：", "insert_test_point 命令，多轮尝试 1%、2%、3% 资源占比，观察 coverage 变化趋势选最优配置"),
    ("插入位置：", "靠近覆盖率损失严重的区域（通过 fault 诊断定位），同时增加 Observation Point 增强输出可观测性"),
    ("经验法则：", "先跑一轮 ATPG 看覆盖率缺口，再针对性插入 TP；TP/OP 会引入面积和时序开销，不要盲目插满"),
], size=14.5, gap=9)

# ================= slide 9: coverage tips 2 =================
s = content_slide("四、覆盖率提升实战（下）")
add_text(s, Inches(0.7), Inches(1.45), Inches(12.0), Inches(0.5),
         [("Sequential Pattern：攻克 Non-Scan Cell 的利器", 18, True, NAVY)])
add_bullets(s, Inches(0.75), Inches(2.0), Inches(11.9), Inches(1.9), [
    ("适用对象：", "时钟门控单元、异步复位路径、模拟模块接口寄存器等传统扫描难以覆盖的时序单元"),
    ("原理：", "通过多拍时钟序列激活和观测 non-scan cell 状态"),
    ("Tessent 配置：", "set_pattern_type -basic on -sequential on；set_atpg_sequential_depth 4（通常 4–8）"),
    ("效果：", "28nm 以下工艺，单个 non-scan cell 可能拖累数百万门设计覆盖率下降 5–10%，Sequential Pattern 通常可补回大半"),
], size=14, gap=8)
add_text(s, Inches(0.7), Inches(4.15), Inches(12.0), Inches(0.5),
         [("多次 Pattern 生成策略", 18, True, NAVY)])
add_bullets(s, Inches(0.75), Inches(4.7), Inches(11.9), Inches(1.6), [
    "ATPG 工具具有随机性和启发式搜索特性，单次 run 可能未收敛到最优解",
    ("做法：", "对同一设计多次执行 create_pattern，保留最高覆盖率结果；结合不同 seeding 策略或 pattern ordering"),
    ("特别适用：", "EAB（Encoding Abort）类 fault，其检测对向量顺序敏感"),
], size=14, gap=8)

# ================= slide 10: coverage report =================
s = content_slide("覆盖率报告分析：数字背后的诊断",
                  "AU 是控制端问题（信号进不去），AN 是观测端问题（信号出不来），定位思路完全不同")
add_table(s, Inches(0.7), Inches(1.55), Inches(11.9), [
    ["Fault 类别", "含义", "处理建议"],
    ["AU（Auto-Uncontrollable）", "自动不可控故障", "检查扫描链连接、时钟/复位控制信号"],
    ["AN（Auto-Unobservable）", "自动不可观测故障", "检查扫描链输出连接、添加 Observation Point"],
    ["UC（Uncontrolled）", "不可控故障", "检查输入端口约束、blackbox 处理"],
    ["UO（Unobserved）", "不可观测故障", "检查输出端口连接、扫描链完整性"],
    ["EAB", "编码容量不足导致放弃", "增加 EDT channel 数、调整 abort limit"],
    ["TC（Timing Critical）", "时序关键路径无法测试", "与项目组协商，采用功能测试向量补充"],
], col_widths=[2.6, 2.8, 4.5], row_h=0.5)

# ================= slide 11: BIST / MBIST =================
s = content_slide("五、BIST 与 MBIST：芯片的自检系统",
                  "扫描测试依赖外部 ATE 设备，BIST 把测试电路集成进芯片，实现自给自足")
add_card(s, Inches(0.7), Inches(1.5), Inches(3.85), Inches(1.75),
         "TPG 测试向量生成器",
         "通常用 LFSR 生成伪随机测试序列，无需存储大量测试数据。", ACCENT)
add_card(s, Inches(4.75), Inches(1.5), Inches(3.85), Inches(1.75),
         "CUT 被测电路",
         "芯片正常功能逻辑，在 BIST 模式下接收 TPG 生成的激励。", ACCENT)
add_card(s, Inches(8.8), Inches(1.5), Inches(3.8), Inches(1.75),
         "ORA 响应分析器",
         "用 MISR 将测试响应压缩成签名，与预期签名比对判断 Pass/Fail。", ACCENT)
add_text(s, Inches(0.7), Inches(3.5), Inches(12.0), Inches(0.5),
         [("MBIST 核心测试算法（存储器专用自测试）", 18, True, NAVY)])
add_table(s, Inches(0.7), Inches(4.0), Inches(11.9), [
    ["算法", "复杂度", "检测故障类型", "适用场景"],
    ["March C-", "10N", "固定、转换、地址故障", "通用 SRAM 测试"],
    ["March C+", "14N", "上述 + 读干扰故障", "高密度 SRAM"],
    ["March LR", "22N", "上述 + 耦合故障", "先进工艺 SRAM"],
    ["Checkerboard", "4N", "单元间耦合故障", "快速筛查测试"],
], col_widths=[1.8, 1.2, 3.6, 2.6], row_h=0.4)
add_text(s, Inches(0.7), Inches(6.15), Inches(11.9), Inches(0.7),
         [[("汽车电子等安全关键领域，MBIST 修复率通常要求达到 99.99%。", 14, True, ACCENT2),
           ("  关键指示信号：RUN（进入测试）/ GO（GO=0 表示 Fail）/ DONE（测试结束）", 13, False, GRAY)]])

# ================= slide 12: JTAG =================
s = content_slide("六、JTAG 边界扫描：板级测试的万能钥匙",
                  "IEEE 1149.1 标准，通过 TCK / TMS / TDI / TDO / TRST 五个引脚观察和控制芯片引脚")
add_bullets(s, Inches(0.75), Inches(1.5), Inches(11.9), Inches(1.3), [
    ("TAP 控制器：", "16 状态有限状态机，由 TMS 信号控制状态转移"),
    ("最常用路径：", "Shift-IR → Update-IR（加载指令）与 Shift-DR → Update-DR（移位数据）"),
], size=14.5, gap=8)
add_table(s, Inches(0.7), Inches(2.85), Inches(11.9), [
    ["应用模式", "指令类型", "功能描述"],
    ["EXTEST", "外部测试指令", "测试芯片引脚与 PCB 走线的连接"],
    ["INTEST", "内部测试指令", "测试芯片内部逻辑（配合扫描链）"],
    ["BYPASS", "旁路指令", "快速跳过当前芯片，测试链上其他芯片"],
    ["IDCODE", "设备识别指令", "读取芯片唯一 ID，用于版本管理"],
    ["USERCODE", "用户自定义指令", "扩展功能，如启动 MBIST、读取熔丝状态"],
], col_widths=[1.8, 2.2, 5.5], row_h=0.44)

# ================= slide 13: pitfalls =================
s = content_slide("七、常见陷阱与规避策略")
add_table(s, Inches(0.7), Inches(1.45), Inches(11.9), [
    ["陷阱", "症状", "根因", "修复策略"],
    ["扫描链断裂", "大量 AU/UC 故障，覆盖率异常低", "触发器未正确连接或 SE 信号未穿透层次", "report_scan_chain 检查链完整性"],
    ["三态总线竞争", "测试模式发热异常甚至损坏", "扫描模式下控制端浮动，多驱动器同时导通", "控制端加 MUX，scan_mode 下固定电平"],
    ["异步复位不可控", "部分触发器状态随机翻转", "reset_n 在测试模式下未被约束", "加逻辑让异步端在 scan_mode 下非有效"],
    ["测试功耗超标", "测试功耗达功能模式 3 倍以上", "所有触发器同时翻转，瞬态电流过大", "时钟门控 + 低功耗扫描压缩方案"],
    ["覆盖率虚高", "ATPG 报 99% 但产线仍漏检", "只看 Stuck-At，忽略 Transition/Bridge 等", "建立多故障模型综合评估体系"],
], col_widths=[1.7, 2.6, 3.0, 2.9], row_h=0.62, header_size=13, body_size=11.5)

# ================= slide 14: career path =================
s = content_slide("八、DFT 工程师的成长路径",
                  "岗位数量不如前端设计和验证多，但资深 DFT 工程师在市场上非常抢手")
add_table(s, Inches(0.7), Inches(1.55), Inches(11.9), [
    ["阶段", "能力要求", "典型任务", "定位"],
    ["初级（0–2 年）", "掌握扫描链插入、ATPG 流程", "跑通工具 flow、生成测试向量", "入门期"],
    ["中级（3–5 年）", "覆盖率优化、故障诊断、跨团队协作", "解决复杂覆盖率问题、优化测试时间", "成长期"],
    ["高级（5–8 年）", "架构设计、测试策略制定、工具二次开发", "制定项目 DFT 方案、开发自动化脚本", "成熟期"],
    ["专家（8 年+）", "前沿技术跟踪、团队培养、行业标准参与", "研究 AI 辅助测试、参与 IEEE 标准制定", "领军期"],
], col_widths=[2.0, 3.4, 3.4, 1.2], row_h=0.52)
add_text(s, Inches(0.7), Inches(4.5), Inches(11.9), Inches(2.0),
         [[("给新人的建议：", 15, True, ACCENT2),
           ("不要只满足于跑通工具。真正让你脱颖而出的，是对电路结构的深入理解、对故障模型的系统掌握、以及从覆盖率报告中发现问题的诊断能力。",
            15, False, DARK)],
          [("多跟前端设计工程师沟通设计意图，多跟测试工程师了解产线痛点。DFT 是连接设计与测试的桥梁，视野越宽，价值越大。",
            15, False, DARK)]], space_after=10)

# ================= slide 15: closing =================
s = prs.slides.add_slide(BLANK)
add_rect(s, 0, 0, prs.slide_width, prs.slide_height, NAVY)
add_rect(s, 0, Inches(4.9), prs.slide_width, Inches(0.06), ACCENT2)
add_text(s, Inches(0.9), Inches(2.1), Inches(11.5), Inches(2.6),
         [("覆盖率背后，是芯片质量的底线", 38, True, WHITE),
          ("每一个百分点的覆盖率提升，背后都是无数次 debug、分析、优化的积累。",
            20, False, RGBColor(0xBF, 0xD7, 0xDE)),
          ("漂亮的覆盖率报告 = 产线更少的报废、更低的测试成本、更高的客户满意度。",
            20, False, RGBColor(0xBF, 0xD7, 0xDE))],
         space_after=14)
add_text(s, Inches(0.9), Inches(5.2), Inches(11.5), Inches(1.2),
         [("芯片测试没有捷径，但好的方法和经验可以让你少踩很多坑。", 16, False, RGBColor(0x9F, 0xB4, 0xC0)),
          ("—— 整理自「全栈芯片工程师」P老师实战经验文章", 13, False, RGBColor(0x7E, 0x94, 0xA1))],
         space_after=8)

out = r"D:\context-infrastructure\adhoc_jobs\dft_pptx\dft_testability_guide.pptx"
prs.save(out)
print("saved:", out, "slides:", len(prs.slides.__iter__.__self__._sldIdLst))
