# -*- coding: utf-8 -*-
r"""无控制台黑窗 回归验证（V1.1，2026-10-10）

⚠️ 必须用**无控制台**的解释器跑才准：
       <py313tk>\pythonw.exe verify_nowindow.py
   （父进程若自带控制台，子进程会复用那个控制台而不新建窗口 → 测不出来）

原理：Windows 的规则是「无控制台的父进程创建控制台子程序 → 新建一个控制台窗口」。
便携版主体是 PyInstaller --windowed（无控制台），所以任何没带 CREATE_NO_WINDOW 的
subprocess 都会弹黑窗（这就是「点开始烘焙冒出『管理员: …』黑窗」的根因）。

本脚本做 A/B：
  A 默认标志（已由 portable_common.silence_console_windows 兜底注入 CREATE_NO_WINDOW）→ 期望 0 个新窗
  B 对照 CREATE_NEW_CONSOLE（绕过兜底）→ 期望 ≥1 个新窗（证明探测有效）

退出码：0=通过  1=不通过（A 应为 0、B 应 ≥1）  3=环境不适用（父进程带控制台，结果仅供参考）
"""
import ctypes
import os
import subprocess
import sys
import time

CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_CONSOLE = 0x00000010
TITLE = "FirstBootKit 烘焙 · 便携版"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

u32 = ctypes.windll.user32
k32 = ctypes.windll.kernel32


def has_console():
    try:
        return bool(k32.GetConsoleWindow())
    except Exception:
        return True


def consoles():
    """当前所有控制台窗口的 hwnd 集合（含 Windows Terminal 宿主）。"""
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(hwnd, _l):
        buf = ctypes.create_unicode_buffer(300)
        u32.GetClassNameW(hwnd, buf, 300)
        if buf.value in ("ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS"):
            found.append(hwnd)
        return True

    u32.EnumWindows(cb, None)
    return set(found)


def probe(flags):
    before = consoles()
    kw = {} if flags is None else {"creationflags": flags}
    try:
        p = subprocess.Popen(["cmd.exe", "/c", "ping -n 4 127.0.0.1 >nul"], **kw)
    except OSError as e:
        return -1, "启动失败: %s" % e
    time.sleep(1.6)
    new = consoles() - before
    try:
        p.kill()
    except Exception:
        pass
    time.sleep(0.8)
    return len(new), ""


def main():
    print("== 无控制台黑窗 回归验证 ==")
    print("解释器     : %s" % sys.executable)
    print("父进程带控制台: %s" % has_console())

    # 兜底闸是否已装（导入 portable_common 即可）
    import portable_common as PC
    PC.silence_console_windows()
    print("静默闸     : portable_common.silence_console_windows() → subprocess 默认带"
          " CREATE_NO_WINDOW = %s" % bool(getattr(subprocess, "_fbk_no_window", False)))

    a, ea = probe(None)
    b, eb = probe(CREATE_NEW_CONSOLE)
    print("A 默认标志            : 新增控制台窗口 %s 个 %s" % (a, ea))
    print("B 对照(CREATE_NEW_CONSOLE): 新增控制台窗口 %s 个 %s" % (b, eb))

    if has_console():
        print("结论       : 【仅供参考】本次在带控制台的解释器下跑，B 可能也是 0；"
              "请用 pythonw.exe 复跑")
        return 3
    ok = (a == 0 and b >= 1)
    print("结论       : %s" % ("PASS —— 默认不再弹黑窗（B 证明探测有效）" if ok
                            else "FAIL —— A 应为 0、B 应 ≥1"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
