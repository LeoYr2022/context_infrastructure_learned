// Generate a 12-slide widescreen PPTX summarizing P老师's DFT WeChat article
// plus layout_manifest.json for deterministic PIL geometry auditing.

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import PptxGenJS from "pptxgenjs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const OUT_PPTX = path.join(__dirname, "dft_mastery_summary.pptx");
const OUT_MANIFEST = path.join(__dirname, "layout_manifest.json");

const SLIDE_W = 13.333;
const SLIDE_H = 7.5;

// Palette (6-hex, no #)
const C_NAVY = "0F1B2D";
const C_NAVY_MID = "162235";
const C_NAVY_CARD = "17273E";
const C_PAPER = "F7F9FC";
const C_WHITE = "FFFFFF";
const C_BORDER = "DCE4EE";
const C_TEXT = "2D3748";
const C_MUTED = "64748B";
const C_SLATE_LIGHT = "CBD5E1";

const C_TEAL = "0D7C8C";
const C_TEAL_LIGHT = "E6F4F6";
const C_TEAL_BRIGHT = "5EEAD4";

const C_AMBER = "D97706";
const C_AMBER_LIGHT = "FEF3C7";
const C_AMBER_BRIGHT = "FCD34D";

const C_CRIMSON = "C53030";
const C_CRIMSON_LIGHT = "FEE2E2";

const C_EMERALD = "15803D";
const C_EMERALD_LIGHT = "DCFCE7";

const C_BLUE = "2563EB";
const C_BLUE_LIGHT = "DBEAFE";

const FONT_CN = "Microsoft YaHei";
const FONT_CODE = "Consolas";

const manifest = { slides: [] };

function newSlide(pres, bgColor = C_PAPER) {
  const slide = pres.addSlide();
  slide.background = { color: bgColor };
  const slideRec = { index: manifest.slides.length + 1, items: [] };
  manifest.slides.push(slideRec);
  return { slide, slideRec };
}

function addRect(
  pres,
  ctx,
  { x, y, w, h, fill = null, line = null, linePt = 1.0, rounded = false, radius = 0.08 }
) {
  const shapeType = rounded ? pres.ShapeType.roundRect : pres.ShapeType.rect;
  const opts = { x, y, w, h };
  if (fill) opts.fill = { color: fill };
  else opts.fill = { type: "none" };
  if (line) opts.line = { color: line, pt: linePt };
  else opts.line = { type: "none" };
  if (rounded) opts.rectRadius = radius;
  ctx.slide.addShape(shapeType, opts);
  ctx.slideRec.items.push({ type: "shape", x, y, w, h, hasText: false });
}

function addArrowRight(pres, ctx, { x, y, w, h, fill }) {
  ctx.slide.addShape(pres.ShapeType.rightArrow, {
    x,
    y,
    w,
    h,
    fill: { color: fill },
    line: { type: "none" },
  });
  ctx.slideRec.items.push({ type: "shape", x, y, w, h, hasText: false });
}

function addPill(
  pres,
  ctx,
  {
    x,
    y,
    w,
    h,
    text,
    fill,
    color,
    fontSize = 10,
    bold = true,
    fontFace = FONT_CN,
    line = null,
    radius = 0.2,
  }
) {
  const marginPt = [1, 4, 1, 4];
  ctx.slide.addText(text, {
    shape: pres.ShapeType.roundRect,
    rectRadius: radius,
    x,
    y,
    w,
    h,
    fill: { color: fill },
    line: line ? { color: line, pt: 0.75 } : { type: "none" },
    fontFace,
    fontSize,
    bold,
    color,
    align: "center",
    valign: "middle",
    margin: marginPt,
  });
  ctx.slideRec.items.push({
    type: "textbox",
    x,
    y,
    w,
    h,
    hasText: true,
    marginPt,
    paragraphs: [
      {
        align: "center",
        spaceAfterPt: 0,
        lineSpacing: 1.18,
        runs: [{ text, fontSize, bold, fontFace }],
      },
    ],
  });
}

function addTextBox(
  ctx,
  {
    x,
    y,
    w,
    h,
    paragraphs,
    valign = "top",
    marginPt = [1, 2, 1, 2],
  }
) {
  const textRuns = [];
  const manifestParas = [];

  paragraphs.forEach((p, pIdx) => {
    const isLastPara = pIdx === paragraphs.length - 1;
    const align = p.align || "left";
    const spaceAfterPt = p.spaceAfter ?? 0;
    const lineSpacing = p.lineSpacing ?? 1.22;

    const runs = p.runs || [
      {
        text: p.text ?? "",
        fontSize: p.size ?? 11.5,
        bold: p.bold ?? false,
        color: p.color ?? C_TEXT,
        fontFace: p.font ?? FONT_CN,
      },
    ];

    manifestParas.push({
      align,
      spaceAfterPt,
      lineSpacing,
      runs: runs.map((r) => ({
        text: r.text,
        fontSize: r.fontSize ?? r.size ?? 11.5,
        bold: r.bold ?? false,
        fontFace: r.fontFace ?? r.font ?? FONT_CN,
      })),
    });

    runs.forEach((r, rIdx) => {
      const isLastRunInPara = rIdx === runs.length - 1;
      const runOpts = {
        fontSize: r.fontSize ?? r.size ?? 11.5,
        bold: r.bold ?? false,
        color: r.color ?? C_TEXT,
        fontFace: r.fontFace ?? r.font ?? FONT_CN,
        align,
        lineSpacingMultiple: lineSpacing,
      };
      if (isLastRunInPara && !isLastPara) {
        runOpts.breakLine = true;
        if (spaceAfterPt > 0) runOpts.paraSpaceAfter = spaceAfterPt;
      }
      textRuns.push({ text: r.text, options: runOpts });
    });
  });

  ctx.slide.addText(textRuns, {
    x,
    y,
    w,
    h,
    valign,
    margin: marginPt,
    wrap: true,
  });

  ctx.slideRec.items.push({
    type: "textbox",
    x,
    y,
    w,
    h,
    hasText: true,
    marginPt,
    paragraphs: manifestParas,
  });
}

function addHeaderFooter(pres, ctx, eyebrow, title, slideIdx, total = 12) {
  addRect(pres, ctx, { x: 0, y: 0, w: SLIDE_W, h: 0.06, fill: C_TEAL });
  addTextBox(ctx, {
    x: 0.55,
    y: 0.20,
    w: 10.5,
    h: 0.26,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: eyebrow, size: 10, bold: true, color: C_TEAL }],
  });
  addTextBox(ctx, {
    x: 0.55,
    y: 0.45,
    w: 12.23,
    h: 0.52,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: title, size: 18.5, bold: true, color: C_NAVY }],
  });
  addRect(pres, ctx, { x: 0.55, y: 1.04, w: 12.23, h: 0.015, fill: C_BORDER });

  // Footer
  addRect(pres, ctx, { x: 0.55, y: 7.06, w: 12.23, h: 0.012, fill: C_BORDER });
  addTextBox(ctx, {
    x: 0.55,
    y: 7.12,
    w: 9.5,
    h: 0.26,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        text: "DFT 可测性设计实战指南 · 原文：全栈芯片工程师 / P老师",
        size: 9,
        color: C_MUTED,
      },
    ],
  });
  addTextBox(ctx, {
    x: 11.2,
    y: 7.12,
    w: 1.58,
    h: 0.26,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        text: `${String(slideIdx).padStart(2, "0")} / ${String(total).padStart(2, "0")}`,
        size: 9,
        bold: true,
        color: C_MUTED,
        align: "right",
      },
    ],
  });
}

function addStyledTable(
  ctx,
  {
    x,
    y,
    w,
    headers,
    rows,
    colW,
    rowH,
    headerFill = C_NAVY,
    headerSize = 11,
    cellSize = 10.5,
    firstColBold = true,
    firstColFont = FONT_CN,
    firstColColor = C_NAVY,
    zebra = true,
  }
) {
  const marginPt = [3, 6, 3, 6];
  const tableRows = [];

  // Header
  tableRows.push(
    headers.map((hTxt) => ({
      text: hTxt,
      options: {
        fill: { color: headerFill },
        color: C_WHITE,
        bold: true,
        fontSize: headerSize,
        fontFace: FONT_CN,
        align: "left",
        valign: "middle",
        margin: marginPt,
      },
    }))
  );

  // Body
  rows.forEach((row, rIdx) => {
    const bg = !zebra || rIdx % 2 === 0 ? C_WHITE : "F1F5F9";
    tableRows.push(
      row.map((val, cIdx) => ({
        text: val,
        options: {
          fill: { color: bg },
          color: cIdx === 0 ? firstColColor : C_TEXT,
          bold: cIdx === 0 ? firstColBold : false,
          fontSize: cellSize,
          fontFace: cIdx === 0 ? firstColFont : FONT_CN,
          align: "left",
          valign: "middle",
          margin: marginPt,
        },
      }))
    );
  });

  const totalH = rowH.reduce((a, b) => a + b, 0);
  ctx.slide.addTable(tableRows, {
    x,
    y,
    w,
    colW,
    rowH,
    border: { pt: 0.75, color: C_BORDER },
  });

  ctx.slideRec.items.push({
    type: "table",
    x,
    y,
    w,
    h: totalH,
    hasText: true,
    colW,
    rowH,
    marginPt,
    headerSize,
    cellSize,
    firstColFont,
    headers,
    rows,
  });
}

