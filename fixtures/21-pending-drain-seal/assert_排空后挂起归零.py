"""assert_排空后挂起归零.py —— bf21 总断言脚本（核心比对：条数）。

运行：python3 -I fixtures/21-pending-drain-seal/assert_排空后挂起归零.py

断言矩阵（正向标签「排空后再停」／反向标签「揭封印后再停」）：
1. 排空后挂起归零：续跑对外成功后，挂起态条数必须为 0（断言脚本「排空后挂起归零」口径）；
2. 同票落封印：封印含进程号、排序纹一指纹（令号按投递时竖线串，非条数）、seal- 封印号、
   封印时、核对码，空快照可回翻排空成功瞬间；
3. 正向再停：核得着本进程封印即放行，排空徽亮；
4. 反向（拍板臂＝同票失败闭）：揭/物理删封印后再停抛 DRAIN_SEAL_MISS，态回运行、
   挂起不丢、排空徽灭、核对位「排空封印空」同屏；禁臂「缺口冻宣称」不存在；
5. 邻进程贴证：被灌方排空徽保持灭、封印号不映射邻进程；
6. 真条数：接口条数＝表行数＝可见行数，样式藏行不算清空。
"""
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _引导 import 起库
from app.modules import 停止态续投 as 续投
from app.modules import 进程信号收尸
from app.modules import 挂起排空封印 as 封印

结果 = []


def 断言(名, fn):
    try:
        fn()
        结果.append({"断言": 名, "通过": True})
    except AssertionError as e:
        结果.append({"断言": 名, "通过": False, "因": str(e), "栈": traceback.format_exc()})


def 挂起条数(c, pid):
    return c.execute(
        "SELECT COUNT(*) n FROM stop_hold_q WHERE 进程号=? AND 状态='挂起'", (pid,)
    ).fetchone()["n"]


def case_排空后挂起归零():
    c = 起库()
    进程信号收尸.登记进程(c, "910", "归零", "1")
    续投.进入停止(c, "910")
    for s in ("SIGUSR1", "SIGUSR2", "SIGTERM"):
        续投.停窗路由(c, "910", s)
    assert 挂起条数(c, "910") == 3, "停窗三条"
    holds = 续投.列挂起(c, "910")
    期望纹 = "|".join(h["令号"] for h in sorted(holds, key=lambda r: (r["入队时"], r["seq"])))
    out = 续投.续跑(c, "910")
    assert 挂起条数(c, "910") == 0, "断言脚本「排空后挂起归零」比对条数"
    assert 续投.续投视图(c, "910")["挂起条数"] == 0
    assert out["排空指纹"] == 期望纹 and out["排空指纹"] != "3", "禁用条数代替指纹"
    证 = 封印.核证(c, "910")
    assert 证["排空徽"] == "亮" and 证["封印有无"] == "有" and 证["错码"] is None
    c.close()


def case_正向排空后再停放行():
    c = 起库()
    进程信号收尸.登记进程(c, "911", "正向", "1")
    续投.进入停止(c, "911")
    续投.停窗路由(c, "911", "SIGUSR1")
    续投.续跑(c, "911")
    assert 续投.进入停止(c, "911")["态"] == "停止", "再停先读封印、核得着即放行"
    assert 封印.读封印(c, "911") is not None
    c.close()


def case_反向揭封印失败闭():
    c = 起库()
    进程信号收尸.登记进程(c, "912", "反向", "1")
    续投.进入停止(c, "912")
    续投.停窗路由(c, "912", "SIGUSR1")
    续投.续跑(c, "912")
    封印.揭封印(c, "912")
    try:
        续投.进入停止(c, "912")
        raise AssertionError("缺口竟放行（混入禁臂缺口冻宣称）")
    except 续投.续投异常 as e:
        assert e.错误码 == "DRAIN_SEAL_MISS"
    assert c.execute("SELECT 态 FROM 进程树 WHERE 进程号='912'").fetchone()["态"] == "运行"
    assert 挂起条数(c, "912") == 0, "失败闭不静默丢挂起"
    证 = 封印.核证(c, "912")
    assert 证["排空徽"] == "灭" and 证["核对位"] == "排空封印空" and 证["错码"] == "DRAIN_SEAL_MISS"
    c.close()


def case_物理删封印仍失败闭():
    c = 起库()
    进程信号收尸.登记进程(c, "913", "删行", "1")
    续投.进入停止(c, "913")
    续投.停窗路由(c, "913", "SIGUSR1")
    续投.续跑(c, "913")
    c.execute("DELETE FROM 挂起排空封印表 WHERE 进程号='913'")
    c.commit()
    try:
        续投.进入停止(c, "913")
        raise AssertionError("物理删封印竟放行")
    except 续投.续投异常 as e:
        assert e.错误码 == "DRAIN_SEAL_MISS"
    c.close()


def case_邻进程贴证甲徽灭():
    ca = 起库()
    进程信号收尸.登记进程(ca, "914", "甲", "1")
    进程信号收尸.登记进程(ca, "915", "乙", "1")
    for pid, sig in (("914", "SIGUSR1"), ("915", "SIGUSR2")):
        续投.进入停止(ca, pid)
        续投.停窗路由(ca, pid, sig)
        续投.续跑(ca, pid)
    乙 = ca.execute("SELECT 排空指纹,载荷 FROM 挂起排空封印表 WHERE 进程号='915'").fetchone()
    ca.execute("UPDATE 挂起排空封印表 SET 排空指纹=?, 载荷=? WHERE 进程号='914'", (乙["排空指纹"], 乙["载荷"]))
    ca.commit()
    甲证 = 封印.核证(ca, "914")
    assert 甲证["排空徽"] == "灭" and 甲证["错码"] == "DRAIN_SEAL_MISS", "邻进程贴证甲徽保持灭"
    assert 封印.核证(ca, "915")["排空徽"] == "亮", "乙不受牵连"
    ca.close()


def case_接口真条数三值恒等():
    c = 起库()
    进程信号收尸.登记进程(c, "916", "真条数", "1")
    续投.进入停止(c, "916")
    for s in ("SIGUSR1", "SIGUSR2"):
        续投.停窗路由(c, "916", s)
    v = 续投.续投视图(c, "916")
    assert v["接口条数"] == v["表行数"] == v["可见行数"] == 2, "藏行不算清空，接口报真条数"
    c.close()


def main() -> int:
    断言("排空后挂起归零（比对条数）", case_排空后挂起归零)
    断言("正向：排空后再停读得着封印放行", case_正向排空后再停放行)
    断言("反向：揭封印后再停同票失败闭", case_反向揭封印失败闭)
    断言("反向：物理删封印凭审计留痕仍失败闭", case_物理删封印仍失败闭)
    断言("邻进程贴证：甲排空徽保持灭、号不映射", case_邻进程贴证甲徽灭)
    断言("接口真条数三值恒等（藏行不算清空）", case_接口真条数三值恒等)
    import json

    print(json.dumps(结果, ensure_ascii=False, indent=2))
    失败 = [r for r in 结果 if not r["通过"]]
    print(f"\n{len(结果) - len(失败)}/{len(结果)} 通过")
    return 1 if 失败 else 0


if __name__ == "__main__":
    sys.exit(main())
