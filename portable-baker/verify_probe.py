# -*- coding: utf-8 -*-
r"""镜像自动识别 + 系统版本下拉 + 成品自动命名 —— 离线验证（不依赖 GUI 窗口，不用打包）。

覆盖：
  0) zh_edition_name / parse_wim_xml 对真实 XML 的解析（含英文名映射、品牌名清洗）
  1) probe_image 对真实成品 WIM（Win10 / Win11，自动发现，缺素材则 SKIP）
  2) probe_image 对真实原版 ISO（挂载 -> 识别 -> 卸载；自动发现，缺素材则 SKIP）
  3) 异常路径：不存在 / 空路径 / 非镜像文件 / wimlib 缺失
  4) _resolve_os / _resolve_edition 的选择逻辑（用 SimpleNamespace 绑定，不起窗口）
  5) 成品命名规则（V2.61：版本号跟 build 走 + 类型跟所选版本走）
  6) 端到端（干跑）：edition 传递 + META 全程不动 + 署名固定（V2.62）+ 真 WIM 不动

素材发现：成品 WIM 找 `输出目录\Win1x*自动化部署*.wim`；原版 ISO 找
`D:\U盘备份` / `D:\桌面\临时` / `D:\桌面` 下的 `*windows_10*22h2*.iso`、`*windows_11*2?h2*.iso`。
"""
import os
import subprocess
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bake_portable_gui as G  # noqa: E402

# ---- 路径本机化：wimlib 用项目载荷里的；成品 WIM / 原版 ISO 自动发现（找不到就跳过该小节）----
OUT_DIR = r"D:\桌面\桌面自动化镜像工具\ISO"
ISO_DIRS = [r"D:\U盘备份", r"D:\桌面\临时", r"D:\桌面"]
IMAGEX = os.path.join(HERE, "payload", "FirstBootKit", "wimlib", "wimlib-imagex.exe")


def _pick(pats, roots):
    """在 roots 里按 glob 找文件（多个命中取 mtime 最新的）；找不到返回 ""。"""
    import glob
    hits = []
    for root in roots:
        for pat in pats:
            hits += glob.glob(os.path.join(root, pat))
    hits = [p for p in hits if os.path.isfile(p)]
    if not hits:
        return ""
    hits.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return hits[0]


WIM10 = _pick(["Win10*自动化部署*.wim"], [OUT_DIR])
WIM11 = _pick(["Win11*自动化部署*.wim"], [OUT_DIR])
ISO10 = _pick(["*windows_10*22h2*.iso"], ISO_DIRS)
ISO11 = _pick(["*windows_11*2?h2*.iso"], ISO_DIRS)

PASS = []
FAIL = []
SKIP = []


def chk(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print("  [%s] %s%s" % ("PASS" if cond else "FAIL", name,
                           ("   <- %s" % extra) if extra else ""))


def skip(name, why=""):
    SKIP.append(name)
    print("  [SKIP] %s%s" % (name, ("   <- %s" % why) if why else ""))


def attached(iso):
    """查询 ISO 是否仍处于挂载状态。"""
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "(Get-DiskImage -ImagePath '%s').Attached" % iso.replace("'", "''"))
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                       capture_output=True, text=True, creationflags=0x08000000)
    return r.stdout.strip().lower() in ("true", "1")


print("=" * 74)
print("0) 单元：zh_edition_name / parse_wim_xml 边界")
print("=" * 74)
chk("去 Windows 前缀", G.zh_edition_name("Windows 10 专业工作站版") == "专业工作站版")
chk("去 Windows 11 前缀", G.zh_edition_name("Windows 11 家庭单语言版") == "家庭单语言版")
chk("无前缀原样", G.zh_edition_name("专业版") == "专业版")
chk("display 空时按英文 NAME 映射成中文类型",
    G.zh_edition_name("", "Windows 10 Pro") == "专业版",
    G.zh_edition_name("", "Windows 10 Pro"))
chk("英文官方名 -> 专业工作站版",
    G.zh_edition_name("", "Windows 11 Pro for Workstations") == "专业工作站版")
chk("本工具产出的品牌名也能清洗回类型",
    G.zh_edition_name("WIN11 26H2专业版-自动化部署by风平雨静时", "Windows 11 Pro") == "专业版")
empty = G.parse_wim_xml("<WIM></WIM>")
chk("空 XML -> editions 为空", empty["editions"] == [] and empty["build"] == 0)