function addChartRec(ctx, chartType, data, opts, chartName) {
  ctx.slide.addChart(chartType, data, opts);
  ctx.slideRec.items.push({
    type: "chart",
    name: chartName,
    x: opts.x,
    y: opts.y,
    w: opts.w,
    h: opts.h,
    hasText: false,
  });
}

// ---------------------------------------------------------------------------
// Slides 1 - 12
// ---------------------------------------------------------------------------

function buildSlide01Cover(pres) {
  const ctx = newSlide(pres, C_NAVY);
  addRect(pres, ctx, { x: 0, y: 0, w: SLIDE_W, h: 0.08, fill: C_TEAL_BRIGHT });

  // Silicon die geometric motif (pure visual)
  addRect(pres, ctx, {
    x: 9.25,
    y: 0.90,
    w: 3.35,
    h: 3.35,
    fill: C_NAVY_CARD,
    line: C_TEAL,
    linePt: 1.5,
    rounded: true,
    radius: 0.04,
  });
  for (let r = 0; r < 3; r++) {
    for (let c = 0; c < 3; c++) {
      const cx = 9.55 + c * 0.96;
      const cy = 1.20 + r * 0.96;
      const colFill = (r + c) % 2 === 0 ? C_TEAL : "1E3A5F";
      addRect(pres, ctx, {
        x: cx,
        y: cy,
        w: 0.80,
        h: 0.80,
        fill: colFill,
        line: r === 1 && c === 1 ? C_TEAL_BRIGHT : null,
        linePt: 1.2,
        rounded: true,
        radius: 0.08,
      });
    }
  }
  for (let i = 0; i < 6; i++) {
    addRect(pres, ctx, { x: 9.55 + i * 0.50, y: 0.72, w: 0.24, h: 0.14, fill: C_TEAL_BRIGHT });
    addRect(pres, ctx, { x: 9.55 + i * 0.50, y: 4.29, w: 0.24, h: 0.14, fill: C_TEAL_BRIGHT });
  }

  addTextBox(ctx, {
    x: 0.75,
    y: 1.15,
    w: 7.8,
    h: 0.32,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      { text: "ARTICLE SUMMARY · 芯片可测性设计 (DFT)", size: 11.5, bold: true, color: C_TEAL_BRIGHT },
    ],
  });
  addTextBox(ctx, {
    x: 0.75,
    y: 1.62,
    w: 8.0,
    h: 0.90,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "DFT 可测性设计实战指南", size: 36, bold: true, color: C_WHITE }],
  });
  addTextBox(ctx, {
    x: 0.75,
    y: 2.56,
    w: 8.1,
    h: 0.95,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        text: "从扫描链基础设施到 ATPG 覆盖率攻坚与大牛成长路径",
        size: 17.5,
        color: C_SLATE_LIGHT,
        lineSpacing: 1.3,
      },
    ],
  });

  addRect(pres, ctx, { x: 0.75, y: 3.68, w: 0.08, h: 0.52, fill: C_TEAL_BRIGHT });
  addTextBox(ctx, {
    x: 0.98,
    y: 3.64,
    w: 7.8,
    h: 0.62,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        text: "原文作者：P老师 · 公众号「全栈芯片工程师」",
        size: 11.5,
        color: C_SLATE_LIGHT,
        spaceAfter: 3,
      },
      {
        text: "《DFT可测性设计方向，怎样才能成为大牛？》",
        size: 11.5,
        color: C_SLATE_LIGHT,
      },
    ],
  });

  const metrics = [
    ["5%–20% → -70%", "面积开销换取最高 70% 量产测试降本", C_TEAL_BRIGHT],
    ["≥99% / ≥95%", "Stuck-At 与 Transition 目标覆盖率", C_AMBER_BRIGHT],
    ["99.99%", "汽车电子等安全关键场景 MBIST 修复率", C_TEAL_BRIGHT],
  ];
  metrics.forEach(([num, desc, col], i) => {
    const x = 0.75 + i * 4.02;
    addRect(pres, ctx, {
      x,
      y: 5.05,
      w: 3.78,
      h: 1.72,
      fill: C_NAVY_CARD,
      line: "2A3F5F",
      linePt: 1.0,
      rounded: true,
      radius: 0.05,
    });
    addRect(pres, ctx, { x: x + 0.22, y: 5.24, w: 0.48, h: 0.05, fill: col });
    addTextBox(ctx, {
      x: x + 0.22,
      y: 5.38,
      w: 3.34,
      h: 0.52,
      marginPt: [0, 0, 0, 0],
      paragraphs: [{ text: num, size: 22, bold: true, color: col, font: FONT_CODE }],
    });
    addTextBox(ctx, {
      x: x + 0.22,
      y: 5.96,
      w: 3.34,
      h: 0.66,
      marginPt: [0, 0, 0, 0],
      paragraphs: [{ text: desc, size: 11.5, color: C_SLATE_LIGHT, lineSpacing: 1.25 }],
    });
  });
}

function buildSlide02WhyDft(pres) {
  const ctx = newSlide(pres);
  addHeaderFooter(
    pres,
    ctx,
    "01 · WHY DFT",
    "DFT 用 5%–20% 面积换取最高 70% 测试降本，核心在于可控性与可观测性",
    2
  );

  // Left card
  addRect(pres, ctx, { x: 0.55, y: 1.22, w: 5.85, h: 3.45, fill: C_WHITE, line: C_BORDER, rounded: true });
  addRect(pres, ctx, { x: 0.55, y: 1.22, w: 0.08, h: 3.45, fill: C_TEAL });
  addTextBox(ctx, {
    x: 0.82,
    y: 1.38,
    w: 5.35,
    h: 0.36,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "为什么不能只靠外部功能测试？", size: 14, bold: true, color: C_NAVY }],
  });
  addTextBox(ctx, {
    x: 0.82,
    y: 1.84,
    w: 5.35,
    h: 2.66,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        spaceAfter: 10,
        lineSpacing: 1.26,
        runs: [
          { text: "黑盒测试困境：", size: 11.5, bold: true, color: C_NAVY },
          {
            text: "现代芯片集成数十亿晶体管，流片后无法拆封探测内部节点，只能从外部「输入→输出」激励验证，深层逻辑极易成为盲区。",
            size: 11.5,
            color: C_TEXT,
          },
        ],
      },
      {
        spaceAfter: 10,
        lineSpacing: 1.26,
        runs: [
          { text: "DFT 预埋策略：", size: 11.5, bold: true, color: C_TEAL },
          {
            text: "在设计阶段预先插入测试结构，让深藏节点变得可读可写。",
            size: 11.5,
            color: C_TEXT,
          },
        ],
      },
      {
        spaceAfter: 0,
        lineSpacing: 1.26,
        runs: [
          { text: "商业生命线：", size: 11.5, bold: true, color: C_AMBER },
          {
            text: "覆盖率不是拿来交差的 KPI 数字，而是直接决定产线良率、ATE 机台成本与商业成败。",
            size: 11.5,
            color: C_TEXT,
          },
        ],
      },
    ],
  });

  // Right card + Native Clustered Column Chart
  addRect(pres, ctx, { x: 6.60, y: 1.22, w: 6.18, h: 3.45, fill: C_WHITE, line: C_BORDER, rounded: true });
  addTextBox(ctx, {
    x: 6.82,
    y: 1.34,
    w: 5.75,
    h: 0.34,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "DFT 投入产出比（面积成本 vs 测试降本幅度）", size: 13, bold: true, color: C_NAVY }],
  });

  addChartRec(
    ctx,
    pres.ChartType.bar,
    [
      {
        name: "比例 (%)",
        labels: ["芯片面积增加(下限)", "芯片面积增加(上限)", "测试成本降幅(最高)"],
        values: [5, 20, 70],
      },
    ],
    {
      x: 6.76,
      y: 1.72,
      w: 5.84,
      h: 2.82,
      barDir: "col",
      barGapWidthPct: 80,
      chartColors: [C_TEAL],
      showLegend: false,
      showValue: true,
      dataLabelPosition: "outEnd",
      dataLabelFormatCode: '0"%"',
      dataLabelFontFace: FONT_CN,
      dataLabelFontSize: 11,
      dataLabelColor: C_NAVY,
      valAxisMinVal: 0,
      valAxisMaxVal: 85,
      valAxisLabelFontFace: FONT_CN,
      valAxisLabelFontSize: 9.5,
      valAxisLabelColor: C_MUTED,
      catAxisLabelFontFace: FONT_CN,
      catAxisLabelFontSize: 10,
      catAxisLabelColor: C_TEXT,
      valGridLine: { color: "E2E8F0", size: 0.5 },
    },
    "why_dft_roi_column_chart"
  );

  // Bottom 2 Pillars
  const pillars = [
    [
      0.55,
      "基础指标一 · 可控性 (Controllability)",
      "精确设置内部节点逻辑值的能力。",
      "没有可控性，就无法在复杂时序深处给被测电路施加正确测试激励。",
      C_TEAL,
    ],
    [
      6.60,
      "基础指标二 · 可观测性 (Observability)",
      "通过主输出端验证内部状态的能力。",
      "没有可观测性，即使电路内部出现制造缺陷，外部也无法捕获异常响应。",
      C_BLUE,
    ],
  ];
  pillars.forEach(([x, pTitle, pSub, pDesc, accent]) => {
    addRect(pres, ctx, { x, y: 4.86, w: 6.18, h: 2.02, fill: C_WHITE, line: C_BORDER, rounded: true });
    addRect(pres, ctx, { x, y: 4.86, w: 6.18, h: 0.08, fill: accent });
    addTextBox(ctx, {
      x: x + 0.24,
      y: 5.06,
      w: 5.70,
      h: 0.36,
      marginPt: [0, 0, 0, 0],
      paragraphs: [{ text: pTitle, size: 13.5, bold: true, color: accent }],
    });
    addTextBox(ctx, {
      x: x + 0.24,
      y: 5.48,
      w: 5.70,
      h: 1.24,
      marginPt: [0, 0, 0, 0],
      paragraphs: [
        { text: pSub, size: 12, bold: true, color: C_NAVY, spaceAfter: 6 },
        { text: pDesc, size: 11.5, color: C_TEXT, lineSpacing: 1.28 },
      ],
    });
  });
}

