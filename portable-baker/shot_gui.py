# -*- coding: utf-8 -*-
"""起真实便携版 GUI 并截图（仅交付预览用，不参与打包）。

两种画面：
  1) ui_预览.png        —— 默认界面（未选镜像）
  2) ui_预览_已识别.png  —— 设 FBK_DEMO_FILL=<真实 ISO> 走**真实识别链路**（含挂载）后的界面

用 PrintWindow 而不是屏幕截图：本机桌面可能开着别的窗口，屏幕截图会被遮挡；
PrintWindow 直接让窗口把自己画到内存 DC，与窗口是否在最前无关。
"""
import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes

# ★ 必须在任何窗口/GDI 调用之前声明 DPI 感知：
#   否则在 150% 缩放屏上 GetWindowRect 返回的是「虚拟化」坐标（1180），
#   而窗口真实物理宽是 1770 → 截出来右边 1/3 被裁掉（曾误判成"预览窗口太窄"）。
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)      # PER_MONITOR_DPI_AWARE
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

from PIL import Image  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
EXE = os.path.join(HERE, "dist", "FirstBootKit烘焙便携版.exe")
PY = sys.executable                      # --src 模式：用当前解释器跑源码（须带 tkinter）


def _newest_assets():
    """取缓存里最新的一份资产目录（避免写死某个 vX_sha 目录）。"""
    root = os.path.join(os.environ.get("LOCALAPPDATA") or "", "FirstBootKitBake", "assets")
    try:
        ds = [os.path.join(root, d) for d in os.listdir(root)
              if os.path.isdir(os.path.join(root, d))]
    except OSError:
        return root
    ds.sort(key=os.path.getmtime, reverse=True)
    return ds[0] if ds else root


ASSETS = os.environ.get("FBK_HOME") or _newest_assets()
SRC_MODE = "--src" in sys.argv          # --src：直接跑源码（免打包，调布局用）
import portable_common as _PC           # noqa: E402  （本目录即工程根，可直接导入）
TITLE = "FirstBootKit 一键烘焙 · 便携版  V%s" % _PC.VERSION
ISO10 = (os.environ.get("FBK_SHOT_ISO")
         or r"D:\U盘备份\zh-cn_windows_10_consumer_editions_version_22h2_updated_oct_2025_x64_dvd_38efd00d.iso")
KILL = ["FirstBootKit烘焙便携版.exe", "fbk_app.exe"]
WIN_W, WIN_H = 1480, 940

SHOTS = [
    (os.path.join(HERE, "ui_预览.png"), None, None, 4.0),              # 页1 未选镜像
    (os.path.join(HERE, "ui_预览_已识别.png"), ISO10, None, 14.0),      # 页1 已识别（真实挂载）
    (os.path.join(HERE, "ui_预览_模块开关.png"), None, 1, 3.5),         # 页2（看预览红色高亮）
    (os.path.join(HERE, "ui_预览_步骤文字.png"), None, 2, 3.5),         # 页3 多行输入框
    (os.path.join(HERE, "ui_预览_确认烘焙.png"), None, 3, 3.5),         # 页4
]

u32 = ctypes.windll.user32
g32 = ctypes.windll.gdi32