print()
print("=" * 74)
print("1) 真实成品 WIM 识别")
print("=" * 74)
for label, path, want in (("Win10 成品", WIM10, "win10"), ("Win11 成品", WIM11, "win11")):
    if not path or not os.path.isfile(path):
        skip("%s 识别" % label, "本机没有对应的成品 WIM")
        continue
    chk("%s 文件名带版本号/类型（V2.61 自动命名）" % label,
        "自动化部署" in os.path.basename(path), os.path.basename(path))
    t = time.time()
    r = G.probe_image(IMAGEX, path)
    dt = time.time() - t
    chk("%s 识别成功 (%.2fs)" % (label, dt), r["ok"], r.get("err", ""))
    if r["ok"]:
        chk("  -> 判定为 %s" % want, r["sysver"] == want, r["label"])
        chk("  -> arch=x64", r["arch_name"] == "x64", r["arch_name"])
        chk("  -> 有版本列表", len(r["editions"]) >= 1,
            "、".join(e["zh"] for e in r["editions"]))
        chk("  -> 版本类型已清洗（不含品牌后缀）",
            all("自动化" not in e["zh"] for e in r["editions"]),
            str([e["zh"] for e in r["editions"]]))

print()
print("=" * 74)
print("2) 真实原版 ISO 识别（挂载 -> 读 -> 卸载）")
print("=" * 74)
for label, iso, want in (("Win10 ISO", ISO10, "win10"), ("Win11 ISO", ISO11, "win11")):
    if not iso or not os.path.isfile(iso):
        skip("%s 识别" % label, "本机没找到原版 ISO（放在 %s 即可）" % " / ".join(ISO_DIRS))
        continue
    chk("%s 存在" % label, True, os.path.basename(iso))
    t = time.time()
    r = G.probe_image(IMAGEX, iso)
    dt = time.time() - t
    chk("%s 识别成功 (%.1fs)" % (label, dt), r["ok"], r.get("err", ""))
    if r["ok"]:
        chk("  -> 判定为 %s" % want, r["sysver"] == want, r["label"])
        chk("  -> 版本数 >= 4", len(r["editions"]) >= 4,
            "%d 个：%s" % (len(r["editions"]),
                           "、".join(e["zh"] for e in r["editions"])))
        names = [e["zh"] for e in r["editions"]]
        chk("  -> 含「专业版」", "专业版" in names, str(names))
        chk("  -> 各版本携带英文 NAME（给 keep_editions 用）",
            all(e["name"].startswith("Windows") for e in r["editions"]),
            str([e["name"] for e in r["editions"]][:2]))
    time.sleep(1)
    chk("%s 已卸载干净" % label, not attached(iso))

print()
print("=" * 74)
print("3) 异常路径")
print("=" * 74)
r = G.probe_image(IMAGEX, "")
chk("空路径 -> 明确报错", (not r["ok"]) and r["err"] == "未选择基础镜像", r["err"])
r = G.probe_image(IMAGEX, r"D:\__no_such_file__.iso")
chk("文件不存在 -> 明确报错", (not r["ok"]) and r["err"] == "文件不存在", r["err"])
r = G.probe_image(IMAGEX, os.path.join(HERE, "verify_probe.py"))
chk("非镜像文件 -> 明确报错（不崩）", (not r["ok"]) and bool(r["err"]), r["err"][:60])
r = G.probe_image("D:\\nonexistent\\wimlib-imagex.exe",
                  os.path.join(HERE, "verify_probe.py"))
chk("wimlib 缺失 -> 明确报错", (not r["ok"]) and bool(r["err"]), r["err"][:60])

print()
print("=" * 74)
print("4) 选择逻辑 _resolve_os / _resolve_edition（不启窗口）")
print("=" * 74)


def fake_app(seg="自动", probe=None, ver=None, pairs=None, manual=None):
    a = types.SimpleNamespace()
    a.os_seg = types.SimpleNamespace(get=lambda: seg)
    a._probe = probe
    a._ver_map = pairs or {}
    a._os_manual = manual
    a.ver_var = types.SimpleNamespace(get=lambda: (ver if ver is not None
                                                   else G.VER_DEFAULT))
    a._resolve_os = types.MethodType(G.App._resolve_os, a)
    a._resolve_edition = types.MethodType(G.App._resolve_edition, a)
    return a


GOOD = {"ok": True, "sysver": "win11", "label": "Windows 11 · Build 26200 · x64"}

