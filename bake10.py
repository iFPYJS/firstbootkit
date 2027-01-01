# -*- coding: utf-8 -*-
# bake10: 加固重烤
#  (1) 重烤 /FirstBoot/FirstBootOrchestrator.ps1
#  (2) 新增 /Windows/Setup/Scripts/SetupComplete.cmd (双保险触发)
#  (3) 新增 /FirstBoot/VcAIO (VC++ 全版本静默安装包 abbodi1406 AIO, 单 exe)
#  (4) 新增 /FirstBoot/DxSetup (DirectX Jun2010 微软官方离线包, DXSETUP.exe + 154 CAB)
#  (5) 删除旧的 /FirstBoot/DxVc (鱼之水心 DX 修复工具, 已淘汰)
import ctypes
import os
lib = ctypes.CDLL(r"D:\WorkBuddy\FirPE\FirstBootKit\wimlib\libwim-15.dll")
lib.wimlib_open_wim.argtypes = [ctypes.c_wchar_p, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)]
lib.wimlib_open_wim.restype = ctypes.c_int
lib.wimlib_delete_path.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p, ctypes.c_int]
lib.wimlib_delete_path.restype = ctypes.c_int
lib.wimlib_add_tree.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_int]
lib.wimlib_add_tree.restype = ctypes.c_int
lib.wimlib_overwrite.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint, ctypes.c_void_p]
lib.wimlib_overwrite.restype = ctypes.c_int
lib.wimlib_free.argtypes = [ctypes.c_void_p]
lib.wimlib_free.restype = None
lib.wimlib_get_error_string.argtypes = [ctypes.c_int]
lib.wimlib_get_error_string.restype = ctypes.c_char_p

wim_path = r"D:\桌面\临时\wimout\sources\Win10专业版-自动化部署版本.wim"
fb = r"D:\WorkBuddy\FirPE\FirstBootKit"

ops = [
  ("delete", "/FirstBoot/FirstBootOrchestrator.ps1", None),
  ("add",    "/FirstBoot/FirstBootOrchestrator.ps1", fb + r"\FirstBootOrchestrator.ps1"),
  ("add",    "/Windows/Setup/Scripts/SetupComplete.cmd", fb + r"\SetupComplete.cmd"),
  ("add",    "/ProgramData/Microsoft/Windows/Start Menu/Programs/Startup/FirstBootLauncher.cmd", fb + r"\FirstBootLauncher.cmd"),
  # 淘汰旧的鱼之水心 DX 修复工具(331MB, 无授权码不可静默)
  ("delete", "/FirstBoot/DxVc", None),
  # 新方案: VC++ AIO 静默安装包 + DirectX Jun2010 微软官方离线包
  ("delete", "/FirstBoot/VcAIO", None),   # 防御性: 残留先清
  ("delete", "/FirstBoot/DxSetup", None), # 防御性
  ("add",    "/FirstBoot/VcAIO/VisualCppRedist_AIO_x86_x64.exe", fb + r"\VcAIO\VisualCppRedist_AIO_x86_x64.exe"),
  ("add",    "/FirstBoot/DxSetup", fb + r"\DxSetup"),
]

wim = ctypes.c_void_p()
rc = lib.wimlib_open_wim(wim_path, 0, ctypes.byref(wim))
print("open:", rc)
if rc != 0:
    print("err:", lib.wimlib_get_error_string(rc).decode("utf-8", "replace"))
    raise SystemExit(1)
for op, wp, src in ops:
    if op == "add" and not os.path.exists(src):
        print("SKIP add (源不存在):", src, "->", wp)
        continue
    if op == "delete":
        # WIMLIB_DELETE_FLAG_RECURSIVE=0x02 (0x01 is FORCE, NOT recursive).
        # Using 0/1 here silently fails to delete directories (rc=32) -> see MEMORY.md bug#2/#11.
        rc = lib.wimlib_delete_path(wim, 1, wp, 0x02)
        print("delete", wp, "->", rc)
    else:
        rc = lib.wimlib_add_tree(wim, 1, src, wp, 0)
        print("add", src, "->", wp, "=", rc)
    if rc != 0:
        print("  err:", lib.wimlib_get_error_string(rc).decode("utf-8", "replace"))
rc = lib.wimlib_overwrite(wim, 0, 1, None)
print("overwrite:", rc)
if rc != 0:
    print("err:", lib.wimlib_get_error_string(rc).decode("utf-8", "replace"))
lib.wimlib_free(wim)
print("done")
