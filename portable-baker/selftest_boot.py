# -*- coding: utf-8 -*-
# =============================================================================
# 便携版 —— 引导层离线自检 (selftest_boot.py)
# -----------------------------------------------------------------------------
# 不依赖 PyInstaller、不碰真 WIM：造一个「小型假载荷 + 假 exe」，验证
#   footer 读写 / 区间解包 / zip-slip 拦截 / SHA 校验 / 路径常量补丁（范围严格性）
#   / 真实 firpe_bake_tool 导入 / 干跑拦截 七项。
#
# 用法: "D:\py313tk\python.exe" -u selftest_boot.py
# =============================================================================
import hashlib
import json
import os
import shutil
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import portable_common as PC    # noqa: E402
import portable_boot as BOOT    # noqa: E402

FB = r"D:\WorkBuddy\FirPE\FirstBootKit"
TOOLDIR = r"D:\桌面\桌面自动化镜像工具"
WORK = os.path.join(tempfile.gettempdir(), "_fbk_boot_selftest")

OK, FAIL = [], []


def chk(name, cond, extra=""):
    (OK if cond else FAIL).append(name)
    print("  [%s] %s%s" % ("OK" if cond else "!!", name, ("  " + extra) if extra else ""))


def build_fake_payload(zip_path):
    files = [
        (os.path.join(TOOLDIR, "firpe_bake_tool.py"), "tools/firpe_bake_tool.py"),
        (os.path.join(FB, "FirstBootOrchestrator.ps1"), "FirstBootKit/FirstBootOrchestrator.ps1"),
        (os.path.join(FB, "manual_cleanup.cmd"), "FirstBootKit/manual_cleanup.cmd"),
        (os.path.join(FB, "popup_dismiss.ps1"), "FirstBootKit/popup_dismiss.ps1"),
        (os.path.join(FB, "SetupComplete.cmd"), "FirstBootKit/SetupComplete.cmd"),
        (os.path.join(HERE, "assets_src", "FirstBootLauncher.cmd"),
         "FirstBootKit/FirstBootLauncher.cmd"),
        (os.path.join(FB, "wimlib", "libwim-15.dll"), "FirstBootKit/wimlib/libwim-15.dll"),
        (os.path.join(FB, "wimlib", "wimlib-imagex.exe"), "FirstBootKit/wimlib/wimlib-imagex.exe"),
    ]
    empty_dirs = ["FirstBootKit/LHM", "FirstBootKit/VcAIO", "FirstBootKit/DxSetup",
                  "tools/DrvCe", "tools/AIDA64", "tools/tm5"]
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for src, arc in files:
            if not os.path.exists(src):
                raise SystemExit("[FAIL] 缺少测试源: %s" % src)
            zf.write(src, arc)
        for d in empty_dirs:
            zf.writestr(d + "/.keep", "")
    return zip_path


def make_fake_exe(zip_path, exe_path):
    with open(exe_path, "wb") as f:
        f.write(b"MZ" + b"\x00" * 4094)
    base = os.path.getsize(exe_path)
    h = hashlib.sha256()
    with open(zip_path, "rb") as s, open(exe_path, "ab") as d:
        while True:
            b = s.read(1 << 20)
            if not b:
                break
            h.update(b)
            d.write(b)
    meta = {"magic": PC.FOOTER_MAGIC, "version": "testsfx",
            "payload_offset": base, "payload_size": os.path.getsize(zip_path),
            "payload_sha256": h.hexdigest()}
    js = json.dumps(meta, separators=(",", ":")).encode("utf-8")
    with open(exe_path, "ab") as f:
        f.write(js)
        f.write(len(js).to_bytes(8, "little"))
    return meta


