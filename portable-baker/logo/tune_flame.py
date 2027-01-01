# -*- coding: utf-8 -*-
"""只调火苗轮廓：同屏对比多组控制点参数，放大看形。"""
import math
import os

from PIL import Image, ImageDraw

OUT = os.path.dirname(os.path.abspath(__file__))
S = 360


def bezier(p0, p1, p2, p3, n=120):
    out = []
    for i in range(n + 1):
        t = i / n
        mt = 1 - t
        out.append((mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
                    mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1]))
    return out


def flame(cx, base_y, w, h, lean=0.22,
          lw=(0.30, 0.40), rw=(0.64, 0.30), tipdy=(0.13, 0.60), rtip=(0.17, 0.66),
          base_ratio=0.46, foot=0.13):
    """可调参数版火苗：lw/rw=左右侧控制点(相对 w/h)；tipdy=尖端附近控制点；foot=底部弧高"""
    y0 = base_y
    tipx, tipy = cx + lean * w, y0 - h
    bl = (cx - base_ratio * w, y0)
    br = (cx + base_ratio * w, y0)
    left = bezier(bl, (cx - lw[0] * w, y0 - lw[1] * h),
                  (tipx - tipdy[0] * w, y0 - tipdy[1] * h), (tipx, tipy))
    right = bezier(br, (cx + rw[0] * w, y0 - rw[1] * h),
                   (tipx + rtip[0] * w, y0 - rtip[1] * h), (tipx, tipy))
    bottom = []
    for i in range(41):
        a = math.radians(180 + 180.0 * i / 40)
        bottom.append((cx + base_ratio * w * math.cos(a), y0 - foot * w * math.sin(a)))
    return left + right[1:][::-1] + bottom[1:]


VARIANTS = [
    ("A 现状", dict()),
    ("B 强凹腰", dict(lw=(0.16, 0.52), rw=(0.78, 0.26), tipdy=(0.10, 0.58), rtip=(0.20, 0.64))),
    ("C 细长尖", dict(lw=(0.20, 0.55), rw=(0.70, 0.24), tipdy=(0.08, 0.62), rtip=(0.14, 0.68),
                      base_ratio=0.40, lean=0.26)),
    ("D 宽腹短", dict(lw=(0.24, 0.46), rw=(0.86, 0.34), tipdy=(0.14, 0.54), rtip=(0.24, 0.60),
                      base_ratio=0.50, lean=0.16)),
    ("E 双凹", dict(lw=(0.12, 0.56), rw=(0.74, 0.22), tipdy=(0.07, 0.64), rtip=(0.12, 0.70),
                    base_ratio=0.42, foot=0.16)),
    ("F 极简", dict(lw=(0.30, 0.50), rw=(0.66, 0.28), tipdy=(0.11, 0.60), rtip=(0.15, 0.64),
                    base_ratio=0.44, foot=0.10)),
]

COLS = 3
rows = (len(VARIANTS) + COLS - 1) // COLS
sheet = Image.new("RGB", (COLS * S, rows * (S + 30)), (18, 20, 26))
d = ImageDraw.Draw(sheet)
for i, (name, kw) in enumerate(VARIANTS):
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    dd = ImageDraw.Draw(im)
    w = S * 0.34
    dd.polygon(flame(S * 0.5, S * 0.80, w, w * 2.1, **kw), fill=(255, 255, 255, 255))
    # 内焰（对比用，看腰在哪）
    dd.polygon(flame(S * 0.5, S * 0.80, w * 0.52, w * 0.52 * 2.2, lean=0.18),
               fill=(34, 211, 238, 255))
    x, y = (i % COLS) * S, (i // COLS) * (S + 30)
    sheet.paste(im.convert("RGB"), (x, y + 30), im)
    d.text((x + 10, y + 8), name, fill=(220, 222, 230))
p = os.path.join(OUT, "out", "火苗调形.png")
sheet.save(p)
print(p, os.path.getsize(p))
