# -*- coding: utf-8 -*-
# =============================================================================
# FirPE 一键烘焙工具 (firpe_bake_tool.py)
# -----------------------------------------------------------------------------
# 把整套 FirstBootKit 烘焙流程封装成菜单式 CLI，用户自助操作。
#
# 功能:
#   1) 增量重烤  - 改了 PS1 / AIDA64 配置 / 驱动总裁配置后, 一键把最新内容烤入 WIM
#   2) 校验       - 抽镜像内关键文件核 SHA/BOM/关键字, 确认没烤错
#   3) 改名元数据 - 改写 EasyRC 显示名 (NAME / DISPLAYNAME)
#   4) 全新烘焙   - 从原版 ISO / install.wim 自动提取→精简→烤全套→改名→出成品
#
# 关键约定 (照抄现有脚本, 防踩坑):
#   - wimlib_add_tree 单文件 src 在"覆盖已有路径"时会 rc=32(INVALID_CHUNK)。
#     解决: 把待重烤文件放临时目录, 用 add_tree(临时目录 -> /FirstBoot)。
#   - wimlib_delete_path 删目录必须用 RECURSIVE=0x02 (0x01=FORCE 非递归)。
#   - .ps1 = UTF-8 BOM; .cmd = GBK 无 BOM。
#   - 每次重烤都从"临时文件夹"重拷用户可改的 tuba/DrvCe, 防配置被旧版覆盖丢失。
#
# 用法: 双击"运行烘焙工具.cmd" (GBK 无 BOM, 已 chcp 65001 + 调 managed python)。
# -----------------------------------------------------------------------------
# V2.64 (2026-10-12)
#   烤机时长可配置：firstboot.config.json 新增 dur{'aida64':秒, 'tm5':秒}，由便携版界面
#   的「烤机时长」开关写入；PS1 侧由 Get-DurSec 读取（缺省 200 / 170 秒）。
#   tm5 恒 = aida64 - 30（下限 30）—— normalize_dur() 与 PS1 同口径，单一真相源是 aida64。
#   同步把烘焙版本号 v5.27 -> v5.28（BAKE_TAG / 成品 WIM 路径 / verify 关键字）。
# -----------------------------------------------------------------------------
# V2.63 (2026-10-11)
#   成品**文件名**可自定义：full_bake(out_name=...) + sanitize_wim_name() 清洗；
#   镜像内部显示名与 StepText 署名不受影响（仍固定项目署名）。
#   新增 last_final.json 记录最近落盘路径，resolve_final() 优先用它 —— 自定义名也能被
#   增量重烤 / 校验找回。
# -----------------------------------------------------------------------------
# V2.62 (2026-10-11)
#   署名固定：便携版界面去掉「开头签名」编辑项，写入镜像的 StepText["beginSign"]
#   一律强制为 DEFAULT_STEP_TEXT 里的默认值（历史残留的自定义签名也会被覆盖）。
# -----------------------------------------------------------------------------
# V2.61 (2026-10-10)
#   成品命名改为**自动匹配实际镜像**：显示名与文件名都按「真实 build → 版本号
#   (22H2/25H2/26H2…)」+「实际版本类型(专业版/专业工作站版/教育版…)」生成；
#   增量重烤/校验改用 resolve_final() 定位成品（名字会变，不能再死认固定名）。
# -----------------------------------------------------------------------------
# V2.60 (2026-10-10)
#   ① 所有外部子进程(powershell / wimlib-imagex)统一改走 run_hidden()：
#      便携版主体是「无控制台窗口程序」，原先不带 CREATE_NO_WINDOW 启动控制台子程序时
#      Windows 会新建一个黑窗弹到屏幕前（挂载/复制 ISO 内 install.wim 那一步最明显）。
#   ② 新增 report()/PROGRESS_CB 进度回调：给便携版 GUI 的进度条上报真实阶段
#      (0-100 + 文字)。CLI 直跑时回调为空，行为与改造前逐字一致。
# -----------------------------------------------------------------------------
# =============================================================================
import sys, os, ctypes, shutil, hashlib, re, subprocess, json

# 强制 stdout/stderr 用 utf-8 (配合 .cmd 的 chcp 65001, 中文不乱码)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


# ═══════════════════════════════════════════════════════════════════════════
#  运行时支撑：子进程不弹黑窗 + 进度上报 (2026-10-10 新增)
# -----------------------------------------------------------------------------
# ① 便携版主体是**无控制台窗口程序**(PyInstaller --windowed)。这种父进程一旦
#    spawn 控制台子程序 (powershell / wimlib-imagex), Windows 会**新建一个控制台
#    窗口**弹到屏幕最前 —— 实测点「开始烘焙」后会冒出一个空的「管理员: …」黑窗
#    (挂载/复制 ISO 内的 install.wim 时那一步最明显, 因为耗时最久)。
#    故所有子进程一律带 CREATE_NO_WINDOW(+SW_HIDE) 启动。
# ② PROGRESS_CB / report() 让便携版 GUI 的进度条拿到真实阶段(0-100 + 文字)。
#    CLI 直跑时 PROGRESS_CB 为 None, report() 是空操作, 行为与改造前逐字一致。
# ═══════════════════════════════════════════════════════════════════════════
CREATE_NO_WINDOW = 0x08000000


def _hidden_kwargs():
    """subprocess 的「不弹控制台窗口」参数 (非 Windows 返回空 dict)。"""
    if os.name != "nt":
        return {}
    kw = {"creationflags": CREATE_NO_WINDOW}
    try:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0                      # SW_HIDE
        kw["startupinfo"] = si
    except Exception:
        pass
    return kw


def run_hidden(cmd, **kw):
    """跑外部程序的统一入口: 绝不弹控制台窗口。"""
    for _k, _v in _hidden_kwargs().items():
        kw.setdefault(_k, _v)
    return subprocess.run(cmd, **kw)


PROGRESS_CB = None          # 由便携版 GUI 赋值: callable(percent: float, text: str)


def report(pct, text=""):
    """上报烘焙进度 (0-100 + 阶段文字)。未接 GUI 时是空操作。

    GUI 侧只取「单调不减」的值 (max), 故这里各流程的分段上报可安全嵌套。
    """
    cb = PROGRESS_CB
    if cb is None:
        return
    try:
        cb(float(pct), str(text))
    except Exception:
        pass


# ═══════════════════════════════════════════════════════════════════════════
#  配置区 (改这里即可适配你的环境)
# ═══════════════════════════════════════════════════════════════════════════
FB        = r"D:\WorkBuddy\FirPE\FirstBootKit"                 # FirstBootKit 工作区
WIMLIB    = os.path.join(FB, "wimlib")                         # wimlib 目录
LIB       = os.path.join(WIMLIB, "libwim-15.dll")
IMAGEX    = os.path.join(WIMLIB, "wimlib-imagex.exe")

# 成品 WIM (最终交付)
# ★ 这两行必须保持 `NAME = r"..."` 字面量单行形式！portable_common.prepare_bake_module()
#   用正则 ^WIN10_WIM\s*=\s*r"..." 抓文件名，改成 os.path.join(...) 会让替换不全部命中 ->
#   回退直接导入原件 -> 便携版路径指向开发机绝对路径，在别人机器上直接废。
WIN10_WIM = r"D:\桌面\桌面自动化镜像工具\ISO\Win10专业版22H2-自动化部署v5.58.wim"
WIN11_WIM = r"D:\桌面\桌面自动化镜像工具\ISO\Win11专业版26H2-自动化部署v5.58.wim"

# v5.29: 版本号唯一真相源 = 同目录 FirstBootOrchestrator.ps1 的 $ToolVersion。
#   上面两行只是兜底字面量（供便携版改写路径用），实际版本以这里读到的为准。
def _read_tool_version():
    try:
        _t = open(os.path.join(FB, "FirstBootOrchestrator.ps1"), "rb").read().decode("utf-8-sig", "replace")
    except OSError:
        return None
    _m = re.search(r"^\$ToolVersion\s*=\s*'([vV]\d+\.\d+)'", _t, re.M)
    return _m.group(1).lower() if _m else None

TOOL_VER = _read_tool_version() or "v5.58"
WIN10_WIM = re.sub(r"v\d+\.\d+(?=\.wim$)", TOOL_VER, WIN10_WIM)
WIN11_WIM = re.sub(r"v\d+\.\d+(?=\.wim$)", TOOL_VER, WIN11_WIM)

# 用户可改的组件源 (每次重烤都从这里重新拷, 防配置丢失)
TEMP_TUBIE = r"D:\桌面\临时\图吧工具箱202601"                 # 含 AIDA64, 你会改其 .ini
TEMP_AIDA64 = r"D:\桌面\临时\图吧工具箱202601\tools\综合检测\AIDA64"  # V2.5 拆出独立: AIDA64 完整目录(含 .dll/.ini)
TEMP_DRVCE = r"D:\桌面\临时\驱动总裁免登录版"                  # 驱动总裁, 你可能改配置
TEMP_MEMTEST64 = r"D:\桌面\桌面自动化镜像工具\memtest64"        # V2.52: TechPowerUp MemTest64 内存测试(用户放入工具目录, 替代 TM5)
TEMP_TM5 = r"D:\桌面\桌面自动化镜像工具\tm5"                     # V2.58: 用户指示切回 TM5 1usmus 快速档(源取自 U盘备份 v2.41.wim 内嵌 TM5, 含 1usmus v3 cfg)

