# -*- coding: utf-8 -*-
# =============================================================================
# FirstBootKit 一键烘焙 · 便携版 —— 内层主体 (portable_ui.py)
# -----------------------------------------------------------------------------
# 由薄壳(portable_boot)解包后拉起，环境变量:
#   FBK_HOME = 资产根目录（已解包）
#   FBK_STUB = 薄壳 exe 路径（用于定位 exe 同级配置文件/输出默认目录）
# 职责: 生成路径补丁副本 → 导入 firpe_bake_tool → 起 GUI；另含 --selftest/--guitest
# =============================================================================
import os
import sys
import time

import portable_common as PC

# ★ 2026-10-10：主体是无控制台的窗口程序（PyInstaller --windowed）。
#   最早时机给 subprocess 兜上 CREATE_NO_WINDOW，避免点「开始烘焙」时弹黑窗。
PC.silence_console_windows()

import bake_portable_gui as GUI   # 本模块含 tkinter，仅内层使用


def assets_root():
    a = os.environ.get("FBK_HOME")
    if not a or not os.path.isdir(a):
        raise RuntimeError("未指定 FBK_HOME —— 本程序需由便携版外壳(portable_boot)启动")
    return a


def selftest():
    lines = ["== 内层主体自检 (portable_ui) ==", "便携版版本 : %s" % PC.VERSION]
    try:
        assets = assets_root()
    except RuntimeError as e:
        lines.append("[FAIL] %s" % e)
        PC.emit("\n".join(lines), "fbk_ui_selftest.log")
        return 2
    lines.append("资产目录   : %s" % assets)
    lines.append("薄壳路径   : %s" % os.environ.get("FBK_STUB", "(未设置)"))
    t0 = time.time()
    bake = PC.prepare_bake_module(assets, out_dir=os.environ.get("FBK_OUT_DIR"),
                                 log=lines.append)
    lines.append("模块导入   : OK  %.2fs  (%s)" % (time.time() - t0,
                                                getattr(bake, "__file__", "?")))
    lines.append("LIB 存在   : %s" % os.path.exists(bake.LIB))
    lines.append("FB 存在    : %s  -> %s" % (os.path.isdir(bake.FB), bake.FB))
    lines.append("成品 WIM   : Win10=%s | Win11=%s"
                 % (os.path.exists(bake.WIN10_WIM), os.path.exists(bake.WIN11_WIM)))
    lines.append("           : %s" % bake.WIN10_WIM)
    lines.append("           : %s" % bake.WIN11_WIM)
    st = getattr(bake, "DEFAULT_STEP_TEXT", {})
    lines.append("步骤键(%d) : %s" % (len(st), ", ".join(st.keys())))
    _locked = getattr(bake, "LOCKED_STEP_TEXT", {}) or {}
    lines.append("固定步骤   : %s"
                 % (", ".join("%s=%r" % (k, v) for k, v in _locked.items()) or "（无）"))
    for name, p in (("DrvCe", bake.TEMP_DRVCE), ("AIDA64", bake.TEMP_AIDA64),
                    ("TM5", bake.TEMP_TM5)):
        import glob
        n = sum(len(f) for _r, _d, f in os.walk(p)) if os.path.isdir(p) else -1
        lines.append("源 %-7s: %s (%s 文件)" % (name, os.path.isdir(p), n))
    lines.append("SELFTEST OK")
    PC.emit("\n".join(lines), "fbk_ui_selftest.log")
    return 0


def guitest(hold_ms=1500):
    lines = ["== 内层主体 GUI 冒烟 (portable_ui) =="]
    try:
        assets = assets_root()
        bake = PC.prepare_bake_module(assets, log=lines.append)
        app = GUI.App(bake, assets, {})
        app.update_idletasks()
        app.update()
        for i in range(len(app.pages)):      # ★ 别写死页数：页面增删时这里必须自动跟上
            app._show_step(i)
            app.render()
        txt = app._preview_text()
        lines.append("GUI 起窗 OK · 预览 %d 字符 / %d 行" % (len(txt), txt.count("\n") + 1))
        lines.append("页面=%d 步骤输入=%d 工具开关=%d 优化开关=%d"
                     % (len(app.pages), len(app.step_entries), len(app.tool_vars),
                        len(app.opt_vars)))
        # 干跑开关联动
        app.dry_sw.toggle()
        app._toggle_dry()
        lines.append("干跑切换后模式标签 = %s" % app.pv_mode.cget("text"))
        app.dry_sw.toggle()
        app._toggle_dry()
        lines.append("恢复后模式标签 = %s / 按钮 = %s"
                     % (app.pv_mode.cget("text"), app.run_btn.cget("text")))
        lines.append("预览首行: %s" % txt.splitlines()[0])
        app.after(hold_ms, app.destroy)
        app.mainloop()
        lines.append("GUI 正常关闭")
        lines.append("GUITEST OK")
    except Exception as e:
        import traceback
        lines.append("[FAIL] GUI 异常: %s" % e)
        lines.append(traceback.format_exc())
    PC.emit("\n".join(lines), "fbk_ui_widgettest.log")
    return 0 if "GUITEST OK" in "\n".join(lines) else 1