function buildSlide03ScanChain(pres) {
  const ctx = newSlide(pres);
  addHeaderFooter(
    pres,
    ctx,
    "02 · SCAN CHAIN INFRASTRUCTURE",
    "扫描链用 2:1 MUX 把触发器重构为移位链，项目应默认选择全扫描",
    3
  );

  // Left card: Scan FF diagram + 3-stage cycle
  addRect(pres, ctx, { x: 0.55, y: 1.22, w: 6.05, h: 5.66, fill: C_WHITE, line: C_BORDER, rounded: true });
  addTextBox(ctx, {
    x: 0.78,
    y: 1.36,
    w: 5.60,
    h: 0.34,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "扫描触发器 (Scan Flip-Flop) 工作原理", size: 13.5, bold: true, color: C_NAVY }],
  });

  addRect(pres, ctx, { x: 0.78, y: 1.80, w: 5.58, h: 2.30, fill: "F8FAFC", line: C_BORDER, rounded: true });

  addPill(pres, ctx, { x: 0.92, y: 2.08, w: 0.90, h: 0.42, text: "D", fill: C_BLUE_LIGHT, color: C_BLUE, fontSize: 12, fontFace: FONT_CODE, line: C_BLUE });
  addTextBox(ctx, { x: 0.92, y: 2.52, w: 0.90, h: 0.26, marginPt: [0, 0, 0, 0], paragraphs: [{ text: "功能数据", size: 9, color: C_MUTED, align: "center" }] });

  addPill(pres, ctx, { x: 0.92, y: 2.98, w: 0.90, h: 0.42, text: "SI", fill: C_TEAL_LIGHT, color: C_TEAL, fontSize: 12, fontFace: FONT_CODE, line: C_TEAL });
  addTextBox(ctx, { x: 0.92, y: 3.42, w: 0.90, h: 0.26, marginPt: [0, 0, 0, 0], paragraphs: [{ text: "扫描输入", size: 9, color: C_MUTED, align: "center" }] });

  addArrowRight(pres, ctx, { x: 1.90, y: 2.20, w: 0.36, h: 0.18, fill: C_BLUE });
  addArrowRight(pres, ctx, { x: 1.90, y: 3.10, w: 0.36, h: 0.18, fill: C_TEAL });

  addPill(pres, ctx, { x: 2.34, y: 2.02, w: 1.15, h: 1.44, text: "2:1\nMUX", fill: C_NAVY, color: C_WHITE, fontSize: 12.5, fontFace: FONT_CODE, radius: 0.08 });
  addPill(pres, ctx, { x: 2.34, y: 3.60, w: 1.15, h: 0.36, text: "SE (0/1)", fill: C_AMBER_LIGHT, color: C_AMBER, fontSize: 10, fontFace: FONT_CODE, line: C_AMBER });

  addArrowRight(pres, ctx, { x: 3.58, y: 2.64, w: 0.36, h: 0.20, fill: C_NAVY });
  addPill(pres, ctx, { x: 4.02, y: 2.12, w: 1.05, h: 1.24, text: "D   Q\nFF", fill: C_WHITE, color: C_NAVY, fontSize: 13, fontFace: FONT_CODE, line: C_NAVY, radius: 0.08 });
  addArrowRight(pres, ctx, { x: 5.15, y: 2.64, w: 0.34, h: 0.20, fill: C_TEAL });
  addPill(pres, ctx, { x: 5.56, y: 2.48, w: 0.68, h: 0.52, text: "Q/SO", fill: C_TEAL_LIGHT, color: C_TEAL, fontSize: 10.5, fontFace: FONT_CODE, line: C_TEAL });

  addTextBox(ctx, {
    x: 0.78,
    y: 4.22,
    w: 5.58,
    h: 1.10,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        spaceAfter: 6,
        runs: [
          { text: "SE = 0 正常功能模式：", size: 11, bold: true, color: C_BLUE },
          { text: "数据经 D 端输入、Q 端输出，与普通触发器完全等价。", size: 11, color: C_TEXT },
        ],
      },
      {
        spaceAfter: 0,
        runs: [
          { text: "SE = 1 扫描移位模式：", size: 11, bold: true, color: C_TEAL },
          { text: "数据经 SI 输入、SO 串出，全链串联为移位寄存器。", size: 11, color: C_TEXT },
        ],
      },
    ],
  });

  addTextBox(ctx, {
    x: 0.78,
    y: 5.38,
    w: 5.58,
    h: 0.28,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "扫描测试三拍闭环", size: 11.5, bold: true, color: C_NAVY }],
  });

  const stages = [
    ["1. Scan-In", "串行加载激励", C_TEAL],
    ["2. Capture", "捕获组合逻辑响应", C_AMBER],
    ["3. Scan-Out", "移出比对预期值", C_NAVY],
  ];
  stages.forEach(([stTitle, stDesc, stCol], i) => {
    const sx = 0.78 + i * 1.92;
    addRect(pres, ctx, { x: sx, y: 5.74, w: 1.66, h: 0.92, fill: C_PAPER, line: stCol, linePt: 1.2, rounded: true });
    addTextBox(ctx, {
      x: sx + 0.08,
      y: 5.84,
      w: 1.50,
      h: 0.74,
      marginPt: [0, 0, 0, 0],
      paragraphs: [
        { text: stTitle, size: 10.5, bold: true, color: stCol, font: FONT_CODE, align: "center", spaceAfter: 4 },
        { text: stDesc, size: 9.5, color: C_TEXT, align: "center" },
      ],
    });
    if (i < 2) addArrowRight(pres, ctx, { x: sx + 1.70, y: 6.12, w: 0.18, h: 0.16, fill: C_MUTED });
  });

  // Right half
  addTextBox(ctx, {
    x: 6.82,
    y: 1.26,
    w: 5.96,
    h: 0.36,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "全扫描 vs 部分扫描对比", size: 14, bold: true, color: C_NAVY }],
  });
  addStyledTable(ctx, {
    x: 6.82,
    y: 1.70,
    w: 5.96,
    headers: ["扫描类型", "实现方式", "覆盖率", "面积开销", "适用场景"],
    rows: [
      ["全扫描\nFull Scan", "所有时序单元替换为扫描触发器", "极高\n(>99%)", "较大\n(10–15%)", "覆盖率要求高的数字逻辑"],
      ["部分扫描\nPartial Scan", "选择性替换关键路径触发器", "中等\n(90–95%)", "较小\n(5–8%)", "面积敏感、时序紧张设计"],
    ],
    colW: [1.14, 1.54, 0.96, 0.96, 1.36],
    rowH: [0.45, 1.10, 1.10],
    headerSize: 10.5,
    cellSize: 10.0,
  });

  addRect(pres, ctx, { x: 6.82, y: 4.62, w: 5.96, h: 2.26, fill: C_TEAL_LIGHT, line: C_TEAL, linePt: 1.5, rounded: true });
  addPill(pres, ctx, { x: 7.04, y: 4.84, w: 1.55, h: 0.34, text: "工程选型建议", fill: C_TEAL, color: C_WHITE, fontSize: 10 });
  addTextBox(ctx, {
    x: 7.04,
    y: 5.30,
    w: 5.52,
    h: 1.40,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      { text: "实际项目默认首选全扫描（Full Scan）。", size: 13, bold: true, color: C_NAVY, spaceAfter: 8 },
      {
        text: "部分扫描虽节省 5% 左右面积，但覆盖率天花板天生受限，流片前后期想补都补不上。除非芯片面积确实紧张到无法妥协，否则不轻易降级。",
        size: 11.5,
        color: C_TEXT,
        lineSpacing: 1.3,
      },
    ],
  });
}

