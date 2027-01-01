# -*- coding: utf-8 -*-
# =============================================================================
# FirstBootKit 便携版 —— LOGO 生成器 (make_logo.py)
#   4 个候选方案 → 1024 主图 PNG + 多尺寸 .ico(16/24/32/48/64/128/256) + 预览对照图
#   全部矢量式程序绘制（超采样 4x 后 LANCZOS 缩放），无 AI 生成的不确定边缘。
#   用法: <venv>\Scripts\python.exe make_logo.py
# =============================================================================
import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
MASTER = 1024
SS = 4                       # 超采样倍数

CYAN = (34, 211, 238)
PURPLE = (167, 139, 250)
DEEP = (10, 14, 22)
INK = (16, 21, 32)
WHITE = (255, 255, 255)

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\seguisb.ttf",      # Segoe UI Semibold
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
]


# ----------------------------------------------------------------- 基础工具
def lerp(c1, c2, t):
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c1, c2))


def grad_image(size, c1, c2, angle=-45):
    """对角线线性渐变。先做竖向渐变再旋转，避免逐像素循环。"""
    n = 512
    g = Image.new("RGB", (n, n))
    d = ImageDraw.Draw(g)
    for i in range(n):
        d.line([(0, i), (n - 1, i)], fill=lerp(c1, c2, i / (n - 1.0)))
    g = g.rotate(angle, resample=Image.BICUBIC, expand=True)
    w, h = g.size
    g = g.crop(((w - n) // 2, (h - n) // 2, (w + n) // 2, (h + n) // 2))
    return g.resize(size, Image.BICUBIC)


def radial_image(size, inner, outer):
    n = 256
    g = Image.new("RGB", (n, n))
    px = g.load()
    cx = cy = (n - 1) / 2.0
    rmax = math.hypot(cx, cy)
    for y in range(n):
        for x in range(n):
            t = min(1.0, math.hypot(x - cx, y - cy) / rmax)
            px[x, y] = lerp(inner, outer, t ** 1.25)
    return g.resize(size, Image.BICUBIC)


def rounded_mask(size, radius, inset=0):
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([inset, inset, size[0] - 1 - inset, size[1] - 1 - inset],
                        radius=radius, fill=255)
    return m


def bezier(p0, p1, p2, p3, n=90):
    pts = []
    for i in range(n + 1):
        t = i / n
        mt = 1 - t
        x = mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0]
        y = mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1]
        pts.append((x, y))
    return pts


def flame_points(cx, base_y, w, h, lean=0.24):
    """火苗轮廓（h 建议 ≈ 2.05w）。宽腹 + 细尖 + 底部圆脚。"""
    y0 = base_y
    tipx, tipy = cx + lean * w, y0 - h
    bl = (cx - 0.44 * w, y0)
    br = (cx + 0.44 * w, y0)
    left = bezier(bl,
                  (cx - 0.18 * w, y0 - 0.50 * h),
                  (tipx - 0.09 * w, y0 - 0.60 * h),
                  (tipx, tipy))
    right = bezier(br,
                   (cx + 0.80 * w, y0 - 0.26 * h),
                   (tipx + 0.16 * w, y0 - 0.66 * h),
                   (tipx, tipy))
    bottom = []
    steps = 40
    for i in range(steps + 1):
        a = math.radians(180 + 180.0 * i / steps)
        bottom.append((cx + 0.44 * w * math.cos(a), y0 - 0.14 * w * math.sin(a)))
    return left + right[1:][::-1] + bottom[1:]


def gap_ring(grad_rgba, size, cx, cy, r, w_px):
    """在半径为 r 的圆外留一圈底色（用底图渐变取样），让前后两个形状分离。"""
    mask = Image.new("L", size, 0)
    d = ImageDraw.Draw(mask)
    d.ellipse([cx - r - w_px, cy - r - w_px, cx + r + w_px, cy + r + w_px], fill=255)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=0)
    lay = Image.new("RGBA", size, (0, 0, 0, 0))
    lay.paste(grad_rgba, (0, 0), mask)
    return lay


