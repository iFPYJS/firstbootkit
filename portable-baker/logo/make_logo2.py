# -*- coding: utf-8 -*-
# =============================================================================
# LOGO 第二批（极简符号向）—— 4 个候选
#   A 电源启动 ⏻   B 字标 F   C 一键安装箭头   D 深色霓虹电源
#   1024 主图 PNG + 多尺寸 .ico + 深/浅底对照预览
#   用法: <venv>\Scripts\python.exe make_logo2.py
# =============================================================================
import math
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out2")
MASTER = 1024
SS = 4

CYAN = (34, 211, 238)
PURPLE = (167, 139, 250)
DEEP = (10, 14, 22)
WHITE = (255, 255, 255)

FONTS = [r"C:\Windows\Fonts\seguisb.ttf", r"C:\Windows\Fonts\segoeuib.ttf",
         r"C:\Windows\Fonts\arialbd.ttf"]
ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]


def lerp(c1, c2, t):
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c1, c2))


def grad_image(size, c1, c2, angle=-45):
    n = 512
    g = Image.new("RGB", (n, n))
    d = ImageDraw.Draw(g)
    for i in range(n):
        d.line([(0, i), (n - 1, i)], fill=lerp(c1, c2, i / (n - 1.0)))
    g = g.rotate(angle, resample=Image.BICUBIC, expand=True)
    w, h = g.size
    g = g.crop(((w - n) // 2, (h - n) // 2, (w + n) // 2, (h + n) // 2))
    return g.resize(size, Image.BICUBIC)


def rounded_mask(size, radius, inset=0):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle(
        [inset, inset, size[0] - 1 - inset, size[1] - 1 - inset], radius=radius, fill=255)
    return m


def tile(size, c1, c2, radius_ratio=0.225, border=None, border_w=0):
    radius = int(size[0] * radius_ratio)
    g = grad_image(size, c1, c2).convert("RGBA")
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.paste(g, (0, 0), rounded_mask(size, radius))
    if border and border_w:
        s2 = (size[0] - border_w * 2, size[1] - border_w * 2)
        inner = Image.new("RGBA", s2, (0, 0, 0, 0))
        inner.paste(grad_image(s2, *border).convert("RGBA"), (0, 0),
                    rounded_mask(s2, radius - border_w))
        out.alpha_composite(inner, (border_w, border_w))
    return out, radius


def gloss(layer, radius, strength=44):
    w, h = layer.size
    band = Image.new("L", (w, h), 0)
    ImageDraw.Draw(band).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=strength)
    fade = Image.new("L", (w, h), 0)
    for y in range(h):
        fade.paste(int(255 * max(0.0, 1 - y / (h * 0.62))), (0, y, w, y + 1))
    band = Image.composite(band, Image.new("L", (w, h), 0), fade)
    white = Image.new("RGBA", (w, h), WHITE + (255,))
    white.putalpha(band)
    layer.alpha_composite(white)
    return layer


def rrect(d, box, radius, fill):
    d.rounded_rectangle(box, radius=radius, fill=fill)


def power_glyph(size, cx, cy, r, stroke, color, gap_deg=58):
    """电源符号 ⏻：圆环（顶部留缺口）+ 竖线（上端圆头）。"""
    lay = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    a0 = 270 + gap_deg / 2.0
    a1 = 270 - gap_deg / 2.0 + 360
    d.arc([cx - r, cy - r, cx + r, cy + r], a0, a1, fill=color + (255,), width=int(stroke))
    # 竖线 + 圆头
    top = cy - r - stroke * 0.62
    bot = cy - r * 0.30
    d.line([cx, top, cx, bot], fill=color + (255,), width=int(stroke))
    rr = stroke / 2.0
    for yy in (top, bot):
        d.ellipse([cx - rr, yy - rr, cx + rr, yy + rr], fill=color + (255,))
    return lay


def arrow_down(size, cx, y0, y1, shaft_w, head_w, color):
    """向下箭头：圆角竖杆 + 圆角三角头。"""
    lay = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    hs = (y1 - y0) * 0.42
    rrect(d, [cx - shaft_w / 2, y0, cx + shaft_w / 2, y1 - hs * 0.80],
          shaft_w / 2, color + (255,))
    pts = [(cx - head_w / 2, y1 - hs), (cx + head_w / 2, y1 - hs), (cx, y1)]
    d.polygon(pts, fill=color + (255,))
    # 三角头圆角化：在三个顶点补小圆
    for (px, py) in pts:
        rr = shaft_w * 0.30
        d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=color + (255,))
    return lay


# ------------------------------------------------------------------ 候选 A
def cand_power(size):
    """A 青紫渐变底 + 白色电源启动符号"""
    S = size[0]
    base, radius = tile(size, CYAN, PURPLE)
    base.alpha_composite(power_glyph(size, S * 0.50, S * 0.535, S * 0.225,
                                     S * 0.072, WHITE))
    gloss(base, radius, 44)
    return base


