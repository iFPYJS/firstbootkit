# -*- coding: utf-8 -*-
# set_meta_win11: Win11 镜像改名 (v7 终版, XML 直写版)
#   NAME=官方名(Windows 11 Pro), DISPLAYNAME=品牌名(WIN11 25H2专业版-自动化部署by风平雨静时)
#   逻辑与 set_meta5.py 完全一致, 仅 official/brand/wim_path 不同
import os
import subprocess
import re

wimlib_imagex = r"D:\WorkBuddy\FirPE\FirstBootKit\wimlib\wimlib-imagex.exe"
wim_path = r"D:\桌面\临时\wim11out\sources\Win11专业版-自动化部署版本.wim"
official = "Windows 11 Pro"
brand = "WIN11 25H2专业版-自动化部署by风平雨静时"


def run(args, **kw):
    cmd = [wimlib_imagex] + args
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print(f"CMD FAIL: {' '.join(cmd[:4])}...")
        print(f"  stdout: {r.stdout[:300]}")
        print(f"  stderr: {r.stderr[:300]}")
        raise RuntimeError(f"wimlib-imagex exit {r.returncode}")
    return r


def write_metadata():
    run([
        "info", wim_path, "1",
        official,
        brand,
        "--image-property", f"DISPLAYNAME={brand}",
        "--image-property", f"DISPLAYDESCRIPTION={brand}",
        "--nocheck",
    ])


def verify_via_xml():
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
    print(f"=== set_meta_win11 v7 ===")
    print(f"目标: NAME={official!r}, DISPLAYNAME={brand!r}")
    write_metadata()
    print("已写入, 开始 XML 验证...")
    fields = verify_via_xml()
    print("XML 实际字段（抽自 wim 末尾, 与 EasyRC 同源）:")
    ok = True
    for tag, expected in [("NAME", official), ("DISPLAYNAME", brand)]:
        actual = fields[tag]
        flag = "✅" if actual == expected else "❌"
        if actual != expected:
            ok = False
        print(f"  <{tag}> = {actual!r}  期望={expected!r}  {flag}")
    for tag in ["DESCRIPTION", "DISPLAYDESCRIPTION"]:
        print(f"  <{tag}> = {fields[tag]!r}  (EasyRC 不显示)")
    if ok:
        print("✅ 全部正确!重启 EasyRC 应看到: Windows 11 Pro [品牌名][xx GB,x64]")
    else:
        print("❌ 字段不匹配,请检查")


if __name__ == "__main__":
    main()
