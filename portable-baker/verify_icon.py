# -*- coding: utf-8 -*-
"""验证 exe 里确实嵌入了我们的图标。

依据：Pillow 写 ICO 时 256×256 那一帧是以 **PNG 原样**存的（Vista+ PNG 压缩 ICO），
而 PyInstaller 会把这帧字节原封不动放进 PE 的 RT_ICON 资源 → 直接在 exe 里搜这串
PNG 字节即可判定（比"看日志说 Copying icon"硬）。

用法: <venv>\Scripts\python.exe verify_icon.py <ico> <exe> [<exe> ...]
"""
import os
import struct
import sys


def ico_frames(path):
    """返回 {尺寸: 该帧原始字节}（ICO 目录项解析，含 PNG 帧）。"""
    raw = open(path, "rb").read()
    cnt = struct.unpack_from("<H", raw, 4)[0]        # 0-1 reserved, 2-3 type, 4-5 count
    out = {}
    for i in range(cnt):
        off = 6 + i * 16
        w, h, _n, _r, _p, _bpp, size, offset = struct.unpack_from("<BBBBHHII", raw, off)
        w = w or 256
        h = h or 256
        out[(w, h)] = raw[offset:offset + size]
    return out


def main():
    ico, exes = sys.argv[1], sys.argv[2:]
    frames = ico_frames(ico)
    png = [(k, v) for k, v in frames.items()
           if v[:8] == b"\x89PNG\r\n\x1a\n"]
    print("ICO: %s" % ico)
    print("  帧: %s" % ", ".join("%dx%d(%s)" % (k[0], k[1],
                                                "PNG" if v[:4] == b"\x89PNG" else "BMP")
                                 for k, v in sorted(frames.items())))
    if not png:
        print("  [!!] 该 ICO 无 PNG 帧，改用 BMP 帧比对需另写（此处跳过）")
        return 1
    key, blob = max(png, key=lambda kv: len(kv[1]))
    print("  取 %dx%d 的 PNG 帧作指纹：%d 字节" % (key[0], key[1], len(blob)))
    rc = 0
    for exe in exes:
        data = open(exe, "rb").read()
        hit = data.find(blob)
        head = data.find(blob[:2048]) if hit < 0 else hit
        ok = (hit >= 0) or (head >= 0 and len(blob) <= 2048)
        print("  %-46s %s  (偏移 %s)"
              % (os.path.basename(exe), "已嵌入 ✓" if ok else "未找到 ✗",
                 ("0x%X" % hit) if hit >= 0 else ("部分匹配 0x%X" % head) if head >= 0 else "-"))
        rc |= 0 if ok else 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
