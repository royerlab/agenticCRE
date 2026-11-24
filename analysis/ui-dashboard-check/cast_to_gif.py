#!/usr/bin/env python
"""Rasterize an asciinema v2 .cast into a GIF (+ last-frame PNG) with Pillow.

Standalone — avoids `agg` (which needs a newer glibc than this RHEL8 node has).
Parses Rich's truecolor SGR (\x1b[38;2;r;g;b / 48;2;.. / 0), ignores cursor/clear
CSI, and draws each cell with a monospace TTF.

Usage: python cast_to_gif.py <in.cast> <out.gif> [per_frame_ms]
"""
import json
import re
import sys

from PIL import Image, ImageDraw, ImageFont
import matplotlib.font_manager as fm

FONTPATH = fm.findfont("DejaVu Sans Mono")
# DejaVu Sans Mono lacks U+232C (dashboard icon) and U+283F (spinner); DejaVu Sans has both.
FALLBACK_PATH = fm.findfont("DejaVu Sans")
_FALLBACK_CACHE = {}


def set_size(size):
    """(Re)build the fonts and the cell size. Call with a larger size for poster-resolution stills."""
    global SIZE, FONT, FALLBACK, CW, CH, _TOFU
    SIZE = size
    FONT = ImageFont.truetype(FONTPATH, SIZE)
    FALLBACK = ImageFont.truetype(FALLBACK_PATH, SIZE)
    CW = int(round(FONT.getlength("M"))) or 10
    CH = int(SIZE * 1.35)
    _TOFU = bytes(FONT.getmask("￿"))  # the glyph the font draws for a missing character
    _FALLBACK_CACHE.clear()


def _font_for(ch):
    if ord(ch) < 128:
        return FONT
    if ch not in _FALLBACK_CACHE:
        _FALLBACK_CACHE[ch] = FALLBACK if bytes(FONT.getmask(ch)) == _TOFU else FONT
    return _FALLBACK_CACHE[ch]


set_size(16)
BG = (20, 17, 31)      # theme bg1 #14111f
FG = (232, 227, 245)   # theme txt #e8e3f5

_SGR = re.compile(r"\x1b\[([0-9;]*)m")
_CSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")  # any other CSI (J/H/K/...) -> ignore


def _draw(data, draw):
    x = y = 0
    fg, bg = FG, None
    i, n = 0, len(data)
    while i < n:
        m = _SGR.match(data, i)
        if m:
            codes = [int(p) for p in m.group(1).split(";") if p != ""] or [0]
            j = 0
            while j < len(codes):
                c = codes[j]
                if c == 0:
                    fg, bg = FG, None
                elif c == 38 and codes[j + 1:j + 2] == [2]:
                    fg = (codes[j + 2], codes[j + 3], codes[j + 4]); j += 4
                elif c == 48 and codes[j + 1:j + 2] == [2]:
                    bg = (codes[j + 2], codes[j + 3], codes[j + 4]); j += 4
                elif c == 39:
                    fg = FG
                elif c == 49:
                    bg = None
                j += 1
            i = m.end(); continue
        m2 = _CSI.match(data, i)
        if m2:
            i = m2.end(); continue
        ch0 = data[i]; i += 1
        if ch0 == "\n":
            x = 0; y += 1; continue
        if ch0 in ("\r", "\x1b", "\x07"):
            continue
        px, py = x * CW, y * CH
        if bg is not None:
            draw.rectangle([px, py, px + CW, py + CH], fill=bg)
        if ch0 != " ":
            draw.text((px, py), ch0, font=_font_for(ch0), fill=fg)
        x += 1


def render(data, cols, rows):
    img = Image.new("RGB", (cols * CW, rows * CH), BG)
    _draw(data, ImageDraw.Draw(img))
    return img


def main():
    cast, outgif = sys.argv[1], sys.argv[2]
    per_ms = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
    lines = [l for l in open(cast).read().splitlines() if l.strip()]
    header = json.loads(lines[0])
    cols, rows = header["width"], header["height"]
    events = [json.loads(l) for l in lines[1:]]
    imgs, durs = [], []
    for k, ev in enumerate(events):
        t, typ, data = ev
        if typ != "o" or not data.strip():
            continue
        imgs.append(render(data, cols, rows))
        nxt = events[k + 1][0] if k + 1 < len(events) else t + 2.5
        durs.append(max(300, int((nxt - t) * 1000)))
    if not imgs:
        print("no frames"); return
    imgs[0].save(outgif, save_all=True, append_images=imgs[1:], duration=durs, loop=0, optimize=True)
    png = outgif.rsplit(".", 1)[0] + "_lastframe.png"
    imgs[-1].save(png)
    print(f"[ok] {outgif}  ({len(imgs)} frames, {sum(durs)/1000:.1f}s)  size={imgs[0].size}")
    print(f"[ok] {png}")


if __name__ == "__main__":
    main()
