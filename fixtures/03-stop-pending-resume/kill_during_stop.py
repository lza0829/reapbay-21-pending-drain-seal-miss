"""kill_during_stop.py —— 半截停态。

宿主（子进程）在停态提交中途被杀（SIGKILL）。BEGIN IMMEDIATE 同票事务未 COMMIT，
重开库后水位必须退回停前：进程仍「运行」、无 rsm- 凭证、无挂起队列行、无改态文案。

子模式：起库 → 登记 → 开停态事务（不提交）→ 通知父进程 → 等待被杀。
父模式：拉起子 → 收到就绪 → SIGKILL → 重开库核对水位。
"""
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _引导 import 报告, 起库, 仓库根  

PID = "401"
就绪标记 = "HALF_STOP_READY"


def 子模式() -> None:
    from app.db import 连接
    from app.modules import 进程信号收尸

    c = 起库()
    进程信号收尸.登记进程(c, PID, "kill_during_stop", "1")
    c.commit()
    
    c.execute("BEGIN IMMEDIATE")
    ts = 进程信号收尸.现在()
    c.execute("UPDATE 进程树 SET 态='停止', 更新时=? WHERE 进程号=?", (ts, PID))
    c.execute(
        "INSERT INTO stop_voucher(凭证号,进程号,签发时,状态,payload_json) "
        "VALUES('rsm-halfstop','" + PID + "',?,'在用','[]')",
        (ts,),
    )
    print(就绪标记, flush=True)
    
    while True:
        time.sleep(0.2)


def main() -> dict:
    env = dict(os.environ)
    child = subprocess.Popen(
        [sys.executable, "-I", str(Path(__file__).resolve()), "--child"],
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    )
    line = child.stdout.readline().strip()
    assert line == 就绪标记, f"子进程未就绪：{line!r}"
    
    os.kill(child.pid, signal.SIGKILL)
    rc = child.wait()
    assert rc < 0, "子进程应被信号杀死"

    
    from app.db import 连接

    db = 连接()
    p = db.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (PID,)).fetchone()
    凭证数 = db.execute(
        "SELECT COUNT(*) n FROM stop_voucher WHERE 进程号=?", (PID,)
    ).fetchone()["n"]
    挂起数 = db.execute(
        "SELECT COUNT(*) n FROM stop_hold_q WHERE 进程号=?", (PID,)
    ).fetchone()["n"]
    文案数 = db.execute(
        "SELECT COUNT(*) n FROM 信号廊 WHERE 目标进程号=?", (PID,)
    ).fetchone()["n"]
    db.close()

    证据 = {
        "子进程退出码": rc,
        "进程号": PID,
        "态": p["态"] if p else None,
        "凭证条数": 凭证数,
        "挂起条数": 挂起数,
        "信号廊条数": 文案数,
        "水位退回停前": (
            p is not None and p["态"] == "运行" and 凭证数 == 0
            and 挂起数 == 0 and 文案数 == 0
        ),
    }
    out = Path(__file__).resolve().parent / "kill_during_stop.evidence.json"
    out.write_text(json.dumps(证据, ensure_ascii=False, indent=2), encoding="utf-8")
    报告("kill_during_stop", 证据)
    assert 证据["水位退回停前"], "半截停态未回滚，留下半停"
    return 证据


if __name__ == "__main__":
    if "--child" in sys.argv:
        子模式()
    else:
        main()
