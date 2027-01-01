# -*- coding: utf-8 -*-
# bake_win11: 把整套 FirstBootKit 烤入 Win11 成品 wim (全新 wim, 无需删旧)
#   含 bake10 漏掉的 DrvCe / Tubie / popup_dismiss.ps1 / manual_cleanup.cmd
import ctypes, os

lib = ctypes.CDLL(r"D:\WorkBuddy\FirPE\FirstBootKit\wimlib\libwim-15.dll")
lib.wimlib_open_wim.argtypes = [ctypes.c_wchar_p, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)]
lib.wimlib_open_wim.restype = ctypes.c_int
lib.wimlib_add_tree.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_int]
lib.wimlib_add_tree.restype = ctypes.c_int
lib.wimlib_overwrite.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint, ctypes.c_void_p]
lib.wimlib_overwrite.restype = ctypes.c_int
lib.wimlib_free.argtypes = [ctypes.c_void_p]
lib.wimlib_free.restype = None
lib.wimlib_get_error_string.argtypes = [ctypes.c_int]
lib.wimlib_get_error_string.restype = ctypes.c_char_p

wim_path = r"D:\桌面\临时\wim11out\sources\Win11专业版-自动化部署版本.wim"
fb = r"D:\WorkBuddy\FirPE\FirstBootKit"
drvce_src = r"D:\桌面\临时\驱动总裁免登录版"
tubie_src = r"D:\桌面\临时\图吧工具箱202601"

ops = [
  ("add", "/FirstBoot/FirstBootOrchestrator.ps1", fb + r"\FirstBootOrchestrator.ps1"),
  ("add", "/FirstBoot/popup_dismiss.ps1", fb + r"\popup_dismiss.ps1"),
  ("add", "/FirstBoot/manual_cleanup.cmd", fb + r"\manual_cleanup.cmd"),
  ("add", "/FirstBoot/DrvCe", drvce_src),
  ("add", "/FirstBoot/Tubie", tubie_src),
  ("add", "/FirstBoot/VcAIO/VisualCppRedist_AIO_x86_x64.exe", fb + r"\VcAIO\VisualCppRedist_AIO_x86_x64.exe"),
  ("add", "/FirstBoot/DxSetup", fb + r"\DxSetup"),
  ("add", "/Windows/Setup/Scripts/SetupComplete.cmd", fb + r"\SetupComplete.cmd"),
  ("add", "/ProgramData/Microsoft/Windows/Start Menu/Programs/Startup/FirstBootLauncher.cmd", fb + r"\FirstBootLauncher.cmd"),
]

wim = ctypes.c_void_p()
rc = lib.wimlib_open_wim(wim_path, 0, ctypes.byref(wim))
print("open:", rc)
if rc != 0:
    print("err:", lib.wimlib_get_error_string(rc).decode("utf-8", "replace"))
    raise SystemExit(1)

for op, wp, src in ops:
    if op == "add":
        if not os.path.exists(src):
            print("SKIP (源不存在):", src, "->", wp)
            continue
        rc = lib.wimlib_add_tree(wim, 1, src, wp, 0)
        print("add", wp, "=", rc, f"  <- {src}")
    if rc != 0:
        print("  err:", lib.wimlib_get_error_string(rc).decode("utf-8", "replace"))

rc = lib.wimlib_overwrite(wim, 0, 1, None)
print("overwrite:", rc)
if rc != 0:
    print("err:", lib.wimlib_get_error_string(rc).decode("utf-8", "replace"))
lib.wimlib_free(wim)
print("done")
