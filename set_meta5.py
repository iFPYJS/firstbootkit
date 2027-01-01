# -*- coding: utf-8 -*-
# set_meta5: 镜像改名（v7 终版，XML 直写版）
# ────────────────────────────────────────────────────────────
# **关键认知（用户 15:43 截图实证）**:
#   EasyRC 显示格式 = `NAME [DISPLAYNAME] [大小,架构]` —— 注意是 DISPLAYNAME 不是 DESCRIPTION
#   示例: `1:Windows 10 Pro [Windows 10 Pro][11.62 GB,x64]`
#     ↑ 主标签    ↑ 方括号        ↑ 自动追加(image size/arch)
#   DESCRIPTION / DISPLAYDESCRIPTION 都被忽略不显示
#
# **用户期望**: `Windows 10 Pro [WIN10 22H2专业版-自动化部署by风平雨静时]`
#   → NAME = 官方名(主标签), DISPLAYNAME = 品牌名(方括号)
#
# **关键技术坑（前 5 版踩过的）**:
#   wimlib 的 set_image_property(CTypes 调用) 写到的是**内部缓存**, XML 字段没改
#   必须用 `wimlib-imagex info <wim> 1 "NAME" "DESC" --image-property DISPLAYNAME=xxx --image-property DISPLAYDESCRIPTION=yyy --nocheck` 才能真正写 XML
#   验证方式: `wimlib-imagex info <wim> 1 --extract-xml FILE` → utf-16 读 + regex 提取 4 字段
#   (exe info 字段显示不可信, wimlib 自检也可能没同步)
#
# **历史废弃版本**:
#   - set_meta4.py: NAME=品牌名 → 显示 "品牌 [品牌]" 让用户误以为有"两个"
#   - set_meta5 v1-v5 (CTypes): 写到内部缓存, XML 没改 → EasyRC 还是看到旧 XML
#   - set_meta5 v6 (命令行但 DISPLAYNAME 错配官方名): 显示 "Windows 10 Pro [Windows 10 Pro]"
#   ✅ v7 是当前正确版本
#
# **DISM 等价命令**(需要管理员):
#   dism /Set-WimInfo /WimFile:"..." /Index:1 /Name:"Windows 10 Pro" /Description:"..."
#   ⚠️ DISM 命令行**不支持改 DISPLAYNAME/DISPLAYDESCRIPTION**, 想精细控制必须用 wimlib
import os
import subprocess
import re

wimlib_imagex = r"D:\WorkBuddy\FirPE\FirstBootKit\wimlib\wimlib-imagex.exe"
wim_path = r"D:\桌面\临时\wimout\sources\Win10专业版-自动化部署版本.wim"
official = "Windows 10 Pro"
brand = "WIN10 22H2专业版-自动化部署by风平雨静时"


def run(args, **kw):
    """调用 wimlib-imagex, 抛错时显示中文路径 + stdout/stderr"""
    cmd = [wimlib_imagex] + args
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print(f"CMD FAIL: {' '.join(cmd[:4])}...")
        print(f"  stdout: {r.stdout[:300]}")
        print(f"  stderr: {r.stderr[:300]}")
        raise RuntimeError(f"wimlib-imagex exit {r.returncode}")
    return r


def write_metadata():
    """v7 终版: NAME=官方名, DISPLAYNAME=品牌名, DESCRIPTION/DISPLAYDESCRIPTION=不可见则随他"""
    # positional: NAME DESCRIPTION
    # --image-property 可多次, 每次一个键值对
    run([
        "info", wim_path, "1",
        official,         # NAME → 主标签(显示)
        brand,            # DESCRIPTION → 不显示但占位
        "--image-property", f"DISPLAYNAME={brand}",                 # 方括号(显示)
        "--image-property", f"DISPLAYDESCRIPTION={brand}",          # 不显示但占位
        "--nocheck",
    ])


def verify_via_xml():
    """抽 XML 用 utf-16 读 + regex 提取 → 这是金标准(跟 EasyRC 走同一套)"""
    tmp_xml = r"D:\WorkBuddy\FirPE\FirstBootKit\_verify_xml.tmp"
    run(["info", wim_path, "1", "--extract-xml", tmp_xml, "--nocheck"])
    try:
        xml = open(tmp_xml, "rb").read().decode("utf-16")
        result = {}
        for tag in ["NAME", "DESCRIPTION", "DISPLAYNAME", "DISPLAYDESCRIPTION"]:
            m = re.search(rf"<{tag}>(.*?)</{tag}>", xml)
            result[tag] = m.group(1) if m else None
        return result
    finally:
        try: os.remove(tmp_xml)
        except OSError: pass


def main():
    print(f"=== set_meta5 v7 (官方名前+品牌名方括号) ===")
    print(f"目标: NAME={official!r}, DISPLAYNAME={brand!r}")
    print()
    write_metadata()
    print("已写入, 开始 XML 验证...")
    print()
    fields = verify_via_xml()
    print("XML 实际字段（抽自 wim 末尾, 与 EasyRC 同源）:")
    ok = True
    for tag, expected in [
        ("NAME", official),
        ("DISPLAYNAME", brand),
    ]:
        actual = fields[tag]
        flag = "✅" if actual == expected else "❌"
        if actual != expected:
            ok = False
        print(f"  <{tag}> = {actual!r}  期望={expected!r}  {flag}")
    for tag in ["DESCRIPTION", "DISPLAYDESCRIPTION"]:
        print(f"  <{tag}> = {fields[tag]!r}  (EasyRC 不显示)")
    print()
    if ok:
        print("✅ 全部正确!重启 EasyRC 应看到: Windows 10 Pro [品牌名][11.62 GB,x64]")
    else:
        print("❌ 字段不匹配,请检查 wim 写权限或重试")


if __name__ == "__main__":
    main()
