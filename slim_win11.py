# -*- coding: utf-8 -*-
# slim_win11: 定位 Win11 Pro index, 删其余版本, 只留专业版 (单 image)
import ctypes, os, re, sys, subprocess

EXE = r"D:\WorkBuddy\FirPE\FirstBootKit\wimlib\wimlib-imagex.exe"
wim_path = r"D:\桌面\临时\wim11out\sources\Win11专业版-自动化部署版本.wim"
PRO_NAME = "Windows 11 Pro"

lib = ctypes.CDLL(r"D:\WorkBuddy\FirPE\FirstBootKit\wimlib\libwim-15.dll")
lib.wimlib_open_wim.argtypes = [ctypes.c_wchar_p, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)]
lib.wimlib_open_wim.restype = ctypes.c_int
lib.wimlib_delete_image.argtypes = [ctypes.c_void_p, ctypes.c_int]
lib.wimlib_delete_image.restype = ctypes.c_int
lib.wimlib_overwrite.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint, ctypes.c_void_p]
lib.wimlib_overwrite.restype = ctypes.c_int
lib.wimlib_free.argtypes = [ctypes.c_void_p]
lib.wimlib_free.restype = None
lib.wimlib_get_error_string.argtypes = [ctypes.c_int]
lib.wimlib_get_error_string.restype = ctypes.c_char_p

# 1) 抽整 wim 的 XML (UTF-16, 避开控制台编码坑) 解析每个 IMAGE 的 INDEX + NAME
tmp = r"D:\WorkBuddy\FirPE\FirstBootKit\_win11_xml.tmp"
r = subprocess.run([EXE, "info", wim_path, "--extract-xml", tmp], capture_output=True)
if r.returncode != 0:
    print("extract-xml 失败:", r.stderr[:300]); sys.exit(1)
xml = open(tmp, "rb").read().decode("utf-16")
imgs = re.findall(r'<IMAGE INDEX="(\d+)">(.*?)</IMAGE>', xml, re.S)

pro_idx = None
all_idx = []
print("=== 镜像内各版本 ===")
for idx, blk in imgs:
    all_idx.append(int(idx))
    m = re.search(r'<NAME>(.*?)</NAME>', blk)
    name = m.group(1) if m else "(无NAME)"
    print(f"  Image {idx}: {name}")
    if name.strip() == PRO_NAME:
        pro_idx = int(idx)

if pro_idx is None:
    print(f"ERROR: 未找到 {PRO_NAME!r}, 无法精简"); sys.exit(1)
print(f"\nPro index = {pro_idx}; 其余将删除: ", end="")
others = sorted([i for i in all_idx if i != pro_idx], reverse=True)
print(others)

# 2) 从大到小删 (保证当前 index 号 == 原 index 号, 不越界)
wim = ctypes.c_void_p()
rc = lib.wimlib_open_wim(wim_path, 0, ctypes.byref(wim))
print("open:", rc)
if rc != 0:
    print("err:", lib.wimlib_get_error_string(rc).decode("utf-8", "replace")); sys.exit(1)
for i in others:
    rc = lib.wimlib_delete_image(wim, i)
    print(f"delete image {i} -> {rc}")
rc = lib.wimlib_overwrite(wim, 0, 1, None)
print("overwrite:", rc)
lib.wimlib_free(wim)
try: os.remove(tmp)
except OSError: pass
print("done: 仅保留 Win11 Pro (单 image index=1)")
