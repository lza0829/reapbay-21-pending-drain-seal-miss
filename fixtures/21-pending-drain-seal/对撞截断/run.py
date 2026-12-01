"""对撞截断 · 再停与再投同窗（双线程，单线程假装并发直接废）。

两线程各持独立连接、busy_timeout=0 在屏障处同时起跑：
- 再停臂：进入停止；再投臂：挂起投递。
不变量：再投永远不得胜出（运行态无凭证 / 再停先成则凭证核销 / 抢锁 database is locked），
败方一律 RESUME_DROP 失败闭；挂起表退回排空后水位（0 挂起、无半行），封印在册自洽。
"""
import json
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _引导 import 报告, 起库
from app.db import 连接
from app.modules import 停止态续投 as 续投
from app.modules import 进程信号收尸
from app.modules import 挂起排空封印 as 封印

PID = "820"
夹具目录 = Path(__file__).resolve().parent


def 抢锁连接():
    c = 连接()
    c.execute("PRAGMA busy_timeout = 0")
    return c


def main() -> dict:
    c = 起库()
    进程信号收尸.登记进程(c, PID, "对撞截断", "1")
    续投.进入停止(c, PID)
    续投.停窗路由(c, PID, "SIGUSR1")
    续投.停窗路由(c, PID, "SIGUSR2")
    续投.续跑(c, PID)  # 排空成功、封印在册
    c.close()

    结果, 线号 = {}, []
    屏障 = threading.Barrier(2)

    def 再停臂():
        cc = 抢锁连接()
        线号.append(threading.get_ident())
        屏障.wait()
        try:
            续投.进入停止(cc, PID)
            结果["再停"] = "ok"
        except Exception as e:  # noqa: BLE001
            结果["再停"] = getattr(e, "错误码", str(e))
        finally:
            cc.close()

    def 再投臂():
        cc = 抢锁连接()
        线号.append(threading.get_ident())
        屏障.wait()
        try:
            续投.挂起投递(cc, PID, "SIGUSR1")
            结果["再投"] = "ok"
        except Exception as e:  # noqa: BLE001
            结果["再投"] = getattr(e, "错误码", str(e))
        finally:
            cc.close()

    t1, t2 = threading.Thread(target=再停臂), threading.Thread(target=再投臂)
    t1.start(); t2.start(); t1.join(); t2.join()

    assert len(set(线号)) == 2, "必须双线程实证"
    assert 结果["再投"] != "ok", "再投在对撞中不得胜出"
    assert 结果["再投"] == "RESUME_DROP"

    db = 连接()
    挂起 = db.execute(
        "SELECT COUNT(*) n FROM stop_hold_q WHERE 进程号=? AND 状态='挂起'", (PID,)
    ).fetchone()["n"]
    态 = db.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (PID,)).fetchone()["态"]
    证 = 封印.核证(db, PID)
    db.close()

    证据 = {
        "场景": "对撞再停与再投同窗",
        "双线程": len(set(线号)) == 2,
        "进程号": PID,
        "再停结局": 结果["再停"],
        "再投结局": 结果["再投"],
        "败方挂起表退回排空后": 挂起 == 0,
        "挂起条数": 挂起,
        "最终态": 态,
        "封印有无": 证["封印有无"],
        "排空徽": 证["排空徽"],
        "valid": 挂起 == 0 and 证["封印有无"] == "有",
    }
    (夹具目录 / "evidence.json").write_text(
        json.dumps(证据, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    报告("对撞截断", 证据)
    assert 证据["valid"]
    return 证据


if __name__ == "__main__":
    main()