function buildSlide04ScanPrinciples(pres) {
  const ctx = newSlide(pres);
  addHeaderFooter(
    pres,
    ctx,
    "03 · SCAN ARCHITECTURE & BALANCING",
    "按时钟域隔离、按物理位置分区并控制链长，28nm 实测同步提效降本",
    4
  );

  const principles = [
    [
      "原则一",
      "按时钟域划分扫描链",
      "不同时钟域触发器必须分配到独立扫描链，严禁混用。多时钟域是现代 SoC 常态，混链会造成时序混乱、测试数据不可靠。",
      C_TEAL,
    ],
    [
      "原则二",
      "按物理位置分区",
      "将物理相邻的触发器划入同一条链，可大幅减少绕线拥塞与时序收敛压力，避免跨模块长距离拉线。",
      C_BLUE,
    ],
    [
      "原则三",
      "保持扫描链平衡",
      "链长失衡直接浪费测试时间。单链建议控制在 500 个触发器以内；大规模设计应引入 EDT 压缩技术。",
      C_AMBER,
    ],
  ];
  principles.forEach(([tag, pTitle, pBody, col], i) => {
    const x = 0.55 + i * 4.14;
    addRect(pres, ctx, { x, y: 1.22, w: 3.95, h: 2.28, fill: C_WHITE, line: C_BORDER, rounded: true });
    addRect(pres, ctx, { x, y: 1.22, w: 3.95, h: 0.08, fill: col });
    addPill(pres, ctx, { x: x + 0.20, y: 1.42, w: 0.90, h: 0.30, text: tag, fill: col, color: C_WHITE, fontSize: 9.5 });
    addTextBox(ctx, {
      x: x + 0.20,
      y: 1.80,
      w: 3.55,
      h: 0.34,
      marginPt: [0, 0, 0, 0],
      paragraphs: [{ text: pTitle, size: 13, bold: true, color: C_NAVY }],
    });
    addTextBox(ctx, {
      x: x + 0.20,
      y: 2.18,
      w: 3.55,
      h: 1.20,
      marginPt: [0, 0, 0, 0],
      paragraphs: [{ text: pBody, size: 10.8, color: C_TEXT, lineSpacing: 1.26 }],
    });
  });

  // 28nm Benchmark Strip
  addRect(pres, ctx, { x: 0.55, y: 3.68, w: 12.23, h: 0.68, fill: C_NAVY, rounded: true });
  addPill(pres, ctx, { x: 0.75, y: 3.84, w: 1.65, h: 0.36, text: "28nm 实战数据", fill: C_TEAL, color: C_WHITE, fontSize: 10 });
  addTextBox(ctx, {
    x: 2.58,
    y: 3.82,
    w: 10.0,
    h: 0.40,
    marginPt: [0, 0, 0, 0],
    valign: "middle",
    paragraphs: [
      {
        runs: [
          { text: "按模块物理位置重新分区扫描链后：  ", size: 12, color: C_SLATE_LIGHT },
          { text: "ATPG 覆盖率 +12%", size: 13.5, bold: true, color: C_TEAL_BRIGHT },
          { text: "    ｜    ", size: 12, color: C_MUTED },
          { text: "测试时间 -35%", size: 13.5, bold: true, color: C_AMBER_BRIGHT },
        ],
      },
    ],
  });

  // Table
  addTextBox(ctx, {
    x: 0.55,
    y: 4.52,
    w: 12.23,
    h: 0.32,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "扫描链平衡实操策略（物理 / 时序 / 功耗三维度）", size: 13, bold: true, color: C_NAVY }],
  });
  addStyledTable(ctx, {
    x: 0.55,
    y: 4.90,
    w: 12.23,
    headers: ["平衡技术", "适用场景", "操作要点", "预期效果"],
    rows: [
      ["物理平衡", "模块化 SoC 设计", "按模块物理位置分组划分扫描链", "减少布线拥塞，覆盖率提升 5%–10%"],
      ["时序平衡", "时序紧张设计", "将关键路径触发器分散到多条扫描链", "避免单条扫描链成为时序收敛瓶颈"],
      ["功耗平衡", "低功耗敏感设计", "交错排列触发器，避免同拍大面积翻转", "显著降低测试模式 IR Drop 与局部过热"],
    ],
    colW: [1.80, 2.40, 4.15, 3.88],
    rowH: [0.42, 0.52, 0.52, 0.52],
    headerSize: 11.0,
    cellSize: 10.5,
  });
}

function buildSlide05AtpgModelsFlow(pres) {
  const ctx = newSlide(pres);
  addHeaderFooter(
    pres,
    ctx,
    "04 · ATPG FAULT MODELS & WORKFLOW",
    "ATPG 面向四类故障模型按六步闭环生成向量，DRC 检查是刚性前置门禁",
    5
  );

  const models = [
    ["Stuck-At 固定型", "目标 ≥99%", "节点永久卡死 0 (s-a-0) 或 1 (s-a-1)，模拟断线及短路到电源/地，最经典基准模型。", C_CRIMSON, C_CRIMSON_LIGHT],
    ["Transition 转换型", "目标 ≥95%", "节点无法按时完成 0→1 或 1→0 翻转，模拟延迟缺陷，先进工艺下重要性持续上升。", C_AMBER, C_AMBER_LIGHT],
    ["Path Delay 路径延迟", "高性能必备", "特定关键路径延迟超标，用于捕获工艺波动导致的时序劣化，检测难度大但至关重要。", C_EMERALD, C_EMERALD_LIGHT],
    ["Bridging 桥接型", "深亚微米上升", "相邻金属线意外短路，模拟光刻缺陷或金属残留，在先进节点中发生率显著增加。", C_BLUE, C_BLUE_LIGHT],
  ];
  models.forEach(([mTitle, mTarget, mDesc, accent, bgLight], i) => {
    const x = 0.55 + i * 3.10;
    addRect(pres, ctx, { x, y: 1.22, w: 2.93, h: 2.46, fill: C_WHITE, line: C_BORDER, rounded: true });
    addRect(pres, ctx, { x, y: 1.22, w: 2.93, h: 0.08, fill: accent });
    addTextBox(ctx, {
      x: x + 0.16,
      y: 1.40,
      w: 2.61,
      h: 0.34,
      marginPt: [0, 0, 0, 0],
      paragraphs: [{ text: mTitle, size: 12.5, bold: true, color: C_NAVY }],
    });
    addPill(pres, ctx, { x: x + 0.16, y: 1.80, w: 1.38, h: 0.28, text: mTarget, fill: bgLight, color: accent, fontSize: 9.5 });
    addTextBox(ctx, {
      x: x + 0.16,
      y: 2.18,
      w: 2.61,
      h: 1.38,
      marginPt: [0, 0, 0, 0],
      paragraphs: [{ text: mDesc, size: 10.5, color: C_TEXT, lineSpacing: 1.26 }],
    });
  });

  addTextBox(ctx, {
    x: 0.55,
    y: 3.92,
    w: 12.23,
    h: 0.34,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "ATPG 六步核心工作流（DRC 不通过则后续流程全部阻断）", size: 13.5, bold: true, color: C_NAVY }],
  });

  const steps = [
    ["01", "读取网表", "加载综合门级网表、ATPG 库及 DRC 规则", false],
    ["02", "建 ATPG 模型", "解析电路拓扑，识别全部可测节点", false],
    ["03", "ATPG DRC 检查", "核验扫描链/时钟/三态合规；不通过即中止", true],
    ["04", "生成故障列表", "按选定故障模型枚举所有潜在故障点", false],
    ["05", "生成测试向量", "用 PODEM/FAN 算法求解激活与传播路径", false],
    ["06", "覆盖率验证", "向量仿真并统计检出故障比例", false],
  ];
  steps.forEach(([num, stTitle, stDesc, isGate], i) => {
    const x = 0.55 + i * 2.07;
    const cardBg = isGate ? C_AMBER_LIGHT : C_WHITE;
    const cardBorder = isGate ? C_AMBER : C_BORDER;
    const badgeBg = isGate ? C_AMBER : C_TEAL;
    addRect(pres, ctx, { x, y: 4.38, w: 1.86, h: 2.40, fill: cardBg, line: cardBorder, linePt: isGate ? 1.5 : 1.0, rounded: true });
    addPill(pres, ctx, { x: x + 0.14, y: 4.54, w: 0.56, h: 0.30, text: num, fill: badgeBg, color: C_WHITE, fontSize: 10, fontFace: FONT_CODE });
    if (isGate) {
      addPill(pres, ctx, { x: x + 0.78, y: 4.54, w: 0.94, h: 0.30, text: "刚性门禁", fill: C_CRIMSON, color: C_WHITE, fontSize: 8.5 });
    }
    addTextBox(ctx, {
      x: x + 0.14,
      y: 4.98,
      w: 1.58,
      h: 0.38,
      marginPt: [0, 0, 0, 0],
      paragraphs: [{ text: stTitle, size: 12, bold: true, color: C_NAVY }],
    });
    addTextBox(ctx, {
      x: x + 0.14,
      y: 5.40,
      w: 1.58,
      h: 1.24,
      marginPt: [0, 0, 0, 0],
      paragraphs: [{ text: stDesc, size: 10.2, color: C_TEXT, lineSpacing: 1.26 }],
    });
    if (i < 5) addArrowRight(pres, ctx, { x: x + 1.89, y: 5.48, w: 0.15, h: 0.18, fill: C_TEAL });
  });
}

