# -*- coding: utf-8 -*-
# =============================================================================
# FirstBootKit 一键烘焙 · 便携版 —— GUI (bake_portable_gui.py)
# -----------------------------------------------------------------------------
# 版式: 顶部步骤指示 + 左内容区 + 右常驻「预览窗口」+ 进度条 + 底部实时日志/导航
# 功能: 模块启停开关 / 步骤文字编辑 / 自定义动作按钮 / 干跑(预演) / 实时预览
#       / 烘焙进度条(真实阶段 + 百分比 + 用时)
#
# ★ 本文件不含烘焙逻辑，全部调用被导入的 firpe_bake_tool（已由引导层重定向路径）。
# ★ 原始 firpe_bake_tool.py 与既有一切逻辑均未改动。
# ★ 2026-10-10 新增：底部进度条。进度来自烘焙工具里的 report() 回调
#   （bake.PROGRESS_CB），没有回调的旧模块则退化为按日志关键字估算。
# ★ 2026-10-10 新增：成品自动命名预览。识别到镜像后按「真实 Build → 22H2/25H2/26H2」
#   + 「所选版本类型」推算文件名与显示名（与烘焙工具的 auto_naming 同一套规则），
#   在右侧预览里先给用户看，避免烤完才发现名字不对。
# =============================================================================
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox

import portable_common as PC

try:
    import customtkinter as ctk
except Exception as e:  # noqa
    tk.Tk().withdraw()
    messagebox.showerror("依赖缺失", "无法加载 CustomTkinter: %s" % e)
    sys.exit(1)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


def _mmss(sec):
    """秒 -> mm:ss / h:mm:ss。"""
    try:
        sec = max(0, int(sec))
    except (TypeError, ValueError):
        sec = 0
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return ("%d:%02d:%02d" % (h, m, s)) if h else ("%02d:%02d" % (m, s))

# --------------------------------------------------------------- 展示用标签
TOOL_LABELS = {
    "DrvCe":     ("驱动总裁 (DrvCe)", "自动装驱动 · 536 MB"),
    "AIDA64":    ("AIDA64 烤机", "独立目录 /FirstBoot/AIDA64 · 68 MB"),
    "TM5":       ("TM5 内存测试", "1usmus v3 快速档"),
    "VcAIO":     ("VC++ 运行库合集", "VisualCppRedist_AIO_x86_x64.exe · 30 MB"),
    "DxSetup":   ("DirectX 组件", "DxSetup 全量 cab · 99 MB"),
}
OPT_LABELS = {
    "Wallpaper":     ("设置壁纸", "含 $osLabel 自动替换"),
    "PopupFix":      ("弹窗修复", ""),
    "CustomMessage": ("自定义结尾文案", "文案在「步骤文字 - 末尾文案」填写"),
}
FIXED_ITEMS = [
    ("LHM 硬件监控", "PawnIO 签名驱动 · 13 MB（烘焙时固定烤入，不可关）"),
    ("popup_dismiss.ps1", "弹窗自动关闭脚本（随 PS1 一同烤入）"),
    ("SetupComplete.cmd", "首次开机计划任务注册（随 PS1 一同烤入）"),
]
STEP_LABELS = {
    "drvce": "第一步·驱动总裁", "aida64": "第二步·AIDA64 烤机",
    "tm5": "第二步·MemTest64/TM5", "runtime": "第三步·运行库注入",
    "wallpaper": "第四步·设置壁纸", "winTidy": "第四步·桌面任务栏整理",
    "cleanup": "第五步·清除痕迹", "begin": "开头正文",
    "beginSign": "开头签名", "end": "末尾文案",
}
STEP_ORDER = ["begin", "beginSign", "drvce", "aida64", "tm5",
              "runtime", "wallpaper", "winTidy", "cleanup", "end"]
# ★ 2026-10-11：署名不再提供编辑入口 —— 由项目统一固定（值取烘焙工具的
#   DEFAULT_STEP_TEXT["beginSign"]），界面上只展示、不出现输入框。
#   把键名加进这里即可「只读固定」；想恢复可编辑就把该键移出本元组。
FIXED_STEPS = ("beginSign",)
PAGES = ["(1) 源与系统", "(2) 模块开关", "(3) 步骤文字", "(4) 确认烘焙"]

# 预览窗口联动：切页 / 点输入框时，把右侧预览滚到对应区块并红色高亮。
# 值 = (区块起始行前缀, 区块结束行前缀 or None=到末尾)
PV_ANCHORS = {
    "cfg":  ("==== 将写入成品 WIM 的配置 ====", "成品 WIM:"),
    "opts": ("工具组件", "成品 WIM:"),
    "wim":  ("成品 WIM:", "==== 步骤文字 ===="),
    "step": ("==== 步骤文字 ====", None),
}
PAGE_PV_TAG = ["cfg", "opts", "step", "wim"]      # 对应 PAGES 各页

# 「系统版本」下拉：正常情况下选项 = 镜像内全部版本 + 末尾「全部版本（不精简）」。
# 只有在还没识别出镜像时才用 VER_DEFAULT 占位（不再混进版本列表里，避免看着像"伪版本"）。
VER_DEFAULT = "（未识别镜像 · 默认按专业版精简）"
VER_ALL = "全部版本（不精简）"

# 进度条兜底：当烘焙模块没有 report() 回调时（例如路径常量替换未命中而回退导入原件），
# 用日志关键字估算进度。值 = (匹配子串, 百分比)。
LOG_PROGRESS = [
    ("=== 全新烘焙", 2), ("挂载 ISO", 6), ("复制 install.wim", 21),
    ("工作 WIM:", 27), ("精简: 仅留", 29), ("保留全部版本", 29),
    ("烤入 FirstBootKit", 34), ("[img1] add", 45), ("[img2] add", 55),
    ("改名元数据", 84), ("✅ 全新烘焙完成", 100),
    ("=== 增量重烤", 2), ("add(PS1+cmd)", 25), ("overwrite rc=", 70),
    ("=== 校验", 5), ("✅ 两张均通过校验", 100),
    ("步骤文字已写入", 100),
]


def _guess_progress(msg):
    """按日志文本估算进度；认不出来返回 None。"""
    for kw, pct in LOG_PROGRESS:
        if kw in msg:
            return pct
    return None


def _exe_dir():
    """便携 exe 所在目录（薄壳通过 FBK_STUB 告知；源码运行时退回解释器目录）。"""
    stub = os.environ.get("FBK_STUB")
    if stub:
        return os.path.dirname(os.path.abspath(stub))
    return os.path.dirname(os.path.abspath(sys.executable))


# ==================================================================== 镜像探测
# 目的：选完基础镜像后自动识别 ①Win10/Win11 ②镜像内可用的系统版本（专业版/专业工作站版…）
# 做法：WIM/ESD 用 wimlib 只读头部 XML（实测 6 GB 文件仅 0.08 s，不解析卷数据）；
#       ISO 需临时挂载 → 读 sources\install.wim|esd → 立即卸载（需管理员权限）。
# 原则：全程只读，不改动镜像本身；失败一律降级为「手动选」，绝不阻断流程。
_CREATE_NO_WINDOW = 0x08000000
_ARCH_NAMES = {0: "x86", 5: "arm", 6: "ia64", 9: "x64", 12: "arm64"}
_BUILD_WIN11 = 22000            # Build >= 22000 视为 Win11（与项目既有 OS 判定口径一致）

# 「版本类型」短中文名：英文官方名兜底表 + 版本号/品牌名清洗（与烘焙工具的自
# 动命名同规则，保证「下拉里选什么」→「成品名里就是什么」）
_ZH_MAX = 8                     # 「专业工作站版」6 字
_REL_RX = re.compile(r"(?<![0-9])(\d{2})\s*[hH]([12])(?![0-9])")
_EDITION_ZH = {
    "pro": "专业版", "professional": "专业版",
    "pro for workstations": "专业工作站版",
    "professional for workstations": "专业工作站版",
    "pro education": "专业教育版", "professional education": "专业教育版",
    "education": "教育版", "enterprise": "企业版",
    "home": "家庭版", "core": "家庭版",
    "home single language": "家庭单语言版", "core single language": "家庭单语言版",
    "se": "SE版",
}


def _ps(script, timeout=150):
    """跑一段 PowerShell（隐藏窗口）。返回 (rc, stdout, stderr)。"""
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, timeout=timeout,
            creationflags=_CREATE_NO_WINDOW)
        return (r.returncode,
                r.stdout.decode("utf-8", "replace"),
                r.stderr.decode("utf-8", "replace"))
    except subprocess.TimeoutExpired:
        return (-1, "", "PowerShell 超时（%ss）" % timeout)
    except OSError as e:
        return (-1, "", str(e))


def _ps_q(s):
    """PowerShell 单引号字符串转义。"""
    return "'" + str(s).replace("'", "''") + "'"


def mount_iso(iso_path):
    """挂载 ISO，返回盘符（如 'G:'）；失败抛 RuntimeError。"""
    rc, out, err = _ps(
        "$ErrorActionPreference='Stop';"
        "$m=Mount-DiskImage -ImagePath %s -PassThru;"
        "$vol=$m|Get-Volume;$d=$vol.DriveLetter+':';"
        "Write-Output ('FBK_MNT:'+$d)" % _ps_q(iso_path))
    for line in out.splitlines():
        s = line.strip()
        if s.startswith("FBK_MNT:"):
            d = s.split(":", 1)[1].strip()
            if d:
                return d
            break
    raise RuntimeError((err.strip() or "挂载失败（多半是没有以管理员身份运行）")[-220:])


def dismount_iso(iso_path):
    """卸载 ISO（失败也不抛，避免遮蔽真正的错误）。"""
    _ps("$ErrorActionPreference='SilentlyContinue';"
        "Dismount-DiskImage -ImagePath %s|Out-Null" % _ps_q(iso_path), timeout=60)


def read_wim_xml(imagex, wim, timeout=180):
    """用 wimlib 读 WIM/ESD 头部 XML（只读）。返回 (xml文本 or None, 错误文本)。"""
    fd, tmp = tempfile.mkstemp(prefix="fbk_probe_", suffix=".xml")
    os.close(fd)
    raw = b""
    try:
        try:
            r = subprocess.run([imagex, "info", wim, "--extract-xml", tmp],
                               capture_output=True, timeout=timeout,
                               creationflags=_CREATE_NO_WINDOW)
        except subprocess.TimeoutExpired:
            return (None, "读取元数据超时")
        except OSError as e:
            return (None, "无法调用 wimlib：%s" % e)
        if r.returncode != 0:
            msg = (r.stderr or b"").decode("utf-8", "replace").strip()
            return (None, (msg[-200:] if msg else "wimlib 退出码 %d" % r.returncode))
        try:
            with open(tmp, "rb") as f:
                raw = f.read()
        except OSError as e:
            return (None, str(e))
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    if not raw:
        return (None, "镜像元数据为空")
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        txt = raw.decode("utf-16", "replace")
    else:
        txt = raw.decode("utf-8", "replace")
    return (txt.lstrip("\ufeff"), None)