def nowintest():
    """回归自检：主体（无控制台窗口程序）拉起控制台子程序时，确认不再弹黑窗。

    2026-10-10 用户反馈「点开始烘焙后冒出一个空的『管理员: …』黑窗」，根因就是
    **无控制台的父进程** spawn 控制台子程序（powershell / wimlib-imagex）时，
    Windows 会为它新建一个控制台窗口。本自检用真实机制做 A/B 对照：
      A 默认（已由 silence_console_windows 兜底注入 CREATE_NO_WINDOW）→ 应 0 个新窗
      B 对照（显式 CREATE_NEW_CONSOLE，绕过兜底）→ 应 ≥1 个新窗
    B 出现新窗即证明本自检的探测能力有效，A 为 0 才说明修复真的生效。
    """
    import ctypes
    import subprocess
    import time

    u32 = ctypes.windll.user32

    def consoles():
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

    def once(flags):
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

    lines = ["== 无控制台窗口回归自检 (portable_ui) ==",
             "主体形式   : %s" % ("frozen exe (PyInstaller --windowed)"
                                  if getattr(sys, "frozen", False) else "源码方式"),
             "兜底已生效 : subprocess 默认带 CREATE_NO_WINDOW = %s"
             % bool(getattr(subprocess, "_fbk_no_window", False)),
             "静默闸版本 : %s" % PC.VERSION]
    a, err_a = once(None)
    b, err_b = once(0x00000010)          # CREATE_NEW_CONSOLE：对照组
    lines.append("A 默认标志      : 新增控制台窗口 %s 个 %s" % (a, err_a))
    lines.append("B 对照(CREATE_NEW_CONSOLE): 新增控制台窗口 %s 个 %s" % (b, err_b))
    ok = (a == 0 and b >= 1)
    lines.append("结论        : %s" % ("PASS —— 修复生效（默认不再弹黑窗）" if ok
                                    else "CHECK —— 请人工确认（A 应 0、B 应 ≥1）"))
    PC.emit("\n".join(lines), "fbk_ui_nowintest.log")
    return 0 if ok else 1


def main():
    argv = sys.argv[1:]
    if "--selftest" in argv:
        sys.exit(selftest())
    if "--nowintest" in argv:
        sys.exit(nowintest())
    if "--widgettest" in argv:
        sys.exit(guitest())
    if "--guitest" in argv:
        # ★ 走**真实主路径**（main → prepare → GUI.run），而不是另建窗口做单测：
        #   2026-10-09 正是这条路径上的一个 TypeError 被漏掉过。
        os.environ["FBK_GUITEST"] = "1"
        os.environ.setdefault("FBK_GUITEST_MS", "2200")
    if "--version" in argv:
        try:
            print("FirstBootKitBake Portable %s (inner)" % PC.VERSION)
        except Exception:
            pass
        sys.exit(0)

    try:
        assets = assets_root()
    except RuntimeError as e:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, str(e), "FirstBootKit 烘焙 · 便携版", 0x10)
        sys.exit(2)

    log_lines = []

    def _log(msg=""):
        log_lines.append(str(msg))

    try:
        bake = PC.prepare_bake_module(assets, out_dir=os.environ.get("FBK_OUT_DIR"),
                                     log=_log)
        # ★ boot_log 必须传「行列表」；传函数会走到 GUI 的 `for line in boot_log` → TypeError
        GUI.run(bake, assets, {}, boot_log=log_lines)
    except Exception:
        import traceback
        tb = traceback.format_exc()
        PC.emit("\n".join(log_lines + ["[FAIL] 启动异常:", tb]), "fbk_ui_crash.log")
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                None, "启动失败，已写入日志：\n%%TEMP%%\\fbk_ui_crash.log\n\n%s"
                % tb.strip().splitlines()[-1], "FirstBootKit 烘焙 · 便携版", 0x10)
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