function buildSlide06AtpgIcgTp(pres) {
  const ctx = newSlide(pres);
  addHeaderFooter(
    pres,
    ctx,
    "05 · COVERAGE TUNING (PART 1)",
    "打通 ICG 测试使能并精准插入 TP/OP，消除深层组合逻辑盲区",
    6
  );

  // Left: ICG
  addRect(pres, ctx, { x: 0.55, y: 1.22, w: 5.95, h: 5.66, fill: C_WHITE, line: C_BORDER, rounded: true });
  addRect(pres, ctx, { x: 0.55, y: 1.22, w: 5.95, h: 0.08, fill: C_AMBER });
  addTextBox(ctx, {
    x: 0.80,
    y: 1.42,
    w: 5.45,
    h: 0.38,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "技巧一 · Clock Gating (ICG) 测试支持", size: 14.5, bold: true, color: C_NAVY }],
  });
  addTextBox(ctx, {
    x: 0.80,
    y: 1.86,
    w: 5.45,
    h: 0.60,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        text: "复杂 SoC 广泛使用 ICG 降功耗，但其使能逻辑极易锁死时钟，成为覆盖率大坑。",
        size: 11.2,
        color: C_TEXT,
        lineSpacing: 1.25,
      },
    ],
  });

  const icgChecks = [
    ["检查 1", "ICG 的 TE (Test Enable) 端是否已接入 scan chain？"],
    ["检查 2", "Shift 阶段 TE 能否强制打开 ICG，确保移位时钟稳定传递？"],
    ["检查 3", "Capture 阶段 ICG 是否恢复功能逻辑控制，覆盖使能路径？"],
  ];
  icgChecks.forEach(([tag, txt], idx) => {
    const cy = 2.58 + idx * 0.78;
    addRect(pres, ctx, { x: 0.80, y: cy, w: 5.45, h: 0.66, fill: C_PAPER, line: C_BORDER, rounded: true });
    addPill(pres, ctx, { x: 0.94, y: cy + 0.17, w: 0.82, h: 0.32, text: tag, fill: C_TEAL, color: C_WHITE, fontSize: 9.5 });
    addTextBox(ctx, {
      x: 1.88,
      y: cy + 0.08,
      w: 4.25,
      h: 0.50,
      marginPt: [0, 0, 0, 0],
      valign: "middle",
      paragraphs: [{ text: txt, size: 10.8, color: C_TEXT, lineSpacing: 1.2 }],
    });
  });

  addRect(pres, ctx, { x: 0.80, y: 5.04, w: 5.45, h: 1.62, fill: C_AMBER_LIGHT, line: C_AMBER, linePt: 1.2, rounded: true });
  addPill(pres, ctx, { x: 0.98, y: 5.20, w: 1.30, h: 0.30, text: "实战血泪教训", fill: C_AMBER, color: C_WHITE, fontSize: 9.5 });
  addTextBox(ctx, {
    x: 0.98,
    y: 5.58,
    w: 5.08,
    h: 0.96,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        lineSpacing: 1.26,
        runs: [
          { text: "关键路径 ICG 务必添加 test point 或专用控制逻辑。某项目忽略此检查导致覆盖率直降 ", size: 11, color: C_TEXT },
          { text: "8%", size: 12.5, bold: true, color: C_CRIMSON },
          { text: "，团队耗时 ", size: 11, color: C_TEXT },
          { text: "2 周", size: 12, bold: true, color: C_CRIMSON },
          { text: " 才定位到根因。", size: 11, color: C_TEXT },
        ],
      },
    ],
  });

  // Right: TP/OP
  addRect(pres, ctx, { x: 6.78, y: 1.22, w: 6.00, h: 5.66, fill: C_WHITE, line: C_BORDER, rounded: true });
  addRect(pres, ctx, { x: 6.78, y: 1.22, w: 6.00, h: 0.08, fill: C_TEAL });
  addTextBox(ctx, {
    x: 7.04,
    y: 1.42,
    w: 5.48,
    h: 0.38,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "技巧二 · 主动引入 Test Point 与 Observation Point", size: 14.5, bold: true, color: C_NAVY }],
  });
  addTextBox(ctx, {
    x: 7.04,
    y: 1.86,
    w: 5.48,
    h: 0.60,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        text: "当常规 ATPG 无法穿透深层组合逻辑长路径时，借助工具插入 TP/OP 打破可测性瓶颈。",
        size: 11.2,
        color: C_TEXT,
        lineSpacing: 1.25,
      },
    ],
  });

  const tpSteps = [
    ["01 先诊断再插点", "先跑基线 ATPG 定位覆盖率损失集中区域，避免开局盲目插满。"],
    ["02 阶梯评估比例", "执行 insert_test_point 对比 1% / 2% / 3% 资源占比的覆盖率走势，选取性价比拐点。"],
    ["03 协同插入 OP", "在控制点外同步增加 Observation Point (OP)，强化深层逻辑输出端可观测性。"],
  ];
  tpSteps.forEach(([st, desc], idx) => {
    const cy = 2.58 + idx * 0.78;
    addRect(pres, ctx, { x: 7.04, y: cy, w: 5.48, h: 0.66, fill: C_PAPER, line: C_BORDER, rounded: true });
    addPill(pres, ctx, { x: 7.18, y: cy + 0.17, w: 1.38, h: 0.32, text: st, fill: C_NAVY, color: C_WHITE, fontSize: 9.5 });
    addTextBox(ctx, {
      x: 8.66,
      y: cy + 0.06,
      w: 3.74,
      h: 0.54,
      marginPt: [0, 0, 0, 0],
      valign: "middle",
      paragraphs: [{ text: desc, size: 10.4, color: C_TEXT, lineSpacing: 1.18 }],
    });
  });

  addRect(pres, ctx, { x: 7.04, y: 5.04, w: 5.48, h: 1.62, fill: C_TEAL_LIGHT, line: C_TEAL, linePt: 1.2, rounded: true });
  addPill(pres, ctx, { x: 7.22, y: 5.20, w: 1.30, h: 0.30, text: "收益与代价权衡", fill: C_TEAL, color: C_WHITE, fontSize: 9.5 });
  addTextBox(ctx, {
    x: 7.22,
    y: 5.58,
    w: 5.12,
    h: 0.96,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        text: "合理使用 TP/OP 能显著减少测试向量数量并拉升覆盖率，但会引入面积开销与潜在时序影响。核心策略是「先跑 ATPG 看缺口，再精准补点」。",
        size: 11,
        color: C_TEXT,
        lineSpacing: 1.26,
      },
    ],
  });
}

function buildSlide07AtpgSeqMulti(pres) {
  const ctx = newSlide(pres);
  addHeaderFooter(
    pres,
    ctx,
    "06 · COVERAGE TUNING (PART 2)",
    "Sequential Pattern 补齐 Non-Scan Cell 缺口，多次寻优突破启发式瓶颈",
    7
  );

  // Left: Sequential Pattern + Dark code box
  addRect(pres, ctx, { x: 0.55, y: 1.22, w: 6.50, h: 5.66, fill: C_WHITE, line: C_BORDER, rounded: true });
  addRect(pres, ctx, { x: 0.55, y: 1.22, w: 6.50, h: 0.08, fill: C_TEAL });
  addTextBox(ctx, {
    x: 0.80,
    y: 1.42,
    w: 6.00,
    h: 0.38,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "技巧三 · Sequential Pattern 攻克 Non-Scan Cell", size: 14, bold: true, color: C_NAVY }],
  });
  addTextBox(ctx, {
    x: 0.80,
    y: 1.86,
    w: 6.00,
    h: 1.28,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        spaceAfter: 6,
        lineSpacing: 1.24,
        runs: [
          { text: "痛点：", size: 11, bold: true, color: C_CRIMSON },
          { text: "时钟门控、异步复位路径、模拟接口寄存器等 non-scan cell 无法直接扫描控制；28nm 以下单个单元即可令数百万门设计覆盖率掉 ", size: 11, color: C_TEXT },
          { text: "5%–10%", size: 11.5, bold: true, color: C_CRIMSON },
          { text: "。", size: 11, color: C_TEXT },
        ],
      },
      {
        spaceAfter: 0,
        lineSpacing: 1.24,
        runs: [
          { text: "解法：", size: 11, bold: true, color: C_TEAL },
          { text: "利用多拍时钟序列激活并观测状态，通常可补回大半覆盖率损失。", size: 11, color: C_TEXT },
        ],
      },
    ],
  });

  addRect(pres, ctx, { x: 0.80, y: 3.24, w: 6.00, h: 3.42, fill: C_NAVY_MID, line: "2D3F5B", rounded: true });
  addPill(pres, ctx, { x: 0.98, y: 3.38, w: 1.80, h: 0.28, text: "Tessent 配置参考", fill: C_TEAL, color: C_WHITE, fontSize: 9 });
  const codeLines = [
    ["# 设置 ATPG 引擎为全速模式", C_SLATE_LIGHT],
    ["set_atpg_mode fullspeed", C_TEAL_BRIGHT],
    ["# 启用时序模式，同时保留基础扫描模式", C_SLATE_LIGHT],
    ["set_pattern_type -basic on -sequential on", C_TEAL_BRIGHT],
    ["# 设置时序深度（按复杂度通常取 4-8）", C_SLATE_LIGHT],
    ["set_atpg_sequential_depth 4", C_AMBER_BRIGHT],
    ["# 查看不同 depth 下的预期覆盖率", C_SLATE_LIGHT],
    ["report_sequential_fault_depth", C_TEAL_BRIGHT],
  ];
  addTextBox(ctx, {
    x: 0.98,
    y: 3.76,
    w: 5.68,
    h: 2.78,
    marginPt: [0, 0, 0, 0],
    paragraphs: codeLines.map(([ln, col]) => ({
      text: ln,
      size: 10.2,
      bold: col !== C_SLATE_LIGHT,
      color: col,
      font: FONT_CODE,
      spaceAfter: 4,
    })),
  });

  // Right: Multi-run strategy
  addRect(pres, ctx, { x: 7.25, y: 1.22, w: 5.53, h: 5.66, fill: C_WHITE, line: C_BORDER, rounded: true });
  addRect(pres, ctx, { x: 7.25, y: 1.22, w: 5.53, h: 0.08, fill: C_BLUE });
  addTextBox(ctx, {
    x: 7.50,
    y: 1.42,
    w: 5.05,
    h: 0.38,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "技巧四 · 多次 Pattern 生成寻优策略", size: 14, bold: true, color: C_NAVY }],
  });
  addTextBox(ctx, {
    x: 7.50,
    y: 1.86,
    w: 5.05,
    h: 0.72,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        text: "ATPG 搜索依赖启发式算法并带有随机性，单次运行往往停留在局部次优解，需要工程化多轮寻优。",
        size: 11.2,
        color: C_TEXT,
        lineSpacing: 1.26,
      },
    ],
  });

  const multiCards = [
    ["多轮执行择优", "对同一网表设计多次运行 create_pattern，对比各轮报告并保留覆盖率最高的结果。", C_TEAL],
    ["切换 Seeding 与排序", "调整不同的随机种子（seeding）策略与 pattern ordering 组合，跳出启发式局部最优。", C_BLUE],
    ["专攻 EAB 故障", "对于编码容量或求解顺序敏感的 EAB (Encoding Abort) 类故障，多次重排收效尤为显著。", C_AMBER],
  ];
  multiCards.forEach(([mTitle, mDesc, col], idx) => {
    const cy = 2.74 + idx * 1.32;
    addRect(pres, ctx, { x: 7.50, y: cy, w: 5.05, h: 1.16, fill: C_PAPER, line: C_BORDER, rounded: true });
    addRect(pres, ctx, { x: 7.50, y: cy, w: 0.08, h: 1.16, fill: col });
    addTextBox(ctx, {
      x: 7.74,
      y: cy + 0.12,
      w: 4.65,
      h: 0.30,
      marginPt: [0, 0, 0, 0],
      paragraphs: [{ text: mTitle, size: 12, bold: true, color: col }],
    });
    addTextBox(ctx, {
      x: 7.74,
      y: cy + 0.44,
      w: 4.65,
      h: 0.64,
      marginPt: [0, 0, 0, 0],
      paragraphs: [{ text: mDesc, size: 10.8, color: C_TEXT, lineSpacing: 1.24 }],
    });
  });
}