# ------------------------------------------------------------------ 候选 B
def cand_letter(size):
    """B 青紫渐变底 + 白色几何字标 F（右下角一道底色斜切做出识别点）"""
    S = size[0]
    base, radius = tile(size, CYAN, PURPLE)
    lay = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    stem_w = S * 0.115
    x0 = S * 0.335
    y0, y1 = S * 0.255, S * 0.745
    arm_h = S * 0.105
    rrect(d, [x0, y0, x0 + stem_w, y1], stem_w * 0.30, WHITE + (255,))
    top_w = S * 0.315
    rrect(d, [x0, y0, x0 + top_w, y0 + arm_h], arm_h * 0.34, WHITE + (255,))
    mid_w = S * 0.245
    rrect(d, [x0, S * 0.445, x0 + mid_w, S * 0.445 + arm_h * 0.92],
          arm_h * 0.34, WHITE + (255,))
    # 斜切识别点（用底色挖掉字标右下）
    cut = Image.new("L", size, 0)
    ImageDraw.Draw(cut).polygon([(S * 0.60, S * 0.86), (S * 0.86, S * 0.60),
                                 (S * 0.86, S * 0.86)], fill=255)
    lay.paste((0, 0, 0, 0), (0, 0), cut)
    base.alpha_composite(lay)
    gloss(base, radius, 44)
    return base


# ------------------------------------------------------------------ 候选 C
def cand_install(size):
    """C 青紫渐变底 + 白色向下安装箭头 + 底部托线（一键装入）"""
    S = size[0]
    base, radius = tile(size, CYAN, PURPLE)
    lay = Image.new("RGBA", size, (0, 0, 0, 0))
    lay.alpha_composite(arrow_down(size, S * 0.50, S * 0.235, S * 0.700,
                                   S * 0.115, S * 0.335, WHITE))
    d = ImageDraw.Draw(lay)
    bar_h = S * 0.075
    rrect(d, [S * 0.265, S * 0.770, S * 0.735, S * 0.770 + bar_h],
          bar_h / 2, WHITE + (255,))
    base.alpha_composite(lay)
    gloss(base, radius, 44)
    return base


# ------------------------------------------------------------------ 候选 D
def cand_power_dark(size):
    """D 深色底 + 青紫描边 + 渐变换色电源符号"""
    S = size[0]
    base = Image.new("RGBA", size, (0, 0, 0, 0))
    radius = int(S * 0.225)
    bg = grad_image(size, (23, 30, 46), (11, 15, 24), -45).convert("RGBA")
    hole = rounded_mask(size, radius)
    inner = Image.new("L", size, 0)
    ImageDraw.Draw(inner).rounded_rectangle(
        [int(S * 0.052), int(S * 0.052), S - 1 - int(S * 0.052), S - 1 - int(S * 0.052)],
        radius=int(radius * 0.82), fill=255)
    ring = Image.composite(hole, Image.new("L", size, 0), inner)
    base.paste(grad_image(size, CYAN, PURPLE).convert("RGBA"), (0, 0), ring)
    base.paste(bg, (0, 0), inner)
    gp = power_glyph(size, S * 0.50, S * 0.535, S * 0.220, S * 0.070, WHITE)
    gm = gp.split()[3]
    grad = grad_image(size, CYAN, PURPLE).convert("RGBA")
    grad.putalpha(gm)
    base.alpha_composite(grad)
    return base


CANDIDATES = [
    ("A-power",       "电源启动 ⏻（青紫渐变）", cand_power),
    ("B-letter-f",    "字标 F", cand_letter),
    ("C-install",     "一键安装 ↓", cand_install),
    ("D-power-dark",  "深色霓虹 ⏻", cand_power_dark),
]


def preview_sheet(items):
    sizes = [256, 96, 48, 32, 16]
    pad, label_w = 26, 210
    row_h = 256 + pad
    W = label_w + sum(s + pad for s in sizes) + pad
    H = pad + (row_h + pad) * len(items) * 2
    sheet = Image.new("RGBA", (W, H), (245, 246, 249, 255))
    d = ImageDraw.Draw(sheet)
    f = ImageFont.truetype(FONTS[0], 20) if os.path.isfile(FONTS[0]) else None
    f = f or ImageFont.load_default()
    y = pad
    for dark in (False, True):
        for name, label, _fn in items:
            ic = Image.open(os.path.join(OUT, "logo_%s.ico" % name))
            d.rounded_rectangle([8, y - 8, W - 8, y + row_h - 20], radius=12,
                                fill=(26, 28, 34, 255) if dark else (255, 255, 255, 255))
            d.text((22, y + 96), label, font=f,
                   fill=(235, 236, 240, 255) if dark else (40, 44, 52, 255))
            x = label_w
            for s in sizes:
                img = ic.resize((s, s), Image.LANCZOS).convert("RGBA")
                sheet.alpha_composite(img, (x, y + (256 - s) // 2))
                d.text((x, y + 256 - 4), "%dpx" % s, font=f, fill=(150, 152, 160, 255))
                x += s + pad
            y += row_h + pad
    out = os.path.join(OUT, "预览对照.png")
    sheet.convert("RGB").save(out)
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        try:
            os.remove(os.path.join(OUT, f))
        except OSError:
            pass
    for name, label, fn in CANDIDATES:
        big = fn((MASTER * SS, MASTER * SS))
        master = big.resize((MASTER, MASTER), Image.LANCZOS)
        master.save(os.path.join(OUT, "logo_%s_1024.png" % name))
        master.save(os.path.join(OUT, "logo_%s.ico" % name),
                    format="ICO", sizes=[(s, s) for s in ICO_SIZES])
        print("  %-14s %-24s png=%s B  ico=%s B"
              % (name, label,
                 os.path.getsize(os.path.join(OUT, "logo_%s_1024.png" % name)),
                 os.path.getsize(os.path.join(OUT, "logo_%s.ico" % name))))
    print("预览:", preview_sheet(CANDIDATES))


if __name__ == "__main__":
    main()