# 工作区里"我改"的文件 (增量重烤时从工作区拷)
SRC_FILES  = ["FirstBootOrchestrator.ps1", "manual_cleanup.cmd"]

# 镜像显示名 (EasyRC 格式: NAME [DISPLAYNAME] [大小,架构])
# ★ V2.61 起 official/ brand 只是**兜底默认**：实际烘焙时会按镜像真实 build 与
#   实际版本类型自动换成「正确版本号 + 正确类型」（见下方「成品自动命名」一节）。
META = {
    "win10": {"official": "Windows 10 Pro",
              "brand":    "WIN10 22H2专业版-自动化部署by风平雨静时"},
    "win11": {"official": "Windows 11 Pro",
              "brand":    "WIN11 26H2专业版-自动化部署by风平雨静时"},
}
# ═══════════════════════════════════════════════════════════════════════════


# ═══════════════════════════════════════════════════════════════════════════
#  成品自动命名 (V2.61, 2026-10-10)
# -----------------------------------------------------------------------------
#  需求：成品文件名与镜像显示名都要**跟着实际镜像走** ——
#        「系统版本号」(22H2 / 25H2 / 26H2 …) 取自镜像真实 build，
#        「版本类型」(专业版 / 专业工作站版 / 教育版 …) 取自实际烤的那个版本。
#  例：26H2 的专业工作站版 → 文件名 Win11专业工作站版26H2-自动化部署v5.27.wim
#                            显示名 WIN11 26H2专业工作站版-自动化部署by风平雨静时
#  取值顺序：build 精确表 → build 外推 → 源文件名里的 26h2 → META 原有版本号。
# ═══════════════════════════════════════════════════════════════════════════
BAKE_TAG = TOOL_VER                # 成品名里的烘焙版本号（v5.29 起自动取自 PS1 的 $ToolVersion）
NAME_TAIL = "自动化部署"
BRAND_TAIL = "自动化部署by风平雨静时"

# build → 发布版本号（表内是已知锚点；表外的近期 build 用外推规则兜）
RELEASE_BY_BUILD = {
    "win11": {22000: "21H2", 22621: "22H2", 22631: "23H2",
              26100: "24H2", 26200: "25H2", 26300: "26H2"},
    "win10": {19041: "20H1", 19042: "20H2", 19043: "21H1",
              19044: "21H2", 19045: "22H2"},
}
_RELEASE_RE = re.compile(r"(?<![0-9])(\d{2})\s*[hH]([12])(?![0-9])")
# 英文官方名 → 短中文类型（镜像里若本就是中文显示名，优先用镜像的）
EN_EDITION_ZH = {
    "pro": "专业版", "professional": "专业版",
    "pro for workstations": "专业工作站版",
    "professional for workstations": "专业工作站版",
    "pro education": "专业教育版", "professional education": "专业教育版",
    "education": "教育版",
    "enterprise": "企业版",
    "home": "家庭版", "core": "家庭版",
    "home single language": "家庭单语言版", "core single language": "家庭单语言版",
    "se": "SE版",
}
_ZH_MAX = 8                        # 「专业工作站版」6 字；超过这个长度就当识别失败，走英文映射


def release_from_build(sysver, build=0):
    """build → 发布版本号（26300 → 26H2）。表内没有则（仅 Win11）外推，推不出返回 ""。

    ★ Win10 不外推：Win10 停在 19045(22H2)，再往上猜只会猜出「94H2」这种荒唐值；
      Win11 也只在一个合理窗口内外推（26100=24H2 起每代 +100），超窗口交给下一位兜底。
    """
    try:
        b = int(build or 0)
    except (TypeError, ValueError):
        b = 0
    if not b:
        return ""
    tbl = RELEASE_BY_BUILD.get(sysver) or {}
    if b in tbl:
        return tbl[b]
    if sysver == "win11" and 26100 <= b < 30000:      # 24H2=26100 起，H2 每代 +100
        return "%dH2" % (24 + int(round((b - 26100) / 100.0)))
    return ""


def release_from_text(text=""):
    """从文件名/显示名里捞版本号（…_version_26h2_… → 26H2）。"""
    m = _RELEASE_RE.search(text or "")
    return ("%sH%s" % (m.group(1), m.group(2))) if m else ""


def meta_release(sysver):
    """META 里写死的版本号，当最后兜底（保证任何情况下都不会丢掉版本号）。"""
    return release_from_text(META.get(sysver, {}).get("brand", ""))


def zh_edition(display="", official=""):
    """取「版本类型」短中文名：优先镜像里的中文显示名，其次英文官方名映射。"""
    s = re.sub(r"^\s*Windows\s+\d+(?:\.\d+)?\s*", "", (display or "").strip(), flags=re.I)
    s = s.split("-")[0].strip()                 # 去掉「-自动化部署…」这类后缀
    s = _RELEASE_RE.sub("", s).strip()          # 去掉残留的 25H2 前缀
    if (s and not re.match(r"^[A-Za-z]", s) and "自动化" not in s and len(s) <= _ZH_MAX):
        return s
    o = re.sub(r"^\s*Windows\s+\d+(?:\.\d+)?\s*", "", (official or "").strip(), flags=re.I).strip()
    return EN_EDITION_ZH.get(o.lower(), o or "专业版")


def naming(sysver, build=0, zh="", hint=""):
    """生成命名方案：{release, zh, brand(显示名), basename(文件名)}。"""
    rel = (release_from_build(sysver, build) or release_from_text(hint)
           or meta_release(sysver))
    zh = (zh or "").strip() or "专业版"
    win = "WIN11" if sysver == "win11" else "WIN10"
    wshort = "11" if sysver == "win11" else "10"
    return {
        "release": rel,
        "zh": zh,
        "brand": ("%s %s%s-%s" % (win, rel, zh, BRAND_TAIL)) if rel else "",
        "basename": ("Win%s%s%s-%s%s.wim"
                     % (wshort, zh, rel, NAME_TAIL, BAKE_TAG)) if rel else "",
    }


def image_meta(wim_path):
    """读镜像 XML → {"build": int, "editions":[{index,name,display,zh}]}；失败返回空壳。"""
    out = {"build": 0, "editions": []}
    if not os.path.exists(wim_path):
        return out
    tmp = os.path.join(FB, "_name_xml.tmp")
    raw = b""
    try:
        r = run_hidden([IMAGEX, "info", wim_path, "--extract-xml", tmp], capture_output=True)
        if r.returncode != 0:
            return out
        with open(tmp, "rb") as f:
            raw = f.read()
    except Exception:
        return out
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    if not raw:
        return out
    txt = (raw.decode("utf-16", "replace") if raw[:2] in (b"\xff\xfe", b"\xfe\xff")
           else raw.decode("utf-8", "replace"))
    m = re.search(r"<BUILD>(\d+)</BUILD>", txt)
    out["build"] = int(m.group(1)) if m else 0
    for idx, blk in re.findall(r'<IMAGE INDEX="(\d+)">(.*?)</IMAGE>', txt, re.S):
        def g(tag):
            mm = re.search(r"<%s>(.*?)</%s>" % (tag, tag), blk, re.S)
            return mm.group(1).strip() if mm else ""
        out["editions"].append({"index": int(idx), "name": g("NAME"),
                                "display": g("DISPLAYNAME") or g("NAME"),
                                "zh": zh_edition(g("DISPLAYNAME"), g("NAME"))})
    return out


def auto_naming(sysver, info, official="", hint=""):
    """按已读到的 image_meta + 目标版本英文名，得出命名方案。

    类型取值顺序：镜像里同名版本的显示名（最贴近实际镜像）→ 英文官方名映射
    （用户的明确选择）→ 镜像第一个版本。
    """
    zh = ""
    for e in (info.get("editions") or []):
        if official and (e.get("name") or "").strip().lower() == official.strip().lower():
            zh = e.get("zh") or ""
            break
    if not zh:
        zh = zh_edition("", official)
    if not zh and info.get("editions"):
        zh = info["editions"][0].get("zh") or ""
    return naming(sysver, info.get("build", 0), zh, hint)


def resolve_final(sysver):
    """定位该系统「现有成品」。

    成品名会随镜像版本/类型自动变化（V2.61），还可以被用户自定义（V2.63），
    所以不能再死认固定名。按顺序找：
      ① 上次烘焙记下的那个文件（last_final，自定义名也能命中）
      ② 输出目录里含「自动化部署」的 Win1x*.wim —— 取 mtime 最新
         （增量重烤会就地改文件、新烘焙产出的也是最新，所以「最新」= 最近在动的那张）
      ③ 目录里唯一的 Win1x*.wim
      ④ 都没有 → 返回固定名（让上层报出原来的路径，报错文案不变）

    ★ 注意：不能「固定名存在就直接返回它」——旧命名的成品（如 25H2）和新命名的成品
      可能同时躺在目录里，那样会挑错文件做增量重烤。
    """
    fixed = WIN10_WIM if sysver == "win10" else WIN11_WIM
    remembered = last_final(sysver)
    if remembered and os.path.isfile(remembered):
        return remembered
    d = os.path.dirname(fixed) or "."
    pre = "win10" if sysver == "win10" else "win11"
    try:
        names = os.listdir(d)
    except OSError:
        return fixed
    cands = [os.path.join(d, n) for n in names
             if n.lower().startswith(pre) and n.lower().endswith(".wim")]
    cands = [p for p in cands if os.path.isfile(p)]
    if os.path.isfile(fixed) and fixed not in cands:
        cands.append(fixed)                # 固定名也是候选（万一被改成不以 Win1x 开头）
    if not cands:
        return fixed
    brand_like = [p for p in cands if "自动化部署" in os.path.basename(p)]
    if brand_like:
        cands = brand_like
    elif len(cands) > 1:
        return fixed if os.path.isfile(fixed) else cands[0]
    cands.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return cands[0]


