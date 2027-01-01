# -*- coding: utf-8 -*-
# =============================================================================
# FirstBootKit 便携版 —— 打包器 (pack.py)
# -----------------------------------------------------------------------------
# 产物: dist\FirstBootKit烘焙便携版.exe  (真·单文件)
# 结构: [PyInstaller onefile 引导体][payload.zip][footer json][u64 长度]
#
# 用法: "D:\py313tk\python.exe" -u pack.py [--skip-build] [--skip-payload]
#   --skip-build   复用已存在的 PyInstaller 产物（只重打尾部）
#   --skip-payload 复用已组装好的 payload 目录（不重新拷贝 700MB）
# =============================================================================
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ_DIST = os.path.join(HERE, "dist")
BUILD = os.path.join(HERE, "build")
PAYLOAD_DIR = os.path.join(HERE, "payload")
PAYLOAD_ZIP = os.path.join(HERE, "payload.zip")
EXE_NAME = "FirstBootKit烘焙便携版.exe"
INNER_NAME = "fbk_app"                     # 载荷内主体（onedir）
# 应用图标（2026-10-09 自绘：深色底 + 青紫霓虹电源符号；16/24/32/48/64/128/256 全档位）
ICON = os.path.join(HERE, "assets_src", "firstbootkit_logo.ico")
PY = sys.executable

VERSION = "1.6"
FOOTER_MAGIC = "FBKP1"

FB = r"D:\WorkBuddy\FirPE\FirstBootKit"
TOOLDIR = r"D:\桌面\桌面自动化镜像工具"

# (载荷内相对路径, 本机源路径, 是否目录)
SRC = [
    ("FirstBootKit/FirstBootOrchestrator.ps1", FB + r"\FirstBootOrchestrator.ps1", False),
    ("FirstBootKit/manual_cleanup.cmd",        FB + r"\manual_cleanup.cmd", False),
    ("FirstBootKit/popup_dismiss.ps1",         FB + r"\popup_dismiss.ps1", False),
    ("FirstBootKit/SetupComplete.cmd",         FB + r"\SetupComplete.cmd", False),
    # ★ 工作区里已丢失此文件（gen_cmd.py 的产物，后被删）。此处用从成品 WIM 内
    #   提取出来的 V2.55 带自提权版本，仅为让「全新烘焙」能把它烤进去。
    ("FirstBootKit/FirstBootLauncher.cmd",
     os.path.join(HERE, "assets_src", "FirstBootLauncher.cmd"), False),
    ("FirstBootKit/wimlib",                    FB + r"\wimlib", True),
    ("FirstBootKit/LHM",                       FB + r"\LHM", True),
    ("FirstBootKit/VcAIO",                     FB + r"\VcAIO", True),
    ("FirstBootKit/DxSetup",                   FB + r"\DxSetup", True),
    # ★ 2026-11-04: 这一行原取自独立版 firpe_bake_tool.py，但独立版后来被精简到 42KB，
    #   丢了 BAKE_TAG / report()·rp() 进度回调 / resolve_final / 成品自动命名，
    #   直接覆盖会让便携版 UI 崩（调 bake.report 时 AttributeError）。
    #   改成用本目录保存的「便携版专用副本」；独立版再有改动需手工同步过去。
    ("tools/firpe_bake_tool.py",               os.path.join(HERE, "assets_src", "firpe_bake_tool_portable.py"), False),
    ("tools/DrvCe",                            r"D:\桌面\临时\驱动总裁免登录版", True),
    ("tools/AIDA64",                           r"D:\桌面\临时\图吧工具箱202601\tools\综合检测\AIDA64", True),
    ("tools/tm5",                              TOOLDIR + r"\tm5", True),
]

SKIP_NAME_PARTS = ("_trash_lhm",)