function buildSlide08CoverageReport(pres) {
  const ctx = newSlide(pres);
  addHeaderFooter(
    pres,
    ctx,
    "07 · ATPG COVERAGE REPORT DIAGNOSIS",
    "拆解六类未测故障定位根因，先严格区分 AU（进不去）与 AN（出不来）",
    8
  );

  addStyledTable(ctx, {
    x: 0.55,
    y: 1.22,
    w: 12.23,
    headers: ["Fault 类别", "英文全称与含义", "排查与处理建议"],
    rows: [
      ["AU", "Auto-Uncontrollable（自动不可控）", "检查扫描链连接完整性、时钟与复位控制信号是否生效"],
      ["AN", "Auto-Unobservable（自动不可观测）", "检查扫描链输出端连接，必要时增设 Observation Point"],
      ["UC", "Uncontrolled（不可控）", "核查主输入端口约束配置、Blackbox 模块边界处理"],
      ["UO", "Unobserved（不可观测）", "核查主输出端口连接、确认扫描链无断裂或旁路阻断"],
      ["EAB", "Encoding Abort（编码容量不足放弃）", "增加 EDT channel 数量、适当调大工具 abort limit"],
      ["TC", "Timing Critical（时序关键路径难测）", "与前端及测试团队协商，采用功能测试向量补充覆盖"],
    ],
    colW: [1.45, 4.45, 6.33],
    rowH: [0.46, 0.60, 0.60, 0.60, 0.60, 0.60, 0.60],
    headerSize: 11.0,
    cellSize: 10.8,
    firstColFont: FONT_CODE,
    firstColColor: C_TEAL,
  });

  addRect(pres, ctx, { x: 0.55, y: 5.46, w: 5.95, h: 1.42, fill: C_AMBER_LIGHT, line: C_AMBER, linePt: 1.2, rounded: true });
  addPill(pres, ctx, { x: 0.78, y: 5.64, w: 1.55, h: 0.34, text: "AU = 控制端问题", fill: C_AMBER, color: C_WHITE, fontSize: 10.5 });
  addTextBox(ctx, {
    x: 0.78,
    y: 6.06,
    w: 5.50,
    h: 0.72,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        text: "核心特征是「测试激励进不去」。排查应沿时钟树、异步复位约束、scan_enable 穿透与输入端口约束顺藤摸瓜。",
        size: 11,
        color: C_TEXT,
        lineSpacing: 1.24,
      },
    ],
  });

  addRect(pres, ctx, { x: 6.83, y: 5.46, w: 5.95, h: 1.42, fill: C_TEAL_LIGHT, line: C_TEAL, linePt: 1.2, rounded: true });
  addPill(pres, ctx, { x: 7.06, y: 5.64, w: 1.55, h: 0.34, text: "AN = 观测端问题", fill: C_TEAL, color: C_WHITE, fontSize: 10.5 });
  addTextBox(ctx, {
    x: 7.06,
    y: 6.06,
    w: 5.50,
    h: 0.72,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        text: "核心特征是「故障响应出不来」。两者定位思路截然不同切忌混淆，应检查输出链路或定点插入 Observation Point。",
        size: 11,
        color: C_TEXT,
        lineSpacing: 1.24,
      },
    ],
  });
}

function buildSlide09BistMbist(pres) {
  const ctx = newSlide(pres);
  addHeaderFooter(
    pres,
    ctx,
    "08 · BIST & MBIST",
    "BIST 降低 ATE 机台依赖，MBIST 借 March 算法守住 99.99% 车规修复红线",
    9
  );

  // Top-left: BIST Architecture + signals
  addRect(pres, ctx, { x: 0.55, y: 1.22, w: 6.30, h: 2.72, fill: C_WHITE, line: C_BORDER, rounded: true });
  addTextBox(ctx, {
    x: 0.78,
    y: 1.34,
    w: 5.85,
    h: 0.32,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "片上自检系统 (BIST) 核心架构与 MBIST 状态信号", size: 13, bold: true, color: C_NAVY }],
  });

  const bistBlocks = [
    ["TPG", "LFSR 伪随机序列", C_TEAL],
    ["CUT", "被测功能逻辑", C_NAVY],
    ["ORA", "MISR 签名压缩", C_BLUE],
  ];
  bistBlocks.forEach(([bCode, bSub, bCol], i) => {
    const bx = 0.78 + i * 1.62;
    addRect(pres, ctx, { x: bx, y: 1.76, w: 1.32, h: 0.88, fill: C_PAPER, line: bCol, linePt: 1.3, rounded: true });
    addTextBox(ctx, {
      x: bx + 0.06,
      y: 1.84,
      w: 1.20,
      h: 0.72,
      marginPt: [0, 0, 0, 0],
      paragraphs: [
        { text: bCode, size: 12.5, bold: true, color: bCol, font: FONT_CODE, align: "center", spaceAfter: 3 },
        { text: bSub, size: 9.2, color: C_TEXT, align: "center" },
      ],
    });
    addArrowRight(pres, ctx, { x: bx + 1.36, y: 2.11, w: 0.22, h: 0.16, fill: C_MUTED });
  });
  addPill(pres, ctx, { x: 5.66, y: 1.94, w: 0.98, h: 0.52, text: "Pass /\nFail", fill: C_EMERALD_LIGHT, color: C_EMERALD, fontSize: 10, fontFace: FONT_CODE, line: C_EMERALD });

  addTextBox(ctx, {
    x: 0.78,
    y: 2.78,
    w: 5.85,
    h: 0.26,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "Tessent MBIST 关键指示信号", size: 10.5, bold: true, color: C_NAVY }],
  });

  const sigs = [
    ["RUN", "Controller 进入测试态", C_TEAL, C_TEAL_LIGHT],
    ["GO", "1=输出向量 / 0=Fail", C_AMBER, C_AMBER_LIGHT],
    ["DONE", "测试结束，与 GO 合判", C_NAVY, "E2E8F0"],
  ];
  sigs.forEach(([sName, sDesc, sCol, sBg], i) => {
    const sx = 0.78 + i * 1.96;
    addRect(pres, ctx, { x: sx, y: 3.08, w: 1.88, h: 0.72, fill: sBg, line: sCol, linePt: 0.9, rounded: true });
    addTextBox(ctx, {
      x: sx + 0.08,
      y: 3.14,
      w: 1.72,
      h: 0.60,
      marginPt: [0, 0, 0, 0],
      paragraphs: [
        { text: sName, size: 10.5, bold: true, color: sCol, font: FONT_CODE, align: "center", spaceAfter: 2 },
        { text: sDesc, size: 8.8, color: C_TEXT, align: "center" },
      ],
    });
  });

  // Top-right: Native Horizontal Bar Chart
  addRect(pres, ctx, { x: 7.05, y: 1.22, w: 5.73, h: 2.72, fill: C_WHITE, line: C_BORDER, rounded: true });
  addTextBox(ctx, {
    x: 7.26,
    y: 1.34,
    w: 5.30,
    h: 0.32,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "MBIST 主流测试算法复杂度对比（×N 操作数）", size: 12.5, bold: true, color: C_NAVY }],
  });

  addChartRec(
    ctx,
    pres.ChartType.bar,
    [
      {
        name: "复杂度 (N)",
        labels: ["Checkerboard", "March C-", "March C+", "March LR"],
        values: [4, 10, 14, 22],
      },
    ],
    {
      x: 7.18,
      y: 1.68,
      w: 5.45,
      h: 2.18,
      barDir: "bar",
      barGapWidthPct: 65,
      chartColors: [C_TEAL],
      showLegend: false,
      showValue: true,
      dataLabelPosition: "outEnd",
      dataLabelFormatCode: '0"N"',
      dataLabelFontFace: FONT_CODE,
      dataLabelFontSize: 10,
      dataLabelColor: C_NAVY,
      valAxisMinVal: 0,
      valAxisMaxVal: 26,
      valAxisLabelFontFace: FONT_CODE,
      valAxisLabelFontSize: 9,
      valAxisLabelColor: C_MUTED,
      catAxisLabelFontFace: FONT_CODE,
      catAxisLabelFontSize: 9.5,
      catAxisLabelColor: C_TEXT,
      valGridLine: { color: "E2E8F0", size: 0.5 },
    },
    "mbist_complexity_bar_chart"
  );

  // Bottom table + 99.99% card
  addStyledTable(ctx, {
    x: 0.55,
    y: 4.12,
    w: 9.25,
    headers: ["算法", "复杂度", "检测故障类型", "适用场景"],
    rows: [
      ["March C-", "10N", "固定故障、转换故障、地址故障", "通用 SRAM 阵列测试"],
      ["March C+", "14N", "March C- 全部 + 读干扰故障", "高密度 SRAM 测试"],
      ["March LR", "22N", "March C+ 全部 + 单元耦合故障", "先进工艺高密度 SRAM"],
      ["Checkerboard", "4N", "相邻单元间耦合故障", "产线快速筛查测试"],
    ],
    colW: [1.75, 1.05, 3.65, 2.80],
    rowH: [0.44, 0.58, 0.58, 0.58, 0.58],
    headerSize: 10.5,
    cellSize: 10.2,
    firstColFont: FONT_CODE,
    firstColColor: C_NAVY,
  });

  addRect(pres, ctx, { x: 10.00, y: 4.12, w: 2.78, h: 2.76, fill: C_NAVY, rounded: true });
  addPill(pres, ctx, { x: 10.22, y: 4.34, w: 1.50, h: 0.30, text: "安全关键红线", fill: C_AMBER, color: C_WHITE, fontSize: 9.5 });
  addTextBox(ctx, {
    x: 10.22,
    y: 4.76,
    w: 2.34,
    h: 0.58,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "99.99%", size: 28, bold: true, color: C_TEAL_BRIGHT, font: FONT_CODE }],
  });
  addTextBox(ctx, {
    x: 10.22,
    y: 5.40,
    w: 2.34,
    h: 1.32,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      {
        text: "汽车电子等安全关键领域的 MBIST 修复率要求。近乎零漏检，对算法深度与测试时间控制提出极高挑战。",
        size: 10.5,
        color: C_SLATE_LIGHT,
        lineSpacing: 1.26,
      },
    ],
  });
}

