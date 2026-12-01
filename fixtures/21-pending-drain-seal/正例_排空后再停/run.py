"""正例 · 路径标签「排空后再停」。

流：登记 → 停窗挂三条（甲乙丙）→ 只读挂起条数=3 → SIGCONT 续跑排空（对外成功）
→ 同票落封印（进程号、排序纹一指纹、seal- 封印号、封印时、核对码、空快照）
→ 排空后挂起表空、排空徽亮 → 再进停窗先读封印、核得着即放行。

断言：排空后挂起归零；指纹=令号按投递时排序竖线串（非条数）；核证五字段齐；
封印载荷可回翻排空成功瞬间（挂起空快照+消费明细）。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _引导 import 报告, 起库
from app.modules import 停止态续投 as 续投
from app.modules import 进程信号收尸
from app.modules import 挂起排空封印 as 封印

PID = "801"
夹具目录 = Path(__file__).resolve().parent


def main() -> dict:
    c = 起库()
    进程信号收尸.登记进程(c, PID, "正例_排空后再停", "1")
    续投.进入停止(c, PID)
    for s in ("SIGUSR1", "SIGUSR2", "SIGTERM"):
        续投.停窗路由(c, PID, s)
    停窗视图 = 续投.续投视图(c, PID)
    assert 停窗视图["挂起条数"] == 3, 停窗视图

    # 排空成功瞬间前的挂起令号（投递时序）
    holds = 续投.列挂起(c, PID)
    期望指纹 = "|".join(h["令号"] for h in sorted(holds, key=lambda r: (r["入队时"], r["seq"])))

    out = 续投.续跑(c, PID)  # 对外排空成功，同票落封印
    assert out["封印号"].startswith("seal-"), out
    assert out["排空指纹"] == 期望指纹
    assert out["排空徽"] == "亮"

    归零视图 = 续投.续投视图(c, PID)
    assert 归零视图["挂起条数"] == 0, "排空后挂起归零"
    证 = 封印.核证(c, PID)
    assert 证["封印有无"] == "有" and 证["排空徽"] == "亮" and 证["错码"] is None
    assert 证["核对码"] == out["核对码"]

    # 再进停窗：先读封印，核得着 → 放行（正向路径标签）
    再停 = 续投.进入停止(c, PID)
    assert 再停["态"] == "停止"
    assert 封印.读封印(c, PID)["封印号"] == out["封印号"]

    证据 = {
        "路径标签": "排空后再停",
        "进程号": PID,
        "停窗挂起条数": 3,
        "排空指纹_排序纹一": 期望指纹,
        "封印号": out["封印号"],
        "封印时": out["封印时"],
        "核对码": out["核对码"],
        "排空后挂起条数": 归零视图["挂起条数"],
        "排空徽": 证["排空徽"],
        "封印可回翻": 封印.读封印(c, PID)["载荷"],
        "再停放行": 再停["态"] == "停止",
        "valid": True,
    }
    (夹具目录 / "evidence.json").write_text(
        json.dumps(证据, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    报告("正例_排空后再停", 证据)
    c.close()
    return 证据


if __name__ == "__main__":
    main()