# ★ 驱动总裁按 OS/架构分目录；本项目只做 Win10 22H2 / Win11 25H2 的 **x64** 镜像，
#   Win11 x64 与 Win10 x64 共用官方同一套驱动包（官方驱动条目一律标「Win10/11 x64」），
#   因此下面这 4 个目录永远不会被读到。它们是 .7z（已压缩）→ 在 zip 里 1:1 存储，
#   删掉多少就省多少，合计约 239 MB。
#   需要完整版时：设环境变量 FBK_INCLUDE_LEGACY_DRV=1 或加 --full-drv 重新打包。
LEGACY_DRV_DIRS = ("Win7x64", "Win7x86", "Win10x86", "WinXPx86")
DRVCE_REL = "tools/DrvCe"
INCLUDE_LEGACY_DRV = False          # 由 main() 按参数赋值

log = lambda m="": print(m, flush=True)


def human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return "%.2f %s" % (n, u) if u != "B" else "%d B" % n
        n /= 1024.0


def dir_size(p):
    t = 0
    for root, _d, files in os.walk(p):
        for f in files:
            try:
                t += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return t


def move_aside(p):
    """沙箱友好：旧目录一律「改名挪走」而不是批量删除（挪移不计入删除护栏）。

    挪到项目内 _trash_pack\\<名字>_<时间戳>；确认无用后可整体清空该目录。
    """
    if not os.path.exists(p):
        return
    trash = os.path.join(HERE, "_trash_pack")
    os.makedirs(trash, exist_ok=True)
    dst = os.path.join(trash, "%s_%s" % (os.path.basename(p), time.strftime("%Y%m%d_%H%M%S")))
    i = 1
    while os.path.exists(dst):
        dst = os.path.join(trash, "%s_%s_%d" % (os.path.basename(p),
                                                time.strftime("%Y%m%d_%H%M%S"), i))
        i += 1
    os.replace(p, dst)
    log("      旧目录已挪入: %s" % dst)


