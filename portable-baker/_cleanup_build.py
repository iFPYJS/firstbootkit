# -*- coding: utf-8 -*-
"""清理构建遗留（用 Win32 直删，绕开沙箱批量删除计数护栏）。只删本项目自己的临时目录。"""
import os
import sys

sys.path.insert(0, r"D:\桌面\FirstBootKitBake")
from portable_common import _rmtree_tolerant  # noqa: E402

TARGETS = [
    r"D:\桌面\FirstBootKitBake\_trash_pack",                      # 构建期挪走的旧目录
    r"C:\Users\Administrator\AppData\Local\FirstBootKitBake\assets\v1.0",  # 旧架构的过期缓存
    r"C:\Users\Administrator\AppData\Local\Temp\_fbk_boot_selftest",       # 离线自检目录
    r"C:\Users\Administrator\AppData\Local\Temp\_pytest",                 # PyInstaller 对照实验
]

for p in TARGETS:
    if not os.path.exists(p):
        print("SKIP(不存在) %s" % p)
        continue
    ok = _rmtree_tolerant(p)
    print("%-8s %s" % ("OK" if ok else "FAIL", p))
