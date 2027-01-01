# -*- coding: utf-8 -*-
"""
verify_dur.py —— 烤机时长开关专项自检（离线，不碰任何真实镜像）

覆盖范围（对应 2026-10-12 需求「可自定义 AIDA64 烤机时长 + TM5 测试时长，
TM5 固定比 AIDA64 少 30 秒，默认 200 / 170 秒」）：

  1. 默认态：开关关 → 输入框 disabled、取值 (200,170)、payload=None（不干预烘焙）
  2. 打开开关：输入框 normal、payload={'aida64':200}
  3. 联动：改 AIDA64，TM5 恒 = AIDA64 − 30（含钳制/非法输入边界）
  4. 关掉开关：全部复位
  5. 预览行文案（默认 / 自定义）
  6. 旧版烘焙模块（无 normalize_dur）兼容：payload 必须为 None，不得抛异常
  7. 调用链透传：_dur_payload() 的结果确实会作为 dur 传进 full_bake（打桩捕获）

需带 tkinter 的解释器（本机 D:\\py313tk\\python.exe）。退出码 0=全通过，3=解释器不可用，1=有失败。
"""
import importlib.util
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["FBK_GUITEST"] = "1"

FAIL, PASS = [], []


def ok(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print("  [%s] %-46s %s" % ("PASS" if cond else "FAIL", name, detail))


def main():
    try:
        import bake_portable_gui as G
    except Exception as e:
        print("[FATAL] 无法导入 GUI 模块（需要带 tkinter + customtkinter 的解释器）: %s" % e)
        return 3

    bt_path = os.path.join(HERE, "payload", "tools", "firpe_bake_tool.py")
    if not os.path.exists(bt_path):
        print("[FATAL] 找不到烘焙模块: %s" % bt_path)
        return 3
    spec = importlib.util.spec_from_file_location("_bt", bt_path)
    bt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bt)
    ok("烘焙模块有 normalize_dur", hasattr(bt, "normalize_dur"))
    ok("DEFAULT_DUR = 200/170", dict(getattr(bt, "DEFAULT_DUR", {})) == {"aida64": 200, "tm5": 170},
       getattr(bt, "DEFAULT_DUR", None))

    app = G.App(bt, os.path.join(HERE, "payload"),
                {"version": "test", "payload_sha256": "x" * 64})
    app.update()

    print("== 1) 默认态（开关关）==")
    ok("开关默认关", app.dur_on.get() is False)
    ok("输入框默认 disabled", str(app.dur_entry.cget("state")) == "disabled",
       app.dur_entry.cget("state"))
    ok("取值 = 默认 200/170", app._dur_values() == (200, 170), app._dur_values())
    ok("payload = None（不干预烘焙）", app._dur_payload() is None, app._dur_payload())
    ok("TM5 标签 = 170 秒", app.dur_tm5_lbl.cget("text") == "170 秒", app.dur_tm5_lbl.cget("text"))
    ok("预览含默认时长行",
       any("烤机时长" in x and "200" in x and "170" in x for x in app._preview_text().splitlines()),
       [x.strip() for x in app._preview_text().splitlines() if x.strip().startswith("烤机时长")])

    print("== 2) 打开开关 ==")
    app.dur_on.set(True)
    app._toggle_dur()
    ok("输入框变 normal", str(app.dur_entry.cget("state")) == "normal",
       app.dur_entry.cget("state"))
    ok("取值仍 200/170", app._dur_values() == (200, 170), app._dur_values())
    ok("payload = {'aida64': 200}", app._dur_payload() == {"aida64": 200}, app._dur_payload())

    print("== 3) 联动：改 AIDA64 → TM5 自动 −30 ==")
    for val, exp_a, exp_m in [("300", 300, 270), ("90", 90, 60), ("1800", 1800, 1770),
                              ("7200", 1800, 1770), ("10", 60, 30), ("abc", 200, 170),
                              ("", 200, 170), ("200", 200, 170)]:
        app.dur_var.set(val)
        app.update()
        got = app._dur_values()
        tm5lbl = app.dur_tm5_lbl.cget("text")
        ok("输入 %-6r -> %s（TM5 标签 %s）" % (val, got, tm5lbl),
           got == (exp_a, exp_m) and tm5lbl == "%d 秒" % exp_m,
           "hint=%s" % app.dur_hint.cget("text"))

    print("== 4) 关掉开关复位 ==")
    app.dur_on.set(False)
    app._toggle_dur()
    ok("输入框回 disabled", str(app.dur_entry.cget("state")) == "disabled")
    ok("取值回 200/170", app._dur_values() == (200, 170), app._dur_values())
    ok("payload 回 None", app._dur_payload() is None)

    print("== 5) 预览行（自定义态）==")
    app.dur_on.set(True)
    app.dur_var.set("300")
    app.update()
    line = [x.strip() for x in app._preview_text().splitlines()
            if x.strip().startswith("烤机时长")]
    ok("预览显示自定义 300/270", bool(line) and "300" in line[0] and "270" in line[0], line)

    print("== 6) 旧版烘焙模块兼容 ==")
    app.bake = types.ModuleType("old_bake")
    ok("无 normalize_dur → payload None", app._dur_payload() is None, app._dur_payload())

    print("== 7) 调用链透传（打桩捕获 kwargs）==")
    called = {}

    class _Spy:
        normalize_dur = staticmethod(bt.normalize_dur)

        @staticmethod
        def full_bake(src, os_v, **kw):
            called.clear()
            called.update(kw)

    app.bake = _Spy
    app.dur_on.set(True)
    app.dur_var.set("240")
    app._full_bake_with_edition("D:/x.iso", "win11", None, {}, {}, {},
                                dur=app._dur_payload())
    ok("开自定义 → 传 dur={'aida64':240}", called.get("dur") == {"aida64": 240}, called.get("dur"))
    app.dur_on.set(False)
    app._full_bake_with_edition("D:/x.iso", "win11", None, {}, {}, {},
                                dur=app._dur_payload())
    ok("关自定义 → 不传 dur", "dur" not in called, called)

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