function buildSlide10Jtag(pres) {
  const ctx = newSlide(pres);
  addHeaderFooter(
    pres,
    ctx,
    "09 · JTAG BOUNDARY SCAN (IEEE 1149.1)",
    "JTAG 用 5 根引脚驱动 16 态 TAP 状态机，统一板级互连与片内 DFT 入口",
    10
  );

  addRect(pres, ctx, { x: 0.55, y: 1.22, w: 5.15, h: 2.75, fill: C_WHITE, line: C_BORDER, rounded: true });
  addTextBox(ctx, {
    x: 0.78,
    y: 1.36,
    w: 4.70,
    h: 0.34,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "JTAG 五根专用引脚", size: 13.5, bold: true, color: C_NAVY }],
  });

  const pins = [
    ["TCK", "测试时钟输入", C_NAVY],
    ["TMS", "TAP 状态转移控制", C_TEAL],
    ["TDI", "串行测试数据输入", C_BLUE],
    ["TDO", "串行测试数据输出", C_BLUE],
    ["TRST", "测试逻辑异步复位", C_AMBER],
  ];
  pins.forEach(([pin, pDesc, col], idx) => {
    const py = 1.80 + idx * 0.40;
    addPill(pres, ctx, { x: 0.78, y: py, w: 0.88, h: 0.32, text: pin, fill: col, color: C_WHITE, fontSize: 10, fontFace: FONT_CODE });
    addTextBox(ctx, {
      x: 1.78,
      y: py + 0.02,
      w: 3.70,
      h: 0.28,
      marginPt: [0, 0, 0, 0],
      valign: "middle",
      paragraphs: [{ text: pDesc, size: 11, color: C_TEXT }],
    });
  });

  addRect(pres, ctx, { x: 0.55, y: 4.14, w: 5.15, h: 2.74, fill: C_WHITE, line: C_BORDER, rounded: true });
  addRect(pres, ctx, { x: 0.55, y: 4.14, w: 5.15, h: 0.08, fill: C_TEAL });
  addTextBox(ctx, {
    x: 0.78,
    y: 4.32,
    w: 4.70,
    h: 0.34,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "16 态 TAP 控制器常用路径", size: 13.5, bold: true, color: C_NAVY }],
  });
  addTextBox(ctx, {
    x: 0.78,
    y: 4.70,
    w: 4.70,
    h: 0.44,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "由 TMS 信号逐拍驱动状态转移，工程中最核心的两条路径：", size: 10.8, color: C_TEXT }],
  });

  addRect(pres, ctx, { x: 0.78, y: 5.24, w: 4.70, h: 0.68, fill: C_TEAL_LIGHT, line: C_TEAL, rounded: true });
  addTextBox(ctx, {
    x: 0.94,
    y: 5.30,
    w: 4.38,
    h: 0.56,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      { text: "Shift-IR → Update-IR", size: 11.5, bold: true, color: C_TEAL, font: FONT_CODE, spaceAfter: 2 },
      { text: "加载指令寄存器，选定当前芯片测试模式", size: 10.2, color: C_TEXT },
    ],
  });

  addRect(pres, ctx, { x: 0.78, y: 6.04, w: 4.70, h: 0.68, fill: C_BLUE_LIGHT, line: C_BLUE, rounded: true });
  addTextBox(ctx, {
    x: 0.94,
    y: 6.10,
    w: 4.38,
    h: 0.56,
    marginPt: [0, 0, 0, 0],
    paragraphs: [
      { text: "Shift-DR → Update-DR", size: 11.5, bold: true, color: C_BLUE, font: FONT_CODE, spaceAfter: 2 },
      { text: "移位数据寄存器，执行具体测试激励与回读", size: 10.2, color: C_TEXT },
    ],
  });

  // Right table
  addTextBox(ctx, {
    x: 5.92,
    y: 1.22,
    w: 6.86,
    h: 0.34,
    marginPt: [0, 0, 0, 0],
    paragraphs: [{ text: "JTAG 在 DFT 中的五大典型应用指令", size: 14, bold: true, color: C_NAVY }],
  });
  addStyledTable(ctx, {
    x: 5.92,
    y: 1.64,
    w: 6.86,
    headers: ["应用模式", "指令类型", "功能描述"],
    rows: [
      ["EXTEST", "外部测试指令", "测试芯片引脚与 PCB 板级走线的互连质量（开路/短路）"],
      ["INTEST", "内部测试指令", "配合片内扫描链测试芯片内部数字逻辑"],
      ["BYPASS", "旁路指令", "将当前芯片缩短为 1-bit 旁路，快速测试菊花链其他芯片"],
      ["IDCODE", "设备识别指令", "读取芯片唯一器件 ID，用于产线版本识别与管理"],
      ["USERCODE", "用户自定义指令", "承载扩展 DFT 能力，如触发 MBIST、读取熔丝状态等"],
    ],
    colW: [1.42, 1.72, 3.72],
    rowH: [0.50, 0.94, 0.94, 0.94, 0.94, 0.98],
    headerSize: 11.0,
    cellSize: 10.8,
    firstColFont: FONT_CODE,
    firstColColor: C_TEAL,
  });
}