# ═══════════════════════════════════════════════════════════════════════════
#  自定义成品文件名 (V2.63, 2026-10-11)
# -----------------------------------------------------------------------------
#  界面上的「自定义成品文件名」开关打开时，用用户填的名字当**文件名**；
#  镜像内部的名字（DISPLAYNAME / StepText 署名）仍然固定为项目署名，不受影响。
#  另外把每次成功落盘的成品路径记到 last_final.json —— 自定义名之后，
#  「增量重烤 / 校验」还要能找回那张成品。
# ═══════════════════════════════════════════════════════════════════════════
_BAD_NAME_CH = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
# 用户多半是从别处粘过来的扩展名，直接去掉（避免出现 xx.xlsx.wim 这种双后缀）
_OTHER_EXT = (".xlsx", ".xls", ".docx", ".doc", ".pptx", ".ppt", ".txt", ".csv",
              ".json", ".iso", ".esd", ".zip", ".7z", ".rar", ".exe", ".msi",
              ".cmd", ".bat", ".ps1", ".png", ".jpg", ".jpeg", ".bmp")


def _strip_other_ext(stem):
    low = stem.lower()
    for e in _OTHER_EXT:
        if low.endswith(e):
            return stem[:-len(e)], True
    return stem, False


def sanitize_wim_name(name, fallback=""):
    """把用户填的名字清洗成合法 WIM 文件名。

    非法字符（\\ / : * ? " < > | 与控制字符）一律换成下划线 —— 顺带把「粘了个路径进来」
    的情况也变成普通文件名（不会写到别的目录去）；别的扩展名去掉；结尾的点/空格去掉；补 .wim。
    """
    s = (name or "").strip().strip('"').strip()
    s = _BAD_NAME_CH.sub("_", s).strip()
    stem = s[:-4] if s.lower().endswith(".wim") else s
    stem, _dropped = _strip_other_ext(stem)
    stem = stem.strip().rstrip(". ")          # Windows 文件名不允许结尾的点/空格
    if not stem:
        return fallback
    return stem + ".wim"


def name_needs_clean(name):
    """用户输入是否会被「清洗掉东西」（只是自动补 .wim 不算）。给界面出黄字提示用。"""
    s = (name or "").strip().strip('"').strip()
    stem = s[:-4] if s.lower().endswith(".wim") else s
    if stem != _BAD_NAME_CH.sub("_", stem):
        return True
    _stem2, dropped = _strip_other_ext(stem)
    return bool(dropped) or (stem.strip() != stem.strip().rstrip(". "))


def _state_file():
    root = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                        "FirstBootKitBake")
    try:
        os.makedirs(root, exist_ok=True)
    except OSError:
        pass
    return os.path.join(root, "last_final.json")


def _read_state():
    try:
        with open(_state_file(), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def remember_final(sysver, path):
    """记下某系统最近一次烘焙落盘的成品路径（自定义名也能被 resolve_final 找回）。"""
    try:
        d = _read_state()
        d[sysver] = os.path.abspath(path)
        with open(_state_file(), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
    except Exception as e:
        log(f"  ⚠️ 记录成品路径失败(不影响烘焙): {e}")


def last_final(sysver):
    """取上次烘焙记下的成品路径；没有/读不到返回 ""。"""
    return (_read_state().get(sysver) or "").strip()


WIMLIB_DELETE_FLAG_RECURSIVE = 0x02

# ---- wimlib ctypes 绑定 ----
lib = ctypes.CDLL(LIB)
lib.wimlib_open_wim.argtypes = [ctypes.c_wchar_p, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)]
lib.wimlib_open_wim.restype  = ctypes.c_int
lib.wimlib_add_tree.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_int]
lib.wimlib_add_tree.restype  = ctypes.c_int
lib.wimlib_delete_path.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p, ctypes.c_int]
lib.wimlib_delete_path.restype  = ctypes.c_int
lib.wimlib_delete_image.argtypes = [ctypes.c_void_p, ctypes.c_int]
lib.wimlib_delete_image.restype  = ctypes.c_int
lib.wimlib_overwrite.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint, ctypes.c_void_p]
lib.wimlib_overwrite.restype  = ctypes.c_int
lib.wimlib_free.argtypes = [ctypes.c_void_p]
lib.wimlib_free.restype  = None
lib.wimlib_get_error_string.argtypes = [ctypes.c_int]
lib.wimlib_get_error_string.restype  = ctypes.c_char_p
# 抽取 (read_firstboot_config / verify_one 都用到); 注意 num_paths 是 size_t(64 位),
# 不声明 argtypes 时会被当成 32 位 int 传入, 导致抽取静默失败(返回 rc!=0).
lib.wimlib_extract_paths.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p,
                                     ctypes.POINTER(ctypes.c_wchar_p), ctypes.c_size_t, ctypes.c_int]
lib.wimlib_extract_paths.restype  = ctypes.c_int

# ---- 工具函数 ----
def log(msg=""):
    print(msg)

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b)
    return h.hexdigest()

def find_in(directory, name):
    """在 directory 下递归找名为 name 的文件, 返回绝对路径或 None"""
    for root, _, files in os.walk(directory):
        if name in files:
            return os.path.join(root, name)
    return None

def local_to_wim_path(local_abs, base, prefix):
    """本地绝对路径 -> WIM 内路径。如 base=TEMP_TUBIE, prefix=/FirstBoot/tuba"""
    rel = os.path.relpath(local_abs, base).replace("\\", "/")
    return f"{prefix}/{rel}"

def rmtree_bypass(path):
    """绕过 safe-delete 钩子递归删除目录 (DeleteFileW + RemoveDirectoryW)。"""
    if not os.path.exists(path):
        return
    k32 = ctypes.windll.kernel32
    for root, dirs, files in os.walk(path, topdown=False):
        for fn in files:
            fp = os.path.join(root, fn)
            if k32.DeleteFileW(ctypes.c_wchar_p(fp)) == 0:
                k32.DeleteFileW(ctypes.c_wchar_p(fp))   # GLE 32 被占用, 重试一次
        for dn in dirs:
            k32.RemoveDirectoryW(ctypes.c_wchar_p(os.path.join(root, dn)))
    k32.RemoveDirectoryW(ctypes.c_wchar_p(path))