a = fake_app(seg="自动", probe=GOOD)
chk("自动 + 已识别 Win11 -> win11", a._resolve_os()[0] == "win11", a._resolve_os()[1])
a = fake_app(seg="自动", probe=None)
chk("自动 + 未识别 -> 回退 win10", a._resolve_os()[0] == "win10", a._resolve_os()[1])
a = fake_app(seg="Win10", probe=GOOD)
chk("手动 Win10 覆盖识别结果", a._resolve_os()[0] == "win10", a._resolve_os()[1])
a = fake_app(seg="Win11", probe=GOOD, manual=None)
chk("识别后自动切到 Win11 且文案为「自动识别」",
    a._resolve_os()[0] == "win11" and "自动识别" in a._resolve_os()[1], a._resolve_os()[1])
a = fake_app(seg="Win10", probe=GOOD, manual="Win10")
chk("用户手动改成 Win10 -> 文案为「手动指定」",
    a._resolve_os()[0] == "win10" and "手动指定" in a._resolve_os()[1], a._resolve_os()[1])
a = fake_app(seg="自动", probe=None, manual=None)
chk("自动 + 未识别 -> 文案提示按默认", "未识别" in a._resolve_os()[1], a._resolve_os()[1])

pro_ed = {"index": 4, "name": "Windows 11 Pro", "zh": "专业版"}
ws_ed = {"index": 6, "name": "Windows 11 Pro for Workstations", "zh": "专业工作站版"}
pairs = {"专业版": pro_ed, "专业工作站版": ws_ed}

a = fake_app(pairs=pairs, ver=G.VER_DEFAULT)
chk("默认项 -> edition=None（走原 slim 逻辑）", a._resolve_edition()[0] is None,
    a._resolve_edition()[1])
a = fake_app(pairs=pairs, ver=G.VER_ALL)
chk("保留全部 -> edition='all'", a._resolve_edition()[0] == "all", a._resolve_edition()[1])
a = fake_app(pairs=pairs, ver="专业工作站版")
e, note = a._resolve_edition()
chk("选具体版本 -> 传英文 NAME", e == "Windows 11 Pro for Workstations", str(e))
chk("  -> 展示名带 index", "index 6" in note, note)
a = fake_app(pairs=pairs, ver="不存在的项")
chk("未知选项 -> 回退 None（安全兜底）", a._resolve_edition()[0] is None)

print()
print("=" * 74)
print("5) 成品命名规则（V2.61：版本号跟 build 走 + 类型跟所选版本走）")
print("=" * 74)

import portable_common as PC  # noqa: E402

ASSETS = os.environ.get("FBK_HOME") or os.path.join(HERE, "payload")
OUT = OUT_DIR
logs = []
bake = PC.prepare_bake_module(ASSETS, out_dir=OUT, log=logs.append)
base_meta = {k: dict(v) for k, v in bake.META.items()}

for sv, build, zh, want in (
    ("win10", 19045, "专业工作站版",
     "Win10专业工作站版22H2-自动化部署%s.wim" % bake.BAKE_TAG),
    ("win11", 26200, "家庭版",
     "Win11家庭版25H2-自动化部署%s.wim" % bake.BAKE_TAG),
    ("win11", 26300, "专业工作站版",
     "Win11专业工作站版26H2-自动化部署%s.wim" % bake.BAKE_TAG),
    ("win11", 26300, "专业版",
     "Win11专业版26H2-自动化部署%s.wim" % bake.BAKE_TAG),
):
    got = bake.naming(sv, build, zh)["basename"]
    chk("%s/%s/%s -> %s" % (sv, build, zh, want.split("-")[0]), got == want, got)

chk("显示名同样跟版本/类型走",
    bake.naming("win11", 26300, "专业工作站版")["brand"]
    == "WIN11 26H2专业工作站版-自动化部署by风平雨静时")

print()
print("=" * 74)
print("6) 端到端（干跑）：edition 传递 + META 全程不动 + 署名固定 + 真 WIM 不动")
print("=" * 74)


def sig(p):
    if not p or not os.path.isfile(p):
        return None
    with open(p, "rb") as f:
        head = f.read(4 << 20)
    import hashlib
    return (os.path.getsize(p), int(os.path.getmtime(p)), hashlib.sha256(head).hexdigest()[:32])


real10 = bake.resolve_final("win10")
real11 = bake.resolve_final("win11")
b10, b11 = sig(real10), sig(real11)

dry_logs = []