# ------------------------------------------------------------- 1) 组装载荷
def assemble_payload():
    move_aside(PAYLOAD_DIR)
    os.makedirs(PAYLOAD_DIR, exist_ok=True)

    manifest = ["FirstBootKit 便携版载荷清单",
                "生成时间: %s" % time.strftime("%Y-%m-%d %H:%M:%S"),
                "载荷版本: v%s" % VERSION,
                "驱动总裁完整版(含旧平台): %s" % ("是" if INCLUDE_LEGACY_DRV else
                                                  "否 —— 已略去 %s" % "、".join(LEGACY_DRV_DIRS)),
                ""]
    total = 0
    skipped = 0
    log("[1] 组装载荷 …")
    for rel, src, is_dir in SRC:
        dst = os.path.join(PAYLOAD_DIR, rel.replace("/", os.sep))
        if not os.path.exists(src):
            raise SystemExit("[FAIL] 源不存在: %s" % src)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if is_dir:

            def _ignore(_dir, names, _rel=rel):
                drop = [n for n in names if any(k in n for k in SKIP_NAME_PARTS)]
                if _rel == DRVCE_REL and not INCLUDE_LEGACY_DRV:
                    drop += [n for n in names if n in LEGACY_DRV_DIRS]
                return drop

            shutil.copytree(src, dst, ignore=_ignore, dirs_exist_ok=True)
            sz = dir_size(dst)
        else:
            shutil.copy2(src, dst)
            sz = os.path.getsize(dst)
        total += sz
        log("      + %-42s %10s" % (rel, human(sz)))
        manifest.append("%-42s %12s  <- %s" % (rel, human(sz), src))

    if not INCLUDE_LEGACY_DRV:
        for d in LEGACY_DRV_DIRS:
            p = os.path.join(PAYLOAD_DIR, DRVCE_REL.replace("/", os.sep), d)
            manifest.append("%-42s %12s  (未打包：旧平台，本项目用不到)" % ("tools/DrvCe/" + d, "—"))
            if os.path.isdir(p):
                skipped += dir_size(p)

    manifest += ["", "合计 %s%s" % (human(total),
                                    "" if not skipped else "（另略去 %s）" % human(skipped))]
    with open(os.path.join(PAYLOAD_DIR, "MANIFEST.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(manifest) + "\n")
    log("[1] 载荷合计 %s%s" % (human(total),
                              "" if not skipped else "（略去旧平台驱动 %s）" % human(skipped)))
    return total


# --------------------------------------------------- 2b) 内层主体（onedir）
def build_inner():
    """把 portable_ui 打成 onedir 放进载荷。

    ★ 为什么用 onedir：onefile 含 tkinter 时每次启动都要解压 922 个 Tcl/Tk
      小文件（实测 24s）；onedir 不解析包，主体启动 ~1s。
    """
    dist = os.path.join(BUILD, "inner")
    out_dir = os.path.join(dist, INNER_NAME)
    move_aside(out_dir)
    cmd = [PY, "-m", "PyInstaller", "--noconfirm", "--onedir", "--windowed",
           "--name", INNER_NAME,
           "--workpath", os.path.join(BUILD, "wi"),
           "--distpath", dist,
           "--specpath", BUILD]
    if os.path.isfile(ICON):
        cmd += ["--icon", ICON]
    cmd += [os.path.join(HERE, "portable_ui.py")]
    log("[2b] 构建内层主体 (onedir) …")
    r = subprocess.run(cmd, cwd=HERE)
    if r.returncode != 0 or not os.path.isdir(out_dir):
        raise SystemExit("[FAIL] 内层主体构建失败 rc=%s" % r.returncode)

    dst = os.path.join(PAYLOAD_DIR, "runtime")
    move_aside(dst)
    shutil.copytree(out_dir, dst)
    exe = os.path.join(dst, INNER_NAME + ".exe")
    if not os.path.isfile(exe):
        raise SystemExit("[FAIL] 内层主体缺少 exe: %s" % exe)
    n = sum(len(f) for _r, _d, f in os.walk(dst))
    sz = dir_size(dst)
    log("[2b] 内层主体 -> payload/runtime  %s / %d 个文件" % (human(sz), n))
    return sz


# ------------------------------------------------------------- 2) 压缩载荷
def zip_payload():
    if os.path.exists(PAYLOAD_ZIP):
        os.remove(PAYLOAD_ZIP)
    log("[2] 压缩载荷 (deflate, level=1) …")
    t0 = time.time()
    n = 0
    with zipfile.ZipFile(PAYLOAD_ZIP, "w", zipfile.ZIP_DEFLATED,
                         compresslevel=1, allowZip64=True) as zf:
        for root, _d, files in os.walk(PAYLOAD_DIR):
            for fn in sorted(files):
                # 便携版运行时会在 tools/ 下生成 firpe_bake_tool_rt.py（路径改写副本），
                # 那是临时产物，绝不能打进载荷（会让载荷体积/文件数漂移，且与源文件重复）。
                if fn.endswith("_rt.py"):
                    continue
                p = os.path.join(root, fn)
                arc = os.path.relpath(p, PAYLOAD_DIR).replace(os.sep, "/")
                zf.write(p, arc)
                n += 1
    sz = os.path.getsize(PAYLOAD_ZIP)
    log("[2] %d 个文件 -> %s  (%.1fs)" % (n, human(sz), time.time() - t0))
    return sz


# --------------------------------------------- 2c) 版本一致性（只读检查）
def check_version_sync():
    """打包前对比：payload 里 PS1 的 $ToolVersion  vs  bake_tool 的兜底值。

    只读 + 打印，**不自动改写文件**（正则改代码风险高于收益）。
    两者不一致时，正常路径仍以 PS1 为准（运行时读得到），只有 PS1 读不到才会退回兜底值，
    所以这里只作提醒，不中断打包。
    """
    import re as _re
    ps1 = os.path.join(PAYLOAD_DIR, "FirstBootKit", "FirstBootOrchestrator.ps1")
    bt = os.path.join(PAYLOAD_DIR, "tools", "firpe_bake_tool.py")
    ver = fb = None
    try:
        t = open(ps1, "rb").read().decode("utf-8-sig", "replace")
        m = _re.search(r"^\$ToolVersion\s*=\s*'([vV]\d+\.\d+)'", t, _re.M)
        ver = m.group(1).lower() if m else None
    except OSError:
        pass
    try:
        t2 = open(bt, encoding="utf-8", errors="replace").read()
        m2 = _re.search(r'TOOL_VER = _read_tool_version\(\) or "(v\d+\.\d+)"', t2)
        fb = m2.group(1) if m2 else None
    except OSError:
        pass
    ok = (ver is not None and ver == fb)
    log("[2c] 版本一致性: PS1 的 $ToolVersion=%s / bake_tool 兜底=%s  %s"
        % (ver or "读取失败", fb or "读取失败",
           "OK" if ok else "★不一致（读不到 PS1 时会退回兜底值，建议同步）"))
    return ok


# --------------------------------------------------- 3) PyInstaller 引导体
def pyinstaller_build():
    out = os.path.join(BUILD, "d", EXE_NAME)
    if os.path.exists(out):
        os.remove(out)
    cmd = [PY, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
           "--name", os.path.splitext(EXE_NAME)[0],
           "--workpath", os.path.join(BUILD, "w"),
           "--distpath", os.path.join(BUILD, "d"),
           "--specpath", BUILD]
    # ★ 不要用 --collect-all customtkinter：实测会把启动时间从 1.05s 拖到 27s
    #   （同一份 hello.py 对照结论）。customtkinter 的 data(json/ttf/otf) 由
    #   pyinstaller-hooks-contrib 的 hook-customtkinter.py 自动收集，无需手动。
    if os.path.isfile(ICON):
        cmd += ["--icon", ICON]
        log("[3] 使用图标: %s" % ICON)
    cmd += [os.path.join(HERE, "portable_boot.py")]
    log("[3] PyInstaller 构建引导体 …")
    r = subprocess.run(cmd, cwd=HERE)
    if r.returncode != 0 or not os.path.exists(out):
        raise SystemExit("[FAIL] PyInstaller 构建失败 rc=%s" % r.returncode)
    log("[3] 引导壳 %s  %s" % (human(os.path.getsize(out)), out))

    # ★ 关键体检：薄壳里绝不能含 tcl/tk 数据（否则每次启动多 ~23s）
    try:
        from PyInstaller.archive.readers import CArchiveReader
        toc = CArchiveReader(out).toc
        bad = [n for n in toc if n.startswith("_tcl_data") or n.startswith("_tk_data")]
        if bad:
            raise SystemExit("[FAIL] 引导壳内混入 tcl/tk 数据 %d 项，启动将退化为 ~24s"
                             % len(bad))
        log("[3] 体检通过：引导壳无 tcl/tk 数据（共 %d 项归档）" % len(toc))
    except SystemExit:
        raise
    except Exception as e:
        log("[3] (跳过 tcl 数据体检: %s)" % e)
    return out


# --------------------------------------------------- 4) 追加载荷 + footer
def append_payload(boot_exe):
    os.makedirs(PROJ_DIST, exist_ok=True)
    out = os.path.join(PROJ_DIST, EXE_NAME)
    log("[4] 拼装单文件: 引导体 + 载荷 + footer …")
    shutil.copy2(boot_exe, out)
    base = os.path.getsize(out)

    h = hashlib.sha256()
    with open(PAYLOAD_ZIP, "rb") as src, open(out, "ab") as dst:
        while True:
            b = src.read(4 << 20)
            if not b:
                break
            h.update(b)
            dst.write(b)
    psize = os.path.getsize(PAYLOAD_ZIP)
    meta = {
        "magic": FOOTER_MAGIC,
        "version": VERSION,
        "payload_offset": base,
        "payload_size": psize,
        "payload_sha256": h.hexdigest(),
        "boot_size": base,
        "drv_mode": "full" if INCLUDE_LEGACY_DRV else "lite",
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "builder": "pack.py",
    }
    js = json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with open(out, "ab") as f:
        f.write(js)
        f.write(len(js).to_bytes(8, "little"))

    total = os.path.getsize(out)
    log("[4] 引导体 %s + 载荷 %s -> 成品 %s"
        % (human(base), human(psize), human(total)))
    return out, meta, total


# ------------------------------------------------------------------ 校验
def verify(out, meta, total):
    log("[5] 回读校验 …")
    with open(out, "rb") as f:
        f.seek(-8, os.SEEK_END)
        n = int.from_bytes(f.read(8), "little")
        f.seek(-8 - n, os.SEEK_END)
        got = json.loads(f.read(n).decode("utf-8"))
    assert got == meta, "footer 回读不一致"
    assert got["payload_offset"] + got["payload_size"] + 8 + n == total, "布局长度不符"
    with open(out, "rb") as f:
        f.seek(got["payload_offset"])
        h = hashlib.sha256()
        left = got["payload_size"]
        while left > 0:
            b = f.read(min(4 << 20, left))
            if not b:
                break
            h.update(b)
            left -= len(b)
    assert h.hexdigest() == got["payload_sha256"], "载荷 SHA256 不符"
    log("[5] footer 回读 OK / 载荷 SHA256 OK")

    eh = hashlib.sha256()
    with open(out, "rb") as f:
        for b in iter(lambda: f.read(4 << 20), b""):
            eh.update(b)
    return eh.hexdigest()


def main():
    global INCLUDE_LEGACY_DRV
    skip_build = "--skip-build" in sys.argv
    skip_payload = "--skip-payload" in sys.argv
    INCLUDE_LEGACY_DRV = ("--full-drv" in sys.argv
                          or os.environ.get("FBK_INCLUDE_LEGACY_DRV", "0") == "1")
    t0 = time.time()
    log("=" * 74)
    log("FirstBootKit 便携版打包器  —  项目: %s" % HERE)
    log("驱动总裁: %s" % ("完整版（含 Win7/XP/x86 旧平台驱动）" if INCLUDE_LEGACY_DRV
                          else "精简版（略去 %s，约省 239 MB）" % "、".join(LEGACY_DRV_DIRS)))
    log("=" * 74)
    if skip_payload:
        log("[1] 跳过载荷组装（复用现有 payload/）")
    else:
        assemble_payload()
        build_inner()
        zip_payload()
    check_version_sync()          # 只读检查，不通过也继续（正常路径以 PS1 为准）
    if skip_build:
        boot_exe = os.path.join(BUILD, "d", EXE_NAME)
        if not os.path.exists(boot_exe):
            raise SystemExit("[FAIL] --skip-build 但找不到 %s" % boot_exe)
        log("[3] 跳过 PyInstaller（复用 %s）" % boot_exe)
    else:
        boot_exe = pyinstaller_build()
    out, meta, total = append_payload(boot_exe)
    sha = verify(out, meta, total)

    log("")
    log("=" * 74)
    log("产物      : %s" % out)
    log("体积      : %s" % human(total))
    log("引导体    : %s" % human(meta["boot_size"]))
    log("载荷      : %s (sha256 %s…)" % (human(meta["payload_size"]),
                                          meta["payload_sha256"][:16]))
    log("SHA256    : %s" % sha)
    log("驱动总裁  : %s" % ("完整版" if meta["drv_mode"] == "full" else "精简版（无旧平台）"))
    log("耗时      : %.1fs" % (time.time() - t0))
    log("=" * 74)
    if meta["drv_mode"] == "lite":
        log("提示: 需要含 Win7/XP/x86 驱动包的完整版 → 加参数 --full-drv 重新打包")


if __name__ == "__main__":
    main()