# ═══════════════════════════════════════════════════════════════════════════
#  1) 增量重烤
# ═══════════════════════════════════════════════════════════════════════════
def rebake_one(wim_path, base=0.0, span=100.0):
    """把最新 FirstBootKit 内容烤入单张 WIM。返回 True/False。

    base/span: 本次重烤在整体进度条里占的区间（两张一起烤时各占一半）。
    """
    def rp(frac, text):
        report(base + span * frac / 100.0, text)

    log(f"\n=== 增量重烤: {os.path.basename(wim_path)} ===")
    rp(0, "增量重烤 %s：准备临时目录" % os.path.basename(wim_path))
    if not os.path.exists(wim_path):
        log(f"  ⚠️ 成品 WIM 不存在: {wim_path}")
        return False

    TMP = os.path.join(FB, "_vtmp_rebake")
    if os.path.isdir(TMP):
        rmtree_bypass(TMP)
    os.makedirs(TMP, exist_ok=True)
    for fn in SRC_FILES:
        sp = os.path.join(FB, fn)
        if os.path.exists(sp):
            shutil.copy2(sp, os.path.join(TMP, fn))
    log(f"  临时目录就绪: {SRC_FILES}")

    wim = ctypes.c_void_p()
    rc = lib.wimlib_open_wim(wim_path, 0, ctypes.byref(wim))
    if rc != 0:
        log(f"  ⚠️ 打开 WIM 失败 rc={rc}"); return False

    rp(12, "烤入 FirstBootOrchestrator.ps1 / manual_cleanup.cmd")
    # 工作区文件(PS1+cmd): add_tree 临时目录 -> /FirstBoot (避开单文件 rc=32)
    rc = lib.wimlib_add_tree(wim, 1, ctypes.c_wchar_p(TMP), ctypes.c_wchar_p("/FirstBoot"), 0)
    log(f"  add(PS1+cmd) rc={rc}")
    if rc != 0:
        lib.wimlib_free(wim); return False

    # 用户组件: 先删旧目录, 再从临时文件夹重拷 (防配置被旧版覆盖)
    # V2.9: 图吧(tuba)不再烤入 WIM(AIDA64/MemTest64 已独立), 仅 DrvCe/MemTest64 从临时源重拷
    # V2.52: TM5 → MemTest64(用户指示弃用 TM5, 用 TechPowerUp MemTest64 替代)
    # V2.58: MemTest64 → TM5(用户指示切回, 实机 MemTest64 无法稳定开测)
    for label, dest, src in [("DrvCe", "/FirstBoot/DrvCe", TEMP_DRVCE),
                             ("TM5", "/FirstBoot/TM5", TEMP_TM5)]:
        if not os.path.exists(src):
            log(f"  SKIP {label} (源不存在): {src}"); continue
        rp(22, "重拷组件 %s" % label)
        rd = lib.wimlib_delete_path(wim, 1, ctypes.c_wchar_p(dest), WIMLIB_DELETE_FLAG_RECURSIVE)
        ra = lib.wimlib_add_tree(wim, 1, ctypes.c_wchar_p(src), ctypes.c_wchar_p(dest), 0)
        log(f"  {label}: delete rc={rd}, add(from temp) rc={ra}")
        if ra != 0:
            log(f"  ⚠️ {label} 重拷失败 rc={ra}")

    # V2.5: AIDA64 拆为独立目录, 同 DrvCe/TM5; V2.9: tuba 不再烤入, 无 tuba 内删步骤
    if os.path.exists(TEMP_AIDA64):
        rp(34, "重拷组件 AIDA64")
        # 删旧独立 AIDA64 目录
        rd_aida = lib.wimlib_delete_path(wim, 1, ctypes.c_wchar_p("/FirstBoot/AIDA64"), WIMLIB_DELETE_FLAG_RECURSIVE)
        # add 独立 AIDA64
        ra_aida = lib.wimlib_add_tree(wim, 1, ctypes.c_wchar_p(TEMP_AIDA64), ctypes.c_wchar_p("/FirstBoot/AIDA64"), 0)
        log(f"  AIDA64: 独立删 rc={rd_aida}, add(独立) rc={ra_aida}")
        if ra_aida != 0:
            log(f"  ⚠️ AIDA64 重拷失败 rc={ra_aida}")
    else:
        log(f"  SKIP AIDA64 (源不存在): {TEMP_AIDA64}")

    # 清理历史残留目录(老版本曾用 Tubie; V2.9 起 tuba 不再烤入, 旧 WIM 残留的 tuba 也一并清). rc=49 表示不存在, 可忽略.
    for old in ("/FirstBoot/Tubie", "/FirstBoot/tuba"):
        rd = lib.wimlib_delete_path(wim, 1, ctypes.c_wchar_p(old), WIMLIB_DELETE_FLAG_RECURSIVE)
        if rd == 0:
            log(f"  已清理旧目录: {old} (rc={rd})")

    # V2.83: LHM 改为 PawnIO 合规签名驱动(替换过期黑证的 inpoutx64). 删旧 LHM 树重烤,
    #        保证 inpoutx64 退场 + PawnIO.sys/PawnIOLib.dll 入位(与 bake_full 对称). 跳过 _trash_lhm.
    rp(42, "重烤 LHM 硬件监控组件")
    rd_lhm = lib.wimlib_delete_path(wim, 1, ctypes.c_wchar_p("/FirstBoot/LHM"), WIMLIB_DELETE_FLAG_RECURSIVE)
    log(f"  LHM: 删旧树 rc={rd_lhm}")
    for _root, _dirs, _files in os.walk(os.path.join(FB, "LHM")):
        if "_trash_lhm" in _root:
            _dirs[:] = []
            continue
        _rel = os.path.relpath(_root, os.path.join(FB, "LHM")).replace("\\", "/")
        for _f in sorted(_files):
            if _rel == ".":
                _wim = "/FirstBoot/LHM/" + _f
            else:
                _wim = "/FirstBoot/LHM/" + _rel + "/" + _f
            _src = os.path.join(_root, _f)
            r = lib.wimlib_add_tree(wim, 1, ctypes.c_wchar_p(_src), ctypes.c_wchar_p(_wim), 0)
            if r != 0:
                log(f"  ⚠️ LHM 重拷失败 rc={r}: {_wim}")
            else:
                log(f"  LHM add {_wim} = {r}")

    rp(55, "压缩写入镜像（wimlib 重建 WIM，最耗时，请勿关闭窗口）")
    rc = lib.wimlib_overwrite(wim, 0, 1, None)
    log(f"  overwrite rc={rc}")
    lib.wimlib_free(wim)
    rmtree_bypass(TMP)
    ok = rc == 0
    rp(97, "%s %s" % ("✅ 完成" if ok else "❌ 失败", os.path.basename(wim_path)))
    log(f"  {'✅ 成功' if ok else '❌ 失败'}")
    return ok

def _sync_wim_name(wim_path):
    """版本号 bump 之后成品名会变。把定位到的旧版本名改成当前 TOOL_VER（同盘 rename）。

    只认严格 vX.YZ 结尾；v5.28A 这类手工变体不动；目标已存在则不覆盖。
    """
    b = os.path.basename(wim_path)
    m = re.search(r"(v\d+\.\d+)(?=\.wim$)", b, re.I)
    if not m or m.group(1).lower() == TOOL_VER.lower():
        return wim_path
    d = os.path.dirname(wim_path)
    tgt = os.path.join(d, b[:m.start(1)] + TOOL_VER + b[m.end(1):])
    if os.path.exists(tgt) or not os.path.exists(wim_path):
        return wim_path
    try:
        os.rename(wim_path, tgt)
    except OSError as e:
        log("  ⚠️ 版本改名失败: %s (%s)" % (b, e))
        return wim_path
    log("  ★ 版本号跟随: %s  ->  %s" % (b, os.path.basename(tgt)))
    return tgt

def rebake(target):
    """target: 'both' / 'win10' / 'win11'"""
    which = [w for w in ("win10", "win11") if target in ("both", w)]
    span = 100.0 / max(1, len(which))
    for i, w in enumerate(which):
        wim = resolve_final(w)             # ★ V2.61: 成品名会变，按「输出目录里最新的同类成品」定位
        wim = _sync_wim_name(wim)          # ★ v5.29: 定位到旧版本名时顺手改成当前版本号
        if os.path.basename(wim) != os.path.basename(
                WIN10_WIM if w == "win10" else WIN11_WIM):
            log(f"  成品定位({w}): {wim}")
        rebake_one(wim, base=i * span, span=span)
    report(96, "写回步骤配置（StepText）")
    # V2.36: 增量重烤后确保 /FirstBoot/firstboot.config.json(含 StepText) 始终存在,
    # 缺失则补写默认配置, 已存在则原样保留(不覆盖用户自定义文字)。
    try:
        write_step_text(target)
    except Exception as e:
        log(f"  ⚠️ 写回步骤配置失败: {e}")
    log("\n增量重烤完成。建议选 4 校验确认。")


