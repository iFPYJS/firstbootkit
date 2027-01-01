# -*- coding: utf-8 -*-
"""
verify_preview.py —— 预览联动高亮专项自检（离线，不需真实镜像）

覆盖范围（对应 2026-10-11 用户的 4 条界面反馈之第 ③ 条「左边点击哪里，右边自动跳到
对应文字区并渲染红色」）：
  1. 逐行高亮：9 个步骤输入框（begin/drvce/aida64/tm5/runtime/wallpaper/winTidy/cleanup/end）
     点一下，预览对应行必须红色高亮；
  2. 区块级高亮：切页时跳到 cfg / wim / step / opts 对应段；
  3. 幂等回归：同一个 tag 连续调用两次，高亮必须仍在（防 `_focus_preview` 里的
     `tag == self._pv_focus: return` 去重被改坏掐断 `render() → _highlight_preview()`）；
  4. 边界：未知 tag / 无匹配行必须静默返回，不得抛异常；
  5. 颜色：`hl` tag 前景色应为红系（#ff6b6b）。

本脚本只起窗口 + 读 `preview.tag_ranges("hl")`，不碰镜像、不写盘。
需带 tkinter 的解释器（本机 D:\\py313tk\\python.exe）。
退出码 0 = 全通过，3 = 解释器不可用，1 = 有失败。
"""
import os
import sys
import types
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["FBK_GUITEST"] = "1"        # 让 App 走自检分支（不弹窗、不阻塞）

FAIL = []
PASS = []


def ok(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print("  [%s] %-46s %s" % ("PASS" if cond else "FAIL", name, detail))


def main():
    try:
        import bake_portable_gui as G
    except Exception as e:
        print("[FATAL] 无法导入 GUI 模块（需要带 tkinter + customtkinter 的解释器）: %s" % e)
        return 3

    # ---- 用真实默认步骤文字构造桩件（保证预览"步骤文字"段非空）----
    bt_path = os.path.join(HERE, "payload", "tools", "firpe_bake_tool.py")
    default_steps = {}
    if os.path.exists(bt_path):
        try:
            spec = importlib.util.spec_from_file_location("_bt", bt_path)
            _bt = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(_bt)
            default_steps = dict(getattr(_bt, "DEFAULT_STEP_TEXT", {}) or {})
        except Exception as e:
            print("[WARN] 读取 firpe_bake_tool.DEFAULT_STEP_TEXT 失败: %s" % e)

    bake = types.ModuleType("bake_stub")
    bake.WIN10_WIM = os.path.join(HERE, "__none__", "win10.wim")
    bake.WIN11_WIM = os.path.join(HERE, "__none__", "win11.wim")
    bake.DEFAULT_STEP_TEXT = default_steps

    app = G.App(bake, os.path.join(HERE, "__none__"), {"version": "x", "payload_sha256": "x" * 64})
    app.update()

    def hl(tag):
        app._focus_preview(tag)
        return tuple(str(x) for x in app.preview.tag_ranges("hl"))

    print("== 1) 逐行高亮：9 个步骤输入框点一下都要亮 ==")
    keys = list(app.step_entries)
    ok("步骤输入项非空（预览步骤段有内容）", bool(keys), "共 %d 项: %s" % (len(keys), keys))
    for k in keys:
        r = hl("step:%s" % k)
        ok("step:%s 高亮" % k, bool(r), r)

    print("== 2) 区块级高亮：切页要跳到对应段 ==")
    for t in ("cfg", "wim", "step", "opts"):
        r = hl(t)
        ok("区块 %s 高亮" % t, bool(r), r)

    print("== 3) 回归：同一个 tag 连续调两次仍要亮（bug①）==")
    for t in ("cfg", "wim", "step", "opts"):
        hl(t)
        r2 = hl(t)
        ok("同 tag 二次调用 %s 仍高亮" % t, bool(r2), r2)

    print("== 4) 边界：未知 tag / 无匹配行不得抛异常 ==")
    try:
        r = hl("step:__不存在__")
        ok("未知步骤键不抛异常", True, r)
    except Exception as e:
        ok("未知步骤键不抛异常", False, e)
    try:
        r = hl("__不存在__")
        ok("未知区块名不抛异常", True, r)
    except Exception as e:
        ok("未知区块名不抛异常", False, e)

    print("== 5) 高亮颜色为红系（用户要求「渲染红色」）==")
    hl("cfg")
    try:
        color = str(app.preview.tag_cget("hl", "foreground"))
    except Exception as e:
        color = "(读取失败: %s)" % e
    ok("hl 前景色已配置", "#ff6b6b" in color.lower(), color)

    app.destroy()

    print()
    print("-" * 62)
    print("PASS=%d  FAIL=%d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("失败项: %s" % " | ".join(FAIL))
    print("-" * 62)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
