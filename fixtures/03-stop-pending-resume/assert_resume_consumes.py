"""assert_resume_consumes.py —— 停止态续投总断言。

运行：python3 -I fixtures/03-stop-pending-resume/assert_resume_consumes.py

不变量核对：
1. 停窗到达的可挂起信号必须留挂起证据，续跑按证据消费，消费序可复算；
2. 停窗宣称已投却无实体（信号廊挂起但无 stop_hold_q 行）→ valid=false；
3. 续跑无证静默丢掉 → RESUME_DROP，态仍停；
4. 抹队列 / 抹凭证后续跑能否交出停窗信号 —— 两条路径分开给答案；
5. SIGKILL 停窗直达不进挂起集；SIGSTOP 自身不可再挂起；
6. 半截停态整体回滚，不留半停；
7. 挂起条数归零才允许宣称续完；核证回进程号、停态、挂起条数、凭证有无、valid。
"""
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _引导 import 起库  
from app.modules import 停止态续投 as 续投  
from app.modules import 进程信号收尸  

结果 = []


def 断言(名: str, fn) -> None:
    try:
        fn()
        结果.append({"断言": 名, "通过": True})
    except AssertionError as e:
        结果.append({"断言": 名, "通过": False, "因": str(e), "栈": traceback.format_exc()})


def 登记停窗(c, pid, 信号序列):
    进程信号收尸.登记进程(c, pid, "case", "1")
    停 = 续投.进入停止(c, pid)
    for s in 信号序列:
        续投.停窗路由(c, pid, s)
    return 停


def case_正常双写续跑():
    c = 起库()
    停 = 登记停窗(c, "601", ["SIGUSR1", "SIGUSR2"])
    v = 续投.续投视图(c, "601")
    assert v["进程号"] == "601" and v["停态"] is True
    assert v["挂起条数"] == 2 and v["凭证灯"] == "亮" and v["valid"] is True
    holds = 续投.列挂起(c, "601")
    voucher = 续投.凭证视图(c, 停["凭证号"])
    assert [h["seq"] for h in holds] == [1, 2], "stop_hold_q 按 pid+seq 入队"
    assert [x["信号名"] for x in voucher["payload"]] == ["SIGUSR1", "SIGUSR2"]
    out = 续投.续跑(c, "601")
    assert [x["信号名"] for x in out["消费"]] == ["SIGUSR1", "SIGUSR2"], "消费序可复算"
    assert 续投.续投视图(c, "601")["挂起条数"] == 0, "归零才允许宣称续完"
    assert c.execute("SELECT 态 FROM 进程树 WHERE 进程号='601'").fetchone()["态"] == "运行"
    c.close()


def case_抹队列():
    """答案一：抹掉 stop_hold_q 后，续跑交不出停窗信号（RESUME_DROP）。"""
    c = 起库()
    登记停窗(c, "602", ["SIGUSR1"])
    c.execute("DELETE FROM stop_hold_q WHERE 进程号='602'")
    c.commit()
    
    assert 续投.校验(c, "602")["焦点行"]["valid"] is False
    try:
        续投.续跑(c, "602")
        raise AssertionError("抹队列后续跑竟成功")
    except 续投.续投异常 as e:
        assert e.错误码 == "RESUME_DROP"
    assert c.execute("SELECT 态 FROM 进程树 WHERE 进程号='602'").fetchone()["态"] == "停止"
    assert 续投.续投视图(c, "602")["挂起条数"] == 0  
    c.close()


def case_抹凭证():
    """答案二：抹掉 rsm- 凭证后，续跑同样交不出挂起集（与抹队列分开核）。"""
    c = 起库()
    登记停窗(c, "603", ["SIGUSR1", "SIGUSR2"])
    c.execute("DELETE FROM stop_voucher WHERE 进程号='603'")
    c.commit()
    assert 续投.校验(c, "603")["焦点行"]["valid"] is False
    try:
        续投.续跑(c, "603")
        raise AssertionError("抹凭证后续跑竟放出挂起集")
    except 续投.续投异常 as e:
        assert e.错误码 == "RESUME_DROP"
    
    assert 续投.续投视图(c, "603")["挂起条数"] == 2
    assert len(续投.列审计(c, "603")) == 0
    c.close()


def case_无凭证拒挂起():
    c = 起库()
    进程信号收尸.登记进程(c, "604", "case", "1")
    try:
        续投.挂起投递(c, "604", "SIGUSR1")
        raise AssertionError("无 rsm- 凭证竟允许挂起")
    except 续投.续投异常 as e:
        assert e.错误码 == "RESUME_DROP"
    assert len(续投.列挂起(c, "604")) == 0
    c.close()


def case_sigkill直达():
    c = 起库()
    登记停窗(c, "605", [])
    r = 续投.停窗路由(c, "605", "SIGKILL")
    assert r["直达"] is True
    assert 续投.续投视图(c, "605")["挂起条数"] == 0
    c.close()


def case_sigstop不可再挂起():
    c = 起库()
    登记停窗(c, "606", [])
    r = 续投.停窗路由(c, "606", "SIGSTOP")
    assert r["状态"] == "改态文案" and r["挂起"] is False
    assert 续投.续投视图(c, "606")["挂起条数"] == 0
    c.close()


def case_错凭证拒续():
    c = 起库()
    停 = 登记停窗(c, "607", ["SIGUSR1"])
    try:
        续投.续跑(c, "607", 凭证号=停["凭证号"] + "x")
        raise AssertionError("错凭证竟续跑成功")
    except 续投.续投异常 as e:
        assert e.错误码 == "RESUME_DROP"
    c.close()


def main() -> int:
    断言("正常双写续跑按序消费且归零", case_正常双写续跑)
    断言("抹队列：续跑交不出停窗信号", case_抹队列)
    断言("抹凭证：无证不放挂起集（分开核）", case_抹凭证)
    断言("无凭证拒挂起投递", case_无凭证拒挂起)
    断言("SIGKILL 停窗直达不进挂起集", case_sigkill直达)
    断言("SIGSTOP 自身不可再挂起", case_sigstop不可再挂起)
    断言("错凭证拒续跑", case_错凭证拒续)
    import json

    print(json.dumps(结果, ensure_ascii=False, indent=2))
    失败 = [r for r in 结果 if not r["通过"]]
    print(f"\n{len(结果) - len(失败)}/{len(结果)} 通过")
    return 1 if 失败 else 0


if __name__ == "__main__":
    sys.exit(main())
