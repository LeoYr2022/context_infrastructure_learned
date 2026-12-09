# -*- coding: utf-8 -*-
"""Rough overflow QA for the generated deck using PIL text metrics."""
import glob
import sys
from pptx import Presentation
from pptx.util import Emu
from PIL import ImageFont

FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
EMU_IN = 914400


def px(pt):
    return max(1, int(round(pt * 96 / 72)))


def measure(text, size, bold=False):
    f = ImageFont.truetype(FONT_BOLD if bold else FONT_PATH, px(size))
    return f.getlength(text) / 96.0  # inches


def wrap_lines(text, size, bold, avail_w):
    if not text:
        return 0
    lines = 0
    for raw in text.split("\n"):
        if not raw:
            lines += 1
            continue
        cur = ""
        for ch in raw:
            if measure(cur + ch, size, bold) <= avail_w:
                cur += ch
            else:
                lines += 1
                cur = ch
        lines += 1
    return lines


prs = Presentation(sys.argv[1])
problems = []
for idx, slide in enumerate(prs.slides, 1):
    for sh in slide.shapes:
        L, T = sh.left / EMU_IN, sh.top / EMU_IN
        Wd, Ht = sh.width / EMU_IN, sh.height / EMU_IN
        if L < -0.01 or T < -0.01 or L + Wd > 13.35 or T + Ht > 7.52:
            problems.append(f"slide {idx}: shape out of bounds {sh.shape_type} at {L:.2f},{T:.2f} {Wd:.2f}x{Ht:.2f}")
        if not sh.has_text_frame:
            continue
        tf = sh.text_frame
        txt = tf.text.strip()
        if not txt:
            continue
        ml = (tf.margin_left or 0) / EMU_IN
        mr = (tf.margin_right or 0) / EMU_IN
        mt = (tf.margin_top or 0) / EMU_IN
        mb = (tf.margin_bottom or 0) / EMU_IN
        avail_w = Wd - ml - mr
        need = mt + mb
        for p in tf.paragraphs:
            if not p.runs:
                continue
            size = max((r.font.size.pt if r.font.size else 12) for r in p.runs)
            bold = any(r.font.bold for r in p.runs)
            ls = p.line_spacing if isinstance(p.line_spacing, float) else 1.2
            text = "".join(r.text for r in p.runs)
            n = wrap_lines(text, size, bold, avail_w)
            need += n * size * 1.32 * (ls or 1.2) / 72.0
            if p.space_after:
                need += p.space_after.pt / 72.0
        if need > Ht + 0.06:
            first = txt.split("\n")[0][:28]
            problems.append(
                f"slide {idx}: text overflow ~{need:.2f}in > box {Ht:.2f}in | {first}"
            )
        # also flag text nearly touching the bottom (tight)
        elif need > Ht - 0.02:
            first = txt.split("\n")[0][:28]
            problems.append(f"slide {idx}: text tight ~{need:.2f}/{Ht:.2f} | {first}")

print("\n".join(problems) if problems else "no obvious overflow")
print("total flags:", len(problems))