# -*- coding: utf-8 -*-
# =============================================================================
# FirstBootKit 便携版 —— 公共层 (portable_common.py)
#   · 引导壳(portable_boot) 与 内层主体(portable_ui) 共用
#   · 含: footer 读写 / 载荷区间只读视图 / 分阶段解包 / 路径常量补丁 / 干跑拦截
#   · 不含任何界面依赖（保证薄壳可保持「无 tkinter」→ 秒级启动）
# ★ 不修改既有 firpe_bake_tool.py：只在运行时副本里替换 8 个路径常量，
#   函数体逐字符不变；替换未全中则回退直接导入原件。
# =============================================================================
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
import zipfile

VERSION = "1.6"
FOOTER_MAGIC = "FBKP1"
LOCAL_ROOT = os.path.join(
    os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "FirstBootKitBake")

# ====================================================== 子进程「不弹黑窗」总闸
# 2026-10-10 实测：本便携版的薄壳与主体都是**无控制台的窗口程序**
#（PyInstaller --windowed）。Windows 的规则是：无控制台的父进程一旦创建控制台
# 子程序，就会**新建一个控制台窗口**显示到屏幕上 —— 表现就是点「开始烘焙」后
# 冒出一个空的「管理员: C:\Windows\System32\…」黑窗（挂载/复制 install.wim 的
# PowerShell 那一步最久，最容易被看到）。
# 处置：除各调用点显式带 CREATE_NO_WINDOW 之外，这里再给 subprocess.Popen
# 兜一层默认值（调用方显式指定时以调用方为准），杜绝以后再漏。
CREATE_NO_WINDOW = 0x08000000


def hidden_kwargs():
    """subprocess 的「不弹控制台窗口」参数（非 Windows 返回空 dict）。"""
    if os.name != "nt":
        return {}
    kw = {"creationflags": CREATE_NO_WINDOW}
    try:
        import subprocess
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0                       # SW_HIDE
        kw["startupinfo"] = si
    except Exception:
        pass
    return kw


def silence_console_windows():
    """把 subprocess.Popen 的默认窗口标志改成「永不弹控制台窗口」。幂等。"""
    if os.name != "nt":
        return False
    import subprocess
    if getattr(subprocess, "_fbk_no_window", False):
        return False
    orig_init = subprocess.Popen.__init__

    def _init(self, *a, **kw):
        if not kw.get("creationflags"):
            kw["creationflags"] = CREATE_NO_WINDOW
        if kw.get("startupinfo") is None:
            _kw = hidden_kwargs()
            if _kw.get("startupinfo") is not None:
                kw["startupinfo"] = _kw["startupinfo"]
        return orig_init(self, *a, **kw)

    subprocess.Popen.__init__ = _init
    subprocess._fbk_no_window = True
    return True

# 需要被重定向的 8 个路径常量（取自 firpe_bake_tool.py 配置区）
PATH_CONSTS = ["FB", "WIN10_WIM", "WIN11_WIM", "TEMP_TUBIE",
               "TEMP_AIDA64", "TEMP_DRVCE", "TEMP_MEMTEST64", "TEMP_TM5"]


# ============================================================ footer 与载荷
def self_path():
    if getattr(sys, "frozen", False):
        return os.path.abspath(sys.executable)
    return os.path.abspath(__file__)


def read_footer(path):
    try:
        with open(path, "rb") as f:
            f.seek(0, io.SEEK_END)
            end = f.tell()
            if end < 8:
                return None
            f.seek(end - 8)
            n = int.from_bytes(f.read(8), "little")
            if n <= 0 or n > 1 << 20:
                return None
            f.seek(end - 8 - n)
            raw = f.read(n)
    except OSError:
        return None
    try:
        meta = json.loads(raw.decode("utf-8"))
    except Exception:
        return None
    return meta if meta.get("magic") == FOOTER_MAGIC else None