def zh_edition_name(display, name=""):
    """官方显示名 → 短中文类型：'Windows 10 专业工作站版' -> '专业工作站版'。

    ★ 也兼容「本工具自己烤出来的品牌显示名」（如 WIN11 25H2专业版-自动化部署by…）：
      先剥掉版本号前缀与「-自动化部署…」后缀；剥不干净就退回英文 <NAME> 的映射表。
      （与烘焙工具 firpe_bake_tool.zh_edition 同一套规则，保证下拉标签与成品名一致。）
    """
    s = (display or name or "").strip()
    s = re.sub(r"^\s*Windows\s+\d+(?:\.\d+)?\s*", "", s, flags=re.I)
    s = s.split("-")[0].strip()                       # 去「-自动化部署…」
    s = _REL_RX.sub("", s).strip()                    # 去「25H2」
    s = re.sub(r"^\s*WIN1[01]\s*", "", s, flags=re.I).strip()   # 去「WIN11」
    if (s and not re.match(r"^[A-Za-z]", s) and "自动化" not in s and len(s) <= _ZH_MAX):
        return s
    o = re.sub(r"^\s*Windows\s+\d+(?:\.\d+)?\s*", "", (name or "").strip(), flags=re.I).strip()
    return _EDITION_ZH.get(o.lower(), o or s or "专业版")


def parse_wim_xml(txt):
    """解析 WIM XML -> {build, arch, editions:[{index,name,display,zh,edition_id,gb}]}。"""
    def first(tag):
        m = re.search(r"<%s>(.*?)</%s>" % (tag, tag), txt, re.S)
        return m.group(1).strip() if m else ""

    def as_int(s):
        try:
            return int(s)
        except (TypeError, ValueError):
            return 0

    eds = []
    for idx, blk in re.findall(r'<IMAGE INDEX="(\d+)">(.*?)</IMAGE>', txt, re.S):
        def g(tag):
            m = re.search(r"<%s>(.*?)</%s>" % (tag, tag), blk, re.S)
            return m.group(1).strip() if m else ""
        tot = g("TOTALBYTES")
        eds.append({
            "index": as_int(idx),
            "name": g("NAME"),
            "display": g("DISPLAYNAME") or g("NAME"),
            "zh": zh_edition_name(g("DISPLAYNAME"), g("NAME")),
            "edition_id": g("EDITIONID"),
            "gb": (as_int(tot) / 1e9) if tot.isdigit() else 0.0,
        })
    return {"build": as_int(first("BUILD")), "arch": as_int(first("ARCH")), "editions": eds}


def probe_image(imagex, path, log=None):
    """识别镜像。返回 {ok, kind, sysver, build, arch, arch_name, label, editions, err}。

    全程只读；ISO 会临时挂载并保证卸载（finally）。
    """
    def _log(m):
        if log:
            log(m)

    res = {"ok": False, "kind": "", "sysver": "", "build": 0, "arch": 0,
           "arch_name": "", "label": "", "editions": [], "err": ""}
    p = (path or "").strip()
    if not p:
        res["err"] = "未选择基础镜像"
        return res
    if not os.path.isfile(p):
        res["err"] = "文件不存在"
        return res

    ext = os.path.splitext(p)[1].lower()
    mounted = False
    target = p
    try:
        if ext == ".iso":
            res["kind"] = "iso"
            _log("  识别 ISO：临时挂载（需要管理员权限）…")
            drive = mount_iso(p)
            mounted = True
            _log("  已挂载到 %s，查找 sources\\install.*" % drive)
            for nm in ("install.wim", "install.esd"):
                q = os.path.join(drive + os.sep, "sources", nm)
                if os.path.isfile(q):
                    target = q
                    break
            else:
                res["err"] = "ISO 内未找到 sources\\install.wim 或 install.esd"
                return res
        else:
            res["kind"] = (ext.lstrip(".") or "file")

        _log("  读取镜像元数据：%s" % os.path.basename(target))
        txt, err = read_wim_xml(imagex, target)
        if err:
            res["err"] = "读取元数据失败：%s" % err
            return res
        info = parse_wim_xml(txt)
        if not info["editions"]:
            res["err"] = "未解析到任何系统版本"
            return res

        build = info["build"]
        if build:
            sysver = "win11" if build >= _BUILD_WIN11 else "win10"
        else:      # 兜底：从版本名里找
            blob = " ".join(e["name"] for e in info["editions"])
            sysver = "win11" if re.search(r"Windows\s*11", blob, re.I) else "win10"

        res.update(ok=True, sysver=sysver, build=build, arch=info["arch"],
                   arch_name=_ARCH_NAMES.get(info["arch"], str(info["arch"]) or "?"),
                   editions=info["editions"])
        res["label"] = "%s · Build %s · %s" % (
            "Windows 11" if sysver == "win11" else "Windows 10",
            build or "?", res["arch_name"])
        _log("  ✅ %s，共 %d 个版本：%s"
             % (res["label"], len(res["editions"]),
                "、".join(e["zh"] for e in res["editions"])))
        return res
    except Exception as e:
        res["err"] = str(e)
        return res
    finally:
        if mounted:
            _log("  卸载 ISO …")
            dismount_iso(p)


