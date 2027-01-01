# -*- coding: utf-8 -*-
# =============================================================================
# FirstBootKit 一键烘焙 · 便携版 —— 薄壳 (portable_boot.py)
# -----------------------------------------------------------------------------
# ★ 本文件刻意「不导入任何界面库」。实测原因：
#   PyInstaller onefile 里只要含 tkinter，每次启动都要解压 922 个 Tcl/Tk 小文件
#   → 启动 24s；不含 tkinter 的 onefile 仅 1s。
#   故结构为「薄壳 + 载荷内 onedir 主体」：
#     首次: 薄壳解包载荷到 %LOCALAPPDATA% → 拉起 载荷内 runtime\fbk_app.exe
#     之后: 薄壳秒起（校验标记即过）→ 直接拉起主体
#
# 尾部布局: [PyInstaller 单文件体][payload.zip][footer_json(utf-8)][len(u64 LE)]
#
# -----------------------------------------------------------------------------
# ★ 2026-10-10 新增 sac-guard-1：智能应用控制(SAC) 防护
#   现象：双击后毫无反应。原因：SAC 拦截了未签名的载荷内主体 fbk_app.exe，
#         原第 140 行 subprocess.call 无异常处理 → 薄壳直接崩溃消失（无界面无提示）。
#   处置：① 拉起主体**之前**预检 SAC，开启则询问并（提权）关闭；
#         ② 拉起失败时取证 CodeIntegrity 日志，给出明确报错并支持「关闭后重试」；
#         ③ 全过程写入 %LOCALAPPDATA%\FirstBootKitBake\sac_guard.log
#   诊断入口：  FirstBootKit烘焙便携版.exe --sac-status
#   跳过防护：  FirstBootKit烘焙便携版.exe --no-sac-guard
#   重置提示：  删除 %LOCALAPPDATA%\FirstBootKitBake\.sac_skip
# =============================================================================
import os
import subprocess
import sys
import threading
import time

from portable_common import (FOOTER_MAGIC, GUARD_REV, LOCAL_ROOT,  # noqa: F401
                             VERSION, assets_dir, emit, ensure_assets, is_admin,
                             is_ready, read_footer, sac_blocks, sac_disable,
                             sac_guard_log, sac_report, sac_state, self_path,
                             silence_console_windows)

# ★ 2026-10-10：本壳是无控制台的窗口程序，任何控制台子进程都会弹出一个黑窗。
#   这里在最早时机把 subprocess 默认标志设成 CREATE_NO_WINDOW（幂等）。
silence_console_windows()

INNER_REL = os.path.join("runtime", "fbk_app.exe")
BOX_TITLE = "FirstBootKit 烘焙 · 便携版"
SAC_SKIP_MARK = os.path.join(LOCAL_ROOT, ".sac_skip")


# ------------------------------------------------------- 首次运行的可见提示
# 薄壳不能引入 tkinter（会拖慢启动），故用 Win32 消息框在后台线程提示，
# 解包完成后主动关闭它。
def _box_open(text):
    try:
        import ctypes
        t = threading.Thread(
            target=lambda: ctypes.windll.user32.MessageBoxW(None, text, BOX_TITLE, 0x40),
            daemon=True)
        t.start()
        return t
    except Exception:
        return None


def _box_close(tries=40):
    try:
        import ctypes
        u32 = ctypes.windll.user32
        for _ in range(tries):
            h = u32.FindWindowW(None, BOX_TITLE)
            if h:
                u32.PostMessageW(h, 0x0010, 0, 0)   # WM_CLOSE
                return True
            time.sleep(0.25)
    except Exception:
        pass
    return False


def _errbox(text):
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, BOX_TITLE, 0x10)
    except Exception:
        pass


def _askbox(text):
    """是/否 询问框（MB_YESNO|MB_ICONWARNING）。返回 True = 用户选了「是」。"""
    try:
        import ctypes
        return ctypes.windll.user32.MessageBoxW(None, text, BOX_TITLE, 0x34) == 6
    except Exception:
        return False