def make_app(version_label, pairs):
    a = types.SimpleNamespace()
    a.bake = bake
    a._ver_map = pairs
    a.ver_var = types.SimpleNamespace(get=lambda: version_label)
    a.log = dry_logs.append
    a._full_bake_with_edition = types.MethodType(G.App._full_bake_with_edition, a)
    return a


pairs = {"专业工作站版": {"index": 6, "name": "Windows 11 Pro for Workstations",
                          "zh": "专业工作站版", "display": "Windows 11 专业工作站版"},
         "专业版": {"index": 4, "name": "Windows 11 Pro", "zh": "专业版",
                    "display": "Windows 11 专业版"}}

saved = PC.enable_dry_run(bake, log=dry_logs.append)
try:
    # --- A) 默认（edition=None）：META 一点都不能动 ---
    dry_logs.clear()
    make_app(G.VER_DEFAULT, pairs)._full_bake_with_edition(
        ISO11 or "", "win11", None, dict(bake.DEFAULT_TOOLS), dict(bake.DEFAULT_OPTS), {})
    chk("A 默认路径：META 未被改动",
        {k: dict(v) for k, v in bake.META.items()} == base_meta)

    # --- B) 选具体版本：V2.61 起命名由 full_bake 内的 auto_naming 负责，GUI 不再改 META ---
    dry_logs.clear()
    make_app("专业工作站版", pairs)._full_bake_with_edition(
        ISO11 or "", "win11", "Windows 11 Pro for Workstations",
        dict(bake.DEFAULT_TOOLS), dict(bake.DEFAULT_OPTS), {})
    joined = "\n".join(str(x) for x in dry_logs)
    chk("B edition 传到了 full_bake",
        "Windows 11 Pro for Workstations" in joined, "")
    chk("B 全程不碰 META（命名改由 auto_naming 统一算）",
        {k: dict(v) for k, v in bake.META.items()} == base_meta,
        str(bake.META))
    auto = bake.auto_naming(
        "win11",
        {"build": 26300,
         "editions": [{"index": 1, "name": "Windows 11 Pro for Workstations",
                       "display": "Windows 11 专业工作站版", "zh": "专业工作站版"}]},
        "Windows 11 Pro for Workstations")
    chk("B 按真实 build+类型 推出的文件名正确",
        auto["basename"] == "Win11专业工作站版26H2-自动化部署%s.wim" % bake.BAKE_TAG,
        auto["basename"])
finally:
    PC.disable_dry_run(bake, saved)

# --- 署名固定（V2.62）：写入的 StepText 里 beginSign 必须被强制回默认值 ---
_captured = {}


def _grab(wim, tools, opts, message, imgs, step_text=None, dur=None):
    _captured["step_text"] = dict(step_text or {})
    _captured["dur"] = dict(dur) if dur else None   # V2.64: 顺便捕获烤机时长
    return True


_orig_wfc = bake.write_firstboot_config
bake.write_firstboot_config = _grab
tmp_wim = os.path.join(os.environ.get("TEMP", "."), "_fbk_stepfix_probe.wim")
try:
    with open(tmp_wim, "wb") as f:
        f.write(b"x")
    bake.WIN11_WIM = tmp_wim
    bake.write_step_text("win11", step_text={"beginSign": "------被改过的签名", "drvce": "自定义第一步"})
finally:
    bake.write_firstboot_config = _orig_wfc
    try:
        os.remove(tmp_wim)
    except OSError:
        pass

_st = _captured.get("step_text", {})
chk("署名固定：界面传进来也改不掉",
    _st.get("beginSign") == bake.DEFAULT_STEP_TEXT["beginSign"],
    repr(_st.get("beginSign")))
chk("署名固定：其它步骤文字仍可自定义",
    _st.get("drvce") == "自定义第一步", repr(_st.get("drvce")))

chk("干跑期间真实 WIM 未被改动（Win10）", sig(real10) == b10)
chk("干跑期间真实 WIM 未被改动（Win11）", sig(real11) == b11)

print()
print("=" * 74)
print("结果：%d PASS / %d FAIL / %d SKIP" % (len(PASS), len(FAIL), len(SKIP)))
if FAIL:
    print("失败项：")
    for f in FAIL:
        print("  -", f)
if SKIP:
    print("跳过项（本机缺素材，不算失败）：")
    for s in SKIP:
        print("  -", s)
print("=" * 74)
sys.exit(1 if FAIL else 0)