def disc_layer(size, cx, cy, r, hub, color):
    """白色光盘（中间挖孔）。"""
    lay = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (255,))
    # 挖孔
    hole = Image.new("L", size, 0)
    ImageDraw.Draw(hole).ellipse([cx - hub, cy - hub, cx + hub, cy + hub], fill=255)
    lay.paste((0, 0, 0, 0), (0, 0), hole)
    return lay


def paste_center(base, layer):
    base.alpha_composite(layer)
    return base


# --------------------------------------------------------------- 四个方案
def tile(size, c1, c2, radius_ratio=0.225, border=None, border_w=0):
    """圆角方块底。返回 (RGBA 底图, 圆角半径)"""
    radius = int(size[0] * radius_ratio)
    g = grad_image(size, c1, c2).convert("RGBA")
    mask = rounded_mask(size, radius)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.paste(g, (0, 0), mask)
    if border and border_w:
        inner = Image.new("RGBA", (size[0] - border_w * 2, size[1] - border_w * 2), (0, 0, 0, 0))
        inner.paste(grad_image((size[0] - border_w * 2, size[1] - border_w * 2), *border).convert("RGBA"),
                    (0, 0), rounded_mask((size[0] - border_w * 2, size[1] - border_w * 2),
                                         radius - border_w))
        out.alpha_composite(inner, (border_w, border_w))
    return out, radius


def gloss(layer, radius, strength=42):
    """顶部高光，让扁平图标有一点立体感。"""
    w, h = layer.size
    band = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(band)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=strength)
    fade = Image.new("L", (w, h), 0)
    for y in range(h):
        fade.paste(int(255 * max(0.0, 1 - y / (h * 0.62))), (0, y, w, y + 1))
    band = Image.composite(band, Image.new("L", (w, h), 0), fade)
    white = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    white.putalpha(band)
    layer.alpha_composite(white)
    return layer


