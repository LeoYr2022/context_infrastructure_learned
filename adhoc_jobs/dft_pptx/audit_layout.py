# -*- coding: utf-8 -*-
"""Layout audit: estimate text overflow in each textbox/table cell of the deck."""
from pptx import Presentation
from pptx.util import Emu
from PIL import ImageFont

FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"
_font_cache = {}

def get_font(pt):
    key = int(pt * 4)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(FONT_PATH, key)  # 4px per pt for precision
    return _font_cache[key]

def text_w(text, pt):
    f = get_font(pt)
    return f.getlength(text) / 4.0  # back to pt

def wrap_lines(text, pt, width_pt):
    """Greedy wrap; CJK chars break anywhere, latin words stay together."""
    tokens = []
    buf = ""
    for ch in text:
        if ord(ch) < 0x2E80 and ch != ' ':
            buf += ch
        else:
            if buf:
                tokens.append(buf); buf = ""
            tokens.append(ch)
    if buf:
        tokens.append(buf)
    lines, cur = 1, 0.0
    for t in tokens:
        w = text_w(t, pt)
        if cur + w > width_pt and cur > 0:
            lines += 1
            cur = w if t != ' ' else 0.0
        else:
            cur += w
    return lines

EMU_PER_PT = 12700

def para_height_pt(para, width_pt):
    total = 0.0
    text = "".join(r.text for r in para.runs)
    if not text.strip():
        return 0.0
    pt = max((r.font.size.pt if r.font.size else 18) for r in para.runs)
    n = wrap_lines(text, pt, width_pt)
    return n * pt * 1.22 + (para.space_after.pt if para.space_after else 0)

prs = Presentation(r"D:\context-infrastructure\adhoc_jobs\dft_pptx\dft_testability_guide.pptx")
SLIDE_H_PT = 7.5 * 72
issues = []

for si, slide in enumerate(prs.slides, 1):
    for shape in slide.shapes:
        if shape.has_text_frame and shape.shape_type is not None and not shape.has_table:
            tf = shape.text_frame
            w_pt = (shape.width - Emu(91440*0.2)) / EMU_PER_PT  # minus ~0.2" insets
            h_pt = shape.height / EMU_PER_PT
            used = sum(para_height_pt(p, w_pt) for p in tf.paragraphs)
            if used > h_pt * 1.02:
                issues.append(f"slide {si}: textbox overflow est {used:.0f}pt > {h_pt:.0f}pt :: "
                              f"{tf.text[:40]!r}")
        if shape.has_table:
            tbl = shape.table
            total_h_pt = 0.0
            for r in tbl.rows:
                row_h_pt = r.height / EMU_PER_PT
                need = 0.0
                for c in r.cells:
                    cw_pt = (tbl.columns[r.cells.index(c) if False else 0].width)  # placeholder
                # simpler: per-cell width
                for ci, c in enumerate(r.cells):
                    cw_pt = (tbl.columns[ci].width - Emu(91440*0.14)) / EMU_PER_PT
                    ch = 0.0
                    for p in c.text_frame.paragraphs:
                        text = "".join(run.text for run in p.runs)
                        pt = max((run.font.size.pt if run.font.size else 12) for run in p.runs) if p.runs else 12
                        ch += wrap_lines(text, pt, cw_pt) * pt * 1.22
                    need = max(need, ch + 0.04*72)
                total_h_pt += max(row_h_pt, need)
            top_pt = shape.top / EMU_PER_PT
            if top_pt + total_h_pt > SLIDE_H_PT - 18:  # keep 0.25" margin
                issues.append(f"slide {si}: table bottom est {top_pt+total_h_pt:.0f}pt "
                              f"(slide {SLIDE_H_PT:.0f}pt)")

print("\n".join(issues) if issues else "NO OVERFLOW ISSUES DETECTED")