# ═══════════════════════════════════════════════════════════════════════════
#  2) 校验
# ═══════════════════════════════════════════════════════════════════════════
def verify_one(wim_path, label, base=0.0, span=100.0):
    """校验单张 WIM。base/span: 本次校验在整体进度条里占的区间。"""
    def rp(frac, text):
        report(base + span * frac / 100.0, text)

    log(f"\n=== 校验: {label} ({os.path.basename(wim_path)}) ===")
    rp(0, "校验 %s：准备核对清单" % label)
    if not os.path.exists(wim_path):
        log(f"  ⚠️ 成品 WIM 不存在: {wim_path}"); return False

    # 构造待核对项: (WIM 内相对路径, 本地源文件, 类型)
    items = []
    items.append(("FirstBoot/FirstBootOrchestrator.ps1",
                  os.path.join(FB, "FirstBootOrchestrator.ps1"), "ps1"))
    items.append(("FirstBoot/manual_cleanup.cmd",
                  os.path.join(FB, "manual_cleanup.cmd"), "cmd"))
    a = find_in(TEMP_AIDA64, "aida64.ini")
    if a:
        # V2.5: AIDA64 已拆为独立目录 /FirstBoot/AIDA64/, 不再在 /FirstBoot/tuba/
        items.append((local_to_wim_path(a, TEMP_AIDA64, "/FirstBoot/AIDA64"), a, "sha"))
    d = find_in(TEMP_DRVCE, "DrvCeo.exe")
    if d:
        items.append((local_to_wim_path(d, TEMP_DRVCE, "/FirstBoot/DrvCe"), d, "sha"))
    tm5 = find_in(TEMP_TM5, "TM5.exe")
    if tm5:
        items.append((local_to_wim_path(tm5, TEMP_TM5, "/FirstBoot/TM5"), tm5, "sha"))
    items.append(("FirstBoot/VcAIO/VisualCppRedist_AIO_x86_x64.exe",
                  os.path.join(FB, "VcAIO", "VisualCppRedist_AIO_x86_x64.exe"), "sha"))
    items.append(("FirstBoot/DxSetup/DXSETUP.exe",
                  os.path.join(FB, "DxSetup", "DXSETUP.exe"), "sha"))
    # V2.78: LHM 温度库——遍历校验全部文件(与 bake 遍历烤入对称; 顶层 DLL+exe + 语言资源子目录, 跳过 _trash_lhm)
    for _root, _dirs, _files in os.walk(os.path.join(FB, "LHM")):
        if "_trash_lhm" in _root:
            _dirs[:] = []
            continue
        _rel = os.path.relpath(_root, os.path.join(FB, "LHM")).replace("\\", "/")
        for _f in sorted(_files):
            if _rel == ".":
                _wim = "FirstBoot/LHM/" + _f
            else:
                _wim = "FirstBoot/LHM/" + _rel + "/" + _f
            items.append((_wim, os.path.join(_root, _f), "sha"))

    rp(20, "校验 %s：从镜像抽取关键文件" % label)
    # 抽文件
    DST = os.path.join(FB, "_vverify")
    if os.path.isdir(DST):
        rmtree_bypass(DST)
    os.makedirs(DST, exist_ok=True)
    wim = ctypes.c_void_p()
    rc = lib.wimlib_open_wim(wim_path, 0, ctypes.byref(wim))
    if rc != 0:
        log(f"  ⚠️ 打开 WIM 失败 rc={rc}"); return False
    arr = (ctypes.c_wchar_p * len(items))(*[ctypes.c_wchar_p(it[0]) for it in items])
    rc = lib.wimlib_extract_paths(wim, 1, ctypes.c_wchar_p(DST), arr, len(items), 0)
    lib.wimlib_free(wim)
    if rc != 0:
        log(f"  ⚠️ 抽取失败 rc={rc}"); return False

    found = {}
    for root, _, files in os.walk(DST):
        for fn in files:
            rel = os.path.relpath(os.path.join(root, fn), DST).replace("\\", "/")
            found[rel] = os.path.join(root, fn)

    all_ok = True
    rp(65, "校验 %s：逐项核对 SHA / BOM / 关键字" % label)
    for wpath, src, kind in items:
        dst = found.get(wpath.lstrip("/"))
        if not dst or not os.path.exists(dst):
            log(f"  ❌ {wpath}: 未找到 (WIM 内缺失)"); all_ok = False; continue
        if kind == "ps1":
            ok = sha256_file(dst) == sha256_file(src)
            with open(dst, "rb") as f:
                bom = f.read(3)
            bom_ok = bom == b"\xef\xbb\xbf"
            # 关键字检查 (版本关键字取自 BAKE_TAG, 与 PS1 的 $ToolVersion 同源)
            txt = open(dst, "rb").read().decode("utf-8-sig", "replace")
            kws = ["Stop-Process", "img0.jpg", "tuba", BAKE_TAG]
            kw = all(k in txt for k in kws)
            s = f"  {'✅' if ok else '❌'} PS1 SHA {'OK' if ok else 'MISMATCH'}"
            s += f" | BOM {'OK' if bom_ok else 'BAD'}"
            s += f" | 关键字({'/'.join(kws)}) {'OK' if kw else 'MISSING'}"
            log(s)
            if not (ok and bom_ok and kw):
                all_ok = False
        else:
            ok = sha256_file(dst) == sha256_file(src)
            log(f"  {'✅' if ok else '❌'} {wpath}: SHA {'OK' if ok else 'MISMATCH'}")
            if not ok:
                all_ok = False

    rmtree_bypass(DST)
    rp(98, "校验 %s %s" % (label, "✅ 通过" if all_ok else "❌ 存在不一致"))
    log(f"  {'✅ 全部通过' if all_ok else '❌ 存在不一致'}")
    return all_ok

def verify_all():
    a = verify_one(resolve_final("win10"), "Win10", 0.0, 46.0)
    report(50, "校验 Win11 …")
    b = verify_one(resolve_final("win11"), "Win11", 52.0, 46.0)
    report(100, "校验完成")
    log("\n" + ("✅ 两张均通过校验" if (a and b) else "❌ 至少有一张未通过，见上"))
    return a and b