# ============================================== 智能应用控制(SAC) 防护 sac-guard-1
_SAC_OFF_HOWTO = ("手动关闭方法：\n"
                  "  设置 → 隐私和安全性 → Windows 安全中心 → 应用和浏览器控制\n"
                  "       → 智能应用控制 → 关闭\n"
                  "（关闭后需重置或重装 Windows 才能重新启用）")


def _elevate_disable_sac(me):
    """以管理员身份重新运行自身并执行 --disable-sac。返回 (ok, 说明)。"""
    try:
        import ctypes
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", me, "--disable-sac",
                                                 None, 1)
        if rc <= 32:
            return False, "提权被拒绝或失败（ShellExecuteW 返回 %s）" % rc
        return True, "已提权执行关闭流程"
    except Exception as e:
        return False, "提权异常：%s" % e


def _do_disable_sac(me):
    """关闭 SAC 的统一入口：已是管理员则直接执行，否则提权。返回 (ok, 说明)。"""
    if is_admin():
        try:
            return sac_disable()
        except Exception as e:
            return False, "异常：%s" % e
    return _elevate_disable_sac(me)


def _sac_skip_set(why):
    try:
        with open(SAC_SKIP_MARK, "w", encoding="utf-8") as f:
            f.write("%s\n%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), why))
    except OSError:
        pass


def guard_sac(me):
    """拉起内层主体**之前**的 SAC 预检。返回 True 表示可以继续启动。

    这是本防护的关键：fbk_app.exe 一旦被拦截，它自己就没机会运行了，
    所以必须在薄壳里（薄壳是用户双击启动的，会被放行）先把 SAC 处理掉。
    """
    code, text = sac_state()
    if code not in (1, 2):
        sac_guard_log("预检：SAC %s，无需处理" % text)
        return True
    if os.path.isfile(SAC_SKIP_MARK):
        sac_guard_log("预检：SAC %s，但此前用户选择不再提示，跳过" % text)
        return True

    sac_guard_log("预检：检测到 SAC %s" % text)
    yes = _askbox(
        "检测到 Windows「智能应用控制」已开启。\n\n"
        "它会拦截本程序内置的未签名组件（runtime\\fbk_app.exe），\n"
        "导致双击后没有任何反应 —— 这就是常见的「打不开」。\n\n"
        "是否现在关闭智能应用控制并继续启动？\n\n"
        "注意：关闭后，需重置或重装 Windows 才能重新启用。")
    if yes:
        ok, msg = _do_disable_sac(me)
        sac_guard_log("用户同意关闭 SAC（管理员=%s）→ %s / %s"
                      % (is_admin(), ok, msg))
        if ok:
            time.sleep(1.5)                       # 等策略刷新落定
            nc, nt = sac_state()
            sac_guard_log("关闭后复核：SAC %s（值=%s）" % (nt, nc))
            if nc not in (0, None):
                _errbox("已执行关闭，但复核仍显示：%s\n\n"
                        "建议重启 Windows 后再运行本程序。" % nt)
        else:
            _errbox("自动关闭智能应用控制失败：\n%s\n\n%s" % (msg, _SAC_OFF_HOWTO))
    else:
        _sac_skip_set("用户在预检时选择暂不关闭")
        sac_guard_log("用户暂不关闭 SAC，继续尝试启动")
    return True


def _blocked_dialog(inner, why, me, env, argv):
    """内层主体没能起来时的取证 + 明确报错 +「关闭 SAC 后重试」。"""
    code, text = sac_state()
    blocks = sac_blocks(6)
    # 事件里的路径是 \Device\HarddiskVolumeX\... 设备路径，用文件名比对最稳
    inner_base = os.path.basename(inner).lower()
    hit = [b for b in blocks if inner_base in (b[3] or "").lower()]

    lines = ["内置主体未能启动：", inner, "", "原因：" + why, "",
             "智能应用控制(SAC)：" + text]
    if hit:
        rid, eid, ts, path, who, pol = hit[0]
        lines += ["", "已在代码完整性日志中找到对应拦截记录：",
                  "  事件 %s（%s）" % (eid, ts), "  被拦截：" + path]
        if pol:
            lines.append("  策略：" + pol)
    sac_guard_log("启动失败 → %s | SAC %s | 命中拦截记录=%s" % (why, text, bool(hit)))
    body = "\n".join(lines)

    if code in (1, 2) or hit:
        if _askbox(body + "\n\n是否现在关闭智能应用控制并重试启动？\n"
                          "（关闭后需重置或重装 Windows 才能重新启用）"):
            ok, msg = _do_disable_sac(me)
            sac_guard_log("失败后选择关闭 SAC → %s / %s" % (ok, msg))
            if ok:
                time.sleep(2.0)          # 等关闭流程写完策略再重试
                try:
                    return subprocess.call([inner] + list(argv), env=env)
                except OSError as e:
                    _errbox("关闭后重试仍然失败：\n%s\n\n"
                            "建议重启 Windows 后再双击本程序。\n\n"
                            "详细日志：%%TEMP%%\\fbk_boot_selftest.log\n"
                            "自检命令：%s --selftest" % (e, me))
                    return 7
            _errbox("自动关闭失败：%s\n\n%s" % (msg, _SAC_OFF_HOWTO))
        return 6

    _errbox(body + "\n\n"
                   "未发现智能应用控制相关拦截，请运行自检取证：\n"
                   "  %s --selftest\n"
                   "日志：%%TEMP%%\\fbk_boot_selftest.log" % me)
    return 6


def launch_inner(inner, argv, env, me):
    """拉起内层主体。被安全策略拦掉时给出明确原因，而不是静默消失。"""
    try:
        p = subprocess.Popen([inner] + argv, env=env)
    except OSError as e:
        # ← 原实现就是在这里无声崩溃的（双击无反应）
        return _blocked_dialog(inner, "创建进程被系统拒绝：%s" % e, me, env, argv)

    try:                              # 另一种表现：起来了但立刻被终止
        time.sleep(2.5)
        early = p.poll()
    except Exception:
        early = None
    if early is not None:
        return _blocked_dialog(inner, "内层主体启动后立即退出（返回码 %s）" % early,
                               me, env, argv)
    return p.wait()


# ------------------------------------------------------------------ 自检入口
def selftest():
    lines = ["== 薄壳自检 (portable_boot) ==", "便携版版本 : %s" % VERSION]
    lines.append("防护层     : %s" % GUARD_REV)
    _code, _txt = sac_state()
    lines.append("SAC 状态   : %s（值=%s）%s" % (_txt, _code,
                 "  ← 可能拦截未签名组件" if _code in (1, 2) else ""))
    lines.append("当前权限   : %s" % ("管理员" if is_admin() else "普通用户"))
    _b = sac_blocks(6)
    lines.append("近期拦截   : %s" % (("发现 %d 条" % len(_b)) if _b else "无"))
    me = self_path()
    lines.append("可执行体   : %s (%s B)" % (me, "{:,}".format(os.path.getsize(me))))
    meta = read_footer(me)
    if not meta:
        lines.append("[FAIL] 未找到尾部载荷 footer")
        emit("\n".join(lines), "fbk_boot_selftest.log")
        return 2
    lines.append("载荷       : offset=%s size=%s sha256=%s…"
                 % (meta["payload_offset"], "{:,}".format(meta["payload_size"]),
                    meta["payload_sha256"][:12]))
    t0 = time.time()
    assets = ensure_assets(meta, me)
    lines.append("资产目录   : %s  (%s %.1fs)"
                 % (assets, "命中缓存" if time.time() - t0 < 0.2 else "已解包",
                    time.time() - t0))
    inner = os.path.join(assets, INNER_REL)
    lines.append("内层主体   : %s (%s B)"
                 % (inner, "{:,}".format(os.path.getsize(inner)) if os.path.isfile(inner)
                    else "缺失"))
    lines.append("-- 转交内层主体自检 --")
    env = dict(os.environ)
    env["FBK_HOME"] = assets
    env["FBK_STUB"] = me
    try:
        rc = subprocess.call([inner, "--selftest"], env=env)
    except OSError as e:
        # 被安全策略拦下时这里同样会抛异常 —— 必须留下痕迹，不能静默
        lines.append("[FAIL] 无法启动内层主体：%s" % e)
        lines.append("提示：SAC=%s" % sac_state()[1])
        lines.append("      若确为拦截，请不带参数运行本程序，按弹窗提示关闭智能应用控制。")
        emit("\n".join(lines), "fbk_boot_selftest.log")
        return 8
    lines.append("内层主体自检返回码：%s" % rc)
    emit("\n".join(lines), "fbk_boot_selftest.log")
    return rc


def main():
    argv = sys.argv[1:]

    # ---------------------------------------- 防护层自带入口（先于一切处理）
    if "--sac-status" in argv:                     # 只体检，不启动主体
        rep = sac_report()
        sac_guard_log("手动体检 --sac-status")
        emit(rep, "fbk_sac_status.log")
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, rep, BOX_TITLE, 0x40)
        except Exception:
            pass
        sys.exit(0)
    if "--disable-sac" in argv:                    # 提权后被调用的实际执行体
        ok, msg = sac_disable()
        sac_guard_log("执行关闭 SAC（管理员=%s）→ %s / %s" % (is_admin(), ok, msg))
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                None,
                ("智能应用控制已关闭。\n\n%s\n\n"
                 "建议重启 Windows 让策略彻底刷新后再运行本程序。" % msg) if ok
                else ("关闭失败：\n%s\n\n%s" % (msg, _SAC_OFF_HOWTO)),
                BOX_TITLE, 0x40 if ok else 0x10)
        except Exception:
            pass
        sys.exit(0 if ok else 1)

    if "--selftest" in argv or "--bootselftest" in argv:
        sys.exit(selftest())
    if "--version" in argv:
        try:
            print("FirstBootKitBake Portable %s (boot stub, %s)" % (VERSION, GUARD_REV))
        except Exception:
            pass
        sys.exit(0)

    inner_argv = [a for a in argv if a != "--no-sac-guard"]

    me = self_path()
    meta = read_footer(me)
    if not meta:
        _errbox("未在可执行体尾部找到内置组件载荷。\n\n"
                "可能原因：\n"
                "  1) 该 exe 不是完整的便携版（复制/传输时被截断）\n"
                "  2) 该 exe 被其它工具改写过尾部")
        sys.exit(3)

    if not is_ready(meta):
        _box_open("首次运行：正在准备内置组件（约 30 秒至 1 分钟），\n"
                  "准备完成后界面会自动出现，请勿关闭或重复双击。")
        try:
            assets = ensure_assets(meta, me)
        except Exception as e:
            _box_close()
            _errbox("准备内置组件失败：\n\n%s" % e)
            sys.exit(4)
        finally:
            _box_close()
    else:
        assets = assets_dir(meta)

    inner = os.path.join(assets, INNER_REL)
    if not os.path.isfile(inner):
        _errbox("内置组件不完整，缺少主体程序：\n%s\n\n"
                "可删除目录后重试：\n%s" % (inner, assets_dir(meta)))
        sys.exit(5)

    env = dict(os.environ)
    env["FBK_HOME"] = assets
    env["FBK_STUB"] = me

    # ★ 关键顺序：必须**先**处置 SAC，再拉起主体。
    #   主体一旦被拦，它自己就没有机会运行了（薄壳会被放行，所以防护放这里）。
    if "--no-sac-guard" not in argv:
        try:
            guard_sac(me)
        except Exception as e:
            sac_guard_log("预检异常（忽略继续）：%s" % e)

    sys.exit(launch_inner(inner, inner_argv, env, me))


if __name__ == "__main__":
    main()
