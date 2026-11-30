"""kill_passthru/ —— 对照臂：SIGKILL 停窗直达，不进挂起集。

停止态期间投 SIGKILL：不可挂起，信号廊直接落「已投递」，
stop_hold_q 与凭证 payload_json 都不得出现该令号。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _引导 import 报告, 起库  
from app.modules import 停止态续投 as 续投  
from app.modules import 进程信号收尸  

PID = "501"


def main() -> dict:
    c = 起库()
    进程信号收尸.登记进程(c, PID, "kill_passthru", "1")
    停 = 续投.进入停止(c, PID)
    r = 续投.停窗路由(c, PID, "SIGKILL")

    holds = 续投.列挂起(c, PID)
    voucher = 续投.凭证视图(c, 停["凭证号"])
    kill_rows = c.execute(
        "SELECT 状态 FROM 信号廊 WHERE 目标进程号=? AND 信号名='SIGKILL'", (PID,)
    ).fetchall()
    c.close()

    证据 = {
        "进程号": PID,
        "直达": r.get("直达") is True,
        "SIGKILL信号廊状态": [x["状态"] for x in kill_rows],
        "挂起条数": len(holds),
        "凭证payload条数": len(voucher["payload"]),
        "不进挂起集": (
            r.get("直达") is True
            and len(holds) == 0
            and len(voucher["payload"]) == 0
            and all(x["状态"] == "已投递" for x in kill_rows)
        ),
    }
    out = Path(__file__).resolve().parent / "evidence.json"
    out.write_text(json.dumps(证据, ensure_ascii=False, indent=2), encoding="utf-8")
    报告("kill_passthru", 证据)
    assert 证据["不进挂起集"], "SIGKILL 被错误挂起"
    return 证据


if __name__ == "__main__":
    main()