def disc_mark(size, cx, cy, r, hub, ring_color, sheen_color, sheen_alpha=70):
    """光盘标记：白色盘面 + 中心孔（+ 可选极细反光弧）。"""
    lay = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=WHITE + (255,))
    if sheen_color is not None:
        sheen = Image.new("RGBA", size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(sheen)
        for a0, a1 in ((-58, -30), (118, 146)):
            rr = r * 0.86
            sd.arc([cx - rr, cy - rr, cx + rr, cy + rr], a0, a1,
                   fill=sheen_color + (sheen_alpha,), width=max(2, int(r * 0.035)))
        lay.alpha_composite(sheen)
    hole = Image.new("L", size, 0)
    ImageDraw.Draw(hole).ellipse([cx - hub, cy - hub, cx + hub, cy + hub], fill=255)
    lay.paste((0, 0, 0, 0), (0, 0), hole)
    return lay


def cand_disc_flame(size):
    """① 青紫渐变底 + 白火苗（上） + 白光盘（下，带中心孔）—— 上下分离，不重叠"""
    S = size[0]
    base, radius = tile(size, CYAN, PURPLE)
    glyph = Image.new("RGBA", size, (0, 0, 0, 0))
    fw = S * 0.245
    ImageDraw.Draw(glyph).polygon(flame_points(S * 0.485, S * 0.455, fw, fw * 2.05,
                                               lean=0.26), fill=WHITE + (255,))
    dcx, dcy, dr = S * 0.500, S * 0.700, S * 0.196
    glyph.alpha_composite(disc_mark(size, dcx, dcy, dr, dr * 0.27,
                                    (58, 38, 116), (52, 38, 104)))
    base.alpha_composite(glyph)
    gloss(base, radius, 46)
    return base


def cand_dark_neon(size):
    """② 深色底 + 青紫描边 + 渐变火苗 + 白色光盘"""
    S = size[0]
    base = Image.new("RGBA", size, (0, 0, 0, 0))
    radius = int(S * 0.225)
    bg = grad_image(size, (23, 30, 46), (11, 15, 24), -45).convert("RGBA")
    hole = Image.new("L", size, 0)
    ImageDraw.Draw(hole).rounded_rectangle([0, 0, S - 1, S - 1], radius=radius, fill=255)
    inner = Image.new("L", size, 0)
    ImageDraw.Draw(inner).rounded_rectangle([int(S * 0.052), int(S * 0.052),
                                             S - 1 - int(S * 0.052), S - 1 - int(S * 0.052)],
                                            radius=int(radius * 0.82), fill=255)
    ring = Image.composite(hole, Image.new("L", size, 0), inner)  # 边框区
    base.paste(grad_image(size, CYAN, PURPLE).convert("RGBA"), (0, 0), ring)
    base.paste(bg, (0, 0), inner)

    glyph = Image.new("RGBA", size, (0, 0, 0, 0))
    fw = S * 0.235
    fl = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(fl).polygon(flame_points(S * 0.485, S * 0.465, fw, fw * 2.05,
                                            lean=0.26), fill=WHITE + (255,))
    gm = fl.split()[3]
    fl = grad_image(size, CYAN, PURPLE).convert("RGBA")
    fl.putalpha(gm)
    glyph.alpha_composite(fl)
    dcx, dcy, dr = S * 0.500, S * 0.705, S * 0.190
    glyph.alpha_composite(disc_mark(size, dcx, dcy, dr, dr * 0.27, None,
                                    (14, 18, 30), sheen_alpha=95))
    base.alpha_composite(glyph)
    return base


def cand_monogram(size):
    """③ 青紫渐变底 + 白色光盘 + 深色火苗从盘心升起（盘内负形，强对比、最干净）"""
    S = size[0]
    base, radius = tile(size, CYAN, PURPLE)
    cx = cy = S * 0.50
    r = S * 0.300
    lay = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).ellipse([cx - r, cy - r, cx + r, cy + r], fill=WHITE + (255,))
    base.alpha_composite(lay)
    # 盘面极细反光环（渐变取样，几乎看不出但让白盘有"盘"感）
    gr = gradient_disc(size, cx, cy, r, CYAN, PURPLE)
    base.alpha_composite(gr)
    # 深色火苗（完全在盘内）
    f = Image.new("RGBA", size, (0, 0, 0, 0))
    fw = S * 0.205
    ImageDraw.Draw(f).polygon(flame_points(cx - S * 0.004, cy + S * 0.185, fw, fw * 2.00,
                                           lean=0.24), fill=DEEP + (255,))
    base.alpha_composite(f)
    gloss(base, radius, 44)
    return base


def gradient_disc(size, cx, cy, r, c1, c2):
    """白盘上的极细渐变换色环（半径 0.88r，宽度 1.6% S），仅作盘面质感。"""
    w = max(2, int(size[0] * 0.016))
    mask = Image.new("L", size, 0)
    d = ImageDraw.Draw(mask)
    d.ellipse([cx - r * 0.88, cy - r * 0.88, cx + r * 0.88, cy + r * 0.88],
              outline=255, width=w)
    lay = Image.new("RGBA", size, (0, 0, 0, 0))
    lay.paste(grad_image(size, c1, c2).convert("RGBA"), (0, 0), mask)
    lay.putalpha(lay.split()[3].point(lambda v: int(v * 0.45)))
    return lay