function buildSlide11Pitfalls(pres) {
  const ctx = newSlide(pres);
  addHeaderFooter(
    pres,
    ctx,
    "10 · COMMON PITFALLS & MITIGATION",
    "规避扫描链断裂、总线竞争与覆盖率虚高等五大工程陷阱",
    11
  );

  const traps = [
    [
      "01",
      "扫描链断裂",
      C_CRIMSON,
      "症状：ATPG 报大量 AU/UC，覆盖率异常低。\n根因：链上存在未接通 FF，或 scan_enable 未传到底层。",
      "执行 report_scan_chain 核验每条链完整性；检查 scan_mode 是否穿透所有设计层次。",
    ],
    [
      "02",
      "三态总线竞争",
      C_CRIMSON,
      "症状：测试模式下芯片异常发热甚至烧毁。\n根因：扫描态三态控制端浮动，导致多驱动器同时导通。",
      "在三态使能端插入 MUX，在 scan_mode 下将控制端固定为安全的逻辑 0 或 1。",
    ],
    [
      "03",
      "异步复位不可控",
      C_AMBER,
      "症状：部分触发器状态在测试模式下随机翻转。\n根因：异步复位信号（reset_n）在扫描态未受约束。",
      "添加额外门控逻辑，确保异步复位/置位端在 scan_mode 下保持非有效状态。",
    ],
    [
      "04",
      "测试功耗超标",
      C_AMBER,
      "症状：测试功耗达功能模式 3 倍以上，引发 IR Drop 与过热。\n根因：移位期全芯片 FF 同步翻转产生巨大瞬态电流。",
      "移位期间启用时钟门控抑制无关时钟活动，并配合低功耗扫描压缩方案。",
    ],
    [
      "05",
      "覆盖率虚高",
      C_BLUE,
      "症状：ATPG 报告 99% 覆盖率，但产线样品仍频繁漏检。\n根因：只关注 Stuck-At，忽视 Transition 与 Bridge 缺陷。",
      "建立包含 Stuck-At、Transition、Path Delay 与 Bridge 的多模型综合评估体系。",
    ],
  ];

  addRect(pres, ctx, { x: 0.55, y: 1.18, w: 12.23, h: 0.36, fill: C_NAVY, rounded: true });
  addTextBox(ctx, { x: 0.72, y: 1.22, w: 2.20, h: 0.28, marginPt: [0, 0, 0, 0], paragraphs: [{ text: "常见工程陷阱", size: 10.5, bold: true, color: C_WHITE }] });
  addTextBox(ctx, { x: 3.05, y: 1.22, w: 4.95, h: 0.28, marginPt: [0, 0, 0, 0], paragraphs: [{ text: "典型症状与根因定位", size: 10.5, bold: true, color: C_WHITE }] });
  addTextBox(ctx, { x: 8.20, y: 1.22, w: 4.40, h: 0.28, marginPt: [0, 0, 0, 0], paragraphs: [{ text: "排查与规避策略", size: 10.5, bold: true, color: C_TEAL_BRIGHT }] });

  traps.forEach(([num, title, col, symp, fix], idx) => {
    const y = 1.62 + idx * 1.06;
    addRect(pres, ctx, { x: 0.55, y, w: 12.23, h: 0.96, fill: C_WHITE, line: C_BORDER, rounded: true });
    addRect(pres, ctx, { x: 0.55, y, w: 0.08, h: 0.96, fill: col });
    addPill(pres, ctx, { x: 0.75, y: y + 0.14, w: 0.44, h: 0.28, text: num, fill: col, color: C_WHITE, fontSize: 9.5, fontFace: FONT_CODE });
    addTextBox(ctx, {
      x: 0.75,
      y: y + 0.46,
      w: 2.15,
      h: 0.40,
      marginPt: [0, 0, 0, 0],
      paragraphs: [{ text: title, size: 12, bold: true, color: C_NAVY }],
    });
    const sympLines = symp.split("\n");
    addTextBox(ctx, {
      x: 3.05,
      y: y + 0.08,
      w: 4.95,
      h: 0.80,
      marginPt: [0, 0, 0, 0],
      valign: "middle",
      paragraphs: sympLines.map((ln, li) => ({
        text: ln,
        size: 10.2,
        color: C_TEXT,
        lineSpacing: 1.2,
        spaceAfter: li === 0 ? 3 : 0,
      })),
    });
    addRect(pres, ctx, { x: 8.12, y: y + 0.10, w: 4.52, h: 0.76, fill: C_EMERALD_LIGHT, line: "BBF7D0", rounded: true });
    addTextBox(ctx, {
      x: 8.24,
      y: y + 0.12,
      w: 4.28,
      h: 0.72,
      marginPt: [0, 0, 0, 0],
      valign: "middle",
      paragraphs: [{ text: fix, size: 10.2, color: C_EMERALD, lineSpacing: 1.2 }],
    });
  });
}

function buildSlide12GrowthClosing(pres) {
  const ctx = newSlide(pres);
  addHeaderFooter(
    pres,
    ctx,
    "11 · CAREER PATH & TAKEAWAYS",
    "从「跑通工具」迈向「连接设计与测试的桥梁」，守住芯片质量底线",
    12
  );

  const stages = [
    ["初级 · 0–2 年", "入门期", "掌握扫描链插入、ATPG 基础流程", "跑通工具 flow、生成合格测试向量", "0D9488"],
    ["中级 · 3–5 年", "成长期", "覆盖率优化、故障诊断、跨团队协作", "解决复杂覆盖率缺口、压缩测试时间", C_TEAL],
    ["高级 · 5–8 年", "成熟期", "架构设计、测试策略制定、工具二次开发", "制定项目级 DFT 方案、开发自动化脚本", "0F5275"],
    ["专家 · 8 年+", "领军期", "前沿技术跟踪、团队培养、行业标准参与", "研究 AI 辅助测试、参与 IEEE 标准制定", C_NAVY],
  ];
  stages.forEach(([stYr, stTag, req, task, hdrCol], i) => {
    const x = 0.55 + i * 3.10;
    addRect(pres, ctx, { x, y: 1.22, w: 2.93, h: 2.48, fill: C_WHITE, line: C_BORDER, rounded: true });
    addRect(pres, ctx, { x, y: 1.22, w: 2.93, h: 0.54, fill: hdrCol, rounded: true });
    addTextBox(ctx, {
      x: x + 0.14,
      y: 1.31,
      w: 1.75,
      h: 0.36,
      marginPt: [0, 0, 0, 0],
      valign: "middle",
      paragraphs: [{ text: stYr, size: 12, bold: true, color: C_WHITE }],
    });
    addPill(pres, ctx, { x: x + 1.98, y: 1.34, w: 0.80, h: 0.28, text: stTag, fill: C_WHITE, color: hdrCol, fontSize: 9 });
    addTextBox(ctx, {
      x: x + 0.16,
      y: 1.88,
      w: 2.61,
      h: 1.70,
      marginPt: [0, 0, 0, 0],
      paragraphs: [
        { text: "核心能力", size: 9.5, bold: true, color: C_MUTED, spaceAfter: 2 },
        { text: req, size: 10.8, bold: true, color: C_NAVY, spaceAfter: 10, lineSpacing: 1.22 },
        { text: "典型任务", size: 9.5, bold: true, color: C_MUTED, spaceAfter: 2 },
        { text: task, size: 10.5, color: C_TEXT, lineSpacing: 1.22 },
      ],
    });
  });

  const advices = [
    ["吃透电路与模型", "不止步于跑通工具，深挖电路结构与多故障模型机理", C_TEAL],
    ["练就报告诊断力", "从覆盖率报告定位设计根因，而不是只盯着总分数", C_BLUE],
    ["打通设计与产线", "向上理解前端设计意图，向下贴近产线测试真实痛点", C_AMBER],
  ];
  advices.forEach(([aTitle, aDesc, col], i) => {
    const x = 0.55 + i * 4.14;
    addRect(pres, ctx, { x, y: 3.88, w: 3.95, h: 1.12, fill: C_WHITE, line: C_BORDER, rounded: true });
    addRect(pres, ctx, { x, y: 3.88, w: 0.08, h: 1.12, fill: col });
    addTextBox(ctx, {
      x: x + 0.22,
      y: 3.98,
      w: 3.55,
      h: 0.92,
      marginPt: [0, 0, 0, 0],
      paragraphs: [
        { text: aTitle, size: 12, bold: true, color: col, spaceAfter: 4 },
        { text: aDesc, size: 10.5, color: C_TEXT, lineSpacing: 1.22 },
      ],
    });
  });

  addRect(pres, ctx, { x: 0.55, y: 5.18, w: 12.23, h: 1.68, fill: C_NAVY, rounded: true });
  addRect(pres, ctx, { x: 0.80, y: 5.42, w: 0.08, h: 1.20, fill: C_TEAL_BRIGHT });
  addTextBox(ctx, {
    x: 1.08,
    y: 5.36,
    w: 11.40,
    h: 1.34,
    marginPt: [0, 0, 0, 0],
    valign: "middle",
    paragraphs: [
      {
        text: "「覆盖率数字背后连接的是实实在在的芯片良品率与财务报表上的成本节约。」",
        size: 15.5,
        bold: true,
        color: C_WHITE,
        spaceAfter: 8,
      },
      {
        text: "一个扎实的覆盖率报告，意味着产线上更少的报废、更低的测试成本与更高的客户满意度——这就是 DFT 工程师不可替代的核心价值。",
        size: 11.8,
        color: C_SLATE_LIGHT,
        lineSpacing: 1.28,
      },
    ],
  });
}

async function main() {
  const pres = new PptxGenJS();
  pres.layout = "LAYOUT_WIDE";
  pres.author = "全栈芯片工程师 / P老师 (总结整理)";
  pres.title = "DFT 可测性设计实战指南";

  buildSlide01Cover(pres);
  buildSlide02WhyDft(pres);
  buildSlide03ScanChain(pres);
  buildSlide04ScanPrinciples(pres);
  buildSlide05AtpgModelsFlow(pres);
  buildSlide06AtpgIcgTp(pres);
  buildSlide07AtpgSeqMulti(pres);
  buildSlide08CoverageReport(pres);
  buildSlide09BistMbist(pres);
  buildSlide10Jtag(pres);
  buildSlide11Pitfalls(pres);
  buildSlide12GrowthClosing(pres);

  fs.writeFileSync(OUT_MANIFEST, JSON.stringify(manifest, null, 2), "utf8");
  await pres.writeFile({ fileName: OUT_PPTX });
  console.log(`Saved ${manifest.slides.length} slides to ${OUT_PPTX}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
