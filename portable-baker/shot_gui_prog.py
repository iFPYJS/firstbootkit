# -*- coding: utf-8 -*-
"""给便携版 GUI 拍一张「烘焙进行中」的进度条预览图（仅交付预览用，不参与打包）。

与 shot_gui.py 同一套 PrintWindow 抓图；区别是这里用**外部壳**给 App 挂一个假进度
（monkeypatch GUI.App 的子类），从而在不改动交付代码的前提下拍到进度条运行中的样子。

用法:
  <py313tk>/python.exe shot_gui_prog.py            # 源码模式（本项目默认）
"""
import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

from PIL import Image  # noqa: E402

HERE = r"D:\桌面\FirstBootKitBake"
ASSETS = (os.environ.get("FBK_SHOT_ASSETS")
          or r"C:\Users\Administrator\AppData\Local\FirstBootKitBake\assets\v1.2_013363f80298")
OUT = os.environ.get("FBK_SHOT_OUT") or os.path.join(HERE, "ui_预览_进度条.png")
FILL = os.environ.get("FBK_SHOT_FILL") or ""        # 填入基础镜像 → 走真实识别（拍自动命名预览）
VER = os.environ.get("FBK_SHOT_VER") or ""          # 识别完成后自动选中含该子串的「系统版本」
NAME = os.environ.get("FBK_SHOT_NAME") or ""        # 打开「自定义成品文件名」并填入该名字
WAIT = float(os.environ.get("FBK_SHOT_WAIT") or 6.0)
VER_MS = int(os.environ.get("FBK_SHOT_VER_MS") or 6000)
PROG = os.environ.get("FBK_SHOT_PROG", "1") == "1"  # 是否喂一段假进度（拍进度条运行中）
TITLE = "FirstBootKit 一键烘焙 · 便携版  V1.4"

sys.path.insert(0, HERE)
os.environ["FBK_HOME"] = ASSETS

import bake_portable_gui as GUI      # noqa: E402
import portable_ui as PU             # noqa: E402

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


u32.GetWindowDC.restype = ctypes.c_void_p
u32.GetWindowDC.argtypes = [wintypes.HWND]
u32.PrintWindow.argtypes = [wintypes.HWND, ctypes.c_void_p, wintypes.UINT]
u32.ReleaseDC.argtypes = [wintypes.HWND, ctypes.c_void_p]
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


def grab_window(h, path, cols=1400):
    rc = wintypes.RECT()
    u32.GetWindowRect(h, ctypes.byref(rc))
    w, hh = rc.right - rc.left, rc.bottom - rc.top
    hdc = u32.GetWindowDC(h)
    mdc = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, w, hh)
    g32.SelectObject(mdc, bmp)
    ok = u32.PrintWindow(h, mdc, 2)
    bi = BMI()
    bi.bmiHeader.biSize = ctypes.sizeof(BMIH)
    bi.bmiHeader.biWidth = w
    bi.bmiHeader.biHeight = -hh
    bi.bmiHeader.biPlanes = 1
    bi.bmiHeader.biBitCount = 32
    bi.bmiHeader.biCompression = 0
    buf = ctypes.create_string_buffer(w * hh * 4)
    g32.GetDIBits(mdc, bmp, 0, hh, buf, ctypes.byref(bi), 0)
    img = Image.frombuffer("RGBA", (w, hh), buf, "raw", "BGRA", 0, 1).convert("RGB")
    if img.width > cols:
        img = img.resize((cols, max(1, int(img.height * cols / float(img.width)))),
                         Image.LANCZOS)
    img.save(path)
    g32.DeleteObject(bmp)
    g32.DeleteDC(mdc)
    u32.ReleaseDC(h, hdc)
    print("  截图 %s  %s  PrintWindow=%s" % (os.path.basename(path), (w, hh), ok))
    return img