class BMIH(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", ctypes.c_long),
                ("biHeight", ctypes.c_long), ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", ctypes.c_long),
                ("biYPelsPerMeter", ctypes.c_long), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


class BMI(ctypes.Structure):
    _fields_ = [("bmiHeader", BMIH), ("bmiColors", wintypes.DWORD * 3)]


# 64 位下必须显式声明句柄类型，否则会被截成 32 位
u32.GetWindowDC.restype = ctypes.c_void_p
u32.GetWindowDC.argtypes = [wintypes.HWND]
u32.PrintWindow.argtypes = [wintypes.HWND, ctypes.c_void_p, wintypes.UINT]
u32.ReleaseDC.argtypes = [wintypes.HWND, ctypes.c_void_p]
u32.SetWindowPos.argtypes = [wintypes.HWND, ctypes.c_void_p, ctypes.c_int,
                             ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
g32.CreateCompatibleDC.restype = ctypes.c_void_p
g32.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
g32.CreateCompatibleBitmap.restype = ctypes.c_void_p
g32.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
g32.SelectObject.restype = ctypes.c_void_p
g32.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
g32.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT, wintypes.UINT,
                          ctypes.c_void_p, ctypes.POINTER(BMI), wintypes.UINT]
g32.DeleteObject.argtypes = [ctypes.c_void_p]
g32.DeleteDC.argtypes = [ctypes.c_void_p]


def grab_window(h, path):
    rc = wintypes.RECT()
    u32.GetWindowRect(h, ctypes.byref(rc))
    w, hh = rc.right - rc.left, rc.bottom - rc.top
    hdc = u32.GetWindowDC(h)
    mdc = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, w, hh)
    g32.SelectObject(mdc, bmp)
    ok = u32.PrintWindow(h, mdc, 2)              # 2 = PW_RENDERFULLCONTENT
    bi = BMI()
    bi.bmiHeader.biSize = ctypes.sizeof(BMIH)
    bi.bmiHeader.biWidth = w
    bi.bmiHeader.biHeight = -hh                  # 负数 = top-down
    bi.bmiHeader.biPlanes = 1
    bi.bmiHeader.biBitCount = 32
    bi.bmiHeader.biCompression = 0               # BI_RGB
    buf = ctypes.create_string_buffer(w * hh * 4)
    g32.GetDIBits(mdc, bmp, 0, hh, buf, ctypes.byref(bi), 0)
    img = Image.frombuffer("RGBA", (w, hh), buf, "raw", "BGRA", 0, 1).convert("RGB")
    if img.width > 1400:          # 高 DPI 下原图很大（150% 时 1770 宽），缩到便于查看
        img = img.resize((1400, max(1, int(img.height * 1400.0 / img.width))),
                         Image.LANCZOS)
    img.save(path)
    g32.DeleteObject(bmp)
    g32.DeleteDC(mdc)
    u32.ReleaseDC(h, hdc)
    print("  截图 %s  %s  PrintWindow=%s" % (os.path.basename(path), (w, hh), ok))
    return img


def kill_proc(p):
    """结束本次启动的进程（源码模式是 python，打包模式是 exe + fbk_app 子进程）。"""
    if p is not None and p.poll() is None:
        try:
            p.terminate()
        except Exception:
            pass
        time.sleep(0.5)
        if p.poll() is None:
            try:
                p.kill()
            except Exception:
                pass
    for nm in KILL:
        subprocess.run(["taskkill", "/F", "/IM", nm], capture_output=True)


kill_proc(None)
rc_all = 0
for out, demo, page, wait in SHOTS:
    env = dict(os.environ)
    if demo:
        env["FBK_DEMO_FILL"] = demo
    if page is not None:
        env["FBK_DEMO_PAGE"] = str(page)
    if SRC_MODE:
        env["FBK_HOME"] = ASSETS
        cmd = [PY, "-u", os.path.join(HERE, "portable_ui.py")]
        cwd = HERE
    else:
        cmd = [EXE]
        cwd = os.path.dirname(EXE)
    p = subprocess.Popen(cmd, cwd=cwd, env=env)
    hwnd = 0
    for _ in range(90):
        time.sleep(0.4)
        hwnd = u32.FindWindowW(None, TITLE)
        if hwnd:
            break
    if not hwnd:
        print("FAIL: 未找到窗口（%s）" % os.path.basename(out))
        kill_proc(p)
        rc_all = 1
        continue
    # 注意：外部 SetWindowPos 改大小不会被 tk 重排（内部按 1180x880 布局），故不调
    time.sleep(wait)
    grab_window(hwnd, out)
    kill_proc(p)
    time.sleep(1.0)

left = subprocess.run(["tasklist"], capture_output=True).stdout or b""
print("残留 fbk_app:", b"fbk_app" in left)
sys.exit(rc_all)
