# -*- coding: utf-8 -*-
# =============================================================================
# 便携版 —— 干跑(预演)安全实证 (verify_dryrun.py)
# -----------------------------------------------------------------------------
# 用真实成品 WIM 验证：干跑模式下调用 rebake / full_bake 后，
#   ① WIM 的 mtime / 体积 / 前 4MB 抽样 SHA 完全不变
#   ② 写盘入口确实被替换为「只打印」的包装
# 用法: 设好 FBK_HOME 后  "D:\py313tk\python.exe" -u verify_dryrun.py
# =============================================================================
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import portable_common as PC  # noqa: E402

OK, FAIL = [], []


def chk(name, cond, extra=""):
    (OK if cond else FAIL).append(name)
    print("  [%s] %s%s" % ("OK" if cond else "!!", name, ("  " + extra) if extra else ""))


def stamp(p):
    if not os.path.isfile(p):
        return None
    st = os.stat(p)
    with open(p, "rb") as f:
        head = hashlib.sha256(f.read(4 << 20)).hexdigest()[:16]
    return (st.st_size, int(st.st_mtime), head)


def main():
    assets = os.environ.get("FBK_HOME")
    if not assets or not os.path.isdir(assets):
        print("[FAIL] 未设置有效的 FBK_HOME")
        return 2
    print("资产目录:", assets)
    logs = []
    bake = PC.prepare_bake_module(assets, log=logs.append)

    w10, w11 = bake.WIN10_WIM, bake.WIN11_WIM
    before = {w10: stamp(w10), w11: stamp(w11)}
    for p, s in before.items():
        print("  目标 WIM: %s -> size=%s mtime=%s" % (os.path.basename(p), s[0], s[1]))

    print("== 1) 开干跑，跑 rebake(both) ==")
    saved = PC.enable_dry_run(bake, log=logs.append)
    r = bake.rebake("both")
    chk("rebake 返回 True（被拦截）", r is True)
    chk("日志含「将调用 rebake」", any("将调用 rebake" in x for x in logs))
    # 顶层入口已被拦截 → 其内部（如 write_step_text）不应被真正执行
    chk("未深入执行下层入口（顶层已拦下）",
        not any("将调用 write_step_text" in x for x in logs))

    print("== 2) 开干跑，跑 full_bake（源不存在也应被拦截而不是去建目录）==")
    logs.clear()
    r2 = bake.full_bake("Z:/__no_such__.iso", "win10", tools={"DrvCe": True}, opts={},
                        message="", step_text={})
    chk("full_bake 返回 True（被拦截）", r2 is True)
    chk("日志含「将调用 full_bake」", any("将调用 full_bake" in x for x in logs))

    print("== 3) 关干跑，接口应恢复为原函数 ==")
    PC.disable_dry_run(bake, saved)
    chk("full_bake 名字恢复", bake.full_bake.__name__ == "full_bake")
    chk("rebake 名字恢复", bake.rebake.__name__ == "rebake")

    print("== 4) 关键：目标 WIM 必须一字节未动 ==")
    after = {w10: stamp(w10), w11: stamp(w11)}
    for p in (w10, w11):
        chk("%s 未变" % os.path.basename(p), before[p] == after[p],
            "%s -> %s" % (before[p], after[p]))
    tmp = os.path.join(bake.FB, "_vtmp_rebake")
    chk("未残留 _vtmp_rebake 临时目录", not os.path.isdir(tmp), tmp)

    print()
    print("=" * 60)
    print("PASS %d / FAIL %d" % (len(OK), len(FAIL)))
    for f in FAIL:
        print("  FAIL:", f)
    print("=" * 60)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