class DemoApp(GUI.App):
    """开窗后按需：喂一段「真实烘焙中途」的进度 / 填入镜像走真实识别 / 选中某个版本，用于交付预览图。"""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        if PROG:
            self.after(900, self._demo_feed)
        if FILL:
            self.after(500, lambda: self.src_var.set(FILL))
        if VER:
            self.after(VER_MS, self._demo_pick_ver)
        if NAME:
            self.after(VER_MS + 400, self._demo_set_name)

    def _demo_set_name(self):
        """打开「自定义成品文件名」开关并填入名字（拍 V1.4 的自定义命名）。"""
        if not hasattr(self, "name_sw"):
            return
        if not bool(self.name_sw.get()):
            self.name_sw.toggle()
            self._toggle_custom_name()
        self.name_var.set(NAME)
        self.render()
        print("  自定义文件名: %r -> %r" % (NAME, self._custom_name_stem()))

    def _demo_pick_ver(self):
        """在「系统版本」下拉里选中包含 VER 子串的那一项，然后刷新预览。"""
        for label in self.ver_menu.cget("values"):
            if VER in label:
                self.ver_var.set(label)
                self.render()
                print("  已选中版本: %s" % label)
                print("  预览里的成品名: %s"
                      % (self._predict_naming().get("basename") or "(未推算出来)"))
                return
        print("  [!!] 下拉里没有含 %r 的版本项：%s" % (VER, list(self.ver_menu.cget("values"))))

    def _demo_feed(self):
        self._prog_begin("全新烘焙")
        self._prog["t0"] = time.time() - 257          # 假装已用 04:17
        self._prog["target"] = 68.0
        self._prog["shown"] = 0.0
        self._prog_apply(21, "复制 install.wim 到工作目录（大文件，请稍候）")
        self._prog_apply(64, "烤入 /FirstBoot/LHM/LibreHardwareMonitorLib.dll")
        self._prog["shown"] = 61.0
        for _ in range(30):
            self._prog_tick()
            if self._prog["job"]:
                self.after_cancel(self._prog["job"])
                self._prog["job"] = None
        self.prog_time.configure(text="已用 04:17")


GUI.App = DemoApp


def find_main_window(title, min_w=600):
    """按标题找**主窗口**。

    ★ 坑：Tk 在 Windows 上给每个顶层窗口还配了一个同名的包装窗口（很小），
      FindWindowW 有时会返回那个 → 截出来只有 160x28。这里枚举同标题窗口取最大者。
    """
    cands = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def _cb(h, _l):
        b = ctypes.create_unicode_buffer(400)
        u32.GetWindowTextW(h, b, 400)
        if b.value == title:
            rc = wintypes.RECT()
            u32.GetWindowRect(h, ctypes.byref(rc))
            cands.append((h, rc.right - rc.left, rc.bottom - rc.top))
        return True

    u32.EnumWindows(_cb, None)
    big = [c for c in cands if c[1] >= min_w]
    if big:
        return max(big, key=lambda c: c[1] * c[2])[0]
    return max(cands, key=lambda c: c[1] * c[2])[0] if cands else 0


def watcher():
    """后台线程等窗口出现 → 等进度动画稳定 → 抓图 → 关窗。"""
    hwnd = 0
    for _ in range(120):
        time.sleep(0.4)
        hwnd = find_main_window(TITLE)
        if hwnd:
            break
    if not hwnd:
        print("FAIL: 没找到窗口 %r" % TITLE)
        os._exit(1)
    time.sleep(WAIT)
    hwnd = find_main_window(TITLE) or hwnd
    grab_window(hwnd, OUT)
    u32.PostMessageW(hwnd, 0x0010, 0, 0)          # WM_CLOSE


if __name__ == "__main__":
    import threading

    import portable_common as PC

    bake = PC.prepare_bake_module(ASSETS, log=print)
    threading.Thread(target=watcher, daemon=True).start()
    DemoApp(bake, ASSETS, {}).mainloop()
    subprocess.run(["taskkill", "/F", "/IM", "fbk_app.exe"], capture_output=True)
    print("done ->", OUT)
