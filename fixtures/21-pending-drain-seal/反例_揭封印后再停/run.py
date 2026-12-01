"""反例 · 路径标签「揭封印后再停」。

拍板臂＝同票失败闭（DRAIN_SEAL_MISS）。两袋分开核：
- 同票排空袋：消费审计留痕，删封印也抹不掉；
- 静默丢缺口袋：挂起排空封印表缺口（揭/物理删/邻进程贴证）。

流：停窗挂起 → 续跑排空、徽亮 → 揭封印（置「揭」留痕）→ 核证缺口：徽灭、
核对位「排空封印空」、错码 DRAIN_SEAL_MISS 同屏 → 再停同票失败闭：拒入停窗、
态仍运行、挂起不丢、无半停；再物理删行，凭消费审计留痕仍失败闭。
另核禁臂「缺口冻宣称」不存在：闸口只抛错，绝不返回放行结构。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _引导 import 报告, 起库
from app.modules import 停止态续投 as 续投
from app.modules import 进程信号收尸
from app.modules import 挂起排空封印 as 封印

PID = "810"
夹具目录 = Path(__file__).resolve().parent


def main() -> dict:
    c = 起库()
    进程信号收尸.登记进程(c, PID, "反例_揭封印后再停", "1")
    续投.进入停止(c, PID)
    续投.停窗路由(c, PID, "SIGUSR1")
    续投.停窗路由(c, PID, "SIGUSR2")
    out = 续投.续跑(c, PID)
    assert 封印.排空徽(c, PID) == "亮"

    # 揭封印：留痕不抹行
    封印.揭封印(c, PID)
    揭后证 = 封印.核证(c, PID)
    assert 揭后证["排空徽"] == "灭"
    assert 揭后证["核对位"] == 封印.错码文案 and 揭后证["错码"] == 封印.错误码

    # 再停同票失败闭
    try:
        续投.进入停止(c, PID)
        raise AssertionError("缺口竟放行（混入禁臂：缺口冻宣称）")
    except 续投.续投异常 as e:
        assert e.错误码 == "DRAIN_SEAL_MISS"
        再停错码 = e.错误码
    态_揭 = c.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (PID,)).fetchone()["态"]
    assert 态_揭 == "运行", "失败闭回滚，不留半停"
    assert c.execute(
        "SELECT COUNT(*) n FROM stop_hold_q WHERE 进程号=? AND 状态='挂起'", (PID,)
    ).fetchone()["n"] == 0

    # 物理删行：消费审计留痕仍钉住排空史，继续失败闭
    c.execute("DELETE FROM 挂起排空封印表 WHERE 进程号=?", (PID,))
    c.commit()
    try:
        续投.进入停止(c, PID)
        raise AssertionError("物理删封印竟放行")
    except 续投.续投异常 as e:
        删行错码 = e.错误码
    审计留痕 = c.execute(
        "SELECT COUNT(*) n FROM 消费审计 WHERE 进程号=?", (PID,)
    ).fetchone()["n"]

    证据 = {
        "路径标签": "揭封印后再停",
        "收口臂": "同票失败闭",
        "进程号": PID,
        "原封印号": out["封印号"],
        "揭后徽": 揭后证["排空徽"],
        "核对位": 揭后证["核对位"],
        "错码_同屏": 揭后证["错码"],
        "再停错码": 再停错码,
        "删行再停错码": 删行错码,
        "失败闭后态": 态_揭,
        "挂起条数_不丢": 0,
        "消费审计留痕条数": 审计留痕,
        "禁臂_缺口冻宣称_不存在": not any("冻宣称" in n for n in dir(封印) + dir(续投)),
        "valid": False,
    }
    (夹具目录 / "evidence.json").write_text(
        json.dumps(证据, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    报告("反例_揭封印后再停", 证据)
    c.close()
    return 证据


if __name__ == "__main__":
    main()
