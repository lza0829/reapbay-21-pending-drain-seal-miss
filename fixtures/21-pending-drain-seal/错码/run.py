"""错码 · 错码排空封印空：封印健康时错码为空，缺口时同屏亮 DRAIN_SEAL_MISS。

另钉：
- 封印号禁映射邻进程：邻进程贴证时被灌方徽保持灭、错码亮；
- 接口报真条数：藏行（样式层概念，后端不实现隐藏）不算清空，接口条数=表真实行数；
- 停态页挂起表可见行与接口条数不一致亮错码（本夹具以 接口条数/表行数/可见行数 三值
  恒等表达同源，前端不得用藏行制造不一致）。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _引导 import 报告, 起库
from app.modules import 停止态续投 as 续投
from app.modules import 进程信号收尸
from app.modules import 挂起排空封印 as 封印

夹具目录 = Path(__file__).resolve().parent


def main() -> dict:
    c = 起库()
    # 甲、乙各自停窗排空
    for pid, sig in (("830", "SIGUSR1"), ("831", "SIGUSR2")):
        进程信号收尸.登记进程(c, pid, "错码案例", "1")
        续投.进入停止(c, pid)
        续投.停窗路由(c, pid, sig)
        续投.续跑(c, pid)

    健康 = 封印.核证(c, "830")
    assert 健康["错码"] is None and 健康["核对位"] == "在"

    # 缺口：揭甲封印
    封印.揭封印(c, "830")
    缺口 = 封印.核证(c, "830")
    assert 缺口["错码"] == "DRAIN_SEAL_MISS" and 缺口["核对位"] == "排空封印空"

    # 邻进程贴证：把乙的载荷贴到甲名下
    乙载荷 = c.execute(
        "SELECT 载荷, 排空指纹 FROM 挂起排空封印表 WHERE 进程号='831' AND 状态='封印'"
    ).fetchone()
    c.execute(
        "UPDATE 挂起排空封印表 SET 状态='封印', 排空指纹=?, 载荷=? WHERE 进程号='830'",
        (乙载荷["排空指纹"], 乙载荷["载荷"]),
    )
    c.commit()
    贴证 = 封印.核证(c, "830")
    assert 贴证["排空徽"] == "灭" and 贴证["错码"] == "DRAIN_SEAL_MISS"
    # 乙不受牵连，封印号不映射
    assert 封印.核证(c, "831")["排空徽"] == "亮"
    assert 贴证["封印号"] is None

    # 接口真条数：另起一进程停窗挂三条，三值恒等
    进程信号收尸.登记进程(c, "832", "真条数", "1")
    续投.进入停止(c, "832")
    for s in ("SIGUSR1", "SIGUSR2", "SIGTERM"):
        续投.停窗路由(c, "832", s)
    视图 = 续投.续投视图(c, "832")
    assert 视图["接口条数"] == 视图["表行数"] == 视图["可见行数"] == 3

    现场 = 封印.查现场(c)
    证据 = {
        "健康错码为空": 健康["错码"] is None,
        "缺口错码": 缺口["错码"],
        "缺口核对位": 缺口["核对位"],
        "邻进程贴证_甲徽": 贴证["排空徽"],
        "邻进程贴证_甲错码": 贴证["错码"],
        "邻进程_乙徽保持": 封印.核证(c, "831")["排空徽"],
        "封印号禁映射": 贴证["封印号"] is None,
        "接口真条数三值恒等": [视图["接口条数"], 视图["表行数"], 视图["可见行数"]],
        "现场缺口进程": 现场["缺口进程"],
        "valid": 缺口["错码"] == "DRAIN_SEAL_MISS" and 贴证["排空徽"] == "灭",
    }
    (夹具目录 / "evidence.json").write_text(
        json.dumps(证据, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    报告("错码", 证据)
    c.close()
    return 证据


if __name__ == "__main__":
    main()
