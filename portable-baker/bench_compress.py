# -*- coding: utf-8 -*-
"""压缩方案实测：deflate(1/9) vs LZMA(xz) 对各组载荷的实际压缩率。

用途：回答「exe 还能不能再压小」。
用法: "D:\py313tk\python.exe" -u bench_compress.py
"""
import lzma
import os
import time
import zipfile

BASE = r"D:\桌面\FirstBootKitBake\payload"
SAMPLE_MB = 60          # 对超大文件只取前 N MB（压缩率具代表性）

GROUPS = [
    ("已压缩包 · Network.7z(切片)", os.path.join(BASE, r"tools\DrvCe\Win10x64\Network.7z"), SAMPLE_MB),
    ("已压缩包 · DxSetup(cab全量)", os.path.join(BASE, r"FirstBootKit\DxSetup"), None),
    ("AIDA64 全量", os.path.join(BASE, r"tools\AIDA64"), None),
    ("runtime onedir 全量", os.path.join(BASE, "runtime"), None),
    ("VcAIO 单 exe", os.path.join(BASE, r"FirstBootKit\VcAIO"), None),
    ("LHM 全量", os.path.join(BASE, r"FirstBootKit\LHM"), None),
]


def collect(path, limit_mb=None):
    """返回 [(arcname, bytes)]，总字节不超过 limit_mb。"""
    out, total, cap = [], 0, (limit_mb or 0) * 1024 * 1024
    if os.path.isfile(path):
        with open(path, "rb") as f:
            b = f.read(cap) if cap else f.read()
        return [(os.path.basename(path), b)]
    for root, _d, files in os.walk(path):
        for fn in sorted(files):
            p = os.path.join(root, fn)
            try:
                with open(p, "rb") as f:
                    b = f.read()
            except OSError:
                continue
            out.append((os.path.relpath(p, path), b))
            total += len(b)
            if cap and total >= cap:
                return out
    return out


def human(n):
    return "%.1f MB" % (n / 1048576.0)


def main():
    print("%-30s %10s %10s %10s %10s" % ("样本", "原始", "zip-1", "zip-9", "xz-6"))
    print("-" * 76)
    tot = [0, 0, 0, 0]
    for label, path, cap in GROUPS:
        if not os.path.exists(path):
            print("%-30s  (缺失)" % label)
            continue
        items = collect(path, cap)
        raw = sum(len(b) for _n, b in items)
        t = time.time()
        s1 = len(_zip(items, 1))
        s9 = len(_zip(items, 9))
        sx = len(_xz(items))
        tot[0] += raw
        tot[1] += s1
        tot[2] += s9
        tot[3] += sx
        print("%-30s %10s %10s %10s %10s   (%.0fs)"
              % (label, human(raw), human(s1), human(s9), human(sx), time.time() - t))
    print("-" * 76)
    print("%-30s %10s %10s %10s %10s" % ("合计", human(tot[0]), human(tot[1]),
                                         human(tot[2]), human(tot[3])))
    for i, nm in ((1, "zip-1"), (2, "zip-9"), (3, "xz-6")):
        print("  %s 相对原始节省 %.1f%%" % (nm, 100.0 * (tot[0] - tot[i]) / tot[0]))


def _zip(items, level):
    import io
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=level) as zf:
        for n, b in items:
            zf.writestr(n, b)
    return buf.getvalue()


def _xz(items):
    import io
    buf = io.BytesIO()
    filt = [{"id": lzma.FILTER_LZMA2, "preset": 6}]
    with lzma.LZMAFile(buf, "w", format=lzma.FORMAT_XZ, filters=filt) as f:
        for n, b in items:
            f.write(len(n).to_bytes(2, "little"))
            f.write(n.encode("utf-8"))
            f.write(len(b).to_bytes(8, "little"))
            f.write(b)
    return buf.getvalue()


if __name__ == "__main__":
    main()