def cand_panes_badge(size):
    """④ 青紫渐变底 + 白色四窗格 + 右下角火苗角标"""
    S = size[0]
    base, radius = tile(size, CYAN, PURPLE)
    glyph = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(glyph)
    gap = S * 0.045
    pw = S * 0.215
    x0 = S * 0.5 - pw - gap / 2
    y0 = S * 0.46 - pw - gap / 2
    for r in range(2):
        for c in range(2):
            x = x0 + c * (pw + gap)
            y = y0 + r * (pw + gap)
            d.rounded_rectangle([x, y, x + pw, y + pw], radius=pw * 0.22,
                                fill=WHITE + (255,))
    base.alpha_composite(glyph)
    # 角标火苗（右下，压边）
    bd = Image.new("RGBA", size, (0, 0, 0, 0))
    cx, cy, r = S * 0.735, S * 0.735, S * 0.215
    ImageDraw.Draw(bd).ellipse([cx - r, cy - r, cx + r, cy + r], fill=PURPLE + (255,))
    f = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(f).polygon(flame_points(cx, cy + r * 0.50, r * 1.00, r * 2.10),
                              fill=WHITE + (255,))
    bd.alpha_composite(f)
    base.alpha_composite(bd)
    gloss(base, radius, 44)
    return base


CANDIDATES = [
    ("01-disc-flame", "白光盘 + 火苗（青紫渐变）", cand_disc_flame),
    ("02-dark-neon",  "深色科技风（青紫描边）", cand_dark_neon),
    ("03-dark-disc",  "暗盘托火（强对比）", cand_monogram),
    ("04-panes",      "四窗格 + 火苗角标", cand_panes_badge),
]

ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]


def render_one(name, fn):
    big = fn((MASTER * SS, MASTER * SS))
    master = big.resize((MASTER, MASTER), Image.LANCZOS)
    png = os.path.join(OUT, "logo_%s_1024.png" % name)
    master.save(png)
    ico = os.path.join(OUT, "logo_%s.ico" % name)
    master.save(ico, format="ICO", sizes=[(s, s) for s in ICO_SIZES])
    return png, ico


def preview_sheet(items):
    """对照图：深/浅两种底 × 256/96/48/32/16 五档。"""
    sizes = [256, 96, 48, 32, 16]
    pad, label_w = 26, 150
    row_h = 256 + pad
    W = label_w + sum(s + pad for s in sizes) + pad
    H = pad + (row_h + pad) * len(items) * 2
    sheet = Image.new("RGBA", (W, H), (245, 246, 249, 255))
    d = ImageDraw.Draw(sheet)
    f = None
    for p in FONT_CANDIDATES:
        if os.path.isfile(p):
            f = ImageFont.truetype(p, 20)
            break
    f = f or ImageFont.load_default()
    y = pad
    for dark in (False, True):
        for name, label, _fn in items:
            ic = Image.open(os.path.join(OUT, "logo_%s.ico" % name))
            if dark:
                d.rounded_rectangle([8, y - 8, W - 8, y + row_h - 20], radius=12,
                                    fill=(26, 28, 34, 255))
            else:
                d.rounded_rectangle([8, y - 8, W - 8, y + row_h - 20], radius=12,
                                    fill=(255, 255, 255, 255))
            d.text((22, y + 96), label, font=f,
                   fill=(235, 236, 240, 255) if dark else (40, 44, 52, 255))
            x = label_w
            for s in sizes:
                img = ic.resize((s, s), Image.LANCZOS).convert("RGBA")
                sheet.alpha_composite(img, (x, y + (256 - s) // 2))
                d.text((x, y + 256 - 4), "%dpx" % s, font=f,
                       fill=(150, 152, 160, 255))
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
    print("生成候选 …")
    for name, label, fn in CANDIDATES:
        png, ico = render_one(name, fn)
        print("  %-14s %-24s png=%s B  ico=%s B"
              % (name, label, os.path.getsize(png), os.path.getsize(ico)))
    sheet = preview_sheet(CANDIDATES)
    print("预览图: %s (%s B)" % (sheet, os.path.getsize(sheet)))
    # 单张放大预览（256px 更易看细节）
    single = Image.open(os.path.join(OUT, "logo_01-disc-flame.ico"))
    print("ICO 内含尺寸:", sorted(single.info.get("sizes", [])))


if __name__ == "__main__":
    main()