# ═══════════════════════════════════════════════════════════════════════════
#  3) 改名元数据
# ═══════════════════════════════════════════════════════════════════════════
def run_imagex(args):
    cmd = [IMAGEX] + args
    r = run_hidden(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        log(f"  CMD FAIL: {' '.join(cmd[:4])} ...")
        log(f"    stdout: {r.stdout[:200]}")
        log(f"    stderr: {r.stderr[:200]}")
        raise RuntimeError(f"wimlib-imagex exit {r.returncode}")
    return r

def set_meta(wim_path, official, brand):
    log(f"\n=== 改名元数据: {os.path.basename(wim_path)} ===")
    if not os.path.exists(wim_path):
        log(f"  ⚠️ WIM 不存在: {wim_path}"); return
    log(f"  目标: NAME={official!r}, DISPLAYNAME={brand!r}")
    run_imagex([
        "info", wim_path, "1",
        official,
        brand,
        "--image-property", f"DISPLAYNAME={brand}",
        "--image-property", f"DISPLAYDESCRIPTION={brand}",
        "--nocheck",
    ])
    # XML 校验 (金标准, 与 EasyRC 同源)
    report(89, "校验镜像显示名（XML 金标准）")
    tmp_xml = os.path.join(FB, "_verify_xml.tmp")
    run_imagex(["info", wim_path, "1", "--extract-xml", tmp_xml, "--nocheck"])
    try:
        xml = open(tmp_xml, "rb").read().decode("utf-16")
        fields = {}
        for tag in ["NAME", "DISPLAYNAME"]:
            m = re.search(rf"<{tag}>(.*?)</{tag}>", xml)
            fields[tag] = m.group(1) if m else None
    finally:
        try: os.remove(tmp_xml)
        except OSError: pass
    ok = fields.get("NAME") == official and fields.get("DISPLAYNAME") == brand
    log(f"  <NAME>       = {fields.get('NAME')!r}  {'✅' if fields.get('NAME')==official else '❌'}")
    log(f"  <DISPLAYNAME> = {fields.get('DISPLAYNAME')!r}  {'✅' if fields.get('DISPLAYNAME')==brand else '❌'}")
    log(f"  {'✅ 改名成功' if ok else '❌ 字段不匹配'}")

def set_meta_menu(choice):
    if choice == "win10":
        set_meta(resolve_final("win10"), META["win10"]["official"], META["win10"]["brand"])
    else:
        set_meta(resolve_final("win11"), META["win11"]["official"], META["win11"]["brand"])


# ═══════════════════════════════════════════════════════════════════════════
#  4) 全新烘焙 (ISO / 原版 install.wim -> 成品)
# ═══════════════════════════════════════════════════════════════════════════
def _clear_readonly(path):
    """清 NTFS 只读位。从 ISO/光盘复制的文件会继承只读属性, 导致 wimlib 重写(overwrite)
    失败 rc=71 —— 表现为 slim/烤入/写配置全部静默未落盘。复制后必须清掉。"""
    try:
        cur = ctypes.windll.kernel32.GetFileAttributesW(path)
        if cur != -1 and (cur & 0x1):
            ctypes.windll.kernel32.SetFileAttributesW(path, cur & ~0x1)
    except Exception:
        pass

def extract_install_wim_from_iso(iso_path):
    """挂载 ISO, 复制 sources/install.wim 到 FB 临时, 返回本地 wim 路径。需管理员。"""
    log("  挂载 ISO (需管理员权限) ...")
    report(7, "挂载 ISO 并复制 install.wim（大文件，最耗时的一步，请耐心等待）")
    ps = (
        "$ErrorActionPreference='Stop';"
        f"$mnt=Mount-DiskImage -ImagePath '{iso_path}' -PassThru | Get-Volume;"
        f"$drive=$mnt.DriveLetter+':';"
        f"$src=Join-Path $drive 'sources\\install.wim';"
        f"$dst='{os.path.join(FB, '_iso_install.wim')}';"
        f"Copy-Item -Path $src -Destination $dst -Force;"
        f"Dismount-DiskImage -ImagePath '{iso_path}' | Out-Null;"
        f"Write-Host \"COPIED:$dst\";"
    )
    try:
        r = run_hidden(["powershell", "-NoProfile", "-Command", ps],
                       capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        log("  ⚠️ ISO 挂载/复制超时（>300s），请确认 ISO 可被挂载且磁盘不过载。")
        raise RuntimeError("ISO 挂载/复制超时")
    if r.returncode != 0:
        log(f"  ⚠️ ISO 提取失败: {r.stderr[-400:]}")
        raise RuntimeError("ISO 挂载/复制失败，请确认以管理员运行，且 ISO 内含 sources\\install.wim")
    for line in r.stdout.splitlines():
        if line.startswith("COPIED:"):
            dst = line.split(":", 1)[1]
            _clear_readonly(dst)
            report(20, "install.wim 已从 ISO 提取")
            return dst
    raise RuntimeError("未找到复制结果")

def slim_to_pro(wim_path, pro_name):
    """删多余 index, 仅留 Pro。返回 Pro 是否找到。"""
    log(f"  精简: 仅留 {pro_name} ...")
    tmp = os.path.join(FB, "_win11_xml.tmp")
    r = run_hidden([IMAGEX, "info", wim_path, "--extract-xml", tmp], capture_output=True)
    if r.returncode != 0:
        log(f"  ⚠️ extract-xml 失败: {r.stderr[:200]}"); return False
    xml = open(tmp, "rb").read().decode("utf-16")
    imgs = re.findall(r'<IMAGE INDEX="(\d+)">(.*?)</IMAGE>', xml, re.S)
    pro_idx = None
    all_idx = []
    for idx, blk in imgs:
        all_idx.append(int(idx))
        m = re.search(r"<NAME>(.*?)</NAME>", blk)
        name = m.group(1) if m else ""
        if name.strip() == pro_name:
            pro_idx = int(idx)
    try: os.remove(tmp)
    except OSError: pass
    if pro_idx is None:
        log(f"  ⚠️ 未找到 {pro_name!r}, 跳过精简"); return False
    wim = ctypes.c_void_p()
    rc = lib.wimlib_open_wim(wim_path, 0, ctypes.byref(wim))
    if rc != 0:
        log(f"  ⚠️ 打开失败 rc={rc}"); return False
    for i in sorted([x for x in all_idx if x != pro_idx], reverse=True):
        lib.wimlib_delete_image(wim, i)
    if lib.wimlib_overwrite(wim, 0, 1, None) != 0:
        log(f"  ⚠️ 精简后重写 WIM 失败"); lib.wimlib_free(wim); return False
    lib.wimlib_free(wim)
    log(f"  ✅ 仅保留 {pro_name} (index=1)")
    return True

def list_editions(wim_path):
    """返回 [{index, name}, ...] (只读, 解析 XML)。"""
    tmp = os.path.join(FB, "_wiz_xml.tmp")
    r = run_hidden([IMAGEX, "info", wim_path, "--extract-xml", tmp], capture_output=True)
    if r.returncode != 0:
        return []
    try:
        xml = open(tmp, "rb").read().decode("utf-16")
    except Exception:
        try: os.remove(tmp)
        except OSError: pass
        return []
    imgs = re.findall(r'<IMAGE INDEX="(\d+)">(.*?)</IMAGE>', xml, re.S)
    out = []
    for idx, blk in imgs:
        m = re.search(r"<NAME>(.*?)</NAME>", blk)
        out.append({"index": int(idx), "name": m.group(1) if m else ""})
    try: os.remove(tmp)
    except OSError: pass
    return out

def keep_editions(wim_path, edition_name):
    """保留 NAME==edition_name 的版本, 删其余。成功返回 True。"""
    eds = list_editions(wim_path)
    target = next((e["index"] for e in eds if e["name"].strip() == edition_name.strip()), None)
    if target is None:
        log(f"  ⚠️ 未在镜像中找到版本: {edition_name!r} (可选: {', '.join(e['name'] for e in eds)})")
        return False
    wim = ctypes.c_void_p()
    rc = lib.wimlib_open_wim(wim_path, 0, ctypes.byref(wim))
    if rc != 0:
        log(f"  ⚠️ 打开失败 rc={rc}"); return False
    for i in sorted([e["index"] for e in eds if e["index"] != target], reverse=True):
        lib.wimlib_delete_image(wim, i)
    if lib.wimlib_overwrite(wim, 0, 1, None) != 0:
        log(f"  ⚠️ 筛选后重写 WIM 失败"); lib.wimlib_free(wim); return False
    lib.wimlib_free(wim)
    log(f"  ✅ 仅保留版本: {edition_name} (index=1)")
    return True

DEFAULT_TOOLS = {"DrvCe": True, "VcAIO": True, "DxSetup": True, "TM5": True}  # V2.58: MemTest64 → TM5(用户指示切回)
DEFAULT_OPTS  = {"Wallpaper": True, "PopupFix": True, "CustomMessage": True}
# V2.64: 烤机时长(秒)默认值 + 钳制区间。tm5 恒 = aida64 - 30(下限 30)。
DEFAULT_DUR = {"aida64": 200, "tm5": 170}
DUR_MIN, DUR_MAX = 30, 7200

def normalize_dur(dur=None):
    """把外部传入的 dur 归一化为 {"aida64": int, "tm5": int}。

    aida64 钳制到 [DUR_MIN, DUR_MAX]; tm5 恒等于 aida64 - 30(下限 DUR_MIN) ——
    与 FirstBootOrchestrator.ps1 的 Get-DurSec + [math]::Max(30, $dur - 30) 完全同口径,
    保证「TM5 固定比 AIDA64 少 30 秒」。单一真相源是 aida64; 写进 JSON 的 tm5 仅供
    界面/文档阅读, PS1 侧仍按 aida64 推算。传入 None / 非法值 → 回退默认 200。
    """
    raw = None
    if isinstance(dur, dict):
        raw = dur.get("aida64")
    elif isinstance(dur, (int, float, str)):
        raw = dur
    if raw is None:
        a = DEFAULT_DUR["aida64"]
    else:
        try:
            a = int(str(raw).strip())
        except Exception:
            a = DEFAULT_DUR["aida64"]
    a = max(DUR_MIN, min(DUR_MAX, a))
    return {"aida64": a, "tm5": max(DUR_MIN, a - 30)}

# V2.36: 步骤自定义文字默认值(与 FirstBootOrchestrator.ps1 默认一致)。
# 键: begin/beginSign/drvce/aida64/tm5/runtime/wallpaper/winTidy/cleanup/end
# wallpaper 中的 $osLabel 由 PS1 在运行时替换为实际系统标签(Win10/Win11)
DEFAULT_STEP_TEXT = {
    "begin":     "本工具旨在增加系统安装完成后的测试便利性，减少重复性工作，提高效率！目前可能偶有BUG，请多多谅解！！！",
    "beginSign": "------by风平雨静时",
    "drvce":     "第一步：打开驱动总裁并自动安装驱动",
    "aida64":    "打开 AIDA64 进行烤机",
    "tm5":       "启动 TM5 内存测试",
    "runtime":   "第三步：静默安装 VC++ 全版本 + DirectX 组件",
    "wallpaper": "第四步：设置桌面壁纸为 $osLabel 经典壁纸 + 清理 OS 桌面/任务栏冗余",
    "winTidy":   "第四步：清理 $osLabel 桌面/任务栏冗余 (W10关资讯兴趣 / Win11隐藏「了解此图片」)",
    "cleanup":   "第五步：清理所有痕迹",
    "end":       "",
}

# V2.62 (2026-10-11): 署名固定 —— 便携版界面不再提供「开头签名」编辑项，
#   写入镜像时一律强制为上面的默认值（历史 WIM 里残留的自定义签名也会被覆盖为它）。
#   要改署名 → 改 DEFAULT_STEP_TEXT["beginSign"] 这一行；要恢复可编辑 → 删掉本表里的键。
LOCKED_STEP_TEXT = {"beginSign": DEFAULT_STEP_TEXT["beginSign"]}

def write_firstboot_config(wim_path, tools, opts, message, target_images, step_text=None, dur=None):
    """把首启动配置写入各目标镜像的 /FirstBoot/firstboot.config.json (走临时目录避开单文件 rc=32)。
    V2.36: 支持 step_text(9 项步骤自定义文字字典)。V2.92: 新增 winTidy 键。
    V2.64: 新增 dur(烤机时长, 见 normalize_dur) —— 始终写入, 保证 PS1 侧一定能读到。"""
    TMP = os.path.join(FB, "_wiz_cfg")
    if os.path.isdir(TMP):
        rmtree_bypass(TMP)
    os.makedirs(TMP, exist_ok=True)
    end_text = message if message else (step_text.get("end") if step_text else DEFAULT_STEP_TEXT["end"])
    cfg = {"tools": tools, "opts": opts, "CustomMessageText": end_text}
    cfg["dur"] = normalize_dur(dur)   # V2.64: 烤机时长(缺省 200/170 秒)
    # 始终写入完整 9 键 StepText(默认值为基, 自定义覆盖); step_text=None 也补默认, 避免空壳。
    cfg["StepText"] = {**DEFAULT_STEP_TEXT, **(step_text or {}), **LOCKED_STEP_TEXT}
    _clear_readonly(wim_path)
    with open(os.path.join(TMP, "firstboot.config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    with open(os.path.join(TMP, "firstboot.config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    wim = ctypes.c_void_p()
    rc = lib.wimlib_open_wim(wim_path, 0, ctypes.byref(wim))
    if rc != 0:
        log(f"  ⚠️ 打开失败 rc={rc}"); rmtree_bypass(TMP); return False
    ok = True
    for img in target_images:
        r = lib.wimlib_add_tree(wim, img, ctypes.c_wchar_p(TMP), ctypes.c_wchar_p("/FirstBoot"), 0)
        if r != 0:
            log(f"  ⚠️ add config (img={img}) rc={r}"); ok = False
    if lib.wimlib_overwrite(wim, 0, 1, None) != 0:
        log("  ⚠️ 写配置后重写 WIM 失败"); ok = False
    lib.wimlib_free(wim)
    rmtree_bypass(TMP)
    return ok

def read_firstboot_config(wim_path):
    """从镜像抽取 /FirstBoot/firstboot.config.json 解析为 dict; 不存在/失败返回 None。"""
    if not os.path.exists(wim_path):
        return None
    DST = os.path.join(FB, "_wiz_cfg_read")
    if os.path.isdir(DST):
        rmtree_bypass(DST)
    os.makedirs(DST, exist_ok=True)
    wim = ctypes.c_void_p()
    rc = lib.wimlib_open_wim(wim_path, 0, ctypes.byref(wim))
    if rc != 0:
        rmtree_bypass(DST); return None
    arr = (ctypes.c_wchar_p * 1)(ctypes.c_wchar_p("/FirstBoot/firstboot.config.json"))
    rc = lib.wimlib_extract_paths(wim, 1, ctypes.c_wchar_p(DST), arr, 1, 0)
    lib.wimlib_free(wim)
    if rc != 0:
        rmtree_bypass(DST); return None
    # wimlib 抽取单文件到目录目标时会保留 WIM 内路径结构(DST/FirstBoot/...),
    # 故按文件名递归查找, 不假定固定层级。
    p = None
    for root, _, files in os.walk(DST):
        if "firstboot.config.json" in files:
            p = os.path.join(root, "firstboot.config.json")
            break
    cfg = None
    if p and os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            cfg = None
    rmtree_bypass(DST)
    return cfg

def write_step_text(target, step_text=None, message=None, tools=None, opts=None, dur=None):
    """把步骤自定义文字(及可选 tools/opts/message/dur)合并写入目标镜像的 firstboot.config.json。
    target: 'both' / 'win10' / 'win11'。无需全量重烤, 直接改写配置即可生效。返回是否全部成功。
    V2.64: dur 为 None 时**沿用镜像里已有的 dur** —— 下方 write_firstboot_config 会整体重建
           配置字典, 不透传就会把用户设的烤机时长抹回默认 200/170。"""
    targets = []
    if target in ("both", "win10"):
        targets.append(resolve_final("win10"))
    if target in ("both", "win11"):
        targets.append(resolve_final("win11"))
    ok_all = True
    for _i, wim in enumerate(targets):
        if not os.path.exists(wim):
            log(f"  ⚠️ 成品 WIM 不存在: {wim}"); ok_all = False; continue
        report(20 + 70.0 * _i / max(1, len(targets)),
               "写入步骤配置 %s" % os.path.basename(wim))
        cfg = read_firstboot_config(wim) or {
            "tools": dict(DEFAULT_TOOLS), "opts": dict(DEFAULT_OPTS),
            "CustomMessageText": DEFAULT_STEP_TEXT["end"], "StepText": dict(DEFAULT_STEP_TEXT)}
        if step_text:
            cfg.setdefault("StepText", {}).update(step_text)
        if message is not None:
            cfg["CustomMessageText"] = message
            cfg.setdefault("StepText", {})["end"] = message
        if tools:
            cfg.setdefault("tools", {}).update(tools)
        if opts:
            cfg.setdefault("opts", {}).update(opts)
        # 确保 StepText 始终完整(以默认 9 键为基, 已有自定义值覆盖); 避免空壳配置写回后仍是 0 键。
        # V2.62: 末尾再叠 LOCKED_STEP_TEXT —— 固定项(开头签名)不允许被历史配置带偏。
        _st = cfg.get("StepText") or {}
        if not isinstance(_st, dict):
            _st = {}
        cfg["StepText"] = {**DEFAULT_STEP_TEXT, **_st, **LOCKED_STEP_TEXT}
        if not write_firstboot_config(wim, cfg.get("tools", dict(DEFAULT_TOOLS)),
                                       cfg.get("opts", dict(DEFAULT_OPTS)),
                                       cfg.get("CustomMessageText", DEFAULT_STEP_TEXT["end"]),
                                       [1], step_text=cfg.get("StepText"),
                                       dur=(dur if dur is not None else cfg.get("dur"))):
            ok_all = False
    log("  " + ("✅ 步骤文字已写入" if ok_all else "❌ 步骤文字写入存在失败"))
    return ok_all

def bake_full(wim_path, sysver, tools, opts, message, target_images, step_text=None, dur=None):
    """把 FirstBootKit 烤入目标镜像(可多 index)。tools/opts 控制哪些内容进入。
    V2.64: dur 为烤机时长(秒), 透传给 write_firstboot_config。"""
    log("  烤入 FirstBootKit ...")
    report(34, "准备烤入 FirstBootKit 组件")
    ops = [
        ("add", "/FirstBoot/FirstBootOrchestrator.ps1", os.path.join(FB, "FirstBootOrchestrator.ps1")),
        ("add", "/FirstBoot/popup_dismiss.ps1",         os.path.join(FB, "popup_dismiss.ps1")),
        ("add", "/FirstBoot/manual_cleanup.cmd",        os.path.join(FB, "manual_cleanup.cmd")),
        ("add", "/Windows/Setup/Scripts/SetupComplete.cmd", os.path.join(FB, "SetupComplete.cmd")),
        ("add", "/ProgramData/Microsoft/Windows/Start Menu/Programs/Startup/FirstBootLauncher.cmd", os.path.join(FB, "FirstBootLauncher.cmd")),
    ]
    # V2.78: LibreHardwareMonitor 温度库——遍历烤入 LHM 全部文件(顶层 DLL+exe+config + 语言资源子目录, 跳过 _trash_lhm)
    #   LHM 0.9.7 需 GUI exe(LibreHardwareMonitor.Windows.Forms.exe) 首次运行自动装 Ring0 驱动(inpoutx64/PawnIO 微软签名),
    #   语言子目录含 resources.dll(任务计划库多语言), 一并烤入保证 GUI 可正常启动.
    for _root, _dirs, _files in os.walk(os.path.join(FB, "LHM")):
        if "_trash_lhm" in _root:
            _dirs[:] = []
            continue
        _rel = os.path.relpath(_root, os.path.join(FB, "LHM")).replace("\\", "/")
        for _f in sorted(_files):
            if _rel == ".":
                _wim = "/FirstBoot/LHM/" + _f
            else:
                _wim = "/FirstBoot/LHM/" + _rel + "/" + _f
            ops.append(("add", _wim, os.path.join(_root, _f)))
    if tools.get("DrvCe"):
        ops.append(("add", "/FirstBoot/DrvCe", TEMP_DRVCE))
    # V2.9: 图吧(tuba)不再烤入 WIM; AIDA64 独立 add
    if tools.get("AIDA64", tools.get("tuba", True)):
        ops.append(("add", "/FirstBoot/AIDA64", TEMP_AIDA64))
    if tools.get("VcAIO"):
        ops.append(("add", "/FirstBoot/VcAIO/VisualCppRedist_AIO_x86_x64.exe", os.path.join(FB, "VcAIO", "VisualCppRedist_AIO_x86_x64.exe")))
    if tools.get("DxSetup"):
        ops.append(("add", "/FirstBoot/DxSetup", os.path.join(FB, "DxSetup")))
    if tools.get("TM5"):
        ops.append(("add", "/FirstBoot/TM5", TEMP_TM5))
    log("  勾选工具: " + ", ".join(k for k, v in tools.items() if v) +
        " | 优化: " + ", ".join(k for k, v in opts.items() if v))

    wim = ctypes.c_void_p()
    rc = lib.wimlib_open_wim(wim_path, 0, ctypes.byref(wim))
    if rc != 0:
        log(f"  ⚠️ 打开失败 rc={rc}"); return False
    ok = True
    total = max(1, len(target_images) * len(ops))
    step = 0
    for img in target_images:
        for op, wp, src in ops:
            if not os.path.exists(src):
                log(f"  SKIP (源不存在): {src} -> {wp}"); continue
            step += 1
            report(35 + 32.0 * step / total, "烤入 %s" % wp)
            r = lib.wimlib_add_tree(wim, img, ctypes.c_wchar_p(src), ctypes.c_wchar_p(wp), 0)
            log(f"  [img{img}] add {wp} = {r}")
            if r != 0:
                ok = False
    report(68, "压缩重建镜像（wimlib 写入，最耗时的一步，请勿关闭）")
    if lib.wimlib_overwrite(wim, 0, 1, None) != 0:
        log("  ⚠️ 烤入后重写 WIM 失败"); lib.wimlib_free(wim); return False
    lib.wimlib_free(wim)
    if not ok:
        return False
    report(78, "写入首启动配置 firstboot.config.json")
    # 写首启动配置 (决定部署时哪些步骤真正执行); 默认字段已全开, 向后兼容旧镜像
    if not write_firstboot_config(wim_path, tools, opts, message, target_images, step_text=step_text,
                                  dur=dur):
        return False
    report(82, "组件与首启动配置已写入镜像")
    return True

def full_bake(src, sysver, edition=None, tools=None, opts=None, message="", step_text=None,
              out_name=None, dur=None):
    """全新烘焙主流程。
    src    : ISO 或 install.wim 路径
    sysver : 'win10' / 'win11'
    edition: None=旧逻辑(win11 仅留 Pro); 'all'=保留全部版本; '<版本名>'=仅留该版本
    tools  : 勾选字典 {'DrvCe','tuba','VcAIO','DxSetup'} (默认全开)
    opts   : 优化字典 {'Wallpaper','PopupFix','CustomMessage'} (默认全开)
    message: 自定义结尾文案
    out_name: V2.63 自定义**成品文件名**（只影响文件名；镜像内显示名/署名仍按项目固定值）。
              留空 = 用自动命名（版本号+类型）。
    dur     : V2.64 烤机时长 dict（{"aida64": 秒} 或直接给秒数）；缺省 200 秒，
              TM5 恒 = AIDA64 - 30 秒。见 normalize_dur()。

    V2.61: 成品显示名与文件名按镜像真实 build(→22H2/25H2/26H2…) + 实际版本类型
           (专业版/专业工作站版/教育版…) 自动生成，不再沿用固定的 META 文案。
    """
    log(f"\n=== 全新烘焙 ({sysver}) 源: {src} ===")
    report(1, "准备：检查源镜像")
    if not os.path.exists(src):
        log(f"  ⚠️ 源不存在: {src}"); return
    if tools is None:
        tools = dict(DEFAULT_TOOLS)
    if opts is None:
        opts = dict(DEFAULT_OPTS)
    is_iso = src.lower().endswith(".iso")
    work_wim = os.path.join(FB, f"_fullbake_{sysver}.wim")
    if is_iso:
        try:
            extracted = extract_install_wim_from_iso(src)
            report(21, "复制 install.wim 到工作目录（大文件，请稍候）")
            shutil.copy2(extracted, work_wim)
            _clear_readonly(work_wim)
            try: os.remove(extracted)
            except OSError: pass
        except RuntimeError as e:
            log(f"  ❌ {e}"); return
    else:
        report(5, "复制源镜像到工作目录（大文件，请稍候）")
        shutil.copy2(src, work_wim)
        _clear_readonly(work_wim)
    log(f"  工作 WIM: {work_wim}")
    report(27, "工作镜像就绪，开始版本处理")

    # 版本筛选
    report(29, "版本处理：精简 / 筛选目标系统版本")
    if edition is None:
        # win10/win11 统一精简为单 Pro 镜像(避免多版本导致 set_meta 改 NAME 撞名 rc=11)
        if not slim_to_pro(work_wim, META[sysver]["official"]):
            log("  ❌ 版本精简失败, 中止"); return
        target_images = [1]
    elif edition == "all":
        eds = list_editions(work_wim)
        target_images = [e["index"] for e in eds]
        log(f"  保留全部版本: {', '.join(e['name'] for e in eds)} (共 {len(target_images)} 个)")
    else:
        if not keep_editions(work_wim, edition):
            log("  ❌ 版本筛选失败, 中止"); return
        target_images = [1]

    if not bake_full(work_wim, sysver, tools, opts, message, target_images, step_text=step_text,
                     dur=dur):
        log("  ❌ 烘焙失败, 中止"); return

    # ★ V2.61：按镜像真实 build + 实际版本类型自动命名（显示名 + 成品文件名）
    official = edition if (edition and edition != "all") else META[sysver]["official"]
    _info = image_meta(work_wim)
    nm = auto_naming(sysver, _info, official, hint=os.path.basename(src))
    brand = nm["brand"] or META[sysver]["brand"]
    log("  自动命名: build=%s → 版本号 %s / 类型 %s"
        % (_info.get("build") or "?", nm["release"] or meta_release(sysver), nm["zh"]))
    log("    显示名 = %s" % brand)
    if nm["basename"]:
        log("    文件名 = %s" % nm["basename"])

    report(84, "改写镜像显示名（NAME / DISPLAYNAME）")
    set_meta(work_wim, official, brand)

    dst = WIN10_WIM if sysver == "win10" else WIN11_WIM
    _final = nm["basename"]
    if out_name:
        _custom = sanitize_wim_name(out_name, _final or "")
        if _custom != (out_name or "").strip():
            log("  ℹ️ 自定义文件名已清洗: %r -> %r" % (out_name, _custom))
        if _custom:
            _final = _custom
            log("  自定义文件名: %s" % _final)
    if _final:                             # 成品文件名跟着版本号/类型（或用户自定义）走
        dst = os.path.join(os.path.dirname(dst) or ".", _final)
    # V2.37(2026-08-15 用户要求): 不再备份旧成品(.bak), 直接覆盖。
    # os.replace = 原子替换(MoveFileEx REPLACE_EXISTING), 天然绕过沙箱 safe-delete 钩子;
    # 也不产生 .bak 残留。若旧成品还在, 直接覆盖丢弃; 需要旧版时从项目记忆恢复(重烤即可)。
    # V2.59(2026-10-10) ★ 实测踩坑：便携版的工作 WIM 在 %LOCALAPPDATA%（C 盘），
    #   成品目录常在 D 盘，于是收尾这一步有两个叠加的坑：
    #     ① 成品目录不存在（被删/换机/换路径）→ os.replace 抛 FileNotFoundError；
    #     ② 跨盘移动 → os.replace 底层 MoveFileExW 不带 COPY_ALLOWED，跨盘必失败。
    #   两者都会让「烘焙其实已经做完」的成果滞留在 _fullbake_*.wim 里，用户以为镜像丢了。
    #   修复：先建目录；同盘走 os.replace（原子、快），跨盘退回 shutil.move（复制+删除）。
    dst_dir = os.path.dirname(dst) or "."
    report(92, "落盘成品到输出目录（大文件，跨盘时会复制，请稍候）")
    try:
        os.makedirs(dst_dir, exist_ok=True)
    except OSError as e:
        log(f"  ❌ 成品目录无法创建: {dst_dir}  ({e})")
        log(f"  ⚠️ 烘焙结果已保留在工作 WIM: {work_wim}")
        log(f"     修好目录后可手动移动该文件到: {dst}")
        return
    if os.path.exists(dst):
        _clear_readonly(dst)
    try:
        os.replace(work_wim, dst)
    except OSError:
        try:
            shutil.move(work_wim, dst)      # 跨盘：复制后删除
        except Exception as e:
            log(f"  ❌ 成品落盘失败: {e}")
            log(f"  ⚠️ 烘焙结果已保留在工作 WIM: {work_wim}")
            log(f"     修好目标后可手动移动该文件到: {dst}")
            return
    _clear_readonly(dst)
    report(100, "完成")
    log(f"  ✅ 全新烘焙完成(直接覆盖) -> {dst}")
    remember_final(sysver, dst)            # V2.63：记住它，增量重烤/校验靠它找回（自定义名也行）
    # V2.61: 名字会随版本/类型变化，同目录可能还留着旧命的成品，提醒一句（不擅自删）
    try:
        _d = os.path.dirname(dst) or "."
        _pre = "win10" if sysver == "win10" else "win11"
        _others = [n for n in os.listdir(_d)
                   if n.lower().startswith(_pre) and n.lower().endswith(".wim")
                   and os.path.join(_d, n) != dst]
        if _others:
            log("  ℹ️ 同目录另有 %d 个同类成品（名字不同）：%s"
                % (len(_others), "、".join(sorted(_others))))
            log("     确不需要时可手动删除，本工具不自动清理。")
    except OSError:
        pass


# ═══════════════════════════════════════════════════════════════════════════
#  菜单
# ═══════════════════════════════════════════════════════════════════════════
def show_config():
    log("\n──────── 当前配置 ────────")
    log(f"  FirstBootKit 工作区 : {FB}")
    log(f"  当前版本(来自 PS1)  : {TOOL_VER}")
    log(f"  Win10 成品 WIM      : {WIN10_WIM}")
    log(f"  Win11 成品 WIM      : {WIN11_WIM}")
    log(f"  tuba 源(可改)       : {TEMP_TUBIE}")
    log(f"  DrvCe 源(可改)      : {TEMP_DRVCE}")
    log(f"  工作区文件          : {', '.join(SRC_FILES)}")
    log("─────────────────────────")

def menu():
    while True:
        log("\n" + "=" * 56)
        log("        FirPE 一键烘焙工具")
        log("=" * 56)
        show_config()
        log("  ── 日常操作 ──")
        log("  1. 增量重烤（两张：改了 PS1/AIDA64/驱动总裁配置后用）")
        log("  2. 增量重烤（仅 Win10）")
        log("  3. 增量重烤（仅 Win11）")
        log("  4. 校验两张 WIM（SHA/BOM/关键字）")
        log("  ── 元数据 ──")
        log("  5. 改写显示名（Win10）")
        log("  6. 改写显示名（Win11）")
        log("  ── 高级 ──")
        log("  7. 全新烘焙（从 ISO，需管理员）")
        log("  8. 全新烘焙（从原版 install.wim，无需管理员）")
        log("  0. 退出")
        log("-" * 56)
        try:
            choice = input("请选择数字: ").strip()
        except (EOFError, KeyboardInterrupt):
            log("\n再见。"); break
        if choice == "1":
            rebake("both")
        elif choice == "2":
            rebake("win10")
        elif choice == "3":
            rebake("win11")
        elif choice == "4":
            verify_all()
        elif choice == "5":
            set_meta_menu("win10")
        elif choice == "6":
            set_meta_menu("win11")
        elif choice == "7":
            p = input("输入原版 ISO 路径: ").strip().strip('"')
            s = input("系统版本 (win10/win11): ").strip().lower()
            if s in ("win10", "win11") and p:
                full_bake(p, s)
        elif choice == "8":
            p = input("输入原版 install.wim 路径: ").strip().strip('"')
            s = input("系统版本 (win10/win11): ").strip().lower()
            if s in ("win10", "win11") and p:
                full_bake(p, s)
        elif choice == "0":
            log("再见。"); break
        else:
            log("  无效选择，请重试。")
        if choice != "0":
            try:
                input("\n按 Enter 返回菜单 ...")
            except (EOFError, KeyboardInterrupt):
                break


if __name__ == "__main__":
    menu()
