"""stop_then_fire.py —— 停后连投。

流：登记 → SIGSTOP 进停止态（签发 rsm- 凭证）→ 停窗连投 SIGUSR1、SIGUSR2
→ 只读口读挂起条数/凭证灯 → 凭证载荷展开 → 续跑按序消费 → 挂起条数归零。
另取双臂证据快照写入 hold_q_rows/ 与 stop_voucher_blob/。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _引导 import 报告, 起库  
from app.modules import 停止态续投 as 续投
from app.modules import 进程信号收尸

夹具目录 = Path(__file__).resolve().parent
PID = "301"


def main() -> dict:
    c = 起库()
    进程信号收尸.登记进程(c, PID, "stop_then_fire", "1")
    停 = 续投.进入停止(c, PID)
    assert 停["凭证号"].startswith("rsm-"), "凭证必须以 rsm- 前缀签发"
    凭证号 = 停["凭证号"]

    
    续投.停窗路由(c, PID, "SIGUSR1")
    续投.停窗路由(c, PID, "SIGUSR2")

    
    只读 = 续投.续投视图(c, PID)
    assert 只读["挂起条数"] == 2, 只读
    assert 只读["凭证灯"] == "亮", 只读

    
    hold_rows = 续投.列挂起(c, PID)
    (夹具目录 / "hold_q_rows").mkdir(exist_ok=True)
    (夹具目录 / "hold_q_rows" / f"{PID}.json").write_text(
        json.dumps(hold_rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    
    voucher = 续投.凭证视图(c, 凭证号)
    (夹具目录 / "stop_voucher_blob").mkdir(exist_ok=True)
    (夹具目录 / "stop_voucher_blob" / f"{凭证号}.json").write_text(
        json.dumps(voucher, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    
    out = 续投.续跑(c, PID)
    assert out["续完"] is True
    assert [x["信号名"] for x in out["消费"]] == ["SIGUSR1", "SIGUSR2"], out["消费"]
    归零 = 续投.续投视图(c, PID)
    assert 归零["挂起条数"] == 0, "挂起条数归零才允许宣称续完"
    审计 = 续投.列审计(c, PID)
    c.close()

    数据 = {
        "进程号": PID,
        "停态": 停["态"],
        "凭证号": 凭证号,
        "续跑前只读": 只读,
        "消费序": [{"消费序": a["消费序"], "信号名": a["信号名"], "seq": a["seq"]} for a in 审计],
        "挂起条数_续后": 归零["挂起条数"],
        "valid": True,
        "证据": {
            "hold_q_rows": "hold_q_rows/%s.json" % PID,
            "stop_voucher_blob": "stop_voucher_blob/%s.json" % 凭证号,
        },
    }
    报告("stop_then_fire", 数据)
    return 数据


if __name__ == "__main__":
    main()
