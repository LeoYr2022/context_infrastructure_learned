# -*- coding: utf-8 -*-
"""Manifest-driven PIL geometry, chart, overflow, and overlap audit."""

import json
from pathlib import Path
from PIL import ImageFont

MANIFEST_PATH = Path(__file__).resolve().parent / "layout_manifest.json"
FONT_CN_PATH = r"C:\Windows\Fonts\msyh.ttc"
FONT_CODE_PATH = r"C:\Windows\Fonts\consola.ttf"

SLIDE_W_IN = 13.333
SLIDE_H_IN = 7.5
FOOTER_TOP_IN = 7.05

_font_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def get_font(font_name: str | None, pt: float) -> ImageFont.FreeTypeFont:
    path = FONT_CODE_PATH if font_name and "consola" in font_name.lower() else FONT_CN_PATH
    px = max(8, int(round(pt * 4)))
    key = (path, px)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, px)
    return _font_cache[key]


def text_w_pt(text: str, font_name: str | None, pt: float) -> float:
    return get_font(font_name, pt).getlength(text) / 4.0


def wrap_segment_lines(runs: list[dict], width_pt: float) -> int:
    tokens: list[tuple[str, str | None, float]] = []
    for r in runs:
        txt = r.get("text", "")
        fname = r.get("fontFace", "Microsoft YaHei")
        pt = float(r.get("fontSize", 11.5))
        buf = ""
        for ch in txt:
            if ord(ch) < 0x2E80 and ch != " ":
                buf += ch
            else:
                if buf:
                    tokens.append((buf, fname, pt))
                    buf = ""
                tokens.append((ch, fname, pt))
        if buf:
            tokens.append((buf, fname, pt))

    if not tokens:
        return 1
    lines = 1
    cur = 0.0
    for tok, fname, pt in tokens:
        w = text_w_pt(tok, fname, pt)
        if cur + w > width_pt and cur > 0:
            lines += 1
            cur = 0.0 if tok == " " else w
        else:
            cur += w
    return lines


def para_height_pt(para: dict, width_pt: float) -> float:
    runs = para.get("runs", [])
    full_txt = "".join(r.get("text", "") for r in runs)
    if not full_txt.strip():
        return 0.0

    # Split across explicit '\n'
    segments: list[list[dict]] = [[]]
    for r in runs:
        parts = r.get("text", "").split("\n")
        for pi, part in enumerate(parts):
            if pi > 0:
                segments.append([])
            if part:
                segments[-1].append({**r, "text": part})

    line_sp = float(para.get("lineSpacing", 1.22))
    total_pt = 0.0
    for seg_runs in segments:
        max_pt = max((float(r.get("fontSize", 11.5)) for r in seg_runs), default=11.5)
        n_lines = wrap_segment_lines(seg_runs, max(20.0, width_pt))
        total_pt += n_lines * max_pt * max(1.18, line_sp)
    total_pt += float(para.get("spaceAfterPt", 0.0))
    return total_pt


def boxes_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float], tol: float = 0.02) -> bool:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    if ax2 <= bx1 + tol or bx2 <= ax1 + tol:
        return False
    if ay2 <= by1 + tol or by2 <= ay1 + tol:
        return False
    return True


def main() -> int:
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    slides = data.get("slides", [])
    issues: list[str] = []

    if len(slides) != 12:
        issues.append(f"Expected 12 slides, got {len(slides)}")

    for expected_si in (2, 9):
        if expected_si <= len(slides):
            has_chart = any(it["type"] == "chart" for it in slides[expected_si - 1]["items"])
            if not has_chart:
                issues.append(f"Slide {expected_si}: missing expected native chart")

    for sl in slides:
        si = sl["index"]
        text_boxes: list[tuple[tuple[float, float, float, float], str]] = []

        for idx, it in enumerate(sl["items"]):
            x, y, w, h = it["x"], it["y"], it["w"], it["h"]
            r, b = x + w, y + h

            if x < -0.01 or y < -0.01 or r > SLIDE_W_IN + 0.02 or b > SLIDE_H_IN + 0.02:
                issues.append(f"Slide {si} item#{idx} ({it['type']}): out of bounds [{x:.2f}, {y:.2f}, {r:.2f}, {b:.2f}]")

            if it["type"] == "textbox" and it.get("hasText"):
                mt, mr, mb, ml = it.get("marginPt", [1, 2, 1, 2])
                w_pt = w * 72.0 - ml - mr
                h_pt = h * 72.0 - mt - mb
                paras = it.get("paragraphs", [])
                used_pt = sum(para_height_pt(p, w_pt) for p in paras)
                preview = "".join(rn.get("text", "") for p in paras for rn in p.get("runs", []))[:35]
                text_boxes.append(((x, y, r, b), preview))
                if used_pt > h_pt * 1.05:
                    issues.append(
                        f"Slide {si}: textbox overflow est {used_pt:.1f}pt > avail {h_pt:.1f}pt :: {preview!r}"
                    )

            elif it["type"] == "table":
                text_boxes.append(((x, y, r, b), f"TABLE({len(it['rows'])}rows)"))
                mt, mr, mb, ml = it.get("marginPt", [3, 6, 3, 6])
                colW = it["colW"]
                rowH = it["rowH"]
                all_rows = [it["headers"]] + it["rows"]
                total_h_in = 0.0
                for ri, (row_vals, rh_in) in enumerate(zip(all_rows, rowH)):
                    rh_pt = rh_in * 72.0
                    need_pt = 0.0
                    for ci, val in enumerate(row_vals):
                        cw_pt = colW[ci] * 72.0 - ml - mr
                        pt_sz = it["headerSize"] if ri == 0 else it["cellSize"]
                        fname = it["firstColFont"] if (ri > 0 and ci == 0) else "Microsoft YaHei"
                        ch_pt = para_height_pt(
                            {
                                "lineSpacing": 1.22,
                                "spaceAfterPt": 0,
                                "runs": [{"text": val, "fontSize": pt_sz, "fontFace": fname}],
                            },
                            cw_pt,
                        ) + mt + mb
                        need_pt = max(need_pt, ch_pt)
                    if need_pt > rh_pt * 1.05:
                        issues.append(
                            f"Slide {si} table row {ri}: cell text est {need_pt:.1f}pt > row {rh_pt:.1f}pt"
                        )
                    total_h_in += max(rh_in, need_pt / 72.0)
                if y + total_h_in > FOOTER_TOP_IN:
                    issues.append(
                        f"Slide {si}: table bottom est {y + total_h_in:.2f}\" > footer top {FOOTER_TOP_IN}\""
                    )

        for i in range(len(text_boxes)):
            for j in range(i + 1, len(text_boxes)):
                ba, ta = text_boxes[i]
                bb, tb = text_boxes[j]
                if boxes_overlap(ba, bb):
                    issues.append(
                        f"Slide {si}: overlapping text shapes {ta!r} {tuple(round(v, 2) for v in ba)} "
                        f"vs {tb!r} {tuple(round(v, 2) for v in bb)}"
                    )

    if issues:
        print(f"AUDIT FAILED ({len(issues)} issues):")
        for iss in issues:
            print(" -", iss)
        return 1
    print("AUDIT PASSED: 12 slides, 2 native charts, 0 overflow, 0 overlap, 0 OOB issues.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