# =================================================================== 主界面
class App(ctk.CTk):
    def __init__(self, bake, assets, footer):
        super().__init__()
        self.bake = bake
        self.assets = assets
        self.footer = footer or {}
        self.title("FirstBootKit 一键烘焙 · 便携版  V%s" % PC.VERSION)
        self.geometry("1180x880")
        self.minsize(1040, 760)

        exe_dir = _exe_dir()
        self.out_dir = (os.environ.get("FBK_OUT_DIR")
                        or (r"D:\桌面\桌面自动化镜像工具\ISO"
                            if os.path.isdir(r"D:\桌面\桌面自动化镜像工具\ISO")
                            else os.path.join(exe_dir, "ISO")))
        os.environ["FBK_OUT_DIR"] = self.out_dir
        self._sync_wim_paths()

        self._busy = False
        self._buttons = []
        self._step = 0
        self._dry_saved = None
        self.dry = False
        self._probe = None           # 最近一次镜像识别结果
        self._probe_job = None       # 防抖 job id
        self._probe_seq = 0          # 结果序号（丢弃过期回调）
        self._ver_map = {}           # 下拉显示名 -> 版本字典
        self._os_manual = None       # 用户手动选过的目标系统；None 表示一直按识别结果走
        self._os_auto_setting = False   # 程序自己在 set 分段按钮（用于区分是否用户点击）
        self._pv_focus = "cfg"       # 预览窗口当前要高亮的区块
        # ★ V1.6: 烤机时长（只作用于「全新烘焙」；写进镜像 firstboot.config.json 的 dur）
        self.dur_on = ctk.BooleanVar(value=False)   # 自定义开关，默认关 = 走 200/170
        self.dur_var = ctk.StringVar(value="200")   # AIDA64 秒数；TM5 恒 = 本值 - 30

        # ---- 烘焙进度条状态 ----
        self._prog = {"running": False, "shown": 0.0, "target": 0.0,
                      "t0": 0.0, "job": None, "act": ""}
        # 新版烘焙模块带 report()/PROGRESS_CB → 用真实阶段；否则退回日志关键字估算
        self._prog_native = callable(getattr(self.bake, "report", None))
        if self._prog_native:
            try:
                self.bake.PROGRESS_CB = self._prog_cb
            except Exception:
                self._prog_native = False

        self._build_ui()
        self.log("便携版 V%s 已就绪" % PC.VERSION)
        self.log("资源缓存: %s" % assets)
        self.log("成品目录: %s" % self.out_dir)

    # ------------------------------------------------------------ 基础工具
    def log(self, msg=""):
        text = str(msg)
        self.after(0, self._append_log, text)
        # 旧版烘焙模块没有 report() 回调时，用日志关键字估个进度，保证进度条不至于一直不动
        if self._prog["running"] and not self._prog_native:
            p = _guess_progress(text)
            if p is not None and p > self._prog["target"]:
                self._prog["target"] = float(p)

    def _append_log(self, msg):
        try:
            self.logbox.configure(state="normal")
            self.logbox.insert("end", msg + "\n")
            self.logbox.see("end")
            self.logbox.configure(state="disabled")
        except Exception:
            pass

    def set_busy(self, b):
        self._busy = b
        for w in self._buttons:
            try:
                w.configure(state="disabled" if b else "normal")
            except Exception:
                pass

    def run_bg(self, fn, done=None, title=None):
        """后台跑一个任务；title 非空时同步驱动底部进度条（开始/结束）。"""
        if self._busy:
            return

        def worker():
            ok = True
            if title:
                self.after(0, self._prog_begin, title)
            try:
                fn()
            except Exception as e:
                ok = False
                self.log("[!!] 异常: %s" % e)
            finally:
                if title:
                    self.after(0, self._prog_end, ok)
                self.after(0, self.set_busy, False)
                if done:
                    self.log(done)
        self.set_busy(True)
        threading.Thread(target=worker, daemon=True).start()

    def _sync_wim_paths(self):
        """把成品 WIM 路径重定向到当前输出目录（只改模块属性，不改源码）。"""
        for attr in ("WIN10_WIM", "WIN11_WIM"):
            cur = getattr(self.bake, attr, "")
            if cur:
                setattr(self.bake, attr, os.path.join(self.out_dir, os.path.basename(cur)))

    # ------------------------------------------------------------ 界面搭建
    def _build_ui(self):
        bar = ctk.CTkFrame(self)
        bar.pack(fill="x", padx=12, pady=(10, 4))
        ctk.CTkLabel(bar, text="FirstBootKit 一键烘焙 · 便携版",
                     font=ctk.CTkFont(size=15, weight="bold")).pack(side="left", padx=6)
        _mode = ("完整驱动" if (self.footer.get("drv_mode") or "lite") == "full"
                 else "精简驱动(仅 Win10x64)")
        ctk.CTkLabel(bar, text="便携模式 · %s" % _mode, text_color="#7fd39a",
                     fg_color="#243b2a", corner_radius=10, padx=10).pack(side="left", padx=8)
        ctk.CTkLabel(bar, text="V%s · baking v5.27" % PC.VERSION,
                     text_color=("gray70", "gray60")).pack(side="right", padx=8)

        ind = ctk.CTkFrame(self)
        ind.pack(fill="x", padx=12, pady=(0, 4))
        self.step_labels = []
        for t in PAGES:
            lbl = ctk.CTkLabel(ind, text=t, font=ctk.CTkFont(size=13),
                               corner_radius=6, padx=8, pady=6, cursor="hand2")
            lbl.pack(side="left", padx=4, fill="x", expand=True)
            lbl.bind("<Button-1>", lambda e, i=len(self.step_labels): self._show_step(i))
            self.step_labels.append(lbl)

        body = ctk.CTkFrame(self)
        body.pack(fill="both", expand=True, padx=12, pady=4)
        self.container = ctk.CTkFrame(body)
        self.container.pack(side="left", fill="both", expand=True, padx=(0, 8))
        self.pages = [self._p_source(), self._p_switch(), self._p_steptext(),
                      self._p_confirm()]
        for p in self.pages:
            p.place(in_=self.container, x=0, y=0, relwidth=1, relheight=1)

        right = ctk.CTkFrame(body, width=430)
        right.pack(side="right", fill="both")
        right.pack_propagate(False)
        self.right = right
        head = ctk.CTkFrame(right)
        head.pack(fill="x", padx=6, pady=(6, 2))
        ctk.CTkLabel(head, text="预览窗口", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left")
        self.pv_mode = ctk.CTkLabel(head, text="实烤", fg_color="#243b2a", corner_radius=9,
                                    text_color="#7fd39a", padx=8)
        self.pv_mode.pack(side="left", padx=8)
        b = ctk.CTkButton(head, text="复制", width=56, command=self._copy_preview)
        b.pack(side="right")
        self._buttons.append(b)
        self.preview = ctk.CTkTextbox(right, wrap="none", font=ctk.CTkFont(family="Consolas", size=12))
        self.preview.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.preview.configure(state="disabled")

        self._build_progress()
        self._build_log()
        self._build_nav()
        self._show_step(0)

    # ---------------------------------------------------------- 烘焙进度条
    def _build_progress(self):
        """底部常驻进度条：状态文字 + 百分比 + 已用时间。烘焙/重烤/校验时实时推进。"""
        wrap = ctk.CTkFrame(self)
        wrap.pack(fill="x", padx=12, pady=(0, 4))
        ctk.CTkLabel(wrap, text="烘焙进度", width=62, anchor="w",
                     font=ctk.CTkFont(size=12, weight="bold")).pack(side="left", padx=(8, 2))
        self.prog_bar = ctk.CTkProgressBar(wrap, width=300, height=14)
        self.prog_bar.set(0)
        self.prog_bar.pack(side="left", padx=(2, 8), pady=9)
        self.prog_pct = ctk.CTkLabel(wrap, text="0%", width=44, anchor="w",
                                     font=ctk.CTkFont(size=12, weight="bold"))
        self.prog_pct.pack(side="left", padx=(0, 4))
        self.prog_stage = ctk.CTkLabel(wrap, text="未开始 · 点右下「▶ 开始烘焙」",
                                       anchor="w", text_color=("gray70", "gray60"))
        self.prog_stage.pack(side="left", padx=6, fill="x", expand=True)
        self.prog_time = ctk.CTkLabel(wrap, text="", width=104, anchor="e",
                                      text_color=("gray70", "gray60"))
        self.prog_time.pack(side="right", padx=8)

    def _prog_cb(self, pct, text=""):
        """由烘焙模块在工作线程里调用 → 转投到 Tk 线程。"""
        try:
            self.after(0, self._prog_apply, float(pct), str(text))
        except Exception:
            pass

    def _prog_apply(self, pct, text=""):
        """（Tk 线程）落地一次烘焙模块上报的阶段事件。"""
        if not self._prog["running"]:
            return
        pct = max(0.0, min(100.0, float(pct)))
        if pct > self._prog["target"]:
            self._prog["target"] = pct
        if text:
            self.prog_stage.configure(text=text)

    def _prog_begin(self, act):
        """（Tk 线程）一次任务开始：归零并起动画。"""
        self._prog.update(running=True, shown=0.0, target=1.5, t0=time.time(),
                          act=act or "烘焙")
        try:
            self.prog_bar.configure(progress_color="#1f6feb")
            self.prog_bar.set(0)
            self.prog_pct.configure(text="0%", text_color=("gray15", "gray90"))
            self.prog_stage.configure(text="%s：准备中…" % self._prog["act"],
                                      text_color="#e0c070")
            self.prog_time.configure(text="已用 00:00")
        except Exception:
            pass
        self._prog_tick()

    def _prog_tick(self):
        """推进动画：有真实事件就快速逼近；长时间无事件（wimlib 压缩整颗 WIM）
        则缓慢蠕动，让用户看出"还在干活"，同时封顶不虚报成 100%。"""
        if not self._prog["running"]:
            return
        elapsed = time.time() - self._prog["t0"]
        shown, target = self._prog["shown"], self._prog["target"]
        if shown < target:
            self._prog["shown"] = min(target, shown + 1.5 + target * 0.15)
        else:
            cap = min(97.0, target + 6.0)
            if shown < cap:
                self._prog["shown"] = min(cap, shown + 0.12)
        v = max(0.0, min(100.0, self._prog["shown"]))
        try:
            self.prog_bar.set(v / 100.0)
            self.prog_pct.configure(text="%d%%" % int(round(v)))
            self.prog_time.configure(text="已用 %s" % _mmss(elapsed))
        except Exception:
            pass
        self._prog["job"] = self.after(600, self._prog_tick)

    def _prog_end(self, ok=True):
        """（Tk 线程）任务结束：定格 100%（成功）或标红（异常/中止）。"""
        if not self._prog["running"]:
            return
        self._prog["running"] = False
        try:
            if self._prog["job"]:
                self.after_cancel(self._prog["job"])
        except Exception:
            pass
        self._prog["job"] = None
        used = _mmss(time.time() - self._prog["t0"])
        act = self._prog["act"] or "烘焙"
        try:
            if ok:
                self._prog["shown"] = 100.0
                self.prog_bar.set(1.0)
                self.prog_pct.configure(text="100%")
                self.prog_bar.configure(progress_color="#2fa84f")
                self.prog_stage.configure(text="✅ %s完成 · 用时 %s" % (act, used),
                                          text_color="#7fd39a")
            else:
                self.prog_bar.configure(progress_color="#c0504d")
                self.prog_stage.configure(text="❌ %s中断 · 用时 %s（详见下方日志）" % (act, used),
                                          text_color="#f0a0a0")
            self.prog_time.configure(text="用时 %s" % used)
        except Exception:
            pass

    def _prog_reset(self, text=None):
        """回到「未开始」状态（用户手动清空 / 切换动作时用）。"""
        self._prog.update(running=False, shown=0.0, target=0.0, act="")
        try:
            if self._prog["job"]:
                self.after_cancel(self._prog["job"])
        except Exception:
            pass
        self._prog["job"] = None
        try:
            self.prog_bar.configure(progress_color=("#3a3a3a", "#3a3a3a"))
            self.prog_bar.set(0)
            self.prog_pct.configure(text="0%")
            self.prog_stage.configure(text=text or "未开始 · 点右下「▶ 开始烘焙」",
                                      text_color=("gray70", "gray60"))
            self.prog_time.configure(text="")
        except Exception:
            pass

    def _build_log(self):
        wrap = ctk.CTkFrame(self)
        wrap.pack(fill="x", padx=12, pady=(0, 4))
        top = ctk.CTkFrame(wrap)
        top.pack(fill="x", padx=4, pady=2)
        b1 = ctk.CTkButton(top, text="[ - ] 实时日志", width=110, anchor="w", command=self._toggle_log)
        b1.pack(side="left", padx=4)
        b2 = ctk.CTkButton(top, text="清空", width=64, command=self._clear_log)
        b2.pack(side="left", padx=4)
        self.loghint = ctk.CTkLabel(top, text="", text_color=("gray70", "gray60"))
        self.loghint.pack(side="right", padx=8)
        self._buttons += [b1, b2]
        self.logbox = ctk.CTkTextbox(wrap, height=150)
        self.logbox.pack(fill="x", padx=6, pady=(0, 6))
        self.logbox.configure(state="disabled")
        self._log_visible = True

    def _toggle_log(self):
        if self._log_visible:
            self.logbox.pack_forget()
            self._log_visible = False
        else:
            self.logbox.pack(fill="x", padx=6, pady=(0, 6))
            self._log_visible = True

    def _clear_log(self):
        self.logbox.configure(state="normal")
        self.logbox.delete("1.0", "end")
        self.logbox.configure(state="disabled")
        if not self._prog["running"]:
            self._prog_reset()

    def _build_nav(self):
        nav = ctk.CTkFrame(self)
        nav.pack(fill="x", padx=12, pady=(0, 10))
        self.dry_box = ctk.CTkFrame(nav, fg_color="#3a2f14")
        self.dry_box.pack(side="left", padx=6, pady=4)
        self.dry_sw = ctk.CTkSwitch(self.dry_box, text="", width=44,
                                    command=self._toggle_dry, onvalue=True, offvalue=False)
        self.dry_sw.pack(side="left", padx=(8, 4), pady=8)
        ctk.CTkLabel(self.dry_box, text="干跑 / 预演\n只打印操作, 不写 WIM",
                     justify="left", text_color=("gray80", "gray70"),
                     font=ctk.CTkFont(size=11)).pack(side="left", padx=(0, 10))
        self.hint = ctk.CTkLabel(nav, text="", anchor="w")
        self.hint.pack(side="left", padx=10, fill="x", expand=True)
        self.prev_btn = ctk.CTkButton(nav, text="← 上一步", width=104, command=self._prev)
        self.prev_btn.pack(side="right", padx=6)
        self.next_btn = ctk.CTkButton(nav, text="下一步 →", width=104, command=self._next)
        self.next_btn.pack(side="right", padx=6)
        self.run_btn = ctk.CTkButton(nav, text="▶ 开始烘焙", width=140, fg_color="#2a7a3a",
                                     command=self._run)
        self._buttons += [self.prev_btn, self.next_btn, self.run_btn, self.dry_sw]

    # -------------------------------------------------------- 页(1) 源与系统
    def _p_source(self):
        f = ctk.CTkFrame(self.container)
        ctk.CTkLabel(f, text="(1) 源与系统", font=ctk.CTkFont(size=16, weight="bold")).pack(
            anchor="w", padx=14, pady=(14, 6))
        ctk.CTkLabel(f, text="全新烘焙需选基础镜像(ISO/WIM)，选好后自动识别系统与可用版本。"
                             "日常只改组件时用「增量重烤」。",
                     text_color=("gray70", "gray60"), wraplength=760, justify="left").pack(
            anchor="w", padx=14, pady=(0, 10))

        r = ctk.CTkFrame(f)
        r.pack(fill="x", padx=14, pady=4)
        ctk.CTkLabel(r, text="目标系统", width=92, anchor="w").pack(side="left", padx=6)
        self.os_seg = ctk.CTkSegmentedButton(r, values=["自动", "Win10", "Win11"],
                                             command=lambda _v: self._on_os_changed())
        self.os_seg.set("自动")
        self.os_seg.pack(side="left", padx=6)
        b = ctk.CTkButton(r, text="重新识别", width=76, command=self._start_probe)
        b.pack(side="right", padx=6)
        self._buttons.append(b)
        self.probe_info = ctk.CTkLabel(r, text="待选择基础镜像", anchor="w",
                                       text_color=("gray65", "gray55"),
                                       corner_radius=10, padx=10)
        self.probe_info.pack(side="left", padx=8)

        r = ctk.CTkFrame(f)
        r.pack(fill="x", padx=14, pady=4)
        ctk.CTkLabel(r, text="基础镜像", width=92, anchor="w").pack(side="left", padx=6)
        self.src_var = ctk.StringVar(value="")
        ctk.CTkEntry(r, textvariable=self.src_var).pack(side="left", padx=6, fill="x", expand=True)
        b = ctk.CTkButton(r, text="浏览…", width=76, command=self._pick_src)
        b.pack(side="left", padx=6)
        self._buttons.append(b)
        self.src_var.trace_add("write", lambda *_: self._on_src_changed())

        r = ctk.CTkFrame(f)
        r.pack(fill="x", padx=14, pady=4)
        ctk.CTkLabel(r, text="系统版本", width=92, anchor="w").pack(side="left", padx=6)
        self.ver_var = ctk.StringVar(value=VER_DEFAULT)
        self.ver_menu = ctk.CTkOptionMenu(r, values=[VER_DEFAULT, VER_ALL],
                                          variable=self.ver_var, width=248,
                                          fg_color=("#2b2b2b", "#2b2b2b"),
                                          button_color=("#3a3a3a", "#3a3a3a"),
                                          button_hover_color=("#4a4a4a", "#4a4a4a"),
                                          command=lambda _v: self.render())
        self.ver_menu.pack(side="left", padx=6)
        self._buttons.append(self.ver_menu)
        self.ver_hint = ctk.CTkLabel(r, text="（选好镜像后自动列出）", anchor="w",
                                     text_color=("gray65", "gray55"))
        self.ver_hint.pack(side="left", padx=6)

        r = ctk.CTkFrame(f)
        r.pack(fill="x", padx=14, pady=4)
        ctk.CTkLabel(r, text="成品输出到", width=92, anchor="w").pack(side="left", padx=6)
        self.out_var = ctk.StringVar(value=self.out_dir)
        ctk.CTkEntry(r, textvariable=self.out_var).pack(side="left", padx=6, fill="x", expand=True)
        b = ctk.CTkButton(r, text="浏览…", width=76, command=self._pick_out)
        b.pack(side="left", padx=6)
        b2 = ctk.CTkButton(r, text="应用", width=60, command=self._apply_out)
        b2.pack(side="left", padx=4)
        self._buttons += [b, b2]

        # ★ V1.4：成品**文件名**可自定义（开关）。镜像内部显示名/署名仍固定，不受这里影响。
        r = ctk.CTkFrame(f)
        r.pack(fill="x", padx=14, pady=4)
        ctk.CTkLabel(r, text="成品文件名", width=92, anchor="w").pack(side="left", padx=6)
        self.name_var = ctk.StringVar(value="")
        self.name_sw = ctk.CTkSwitch(r, text="自定义", width=88,
                                     command=self._toggle_custom_name)
        self.name_sw.pack(side="left", padx=(6, 8))
        self.name_entry = ctk.CTkEntry(r, textvariable=self.name_var,
                                       placeholder_text="自动命名（版本号 + 版本类型）")
        self.name_entry.pack(side="left", padx=6, fill="x", expand=True)
        self.name_entry.configure(state="disabled")
        self.name_hint = ctk.CTkLabel(r, text="自动命名", width=170, anchor="w",
                                      text_color=("gray65", "gray55"))
        self.name_hint.pack(side="left", padx=6)
        self.name_var.trace_add("write", lambda *_: self.render())
        self._buttons.append(self.name_sw)

        r = ctk.CTkFrame(f)
        r.pack(fill="x", padx=14, pady=4)
        ctk.CTkLabel(r, text="资源缓存", width=92, anchor="w").pack(side="left", padx=6)
        ctk.CTkLabel(r, text=self.assets, text_color=("gray70", "gray60")).pack(
            side="left", padx=6)

        ctk.CTkLabel(f, text="日常快捷", font=ctk.CTkFont(size=13, weight="bold")).pack(
            anchor="w", padx=14, pady=(14, 4))
        r = ctk.CTkFrame(f)
        r.pack(fill="x", padx=14, pady=4)
        b = ctk.CTkButton(r, text="▶ 全新烘焙（用上面选的镜像 + 版本）", height=32,
                          fg_color="#2a7a3a", hover_color="#33a04b",
                          command=self._run_full_bake_now)
        b.pack(side="left", padx=6, pady=6)
        self._buttons.append(b)
        r = ctk.CTkFrame(f)
        r.pack(fill="x", padx=14, pady=4)
        for label, fn in [
            ("增量重烤（两张）", lambda: self._run(force="rebake_both")),
            ("仅 Win10", lambda: self._run(force="rebake_win10")),
            ("仅 Win11", lambda: self._run(force="rebake_win11")),
        ]:
            b = ctk.CTkButton(r, text=label, command=fn)
            b.pack(side="left", padx=6, pady=6)
            self._buttons.append(b)
        r = ctk.CTkFrame(f)
        r.pack(fill="x", padx=14, pady=4)
        for label, fn, color in [
            ("校验两张 WIM", lambda: self._run(force="verify"), "#2a7a3a"),
            ("打开成品目录", self._open_out, None),
            ("打开资源缓存", lambda: self._open_path(self.assets), None),
            ("打开日志目录", lambda: self._open_path(os.environ.get("TEMP") or "."), None),
        ]:
            b = ctk.CTkButton(r, text=label, fg_color=color, command=fn)
            b.pack(side="left", padx=6, pady=6)
            self._buttons.append(b)
        return f

    def _pick_src(self):
        p = filedialog.askopenfilename(title="选择 ISO 或 install.wim",
                                       filetypes=[("镜像", "*.iso *.wim *.esd"), ("全部", "*.*")])
        if p:
            self.src_var.set(p)

    # ------------------------------------------- 镜像自动识别（选完镜像自动跑）
    def _on_src_changed(self):
        """输入框内容变化：重绘预览 + 防抖后启动识别（避免打字时反复挂载 ISO）。"""
        self.render()
        if self._probe_job:
            try:
                self.after_cancel(self._probe_job)
            except Exception:
                pass
        self._probe_job = self.after(450, self._start_probe)

    def _start_probe(self):
        if self._probe_job:
            try:
                self.after_cancel(self._probe_job)
            except Exception:
                pass
            self._probe_job = None
        p = self.src_var.get().strip()

        if not p or not os.path.isfile(p):
            self._probe = None
            self._set_ver_values([])
            self._refresh_probe_label()
            self.render()
            return

        self._probe_seq += 1
        seq = self._probe_seq
        self.probe_info.configure(text="正在识别镜像 …（ISO 需临时挂载，稍候）",
                                  text_color="#e0c070", fg_color="#3a2f14")
        imagex = getattr(self.bake, "IMAGEX", "") or ""

        def work():
            r = probe_image(imagex, p, log=self.log)
            self.after(0, lambda: self._apply_probe(seq, r))

        threading.Thread(target=work, daemon=True).start()

    def _apply_probe(self, seq, r):
        if seq != self._probe_seq:
            return                       # 过期结果（用户已换文件）直接丢弃
        self._probe = r
        if r.get("ok"):
            self._set_ver_values(r["editions"])
            # 识别成功 → 把「目标系统」分段按钮切到识别结果，让结果"看得见"
            want = "Win11" if r["sysver"] == "win11" else "Win10"
            if self._os_manual is None and self.os_seg.get() != want:
                self._os_auto_setting = True
                try:
                    self.os_seg.set(want)
                finally:
                    self._os_auto_setting = False
            self.log("已识别镜像：%s；可用版本 %s"
                     % (r["label"], "、".join(e["zh"] for e in r["editions"])))
            # ★ 立刻告诉用户成品会叫什么：版本号按 Build 自动匹配，类型按所选版本匹配
            nm = self._predict_naming()
            if nm.get("basename"):
                self.log("   成品命名将自动匹配：Build %s → %s；例如专业版 → %s"
                         % (nm.get("build") or "?", nm.get("release") or "?",
                            nm["basename"]))
        else:
            self._set_ver_values([])
            self.log("[!!] 镜像识别失败：%s" % (r.get("err") or "未知原因"))
        self._refresh_probe_label()
        self.render()

    def _refresh_probe_label(self):
        """刷新目标系统右侧的状态徽章：绿底=识别成功 / 红底=失败 / 黄底=与手动选择冲突。"""
        r = self._probe
        if not r:
            self.probe_info.configure(
                text="待选择基础镜像" if not self.src_var.get().strip() else "（未识别）",
                text_color=("gray65", "gray55"), fg_color="transparent")
            return
        if not r.get("ok"):
            err = (r.get("err") or "未知原因").replace("\n", " ")
            self.probe_info.configure(text="✗ 识别失败：%s" % err[:38],
                                      text_color="#f0a0a0", fg_color="#3b1e1e")
            return
        base = "Windows 11" if r["sysver"] == "win11" else "Windows 10"
        info = "%s · Build %s · %s" % (base, r.get("build") or "?",
                                       r.get("arch_name") or "?")
        manual = self.os_seg.get()
        if manual in ("Win10", "Win11") and self._os_manual == manual \
                and manual != base.replace("Windows ", ""):
            self.probe_info.configure(text="⚠ %s（你手动选了 %s）" % (info, manual),
                                      text_color="#f0d090", fg_color="#3a2f14")
        else:
            self.probe_info.configure(text="✓ %s" % info,
                                      text_color="#9ae6b4", fg_color="#1e3b2a")

    def _on_os_changed(self):
        """用户点「目标系统」分段按钮（程序自动 set 时会被 _os_auto_setting 挡掉）。"""
        if self._os_auto_setting:
            return
        v = self.os_seg.get()
        self._os_manual = v if v in ("Win10", "Win11") else None
        self._refresh_probe_label()
        self.render()

    def _set_ver_values(self, eds):
        """按识别结果重建「系统版本」下拉。eds 为空则只剩两个特殊项。"""
        self._ver_map = {}
        labels = []
        seen = set()
        for e in eds:
            zh = e.get("zh") or e.get("display") or e.get("name") or ("index %d" % e["index"])
            size = e.get("gb") or 0
            txt = "%s · %.1f GB" % (zh, size) if size else zh
            lbl = txt if zh not in seen else "%s (index %d)" % (txt, e["index"])
            seen.add(zh)
            labels.append(lbl)
            self._ver_map[lbl] = e
        vals = (labels + [VER_ALL]) if labels else [VER_DEFAULT, VER_ALL]
        try:
            self.ver_menu.configure(values=vals)
        except Exception:
            pass
        if self.ver_var.get() not in vals:
            # 默认优先帮用户选「专业版」；镜像里没有就用第一个版本
            pick = next((lb for lb in labels if "专业版" in lb), None)
            self.ver_var.set(pick or (labels[0] if labels else VER_DEFAULT))
        if labels:
            has_pro = any("专业版" in lb for lb in labels)
            self.ver_hint.configure(
                text=("共 %d 个版本可选" % len(labels)) if has_pro
                     else ("⚠ 无「专业版」，将烤第一个：%s" % labels[0].split(" · ")[0]),
                text_color="#7fd39a" if has_pro else "#e0c070")
        else:
            self.ver_hint.configure(text="（选好镜像后自动列出）",
                                    text_color=("gray65", "gray55"))

    def _resolve_os(self):
        """目标系统 -> (sysver, 展示文案)。识别成功后按钮会切到对应项。"""
        v = self.os_seg.get()
        auto = self._os_manual is None        # 用户从未手动改过 → 视作自动识别结果
        if v == "Win10":
            return "win10", "Win10（%s）" % ("自动识别" if auto else "手动指定")
        if v == "Win11":
            return "win11", "Win11（%s）" % ("自动识别" if auto else "手动指定")
        if self._probe and self._probe.get("ok"):
            sv = self._probe["sysver"]
            return sv, "%s（自动识别）" % ("Win11" if sv == "win11" else "Win10")
        return "win10", "Win10（未识别到镜像，按默认）"

    def _resolve_edition(self):
        """系统版本 -> (full_bake 的 edition 参数, 展示文案)。"""
        v = self.ver_var.get()
        if v == VER_ALL:
            return "all", VER_ALL
        e = self._ver_map.get(v)
        if e is None:
            return None, VER_DEFAULT
        return e["name"], "%s (index %d)" % (e.get("zh") or e["name"], e["index"])

    def _predict_naming(self):
        """按识别到的 build + 当前所选版本，推算成品命名。

        返回 {"basename","brand","release","zh","sysver","build"}（推不出返回 {}）。
        与烘焙工具内 full_bake 的 auto_naming 同一套规则（都用 bake.naming）。
        """
        bake = self.bake
        if not callable(getattr(bake, "naming", None)):
            return {}
        r = self._probe or {}
        sv, _ = self._resolve_os()
        build = r.get("build") or 0
        e = self._ver_map.get(self.ver_var.get()) or {}
        zh = (e.get("zh") or "").strip()
        if not zh:                       # 「全部版本」/未选：拿识别到的第一个版本的类型
            eds = r.get("editions") or []
            zh = (eds[0].get("zh") or "").strip() if eds else ""
        hint = os.path.basename(self.src_var.get().strip())
        nm = dict(bake.naming(sv, build, zh, hint))
        nm.update(sysver=sv, build=build, zh=zh or nm.get("zh", ""))
        return nm

    def _pick_out(self):
        p = filedialog.askdirectory(title="选择成品输出目录")
        if p:
            self.out_var.set(p)

    def _apply_out(self):
        d = self.out_var.get().strip()
        if not d:
            return
        self.out_dir = d
        os.environ["FBK_OUT_DIR"] = d
        self._sync_wim_paths()
        self.log("成品目录已切换: %s" % d)
        self.render()

    # ------------------------------------------- 成品文件名自定义（V1.4）
    # ------------------------------------------------------- V1.6 烤机时长
    @staticmethod
    def _parse_dur_sec(s, default=200):
        """输入框 -> 整数秒；非数字回退 default，范围钳到 60~1800。

        ★ 下限 60 是为了保证 TM5 还有 30 秒可跑（TM5 = AIDA64 − 30，其自身下限 30）。
        与烘焙模块 normalize_dur() 的 30~7200 不冲突：那个是防「配置被手改坏」的兜底，
        这里的 60~1800 是界面输入的人为约束。
        """
        try:
            a = int(str(s).strip())
        except Exception:
            return default
        return max(60, min(1800, a))

    def _dur_values(self):
        """当前生效的 (AIDA64 秒, TM5 秒)。开关关 = 默认 (200, 170)。"""
        if not self.dur_on.get():
            return 200, 170
        a = self._parse_dur_sec(self.dur_var.get())
        return a, max(30, a - 30)

    def _dur_payload(self):
        """传给 full_bake 的 dur；开关关 / 旧版烘焙模块不支持 → None（走默认 200/170）。"""
        if not self.dur_on.get() or not hasattr(self.bake, "normalize_dur"):
            return None
        return {"aida64": self._parse_dur_sec(self.dur_var.get())}

    def _dur_note(self):
        """预览里那行「烤机时长」的取值说明。"""
        a, m = self._dur_values()
        if not self.dur_on.get():
            return "默认 AIDA64 %d 秒 / TM5 %d 秒" % (a, m)
        return "自定义 AIDA64 %d 秒 / TM5 %d 秒" % (a, m)

    def _refresh_dur_hint(self):
        """输入框右侧提示 + TM5 联动标签 + 预览刷新。"""
        if not hasattr(self, "dur_hint"):
            return
        if not self.dur_on.get():
            self.dur_hint.configure(text="默认 200 秒", text_color=("gray65", "gray55"))
            # ★ 不能传 text_color=None：customtkinter 会抛
            #   ValueError("color is None, for transparency set color='transparent'")。
            #   这里只改文本，颜色一律不碰（保持 CTkLabel 主题默认）。
            self.dur_tm5_lbl.configure(text="170 秒")
            self.render()
            return
        raw = self.dur_var.get().strip()
        try:
            n = int(raw)
        except Exception:
            n = None
        if n is None:
            self.dur_hint.configure(text="⚠ 请填整数秒（60~1800）", text_color="#e0c070")
            a = 200
        elif n != max(60, min(1800, n)):
            a = max(60, min(1800, n))
            self.dur_hint.configure(text="⚠ 已钳制为 %d 秒" % a, text_color="#e0c070")
        else:
            a = n
            self.dur_hint.configure(text="范围 60~1800 秒", text_color=("gray65", "gray55"))
        self.dur_tm5_lbl.configure(text="%d 秒" % max(30, a - 30))
        self.render()

    def _toggle_dur(self):
        """「自定义」开关：打开才允许填秒数；空的先用默认 200 打底。"""
        on = bool(self.dur_on.get())
        try:
            self.dur_entry.configure(state="normal" if on else "disabled")
        except Exception:
            pass
        if on and not self.dur_var.get().strip():
            self.dur_var.set("200")
        self._refresh_dur_hint()

    def _toggle_custom_name(self):
        """「自定义」开关：打开才允许填文件名；空的先用自动命名的名字打底。"""
        on = bool(self.name_sw.get())
        try:
            self.name_entry.configure(state="normal" if on else "disabled")
        except Exception:
            pass
        if on and not self.name_var.get().strip():
            stem = (self._predict_naming().get("basename") or "").strip()
            if stem:
                self.name_var.set(stem)
        self._refresh_name_hint()
        self.render()

    def _custom_name_stem(self):
        """要传给 full_bake 的自定义文件名；未开启/空 → ""（走自动命名）。"""
        if not bool(self.name_sw.get()):
            return ""
        raw = self.name_var.get().strip()
        if not raw:
            return ""
        try:
            return self.bake.sanitize_wim_name(raw)
        except Exception:
            return raw

    def _refresh_name_hint(self):
        """「成品文件名」那行右侧的小标签：显示最终会用的名字 / 清洗提示。"""
        if not hasattr(self, "name_hint"):
            return
        if not bool(self.name_sw.get()):
            nm = self._predict_naming()
            self.name_hint.configure(
                text="自动: %s" % (nm.get("basename") or "（先选镜像）"),
                text_color=("gray65", "gray55"))
            return
        raw = self.name_var.get().strip()
        if not raw:
            self.name_hint.configure(text="⚠ 还没填名字", text_color="#e0c070")
            return
        try:
            fixed = self.bake.sanitize_wim_name(raw)
            dirty = (self.bake.name_needs_clean(raw)
                     if hasattr(self.bake, "name_needs_clean") else fixed != raw)
        except Exception:
            fixed, dirty = raw, False
        if dirty:
            self.name_hint.configure(text="⚠ 已清洗为 %s" % fixed, text_color="#e0c070")
        else:
            self.name_hint.configure(text="自定义: %s" % fixed, text_color="#7fd39a")

    def _open_out(self):
        self._open_path(self.out_dir)

    def _open_path(self, p):
        try:
            os.makedirs(p, exist_ok=True)
            os.startfile(p)
        except Exception as e:
            self.log("[!!] 打开失败: %s" % e)

    # -------------------------------------------------------- 页(2) 模块开关
    def _p_switch(self):
        f = ctk.CTkFrame(self.container)
        ctk.CTkLabel(f, text="(2) 模块开关", font=ctk.CTkFont(size=16, weight="bold")).pack(
            anchor="w", padx=14, pady=(14, 6))
        ctk.CTkLabel(f, text="开关只决定「本次全新烘焙写不写这一项」，默认值与工具原默认完全一致；"
                             "「增量重烤」不受此处影响。",
                     text_color=("gray70", "gray60"), wraplength=780, justify="left").pack(
            anchor="w", padx=14, pady=(0, 8))

        sf = ctk.CTkScrollableFrame(f)
        sf.pack(fill="both", expand=True, padx=14, pady=4)

        ctk.CTkLabel(sf, text="工具组件", font=ctk.CTkFont(size=13, weight="bold")).pack(
            anchor="w", padx=6, pady=(4, 2))
        self.tool_vars = {}
        for k, (label, desc) in TOOL_LABELS.items():
            self.tool_vars[k] = self._switch_row(sf, label, desc, True)

        ctk.CTkLabel(sf, text="优化项", font=ctk.CTkFont(size=13, weight="bold")).pack(
            anchor="w", padx=6, pady=(12, 2))
        self.opt_vars = {}
        for k, (label, desc) in OPT_LABELS.items():
            self.opt_vars[k] = self._switch_row(sf, label, desc, True)

        # ---- V1.6: 烤机时长（AIDA64 可调；TM5 固定比它少 30 秒，自动联动）----
        ctk.CTkLabel(sf, text="烤机时长", font=ctk.CTkFont(size=13, weight="bold")).pack(
            anchor="w", padx=6, pady=(12, 2))
        ctk.CTkLabel(sf, text="只对「全新烘焙」生效（写进镜像的 firstboot.config.json）。TM5 时长固定 = AIDA64 − 30 秒，随上面的秒数自动联动；开关关掉则用默认 200 / 170 秒。",
                     text_color=("gray65", "gray55"), wraplength=760, justify="left").pack(
            anchor="w", padx=8, pady=(0, 4))

        _r = ctk.CTkFrame(sf)
        _r.pack(fill="x", pady=2)
        self.dur_sw = ctk.CTkSwitch(_r, text="自定义", width=88, variable=self.dur_on,
                                    onvalue=True, offvalue=False, command=self._toggle_dur)
        self.dur_sw.pack(side="left", padx=(6, 10))
        ctk.CTkLabel(_r, text="AIDA64 烤机", width=120, anchor="w").pack(side="left", padx=4)
        self.dur_entry = ctk.CTkEntry(_r, textvariable=self.dur_var, width=90,
                                      state="disabled")
        self.dur_entry.pack(side="left", padx=4)
        ctk.CTkLabel(_r, text="秒", anchor="w").pack(side="left", padx=2)
        self.dur_hint = ctk.CTkLabel(_r, text="", anchor="w")
        self.dur_hint.pack(side="left", padx=8)
        self._buttons.append(self.dur_sw)

        _r2 = ctk.CTkFrame(sf)
        _r2.pack(fill="x", pady=2)
        ctk.CTkLabel(_r2, text="", width=88).pack(side="left", padx=(6, 10))
        ctk.CTkLabel(_r2, text="TM5 内存测试", width=120, anchor="w").pack(side="left", padx=4)
        self.dur_tm5_lbl = ctk.CTkLabel(_r2, text="170 秒", width=90, anchor="w")
        self.dur_tm5_lbl.pack(side="left", padx=4)
        ctk.CTkLabel(_r2, text="秒（= AIDA64 − 30，自动，不可单独改）", anchor="w",
                     text_color=("gray65", "gray55")).pack(side="left", padx=4)
        self.dur_var.trace_add("write", lambda *_: self._refresh_dur_hint())

        ctk.CTkLabel(sf, text="版本处理", font=ctk.CTkFont(size=13, weight="bold")).pack(
            anchor="w", padx=6, pady=(12, 2))
        ctk.CTkLabel(sf, text="★ 已移到 (1) 源与系统的「系统版本」下拉：可选专业版 / 专业工作站版 等，"
                              "或「保留全部版本（不精简）」。",
                     text_color=("gray65", "gray55"), wraplength=760, justify="left").pack(
            anchor="w", padx=8, pady=2)

        ctk.CTkLabel(sf, text="固定项（烘焙时必定烤入，无法关闭）",
                     font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=6, pady=(12, 2))
        for label, desc in FIXED_ITEMS:
            row = ctk.CTkFrame(sf)
            row.pack(fill="x", pady=2)
            ctk.CTkLabel(row, text="[固定]", width=52, text_color=("#e0c070", "#e0c070")).pack(
                side="left", padx=6)
            ctk.CTkLabel(row, text=label, width=160, anchor="w").pack(side="left", padx=6)
            ctk.CTkLabel(row, text=desc, anchor="w",
                         text_color=("gray65", "gray55")).pack(side="left", padx=6)
        return f

    def _switch_row(self, parent, label, desc, default):
        row = ctk.CTkFrame(parent)
        row.pack(fill="x", pady=2)
        var = ctk.BooleanVar(value=default)
        sw = ctk.CTkSwitch(row, text="", width=44, variable=var, onvalue=True, offvalue=False,
                           command=self.render)
        sw.pack(side="left", padx=(6, 10))
        ctk.CTkLabel(row, text=label, width=180, anchor="w").pack(side="left", padx=4)
        if desc:
            ctk.CTkLabel(row, text=desc, anchor="w", text_color=("gray65", "gray55")).pack(
                side="left", padx=6)
        self._buttons.append(sw)
        return var

    # -------------------------------------------------------- 页(3) 步骤文字
    def _p_steptext(self):
        f = ctk.CTkFrame(self.container)
        ctk.CTkLabel(f, text="(3) 步骤文字", font=ctk.CTkFont(size=16, weight="bold")).pack(
            anchor="w", padx=14, pady=(14, 6))
        ctk.CTkLabel(f, text="写入 WIM 内 firstboot.config.json 的 StepText；$osLabel 会按系统自动替换。"
                             "（开头签名为项目固定项，不在这里编辑）",
                     text_color=("gray70", "gray60")).pack(anchor="w", padx=14, pady=(0, 6))

        sf = ctk.CTkScrollableFrame(f)
        sf.pack(fill="both", expand=True, padx=14, pady=6)
        defaults = getattr(self.bake, "DEFAULT_STEP_TEXT", {}) or {}
        self.step_entries = {}
        ordered = [k for k in STEP_ORDER if k in defaults and k not in FIXED_STEPS] + \
                  [k for k in defaults if k not in STEP_ORDER and k not in FIXED_STEPS]
        for key in ordered:
            row = ctk.CTkFrame(sf)
            row.pack(fill="x", pady=4)
            ctk.CTkLabel(row, text=STEP_LABELS.get(key, key), width=150, anchor="nw").pack(
                side="left", padx=6, pady=4)
            # 多行文本框：完整显示文字、自动换行、内容超出时可滚（滚轮不会卡住外层）
            t = ctk.CTkTextbox(row, height=62, wrap="word",
                               font=ctk.CTkFont(size=12))
            t.pack(side="left", padx=6, fill="x", expand=True)
            t.insert("1.0", defaults.get(key, ""))
            t.bind("<KeyRelease>", lambda _e: self.render())
            t.bind("<FocusIn>", lambda _e, k=key: self._focus_preview("step:%s" % k))
            try:      # 接管内部 Text 的滚轮（CTk 默认会吃掉滚轮，导致外层滚不动）
                t._textbox.bind("<MouseWheel>",
                                lambda e, box=t, out=sf: self._wheel_through(e, box, out))
            except Exception:
                pass
            self.step_entries[key] = t
        r = ctk.CTkFrame(f)
        r.pack(fill="x", padx=14, pady=8)
        for label, fn, color in [
            ("从 Win10 WIM 读取", lambda: self._load_step("win10"), None),
            ("从 Win11 WIM 读取", lambda: self._load_step("win11"), None),
            ("恢复默认", self._reset_step, None),
            ("应用到两张 WIM（免重烤）", self._apply_step, "#2a7a3a"),
        ]:
            b = ctk.CTkButton(r, text=label, fg_color=color, command=fn)
            b.pack(side="left", padx=6, pady=6)
            self._buttons.append(b)
        return f

    def _collect_step(self):
        return {k: box.get("1.0", "end-1c") for k, box in self.step_entries.items()}

    def _set_step_box(self, box, text):
        box.delete("1.0", "end")
        box.insert("1.0", text or "")

    def _wheel_through(self, event, box, outer):
        """鼠标停在步骤文本框上滚动：本框内容没超出就把滚轮交给外层滚动容器。"""
        try:
            first, last = box._textbox.yview()
            step = -1 if event.delta > 0 else 1
            if first <= 0.0 and last >= 1.0:
                outer._parent_canvas.yview("scroll", step, "units")
            else:
                box._textbox.yview("scroll", step, "units")
        except Exception:
            pass
        return "break"

    def _load_step(self, which):
        # ★ 成品名会随版本/类型变化 → 用烘焙工具的 resolve_final 定位实际文件
        if hasattr(self.bake, "resolve_final"):
            wim = self.bake.resolve_final(which)
        else:
            wim = self.bake.WIN10_WIM if which == "win10" else self.bake.WIN11_WIM

        def job():
            if not os.path.exists(wim):
                self.log("[!!] %s 不存在: %s" % (which, wim))
                return
            cfg = self.bake.read_firstboot_config(wim)
            if not cfg:
                self.log("[!!] 读取 %s 配置失败" % which)
                return
            st = cfg.get("StepText", {}) or {}
            def upd():
                for k, v in st.items():
                    if k in self.step_entries:
                        self._set_step_box(self.step_entries[k], v)
                self.render()
            self.after(0, upd)
            self.log("[OK] 已从 %s WIM 载入步骤文字（%d 项）" % (which.upper(), len(st)))

        self.run_bg(job, None, title="读取 WIM 配置")

    def _reset_step(self):
        d = getattr(self.bake, "DEFAULT_STEP_TEXT", {}) or {}
        for k, box in self.step_entries.items():
            self._set_step_box(box, d.get(k, ""))
        self.log("已恢复默认步骤文字")

    def _apply_step(self):
        st = self._collect_step()

        def job():
            self.bake.write_step_text("both", step_text=st, message=st.get("end", ""))

        self.run_bg(job, "步骤文字已写入两张 WIM", title="写入步骤文字")

    # ------------------------------------------------------ 页(4) 确认烘焙
    def _p_confirm(self):
        f = ctk.CTkFrame(self.container)
        ctk.CTkLabel(f, text="(4) 确认烘焙", font=ctk.CTkFont(size=16, weight="bold")).pack(
            anchor="w", padx=14, pady=(14, 6))
        ctk.CTkLabel(f, text="选择要执行的动作，核对右侧预览无误后点底部按钮。",
                     text_color=("gray70", "gray60")).pack(anchor="w", padx=14, pady=(0, 10))
        r = ctk.CTkFrame(f)
        r.pack(fill="x", padx=14, pady=6)
        ctk.CTkLabel(r, text="动作", width=60, anchor="w").pack(side="left", padx=6)
        self.act_seg = ctk.CTkSegmentedButton(
            r, values=["全新烘焙", "增量重烤", "仅校验"],
            command=lambda _v: self.render())
        self.act_seg.set("全新烘焙")
        self.act_seg.pack(side="left", padx=6)
        self.warn = ctk.CTkLabel(f, text="", justify="left", wraplength=780,
                                 text_color=("#e0c070", "#e0c070"))
        self.warn.pack(anchor="w", padx=14, pady=6)
        # 大号状态摘要（让本页不只是空白，一眼看出"能不能开烤"）
        self.confirm_big = ctk.CTkLabel(f, text="", font=ctk.CTkFont(size=15, weight="bold"),
                                        justify="left", anchor="w", wraplength=680)
        self.confirm_big.pack(anchor="w", padx=14, pady=(10, 4))
        self.confirm_sub = ctk.CTkLabel(f, text="", justify="left", anchor="w",
                                        text_color=("gray70", "gray60"), wraplength=680)
        self.confirm_sub.pack(anchor="w", padx=14, pady=(0, 8))
        return f

    # ------------------------------------------------------------- 预览窗口
    def _focus_preview(self, tag):
        """把预览窗口的高亮切到指定区块（由切页 / 点输入框触发）。"""
        if tag == self._pv_focus:
            return
        self._pv_focus = tag
        self.render()

    def _highlight_preview(self, tag):
        """滚到对应文字区并红色高亮：区块级用 PV_ANCHORS，逐行用 step:<key>。"""
        try:
            lines = self.preview.get("1.0", "end-1c").split("\n")
        except Exception:
            return
        a = b = None
        if tag.startswith("step:"):
            label = STEP_LABELS.get(tag[5:], "")
            if label:
                a = next((i for i, ln in enumerate(lines)
                          if ln.strip().startswith(label)), None)
                b = a + 1 if a is not None else None
        else:
            anchor = PV_ANCHORS.get(tag)
            if anchor:
                head, nxt = anchor
                a = next((i for i, ln in enumerate(lines) if ln.startswith(head)), None)
                if a is not None:
                    b = len(lines)
                    if nxt:
                        for j in range(a + 1, len(lines)):
                            if lines[j].startswith(nxt):
                                b = j
                                break
        if a is None or b is None:
            return
        try:
            self.preview.tag_remove("hl", "1.0", "end")
            self.preview.tag_add("hl", "%d.0" % (a + 1), "%d.end" % b)
            self.preview.tag_config("hl", foreground="#ff6b6b")
            self.preview.see("%d.0" % (a + 1))
        except Exception:
            pass

    def _copy_preview(self):
        try:
            self.clipboard_clear()
            self.clipboard_append(self._preview_text())
            self.log("预览内容已复制到剪贴板")
        except Exception as e:
            self.log("[!!] 复制失败: %s" % e)

    def _preview_text(self):
        _os_v, os_note = self._resolve_os()
        _ed_p, ed_note = self._resolve_edition()
        act = self.act_seg.get()
        tools = [k for k, v in self.tool_vars.items() if v.get()]
        opts = [k for k, v in self.opt_vars.items() if v.get()]
        L = []
        L.append("==== 将写入成品 WIM 的配置 ====")
        L.append("模式        : %s" % ("干跑/预演（不写盘）" if self.dry else "实烤"))
        _only_new = "" if act == "全新烘焙" else "（仅「全新烘焙」生效）"
        L.append("目标系统    : %s%s" % (os_note, _only_new))
        L.append("动作        : %s" % act)
        L.append("基础镜像    : %s" % (self.src_var.get().strip() or "（未选择）"))
        r = self._probe
        if r and r.get("ok"):
            L.append("镜像识别    : %s · Build %s · %s · %s"
                     % ("Windows 11" if r["sysver"] == "win11" else "Windows 10",
                        r.get("build") or "?", r.get("arch_name") or "?",
                        (r.get("kind") or "").upper()))
            L.append("镜像内版本  : %d 个" % len(r["editions"]))
            chunk = [("%s %.1fG" % (e["zh"], e["gb"])) if e.get("gb") else e["zh"]
                     for e in r["editions"]]
            for i in range(0, len(chunk), 3):
                L.append("   %s" % " · ".join(chunk[i:i + 3]))
        elif r:
            L.append("镜像识别    : ✗ 失败（%s）" % (r.get("err") or "未知"))
        L.append("输出目录    : %s" % self.out_dir)
        L.append("系统版本    : %s%s" % (ed_note, _only_new))
        L.append("工具组件    : %s" % ("、".join(tools) if tools else "无"))
        L.append("固定项      : LHM、popup_dismiss.ps1、SetupComplete.cmd")
        L.append("优化项      : %s" % ("、".join(opts) if opts else "无"))
        L.append("烤机时长    : %s%s" % (self._dur_note(), _only_new))
        L.append("")
        L.append("成品 WIM:")
        nm = self._predict_naming()
        _custom = self._custom_name_stem()
        if act == "全新烘焙":
            L.append("  文件名      : %s" % ((_custom or nm.get("basename"))
                                            or "（先选基础镜像）"))
            L.append("  命名方式    : %s"
                     % ("自定义（开关已开）" if _custom else "自动（版本号 + 类型）"))
            if nm.get("basename"):
                L.append("  版本号/类型 : %s ／ %s（按 Build %s）"
                         % (nm.get("release") or "?", nm.get("zh") or "?",
                            nm.get("build") or "?"))
            L.append("  镜像显示名  : %s  ← 固定，不受文件名开关影响"
                     % (nm.get("brand") or "（沿用默认）"))
        else:
            L.append("  文件名      : （仅「全新烘焙」可指定；本动作针对现有成品）")
        for _sv, _tag in (("win10", "Win10"), ("win11", "Win11")):
            try:
                _cur = (self.bake.resolve_final(_sv)
                        if hasattr(self.bake, "resolve_final")
                        else getattr(self.bake, _sv.upper() + "_WIM", "?"))
            except Exception:
                _cur = "?"
            L.append("  现有成品 %-5s: %s%s" % (_tag, _cur,
                                              "" if os.path.exists(_cur) else "  （不存在）"))
        L.append("")
        L.append("==== 步骤文字 ====")
        for k, v in self.step_entries.items():
            L.append("  %-12s: %s" % (STEP_LABELS.get(k, k),
                                      v.get("1.0", "end-1c") or "（空）"))
        _d = getattr(self.bake, "DEFAULT_STEP_TEXT", {}) or {}
        for k in FIXED_STEPS:            # 固定项：只展示，不出现输入框
            if k in _d:
                L.append("  %-12s: %s  ← 固定（不可编辑）"
                         % (STEP_LABELS.get(k, k), _d.get(k) or "（空）"))
        return "\n".join(L)

    def render(self):
        try:
            self.preview.configure(state="normal")
            self.preview.delete("1.0", "end")
            self.preview.insert("1.0", self._preview_text())
            self.preview.configure(state="disabled")
        except Exception:
            pass
        self._highlight_preview(self._pv_focus)
        self._refresh_name_hint()
        if hasattr(self, "warn"):
            act = self.act_seg.get()
            src = self.src_var.get().strip()
            if act == "全新烘焙" and not src:
                self.warn.configure(text="[注意] 全新烘焙需要先在 (1) 选基础镜像；"
                                         "若只想把最新组件烤进现有成品，请用 (1) 里的「增量重烤」。")
            elif act == "全新烘焙":
                self.warn.configure(text="[注意] 全新烘焙会直接覆盖输出目录下的成品 WIM（无 .bak 备份）。")
            else:
                self.warn.configure(text="")
            self._update_confirm(act, src)

    def _update_confirm(self, act, src):
        """页(4) 的大号摘要：一眼看出当前能不能开烤、烤的是哪个系统/版本。"""
        if not hasattr(self, "confirm_big"):
            return
        if act == "全新烘焙":
            if not src:
                self.confirm_big.configure(text="⚠ 还没选基础镜像 —— 请回 (1) 源与系统 选 ISO / WIM",
                                           text_color="#f0a0a0")
                self.confirm_sub.configure(
                    text="只想把最新组件烤进现有成品？用 (1) 里的「增量重烤」。")
            elif not os.path.isfile(src):
                self.confirm_big.configure(text="⚠ 基础镜像路径不存在", text_color="#f0a0a0")
                self.confirm_sub.configure(text=src)
            else:
                os_note = self._resolve_os()[1]
                ed_note = self._resolve_edition()[1]
                self.confirm_big.configure(text="✓ 参数已就绪 —— 点右下「▶ 开始烘焙」",
                                           text_color="#7fd39a")
                self.confirm_sub.configure(
                    text="目标系统：%s\n系统版本：%s\n基础镜像：%s"
                         % (os_note, ed_note, os.path.basename(src)))
        elif act == "增量重烤":
            self.confirm_big.configure(text="把最新组件重新烤进现有成品 WIM（不重装、不换系统）",
                                       text_color="#e0c070")
            self.confirm_sub.configure(
                text="烤哪几张在 (1) 的「增量重烤（两张）/ 仅 Win10 / 仅 Win11」里选。")
        else:
            self.confirm_big.configure(text="只校验两张成品 WIM 的完整性，不改动任何文件",
                                       text_color="#9ab8e0")
            self.confirm_sub.configure(text="")

    # --------------------------------------------------------------- 干跑开关
    def _toggle_dry(self):
        self.dry = bool(self.dry_sw.get())
        if self.dry:
            self._dry_saved = PC.enable_dry_run(self.bake, log=self.log)
            self.pv_mode.configure(text="预演", fg_color="#3b3520", text_color="#e0c070")
            self.dry_box.configure(fg_color="#1e3322")
            self.run_btn.configure(text="▶ 预演一遍")
            self.log("已切到干跑/预演：只打印将执行的操作，不写 WIM")
        else:
            if self._dry_saved:
                PC.disable_dry_run(self.bake, self._dry_saved)
                self._dry_saved = None
            self.pv_mode.configure(text="实烤", fg_color="#243b2a", text_color="#7fd39a")
            self.dry_box.configure(fg_color="#3a2f14")
            self.run_btn.configure(text="▶ 开始烘焙")
            self.log("已切回实烤模式")
        self.render()

    # --------------------------------------------------------------- 导航
    def _show_step(self, i):
        self._step = i
        for k, lbl in enumerate(self.step_labels):
            if k == i:
                lbl.configure(fg_color="#1f6feb", text_color="white",
                              font=ctk.CTkFont(size=13, weight="bold"))
            else:
                lbl.configure(fg_color=("gray22", "gray28"), text_color=("gray85", "gray75"),
                              font=ctk.CTkFont(size=13))
        self.pages[i].lift()
        self.prev_btn.configure(state="disabled" if i == 0 else "normal")
        last = i == len(self.pages) - 1
        if last:
            self.next_btn.pack_forget()
            self.run_btn.pack(side="right", padx=6)
            self.hint.configure(text="确认无误后点右侧按钮")
        else:
            self.run_btn.pack_forget()
            self.next_btn.pack(side="right", padx=6)
            self.hint.configure(text="第 %d / %d 步 · 点「下一步」继续" % (i + 1, len(self.pages)))
        # 切页 → 右侧预览自动跳到对应区块并红色高亮
        self._pv_focus = PAGE_PV_TAG[i] if i < len(PAGE_PV_TAG) else "cfg"
        self.render()

    def _prev(self):
        if self._step > 0:
            self._show_step(self._step - 1)

    def _next(self):
        if self._step < len(self.pages) - 1:
            self._show_step(self._step + 1)

    # --------------------------------------------------------------- 执行
    def _run_full_bake_now(self):
        """「日常快捷」里的全新烘焙：切到「全新烘焙」动作后直接执行（免翻到第 5 页）。"""
        self.act_seg.set("全新烘焙")
        self._run()

    def _run(self, force=None):
        if self._busy:
            return
        act = {"rebake_both": "增量重烤", "rebake_win10": "增量重烤",
               "rebake_win11": "增量重烤", "verify": "仅校验"}.get(force, self.act_seg.get())
        which = {"rebake_both": "both", "rebake_win10": "win10",
                 "rebake_win11": "win11"}.get(force)
        if force is None:
            self.act_seg.set(act)
        tools = {k: bool(v.get()) for k, v in self.tool_vars.items()}
        opts = {k: bool(v.get()) for k, v in self.opt_vars.items()}
        step_text = self._collect_step()
        dur = self._dur_payload()          # V1.6: 烤机时长（未开自定义 → None）
        edition, ed_note = self._resolve_edition()
        src = self.src_var.get().strip()
        os_v, os_note = self._resolve_os()

        self.log("")
        self.log("===== %s%s =====" % ("[预演] " if self.dry else "", act))
        self.log("  [配置] 目标系统=%s  系统版本=%s" % (os_note, ed_note))
        if self.dry:
            self.log("  [预演] 动作=%s 系统=%s edition=%s" % (act, os_v, edition))
            self.log("  [预演] tools=%s" % tools)
            self.log("  [预演] opts=%s" % opts)

        def job():
            if act == "增量重烤":
                self.bake.rebake(which or "both")
            elif act == "仅校验":
                self.bake.verify_all()
            else:
                if not src or not os.path.exists(src):
                    self.log("[!!] 全新烘焙需要有效的基础镜像（ISO/WIM），请到 (1) 选择")
                    return
                self._full_bake_with_edition(src, os_v, edition, tools, opts, step_text,
                                             out_name=self._custom_name_stem(), dur=dur)

        self.run_bg(job, "===== %s结束 =====" % ("[预演] " if self.dry else ""),
                    title=("[预演] " if self.dry else "") + act)

    def _full_bake_with_edition(self, src, os_v, edition, tools, opts, step_text,
                                out_name=None, dur=None):
        """全新烘焙入口。

        ★ V2.61 起，成品显示名与文件名由烘焙工具按「镜像真实 build + 实际版本类型」
          自动生成（full_bake 内的 auto_naming），GUI 不再临时改写 META。
        ★ V1.4 起，文件名可自定义：out_name 非空时只用它当**文件名**，
          镜像内显示名 / StepText 署名仍按项目固定值（不受影响）。
          edition：None=按专业版精简 / 'all'=保留全部版本 / '<英文版本名>'=仅留该版本。
        """
        kw = {"out_name": out_name} if out_name else {}
        if dur:                     # V1.6: 只在开了自定义时才传（旧版模块无此参数）
            kw["dur"] = dur
        self.bake.full_bake(src, os_v, edition=edition, tools=tools, opts=opts,
                            message=step_text.get("end", ""), step_text=step_text, **kw)


# ===================================================================== 入口
def run(bake, assets, meta=None, boot_log=None):
    """由内层主体 (portable_ui) 调用：资产已就绪、模块已导入。

    boot_log: 可迭代（逐行）或可调用（返回行列表）——两种都收，避免调用方传错就崩。
    设 FBK_GUITEST=1 时自动关窗并落一份日志（用于无人值守自检真实主路径）。
    """
    lines = []
    if boot_log is not None:
        lines = list(boot_log() or []) if callable(boot_log) else list(boot_log)

    app = App(bake, assets, meta or {})
    for line in lines:
        app.log(line)

    # 演示/截图用：设 FBK_DEMO_FILL=<镜像路径> 时自动填入该路径并触发一次**真实识别**
    #（走的就是用户点「浏览…」后的同一条链路；不设置则完全无影响）
    _demo = os.environ.get("FBK_DEMO_FILL")
    if _demo:
        app.after(300, lambda: app.src_var.set(_demo))
    _demo_page = (os.environ.get("FBK_DEMO_PAGE") or "").strip()
    if _demo_page.isdigit():
        _pi = max(0, min(int(_demo_page), len(app.pages) - 1))
        app.after(600, lambda: app._show_step(_pi))

    testing = bool(os.environ.get("FBK_GUITEST"))
    collected = list(lines)

    def _log(msg=""):
        app.log(msg)

    def _log_collect(msg):
        app.log(msg)
        collected.append(str(msg))

    try:
        bake.log = _log_collect if testing else _log
    except Exception:
        pass

    if testing:
        hold = int(os.environ.get("FBK_GUITEST_MS", "2200"))

        def _finish():
            """在窗口销毁之前收集断言（destroy 后再读控件会拿不到值）。"""
            try:
                pv = app._preview_text()
                collected.append(
                    "页面数=%d 步骤输入=%d 工具开关=%d 优化开关=%d"
                    % (len(app.pages), len(app.step_entries), len(app.tool_vars),
                       len(app.opt_vars)))
                collected.append("预览 %d 字符 / %d 行" % (len(pv), pv.count("\n") + 1))
                collected.append("步骤输入框类型: %s"
                                 % type(list(app.step_entries.values())[0]).__name__)
                collected.append("预览高亮(默认页) %s"
                                 % ("有" if app.preview.tag_ranges("hl") else "无"))
                app._focus_preview("step:drvce")
                collected.append("切到 step:drvce 后高亮范围: %s"
                                 % (tuple(app.preview.tag_ranges("hl")),))
                app._focus_preview("step")
                collected.append("切到 step 段后高亮范围: %s"
                                 % (tuple(app.preview.tag_ranges("hl")),))
                # ★ 2026-10-11 回归：同一个 tag 连续调用两次，高亮必须仍在。
                # 防的是 `_focus_preview` 里的 `tag == self._pv_focus: return` 去重
                # 被改坏后导致 `render() → _highlight_preview()` 整条链路被掐断。
                app._focus_preview("step")
                _hl_again = tuple(app.preview.tag_ranges("hl"))
                collected.append("同 tag 二次调用后高亮仍在: %s（范围 %s）"
                                 % (bool(_hl_again), _hl_again))
                app._focus_preview("cfg")
                collected.append("切到 cfg 段后高亮范围: %s"
                                 % (tuple(app.preview.tag_ranges("hl")),))
                collected.append("布局实测: 窗口=%d  左内容=%d  右侧预览=%d"
                                 % (app.winfo_width(), app.container.winfo_width(),
                                    app.right.winfo_width()))
                # --- 进度条（2026-10-10 新增）---
                collected.append("烘焙模块带 report(): %s / PROGRESS_CB 已接: %s"
                                 % (app._prog_native,
                                    callable(getattr(app.bake, "PROGRESS_CB", None))))
                collected.append("进度条初始: %.2f / %s / %s"
                                 % (app.prog_bar.get(), app.prog_pct.cget("text"),
                                    app.prog_stage.cget("text")))
                app._prog_begin("自检烘焙")
                app._prog_apply(42.0, "烤入 /FirstBoot/AIDA64")
                for _ in range(12):          # 跑几拍动画，验证蠕动不会越界
                    app._prog_tick()
                    if app._prog["job"]:
                        app.after_cancel(app._prog["job"])
                        app._prog["job"] = None
                collected.append("喂 42%% 后: 值=%.2f 显示=%s 阶段=%s"
                                 % (app.prog_bar.get(), app.prog_pct.cget("text"),
                                    app.prog_stage.cget("text")))
                app._prog_end(True)
                collected.append("结束后: 值=%.2f 显示=%s 阶段=%s"
                                 % (app.prog_bar.get(), app.prog_pct.cget("text"),
                                    app.prog_stage.cget("text")))
                app._prog_reset()
                collected.append("复位后: 值=%.2f 阶段=%s"
                                 % (app.prog_bar.get(), app.prog_stage.cget("text")))
                # --- (1) 页新控件 ---
                collected.append("目标系统分段: %s" % list(app.os_seg.cget("values")))
                collected.append("当前目标系统: %s" % app.os_seg.get())
                collected.append("识别状态标签: %s" % app.probe_info.cget("text"))
                collected.append("版本下拉(初始) %d 项: %s"
                                 % (len(app.ver_menu.cget("values")),
                                    " | ".join(app.ver_menu.cget("values"))))
                collected.append("(2)页 slim 开关已移除: %s" % (not hasattr(app, "slim_var")))
                _btns = []
                for _b in app._buttons:
                    try:                       # CTkOptionMenu 之类没有 text 参数
                        _btns.append(str(_b.cget("text")))
                    except Exception:
                        pass
                collected.append("按钮文案: %s" % " | ".join(_btns))
                collected.append("有「重新识别」按钮: %s" % ("重新识别" in _btns))
                # ★ 2026-10-11：署名固定 —— 界面不再有「开头签名」编辑项，只在预览里只读展示
                collected.append("步骤输入项 %d 个: %s"
                                 % (len(app.step_entries), " | ".join(app.step_entries)))
                collected.append("「开头签名」已不可编辑: %s"
                                 % ("beginSign" not in app.step_entries))
                collected.append("预览含固定署名行: %s"
                                 % ("固定（不可编辑）" in app._preview_text()))
                # ★ V1.4：成品文件名自定义开关
                collected.append("文件名开关(默认) on=%s 输入框=%s 提示=%r"
                                 % (bool(app.name_sw.get()), app.name_entry.cget("state"),
                                    app.name_hint.cget("text")))
                app.name_sw.toggle()
                app._toggle_custom_name()
                collected.append("打开开关 on=%s 输入框=%s 预填=%r"
                                 % (bool(app.name_sw.get()), app.name_entry.cget("state"),
                                    app.name_var.get()))
                collected.append("   → out_name=%r" % app._custom_name_stem())
                app.name_var.set("客户A / 26H2:测试.xlsx")
                collected.append("输入含非法字符 -> 提示=%r out_name=%r"
                                 % (app.name_hint.cget("text"), app._custom_name_stem()))
                app.name_var.set("订单2026-专业工作站版")
                collected.append("正常输入 -> 提示=%r out_name=%r"
                                 % (app.name_hint.cget("text"), app._custom_name_stem()))
                collected.append("预览文件名行: %s"
                                 % [x.strip() for x in app._preview_text().splitlines()
                                    if x.strip().startswith("文件名")][:1])
                app.name_sw.toggle()
                app._toggle_custom_name()
                collected.append("关掉开关 on=%s out_name=%r（应为空=走自动命名）"
                                 % (bool(app.name_sw.get()), app._custom_name_stem()))
                # --- V1.6: 烤机时长开关 ---
                collected.append("烤机时长 开关默认=%s 输入框=%s 取值=%s"
                                 % (bool(app.dur_on.get()),
                                    str(app.dur_entry.cget("state")), app._dur_values()))
                app.dur_on.set(True)
                app._toggle_dur()
                collected.append("打开开关 -> 输入框=%s 取值=%s payload=%s"
                                 % (str(app.dur_entry.cget("state")), app._dur_values(),
                                    app._dur_payload()))
                app.dur_var.set("300")
                collected.append("设为 300 秒 -> 取值=%s TM5标签=%s 提示=%s"
                                 % (app._dur_values(), app.dur_tm5_lbl.cget("text"),
                                    app.dur_hint.cget("text")))
                app.dur_var.set("10")
                collected.append("设为 10 秒(应钳到 60) -> 取值=%s 提示=%s"
                                 % (app._dur_values(), app.dur_hint.cget("text")))
                app.dur_var.set("abc")
                collected.append("填 abc -> 取值=%s 提示=%s"
                                 % (app._dur_values(), app.dur_hint.cget("text")))
                app.dur_var.set("200")
                app.dur_on.set(False)
                app._toggle_dur()
                collected.append("关掉开关 -> 输入框=%s 取值=%s payload=%s 预览行=%s"
                                 % (str(app.dur_entry.cget("state")), app._dur_values(),
                                    app._dur_payload(),
                                    [x.strip() for x in app._preview_text().splitlines()
                                     if x.strip().startswith("烤机时长")][:1]))
                collected.append("有「全新烘焙」快捷按钮: %s"
                                 % any("全新烘焙" in t for t in _btns))
                # --- 模拟一次识别结果，验证联动（不碰任何真实文件）---
                fake = {"ok": True, "sysver": "win11", "build": 26200, "arch_name": "x64",
                        "kind": "iso",
                        "label": "Windows 11 · Build 26200 · x64",
                        "editions": [
                            {"index": 4, "name": "Windows 11 Pro", "zh": "专业版",
                             "display": "Windows 11 专业版", "gb": 25.9},
                            {"index": 6, "name": "Windows 11 Pro for Workstations",
                             "zh": "专业工作站版", "display": "Windows 11 专业工作站版",
                             "gb": 25.9},
                        ]}
                app._probe_seq += 1
                app._apply_probe(app._probe_seq, fake)
                collected.append("识别后自动切到: %s（应为 Win11）" % app.os_seg.get())
                collected.append("版本下拉 %d 项: %s"
                                 % (len(app.ver_menu.cget("values")),
                                    " | ".join(app.ver_menu.cget("values"))))
                collected.append("版本下拉带大小: %s"
                                 % any("GB" in v for v in app.ver_menu.cget("values")))
                collected.append("徽章: %s | 版本提示: %s"
                                 % (app.probe_info.cget("text"), app.ver_hint.cget("text")))
                collected.append("自动判定目标系统: %s" % (app._resolve_os(),))
                # 模拟用户手动改回 Win10 → 徽章应变成黄色冲突提示
                app._os_manual = None
                app.os_seg.set("Win10")
                app._on_os_changed()
                collected.append("手动改 Win10 后 徽章: %s" % app.probe_info.cget("text"))
                collected.append("手动改 Win10 后 目标系统: %s" % (app._resolve_os(),))
                collected.append("识别后默认选中: %s" % app.ver_var.get())
                # 版本选择
                ws_keys = [k for k in app._ver_map if "专业工作站版" in k]
                app.ver_var.set(ws_keys[0] if ws_keys else VER_ALL)
                _e, _n = app._resolve_edition()
                collected.append("选「%s」-> edition=%r 展示=%r" % (app.ver_var.get(), _e, _n))
                pro_keys = [k for k in app._ver_map if "专业版" in k]
                app.ver_var.set(pro_keys[0] if pro_keys else VER_ALL)
                collected.append("选「%s」-> edition=%r"
                                 % (app.ver_var.get(), app._resolve_edition()[0]))
                # ★ 成品自动命名（V2.61）：版本号跟 Build 走、类型跟所选版本走
                _bake = app.bake
                if callable(getattr(_bake, "naming", None)):
                    collected.append("命名规则 Build26200/专业版 -> %s"
                                     % _bake.naming("win11", 26200, "专业版")["basename"])
                    collected.append("命名规则 Build26300/专业版 -> %s"
                                     % _bake.naming("win11", 26300, "专业版")["basename"])
                    collected.append("命名规则 Build26300/专业工作站版 -> %s"
                                     % _bake.naming("win11", 26300, "专业工作站版")["basename"])
                    collected.append("命名规则 Build19045(Win10)/专业版 -> %s"
                                     % _bake.naming("win10", 19045, "专业版")["basename"])
                    collected.append("命名规则 显示名(Build26300/教育版) -> %s"
                                     % _bake.naming("win11", 26300, "教育版")["brand"])
                    collected.append("现有成品定位 win11 -> %s"
                                     % os.path.basename(_bake.resolve_final("win11")))
                # 把目标系统切回「自动」= 跟随识别结果(Win11)，验证 UI 侧预测
                app.os_seg.set("自动")
                _nm = app._predict_naming()
                collected.append("UI 预测(自动/Win11, Build%s, %s) -> %s"
                                 % (_nm.get("build"), _nm.get("zh") or "?",
                                    _nm.get("basename") or "（无）"))
                # ★ 版本号跟着 Build 走：把假识别的 Build 换成 26300（=26H2）再看
                fake["build"] = 26300
                app._probe_seq += 1
                app._apply_probe(app._probe_seq, fake)
                collected.append("把 Build 改成 26300 -> 徽章 %s" % app.probe_info.cget("text"))
                collected.append("   → UI 预测成品名 %s"
                                 % app._predict_naming().get("basename"))
                app.ver_var.set(VER_ALL)
                collected.append("选「全部版本」-> edition=%r" % (app._resolve_edition()[0],))
                collected.append("GUITEST OK (真实主路径)")
            except Exception as e:
                collected.append("[!!] 自检收集异常: %r" % (e,))
            app.destroy()

        app.after(hold, _finish)
        app.log("[自检] 真实主路径已起窗，%.1fs 后自动关闭" % (hold / 1000.0))
    app.mainloop()

    if testing:
        PC.emit("\n".join(collected), "fbk_ui_guitest.log")
    return 0