class _Region(io.RawIOBase):
    """把 exe 里 [off, off+size) 这段伪装成可随机访问的文件对象。"""

    def __init__(self, path, off, size):
        self._f = open(path, "rb")
        self._off, self._size, self._pos = off, size, 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self._pos

    def seek(self, offset, whence=io.SEEK_SET):
        np = (offset if whence == io.SEEK_SET else
              self._pos + offset if whence == io.SEEK_CUR else self._size + offset)
        self._pos = max(0, min(np, self._size))
        return self._pos

    def readinto(self, buf):
        if self._pos >= self._size:
            return 0
        self._f.seek(self._off + self._pos)
        chunk = self._f.read(min(len(buf), self._size - self._pos))
        buf[:len(chunk)] = chunk
        self._pos += len(chunk)
        return len(chunk)

    def close(self):
        try:
            self._f.close()
        finally:
            super().close()


def _hash_region(path, off, size, chunk=4 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        f.seek(off)
        left = size
        while left > 0:
            b = f.read(min(chunk, left))
            if not b:
                break
            h.update(b)
            left -= len(b)
    return h.hexdigest()


def assets_dir(meta):
    """按「版本 + 载荷 SHA 前 12 位」分目录：换版本/重建后天然换目录，无需删除旧目录。"""
    tag = "v%s_%s" % (meta.get("version", "0"), (meta.get("payload_sha256") or "x")[:12])
    return os.path.join(LOCAL_ROOT, "assets", tag)


def _rmtree_tolerant(path):
    """尽力删除（用 Win32 API 直删，绕过 Python 层钩子）；失败不抛异常。

    仅用于清理自己写的临时目录，量小且路径完全可控。
    """
    import ctypes
    k32 = ctypes.windll.kernel32
    if not os.path.exists(path):
        return True
    for root, dirs, files in os.walk(path, topdown=False):
        for fn in files:
            try:
                k32.DeleteFileW(ctypes.c_wchar_p(os.path.join(root, fn)))
            except Exception:
                pass
        for dn in dirs:
            try:
                k32.RemoveDirectoryW(ctypes.c_wchar_p(os.path.join(root, dn)))
            except Exception:
                pass
    try:
        k32.RemoveDirectoryW(ctypes.c_wchar_p(path))
    except Exception:
        pass
    return not os.path.exists(path)


def _marker_ok(meta, name):
    p = os.path.join(assets_dir(meta), name)
    if not os.path.isfile(p):
        return False
    try:
        with open(p, "r", encoding="utf-8") as f:
            return f.read().strip() == meta.get("payload_sha256", "")
    except OSError:
        return False


def is_ready(meta):
    return _marker_ok(meta, ".ready")


def _safe_check(zf):
    for n in zf.namelist():
        p = n.replace("\\", "/")
        if p.startswith("/") or ".." in p.split("/"):
            raise RuntimeError("载荷内含非法路径: %s" % n)


def ensure_assets(meta, exe_path, progress=None, force=False):
    """把载荷 zip 解到本机缓存目录，返回资产根目录。

    先校验整段载荷的 SHA256，通过后才解包（损坏载荷不会破坏已有缓存）；
    解到带 PID 的临时目录后原子换入，中断/多实例都不会留下半个资产。
    """
    if not meta:
        raise RuntimeError("未提供载荷 footer")
    dest = assets_dir(meta)
    if not force and is_ready(meta):
        return dest

    off, size = int(meta["payload_offset"]), int(meta["payload_size"])
    if progress:
        progress(0, size, "校验载荷完整性 …")
    actual = _hash_region(exe_path, off, size)
    if actual != meta.get("payload_sha256"):
        raise RuntimeError("载荷 SHA256 不符：期望 %s，实际 %s"
                           % (meta.get("payload_sha256"), actual))

    tmp = dest + ".tmp"
    if os.path.isdir(tmp):
        _rmtree_tolerant(tmp)
    os.makedirs(tmp, exist_ok=True)
    reg = _Region(exe_path, off, size)
    try:
        with zipfile.ZipFile(reg) as zf:
            _safe_check(zf)
            done = 0
            for info in zf.infolist():
                if progress:
                    progress(done, size, info.filename)
                zf.extract(info, tmp)
                done += info.compress_size
    finally:
        reg.close()

    with open(os.path.join(tmp, ".ready"), "w", encoding="utf-8") as f:
        f.write(meta.get("payload_sha256", ""))
    if os.path.isdir(dest):
        _rmtree_tolerant(dest)
    os.replace(tmp, dest)
    if progress:
        progress(size, size, "完成")
    return dest


# ========================================================= 路径常量补丁副本
def _orig_defaults(orig_src):
    out = {}
    for name in ("WIN10_WIM", "WIN11_WIM"):
        m = re.search(r'^%s\s*=\s*r"([^"]*)"' % name, orig_src, re.M)
        full = m.group(1) if m else ""
        out[name] = os.path.basename(full)
        out[name + "_DIR"] = os.path.dirname(full)
    return out


def _sub_const(txt, name, expr):
    pat = re.compile(r'^(%s\s*=\s*)r?"[^"]*"' % re.escape(name), re.M)
    return pat.subn(lambda m: m.group(1) + expr, txt)


def prepare_bake_module(assets, out_dir=None, log=print):
    """生成运行时副本并导入，返回模块对象。原始 firpe_bake_tool.py 不改动。"""
    tools_dir = os.path.join(assets, "tools")
    orig = os.path.join(tools_dir, "firpe_bake_tool.py")
    if not os.path.isfile(orig):
        raise RuntimeError("载荷里找不到 firpe_bake_tool.py: %s" % orig)

    with open(orig, "r", encoding="utf-8") as f:
        src = f.read()
    d = _orig_defaults(src)
    out_dir = (out_dir or os.environ.get("FBK_OUT_DIR")
               or d.get("WIN10_WIM_DIR") or "")

    fb_home = os.path.join(assets, "FirstBootKit")
    mapping = {
        "FB":             '_os.path.join(_FBK_HOME, "FirstBootKit")',
        "TEMP_DRVCE":     '_os.path.join(_FBK_HOME, "tools", "DrvCe")',
        "TEMP_AIDA64":    '_os.path.join(_FBK_HOME, "tools", "AIDA64")',
        "TEMP_TM5":       '_os.path.join(_FBK_HOME, "tools", "tm5")',
        "TEMP_TUBIE":     '_os.path.join(_FBK_HOME, "tools", "tuba")',
        "TEMP_MEMTEST64": '_os.path.join(_FBK_HOME, "tools", "memtest64")',
        "WIN10_WIM":      '_os.path.join(_FBK_OUT, r"%s")' % d["WIN10_WIM"],
        "WIN11_WIM":      '_os.path.join(_FBK_OUT, r"%s")' % d["WIN11_WIM"],
    }
    header = (
        "# -*- coding: utf-8 -*-\n"
        "# ===== 由便携版引导层自动生成：仅替换路径常量，原有逻辑逐字未改 =====\n"
        "import os as _os\n"
        "_FBK_HOME = %r\n"
        "_FBK_OUT  = _os.environ.get(\"FBK_OUT_DIR\") or %r\n"
        "# ===== 以下为原始 firpe_bake_tool.py 源码（仅上述路径常量行被替换）=====\n"
        "\n" % (assets, out_dir)
    )

    hits, total = {}, 0
    body = src
    for name in PATH_CONSTS:
        body, n = _sub_const(body, name, mapping[name])
        hits[name] = n
        total += n
    ok = (total == len(PATH_CONSTS) and all(v == 1 for v in hits.values()))
    if not ok:
        log("[!!] 路径常量替换未全部命中 %s，回退为直接导入原件（路径将指向本机绝对路径）" % hits)
        body = src
    else:
        log("[OK] 路径常量替换 %d/%d 处（原始文件未改动）" % (total, len(PATH_CONSTS)))
    log("     工作区: %s" % (fb_home if ok else "(原件默认)"))
    log("     成品目录: %s" % out_dir)

    rt = os.path.join(tools_dir, "firpe_bake_tool_rt.py")
    with open(rt, "w", encoding="utf-8", newline="\n") as f:
        f.write(header)
        f.write(body)

    spec = importlib.util.spec_from_file_location("firpe_bake_tool", rt)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["firpe_bake_tool"] = mod
    spec.loader.exec_module(mod)
    return mod


# ============================================================== 干跑(预演)
_DRY_ENTRIES = ["full_bake", "rebake", "verify_all", "verify_one",
                "write_step_text", "write_firstboot_config",
                "set_meta", "set_meta_menu", "slim_to_pro", "keep_editions"]


def enable_dry_run(bake, log=print):
    saved = {}
    for name in _DRY_ENTRIES:
        if not hasattr(bake, name):
            continue
        saved[name] = getattr(bake, name)

        def make(nm):
            def stub(*a, **k):
                shown = ", ".join([repr(x) for x in a] +
                                  ["%s=%r" % (kk, vv) for kk, vv in k.items()])
                log("  [预演] 将调用 %s(%s)  —— 不写盘、不改镜像" % (nm, shown))
                return True
            return stub
        setattr(bake, name, make(name))
    log("  [预演] 已拦截 %d 个写盘入口: %s" % (len(saved), ", ".join(sorted(saved))))
    return saved


def disable_dry_run(bake, saved):
    for k, v in (saved or {}).items():
        setattr(bake, k, v)


def emit(text, logname):
    """输出到 stdout（可能不可用）并落盘一份，便于无界面时取证。"""
    try:
        print(text)
    except Exception:
        pass
    try:
        with open(os.path.join(os.environ.get("TEMP", "."), logname),
                  "w", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        pass


# ================================================== 智能应用控制(SAC) 防护层
# 背景（2026-10-10 实测）：
#   Windows 11 的「智能应用控制 / Smart App Control」会拦截**未签名**的可执行文件。
#   本便携版结构是「薄壳 → 解包 → 拉起载荷内 runtime\fbk_app.exe」，
#   薄壳是用户双击启动的（放行），而 fbk_app.exe 属于薄壳加载的「来宾文件」，
#   一旦签名无法验证就会被拒绝加载 → 薄壳的 subprocess 抛异常 → 进程直接消失，
#   表现为「双击后没有任何反应」。CodeIntegrity 日志事件 3077/3033 可取证。
#   处置：在拉起内层主体**之前**先把 SAC 关掉（关掉后策略刷新即可立即生效）。
#
# 说明：关闭 SAC 是不可逆操作（需重置/重装 Windows 才能重新启用），
#       故本层一律「先明确告知、由用户确认」，不做静默修改。
SAC_KEY_PATH = r"SYSTEM\CurrentControlSet\Control\CI\Policy"
SAC_VALUE = "VerifiedAndReputablePolicyState"
SAC_TEXT = {0: "已关闭", 1: "已开启（强制执行）", 2: "评估模式"}
CI_LOG = "Microsoft-Windows-CodeIntegrity/Operational"
GUARD_REV = "sac-guard-1"


def sac_state():
    """读取 SAC 状态。返回 (code, 说明文字)；code=None 表示读不到（按未启用对待）。"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, SAC_KEY_PATH) as k:
            v, _ = winreg.QueryValueEx(k, SAC_VALUE)
        v = int(v)
        return v, SAC_TEXT.get(v, "未知取值 %d" % v)
    except FileNotFoundError:
        return 0, "未配置策略（等同关闭）"
    except OSError as e:
        return None, "读取失败：%s" % e


def sac_enabled():
    """SAC 是否处于会拦截未签名程序的状态（开启或评估皆算）。"""
    v, _ = sac_state()
    return v in (1, 2)


def is_admin():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def sac_disable():
    """关闭 SAC：写注册表 + 执行 CiTool.exe -r 刷新策略。需管理员权限。

    返回 (ok, message)。message 里带刷新结果，便于写日志/提示。
    """
    if not is_admin():
        return False, "需要管理员权限，未执行"
    try:
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, SAC_KEY_PATH, 0,
                                winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, SAC_VALUE, 0, winreg.REG_DWORD, 0)
    except OSError as e:
        return False, "写入注册表失败：%s" % e

    # 微软文档：改完注册表必须执行 CiTool.exe -r 使策略刷新
    note = "已写入注册表"
    try:
        import subprocess
        ci = os.path.join(os.environ.get("WinDir") or r"C:\Windows",
                          "System32", "CiTool.exe")
        if os.path.isfile(ci):
            r = subprocess.run([ci, "-r"], capture_output=True, timeout=30,
                               **hidden_kwargs())
            note += "；CiTool -r 已执行（rc=%s）" % r.returncode
        else:
            note += "；未找到 CiTool.exe，重启后生效"
    except Exception as e:
        note += "；CiTool 刷新异常：%s（重启后生效）" % e
    return True, note


def sac_blocks(limit=8):
    """读最近若干条代码完整性拦截记录。

    返回 [(记录号, 事件ID, 时间, 被拦截文件, 发起进程, 策略名)]，
    读不到（日志被禁用/无 wevtutil）时返回空列表，绝不抛异常。

    事件 3077/3033 的 Data 字段实测为：
        File Name / Process Name / PolicyName=VerifiedAndReputableDesktop
    """
    out = []
    try:
        import subprocess
        raw = subprocess.run(
            ["wevtutil", "qe", CI_LOG, "/c:%d" % limit, "/rd:true", "/f:xml"],
            capture_output=True, timeout=25, **hidden_kwargs()).stdout
        text = (raw or b"").decode("utf-8", "replace")
        for blk in text.split("<Event ")[1:]:
            eid = re.search(r"<EventID>(\d+)</EventID>", blk)
            if not eid or eid.group(1) not in ("3077", "3033"):
                continue
            rid = re.search(r"<EventRecordID>(\d+)</EventRecordID>", blk)
            ts = re.search(r"SystemTime='([^']+)'", blk)
            f = dict(re.findall(r"<Data Name='([^']*)'>(.*?)</Data>", blk, re.S))
            fname = (f.get("File Name") or f.get("FileNameBuffer") or "").strip()
            if not fname:                     # 兜底：从描述句里捞
                m = re.search(r"attempted to load\s+(.*?)\s+that did not", blk, re.S)
                fname = m.group(1).strip() if m else ""
            out.append((int(rid.group(1)) if rid else -1, eid.group(1),
                        ts.group(1) if ts else "",
                        fname, (f.get("Process Name") or "").strip(),
                        (f.get("PolicyName") or "").strip()))
    except Exception:
        return []
    return out


def sac_guard_log(text):
    """把 SAC 防护相关动作追加到固定日志，便于事后取证。"""
    try:
        root = LOCAL_ROOT
        os.makedirs(root, exist_ok=True)
        with open(os.path.join(root, "sac_guard.log"), "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (__import__("time").strftime("%Y-%m-%d %H:%M:%S"), text))
    except OSError:
        pass


def sac_report():
    """生成一份可直接给人看的 SAC 体检报告（用于 --sac-status）。"""
    code, text = sac_state()
    lines = ["== 智能应用控制(SAC) 体检 ==",
             "防护层版本 : %s" % GUARD_REV,
             "SAC 状态   : %s（VerifiedAndReputablePolicyState = %s）" % (text, code),
             "当前权限   : %s" % ("管理员" if is_admin() else "普通用户")]
    if code in (1, 2):
        lines.append("风险       : 未签名的内置组件可能被拦截，导致双击后无反应")
    blocks = sac_blocks(8)
    if blocks:
        lines.append("最近拦截记录：")
        for rid, eid, ts, path, who, pol in blocks:
            lines.append("  #%s 事件%s %s%s" % (rid, eid, ts,
                                             ("  策略=" + pol) if pol else ""))
            lines.append("      被拦截: %s" % (path or "(见事件详情)"))
            if who:
                lines.append("      发起者: %s" % who)
    else:
        lines.append("最近拦截记录：无")
    return "\n".join(lines)