def main():
    if os.path.isdir(WORK):
        shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK, exist_ok=True)
    zip_path = os.path.join(WORK, "payload.zip")
    exe_path = os.path.join(WORK, "fake.exe")
    cache_root = os.path.join(WORK, "cache")

    print("== 0) 造测试载荷/假 exe ==")
    build_fake_payload(zip_path)
    meta = make_fake_exe(zip_path, exe_path)
    print("   payload %s B, exe %s B"
          % ("{:,}".format(os.path.getsize(zip_path)), "{:,}".format(os.path.getsize(exe_path))))

    PC.LOCAL_ROOT = cache_root
    BOOT.self_path = lambda: exe_path

    print("== 1) footer 读取 ==")
    got = PC.read_footer(exe_path)
    chk("footer 可读出且字段一致", got == meta,
        "sha=%s…" % (got or {}).get("payload_sha256", "")[:12])
    chk("错误路径返回 None", PC.read_footer(zip_path) is None)

    print("== 2) 首次解包 + SHA 校验 ==")
    assets = PC.ensure_assets(meta, exe_path)
    chk("资产目录已生成", os.path.isdir(assets), assets)
    chk("工具模块已落地", os.path.isfile(os.path.join(assets, "tools", "firpe_bake_tool.py")))
    chk("wimlib dll 已落地",
        os.path.isfile(os.path.join(assets, "FirstBootKit", "wimlib", "libwim-15.dll")))
    chk(".ready 标记存在", os.path.isfile(os.path.join(assets, ".ready")))
    chk("无 .tmp 残留", not [d for d in os.listdir(os.path.dirname(assets))
                             if d.endswith(".tmp")])

    print("== 3) 二次调用应命中缓存（不再解包）==")
    sentinel = os.path.join(assets, "FirstBootKit", "manual_cleanup.cmd")
    with open(sentinel, "ab") as f:
        f.write(b"\r\nREM-sentinel")
    got2 = PC.ensure_assets(meta, exe_path)
    with open(sentinel, "rb") as f:
        cached = f.read().endswith(b"REM-sentinel")
    chk("缓存命中（未被重新解包覆盖）", cached and got2 == assets)

    print("== 4) 载荷被篡改必须被发现 ==")
    bad = dict(meta)
    bad["payload_sha256"] = "0" * 64
    try:
        PC.ensure_assets(bad, exe_path, force=True)
        chk("篡改载荷被拒绝", False, "竟然通过了")
    except RuntimeError as e:
        chk("篡改载荷被拒绝", "SHA256 不符" in str(e))
    chk("篡改被拒后资产仍在",
        os.path.isfile(os.path.join(assets, "tools", "firpe_bake_tool.py")))

    print("== 5) zip-slip 拦截 ==")
    evil = os.path.join(WORK, "evil.zip")
    with zipfile.ZipFile(evil, "w") as zf:
        zf.writestr("../escaped.txt", "x")
    with zipfile.ZipFile(evil) as zf:
        try:
            PC._safe_check(zf)
            chk("zip-slip 被拦截", False, "竟然通过了")
        except RuntimeError as e:
            chk("zip-slip 被拦截", "非法路径" in str(e))

    print("== 6) 路径常量补丁 + 真实模块导入 ==")
    logs = []
    out_dir = os.path.join(WORK, "out")
    os.makedirs(out_dir, exist_ok=True)
    orig_path = os.path.join(TOOLDIR, "firpe_bake_tool.py")
    before = open(orig_path, "rb").read()
    bake = PC.prepare_bake_module(assets, out_dir=out_dir, log=logs.append)
    rt = os.path.join(assets, "tools", "firpe_bake_tool_rt.py")
    src_rt = open(rt, encoding="utf-8").read()
    orig = before.decode("utf-8")
    chk("运行时副本已生成", os.path.isfile(rt))
    chk("8 个路径常量全部替换", any(("替换 8/8 处" in x) for x in logs))
    chk("原始文件未被改动", open(orig_path, "rb").read() == before)
    chk("FB 指向缓存内工作区",
        os.path.normcase(bake.FB) == os.path.normcase(os.path.join(assets, "FirstBootKit")),
        bake.FB)
    chk("DrvCe 源指向缓存", bake.TEMP_DRVCE.startswith(assets), bake.TEMP_DRVCE)
    chk("成品 WIM 落到指定输出目录", os.path.dirname(bake.WIN10_WIM) == out_dir,
        os.path.basename(bake.WIN10_WIM))
    chk("libwim 可加载", getattr(bake, "lib", None) is not None)
    chk("DEFAULT_STEP_TEXT 键数 = 10", len(bake.DEFAULT_STEP_TEXT) == 10,
        str(list(bake.DEFAULT_STEP_TEXT.keys())))

    import difflib
    import re as _re
    marker = "# ===== 以下为原始 firpe_bake_tool.py 源码"
    body = src_rt.split(marker, 1)[-1].split("\n", 1)[-1].lstrip("\n")
    d = list(difflib.unified_diff(orig.splitlines(), body.splitlines(), lineterm="", n=0))
    removed = [l for l in d if l.startswith("-") and not l.startswith("---")]
    added = [l for l in d if l.startswith("+") and not l.startswith("+++")]
    pat = _re.compile(r"^-\s*(FB|WIN10_WIM|WIN11_WIM|TEMP_TUBIE|TEMP_AIDA64|TEMP_DRVCE"
                      r"|TEMP_MEMTEST64|TEMP_TM5)\s*=")
    chk("被删行恰好 8 行且全是路径常量行",
        len(removed) == 8 and all(pat.match(l) for l in removed), "removed=%d" % len(removed))
    chk("新增行恰好 8 行", len(added) == 8, "added=%d" % len(added))
    chk("函数体（def 起）零差异",
        src_rt[src_rt.index("\ndef "):] == orig[orig.index("\ndef "):])

    print("== 7) 干跑拦截 ==")
    calls = []
    bake.log = calls.append
    saved = PC.enable_dry_run(bake, log=calls.append)
    r = bake.full_bake("X:/nope.iso", "win10", tools={"DrvCe": True}, opts={}, message="")
    chk("full_bake 被拦截", r is True and any("将调用 full_bake" in c for c in calls))
    r2 = bake.rebake("both")
    chk("rebake 被拦截", r2 is True and any("将调用 rebake" in c for c in calls))
    PC.disable_dry_run(bake, saved)
    chk("恢复后 full_bake 回到原函数", bake.full_bake.__name__ == "full_bake")

    print()
    print("=" * 66)
    print("PASS %d / FAIL %d" % (len(OK), len(FAIL)))
    for f in FAIL:
        print("  FAIL: %s" % f)
    print("=" * 66)
    print("（测试目录保留以便排查: %s）" % WORK)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
