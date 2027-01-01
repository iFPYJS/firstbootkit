# -*- coding: utf-8 -*-
"""成品自动命名 + 成品定位 回归验证（V2.61，2026-10-10）

跑法（用带 tkinter 的打包解释器或任一 3.13 均可）：
    <py313tk>\python.exe verify_naming.py

覆盖：
  ① build → 版本号（22H2/25H2/26H2…，含外推边界与 Win10 不外推）
  ② 从文件名/显示名捞版本号
  ③ 「版本类型」中文名（镜像显示名优先 / 英文官方名映射 / 品牌名清洗）
  ④ 文件名与显示名拼装
  ⑤ 与改造前的固定命名**逐字一致**（无回归）
  ⑥ resolve_final() 成品定位四场景
  ⑦ 自定义成品文件名（V2.63）：清洗规则 + 是否需要清洗
  ⑧ last_final 记录 + 自定义名也能被 resolve_final 找回
  ⑨ 真实镜像（存在成品时）读 build 并推算版本号

退出码：0=全过  1=有 FAIL
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("FBK_HOME", os.path.join(HERE, "payload"))

import portable_common as PC  # noqa: E402

PASS = FAIL = 0


def check(name, got, want):
    global PASS, FAIL
    ok = (got == want)
    if ok:
        PASS += 1
        print("  [PASS] %-46s %s" % (name, got))
    else:
        FAIL += 1
        print("  [FAIL] %-46s got=%r want=%r" % (name, got, want))


def main():
    bake = PC.prepare_bake_module(os.environ["FBK_HOME"], log=lambda m: None)

    print("== ① build → 版本号 ==")
    for b, want in ((22000, "21H2"), (22621, "22H2"), (22631, "23H2"),
                    (26100, "24H2"), (26200, "25H2"), (26300, "26H2"),
                    (26400, "27H2")):
        check("win11 build=%d" % b, bake.release_from_build("win11", b), want)
    check("win10 build=19045", bake.release_from_build("win10", 19045), "22H2")
    check("win10 build=19044", bake.release_from_build("win10", 19044), "21H2")
    check("win10 不外推(build=26200)", bake.release_from_build("win10", 26200), "")
    check("超窗口不外推(build=40000)", bake.release_from_build("win11", 40000), "")
    check("build=0", bake.release_from_build("win11", 0), "")

    print("\n== ② 从文本捞版本号 ==")
    ISO = "zh-cn_windows_11_consumer_editions_version_26h2_x64_dvd_x.iso"
    check("ISO 文件名 26h2", bake.release_from_text(ISO), "26H2")
    check("成品名 25H2", bake.release_from_text("Win11专业版25H2-自动化部署v5.27.wim"), "25H2")
    check("无关文本", bake.release_from_text("x64_dvd_38efd00d.iso"), "")

    print("\n== ③ 版本类型中文名 ==")
    check("中文显示名优先",
          bake.zh_edition("Windows 11 专业工作站版", "Windows 11 Pro for Workstations"),
          "专业工作站版")
    check("英文名映射 Pro",
          bake.zh_edition("", "Windows 11 Pro"), "专业版")
    check("英文名映射 Education",
          bake.zh_edition("", "Windows 11 Education"), "教育版")
    check("英文名映射 家庭单语言版",
          bake.zh_edition("", "Windows 10 Home Single Language"), "家庭单语言版")
    check("品牌名清洗（本工具产的成品名）",
          bake.zh_edition("WIN11 25H2专业版-自动化部署by风平雨静时", "Windows 11 Pro"),
          "专业版")
    check("空参数兜底", bake.zh_edition("", ""), "专业版")

    print("\n== ④ 文件名 / 显示名拼装 ==")
    nm = bake.naming("win11", 26300, "专业工作站版")
    check("文件名(26H2 专业工作站版)", nm["basename"],
          "Win11专业工作站版26H2-自动化部署%s.wim" % bake.BAKE_TAG)
    check("显示名(26H2 专业工作站版)", nm["brand"],
          "WIN11 26H2专业工作站版-自动化部署by风平雨静时")
    check("文件名(26H2 专业版)", bake.naming("win11", 26300, "专业版")["basename"],
          "Win11专业版26H2-自动化部署%s.wim" % bake.BAKE_TAG)
    check("文件名(Win10 22H2 专业版)", bake.naming("win10", 19045, "专业版")["basename"],
          "Win10专业版22H2-自动化部署%s.wim" % bake.BAKE_TAG)
    check("build 缺失时用源文件名兜底",
          bake.naming("win11", 0, "专业版", hint=ISO)["basename"],
          "Win11专业版26H2-自动化部署%s.wim" % bake.BAKE_TAG)

    print("\n== ⑤ 与改造前的固定命名逐字一致（无回归）==")
    check("win11 25H2 专业版 == 旧 WIN11_WIM",
          bake.naming("win11", 26200, "专业版")["basename"],
          os.path.basename(bake.WIN11_WIM))
    check("win10 22H2 专业版 == 旧 WIN10_WIM",
          bake.naming("win10", 19045, "专业版")["basename"],
          os.path.basename(bake.WIN10_WIM))
    check("win11 25H2 专业版 显示名 == 旧 META",
          bake.naming("win11", 26200, "专业版")["brand"], bake.META["win11"]["brand"])

    print("\n== ⑥ resolve_final() 成品定位 ==")
    tmp = os.path.join(os.environ.get("TEMP", "."), "_fbk_verify_resolve")
    os.makedirs(tmp, exist_ok=True)
    # ★ 把 last_final 状态文件也指到临时目录 —— 否则 App 真跑过一遍后
    #   「上次烘焙记下的路径」会盖过本节的候选，测试就不 hermetic 了。
    _orig_state = bake._state_file
    bake._state_file = lambda: os.path.join(tmp, "last_final.json")
    try:
        _run_resolve_checks(bake, tmp)
    finally:
        bake._state_file = _orig_state

    print("\n== ⑦ 自定义成品文件名（V2.63）==")
    for raw, want in (("订单2026", "订单2026.wim"),
                      ("订单2026.wim", "订单2026.wim"),
                      ("客户A / 26H2:测试.xlsx", "客户A _ 26H2_测试.wim"),
                      ("v5.27 保留点号", "v5.27 保留点号.wim"),
                      ("名字结尾有点...", "名字结尾有点.wim"),
                      ("", ""), ("   ", "")):
        check("清洗 %-22r" % raw[:20], bake.sanitize_wim_name(raw), want)
    check("清洗：空值用 fallback", bake.sanitize_wim_name("  ", "fallback.wim"),
          "fallback.wim")
    for raw, want in (("订单2026", False), ("订单2026.wim", False),
                      ("Win11专业版26H2-自动化部署v5.27", False),
                      ("a/b", True), ("a.xlsx", True), ("结尾..", True)):
        check("需要清洗? %-22r" % raw[:20], bake.name_needs_clean(raw), want)

    print("\n== ⑧ last_final 记录 + 自定义名也能被找回 ==")
    tmp2 = os.path.join(os.environ.get("TEMP", "."), "_fbk_verify_lastfinal")
    os.makedirs(tmp2, exist_ok=True)
    keep_state = bake._state_file
    keep_wim = bake.WIN11_WIM
    bake._state_file = lambda: os.path.join(tmp2, "last_final.json")
    try:
        custom = os.path.join(tmp2, "订单2026-专业工作站版.wim")   # 自定义名，不以 Win11 开头
        fixedname = os.path.join(tmp2, "Win11专业版25H2-自动化部署v5.27.wim")
        for p in (custom, fixedname):
            with open(p, "wb") as f:
                f.write(b"x")
        bake.WIN11_WIM = fixedname
        bake.remember_final("win11", custom)
        check("last_final 回读", bake.last_final("win11"), custom)
        check("resolve_final 优先 last_final（自定义名可找回）",
              bake.resolve_final("win11"), custom)
        os.remove(custom)
        check("记录的文件没了 → 回落到固定名", bake.resolve_final("win11"), fixedname)
        bake.remember_final("win11", "")
        check("清空记录后仍能正常回落", bake.resolve_final("win11"), fixedname)
    finally:
        bake._state_file = keep_state
        bake.WIN11_WIM = keep_wim

    print("\n== ⑨ 真实镜像（存在成品时）==")
    real = bake.resolve_final("win11")
    if os.path.exists(real):
        info = bake.image_meta(real)
        rel = bake.release_from_build("win11", info["build"])
        print("  成品: %s" % os.path.basename(real))
        print("  build=%s → 版本号=%s；镜像内版本: %s"
              % (info["build"], rel or "?",
                 "、".join(e["zh"] for e in info["editions"])))
        check("真实镜像 build 合理(>=22000)", info["build"] >= 22000, True)
        check("真实镜像能算出发布版本号", bool(rel), True)
    else:
        print("  （跳过：%s 不存在）" % real)

    print("\n---- 合计 PASS=%d FAIL=%d ----" % (PASS, FAIL))
    return 0 if FAIL == 0 else 1


def _run_resolve_checks(bake, tmp):
    """⑥ 的四个场景（单独拆出来，方便统一换掉 last_final 状态文件）。"""
    old = os.path.join(tmp, "Win11专业版25H2-自动化部署v5.27.wim")        # 旧固定名
    new = os.path.join(tmp, "Win11专业工作站版26H2-自动化部署v5.27.wim")   # 新名
    other = os.path.join(tmp, "Win11_24H2_x64_微软原版.wim")              # 无关镜像
    for p, t in ((old, 1000), (other, 2000), (new, 3000)):
        with open(p, "wb") as f:
            f.write(b"x")
        os.utime(p, (t, t))
    keep = bake.WIN11_WIM
    bake.WIN11_WIM = old
    try:
        check("旧名+新名+原版并存 → 取最新", bake.resolve_final("win11"), new)
        os.utime(old, (4000, 4000))
        check("旧名被增量重烤过(mtime 最新) → 取它", bake.resolve_final("win11"), old)
        os.remove(new)
        os.remove(old)
        check("只剩一张原版镜像 → 取唯一候选", bake.resolve_final("win11"), other)
        os.remove(other)
        check("目录里没有 Win11*.wim → 返回固定名(报错文案不变)",
              bake.resolve_final("win11"), old)
    finally:
        bake.WIN11_WIM = keep


if __name__ == "__main__":
    sys.exit(main())
