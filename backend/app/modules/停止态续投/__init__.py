"""停止态续投 —— 口径：混写队列表与凭证即双写；排空同票落封印、再停先读封印。

两臂（必须分别可核，抹掉任意一臂续跑都交不出停窗信号）：
1. 挂起队列表落行臂（表 ``stop_hold_q``）：停窗投递只写入挂起队列表（同票写信号廊
   挂起行），续跑同票出队并写消费审计；缺队列行不得声称已投递。
2. 停态凭证载荷封印臂（表 ``stop_voucher``，凭证号前缀 ``rsm-``）：进入停止即签发
   凭证并把停窗信号封进 ``payload_json`` 快照；续跑必须持凭证消费，无凭证禁止放出
   挂起集。

排空封印（模块 ``挂起排空封印``，拍板臂＝同票失败闭 ``DRAIN_SEAL_MISS``）：
- 续跑排空成功的同票事务内向 ``挂起排空封印表`` 落唯一封印（进程号、排序纹一指纹、
  seal- 封印号、封印时、核对码、空快照）；
- 其后再进停窗（进入停止）或停态再投（挂起投递）必须先读本进程有效封印；曾排空却
  无有效封印（揭/删/邻进程贴证）一律 ``DRAIN_SEAL_MISS`` 失败闭，拒入停窗、回滚、
  挂起不丢、排空徽灭；缺口冻宣称臂禁止混写。

硬约束：
- 停续动作与挂起证据同票（单 BEGIN IMMEDIATE 事务，半截失败闭、整体回滚）；
- 停窗投递与续跑抢锁失败闭（sqlite 锁错一律转 RESUME_DROP）；
- 停态切换没写完不得留下半停；
- SIGKILL 不可挂起，停窗直达，不进挂起集；
- SIGSTOP 自身不可再挂起；改态文案不算挂起完成；
- 挂起条数归零才允许宣称续完。
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from app.modules import 挂起排空封印 as 封印

__all__ = [
    "口径名",
    "凭证前缀",
    "错误码",
    "续投异常",
    "初始化",
    "事务",
    "现在",
    "进入停止",
    "停窗路由",
    "挂起投递",
    "续跑",
    "续投视图",
    "凭证视图",
    "列挂起",
    "列审计",
    "校验",
]

口径名 = "混写队列表与凭证即双写"
凭证前缀 = "rsm-"
错误码 = "RESUME_DROP"


class 续投异常(Exception):
    """停止态续投闸门的一切失败都失败闭，默认带 RESUME_DROP 错误码。"""

    def __init__(self, info: str, 错误码: str = 错误码):
        super().__init__(info)
        self.错误码 = 错误码


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 初始化(c: sqlite3.Connection) -> None:
    
    c.execute(
        "CREATE TABLE IF NOT EXISTS stop_hold_q ("
        "编号 INTEGER PRIMARY KEY AUTOINCREMENT, "
        "进程号 TEXT NOT NULL, "
        "seq INTEGER NOT NULL, "
        "令号 TEXT NOT NULL, "
        "信号名 TEXT NOT NULL, "
        "入队时 TEXT NOT NULL, "
        "状态 TEXT NOT NULL DEFAULT '挂起', "
        "凭证号 TEXT NOT NULL, "
        "UNIQUE(进程号, seq))"
    )
    
    c.execute(
        "CREATE TABLE IF NOT EXISTS stop_voucher ("
        "凭证号 TEXT PRIMARY KEY, "
        "进程号 TEXT NOT NULL, "
        "签发时 TEXT NOT NULL, "
        "状态 TEXT NOT NULL DEFAULT '在用', "
        "payload_json TEXT NOT NULL DEFAULT '[]')"
    )
    
    c.execute(
        "CREATE TABLE IF NOT EXISTS 消费审计 ("
        "审计号 TEXT PRIMARY KEY, "
        "进程号 TEXT NOT NULL, "
        "凭证号 TEXT NOT NULL, "
        "令号 TEXT NOT NULL, "
        "seq INTEGER NOT NULL, "
        "信号名 TEXT NOT NULL, "
        "消费序 INTEGER NOT NULL, "
        "消费时 TEXT NOT NULL)"
    )


@contextmanager
def 事务(c: sqlite3.Connection):
    """停续闸口：停续动作与挂起证据同票，抢锁/任一步失败即回滚。"""
    c.execute("BEGIN IMMEDIATE")
    try:
        yield
        c.execute("COMMIT")
    except BaseException:
        c.execute("ROLLBACK")
        raise


def _新令号() -> str:
    return "SIG-" + uuid.uuid4().hex[:10]


def _新凭证号() -> str:
    return 凭证前缀 + uuid.uuid4().hex[:12]


def _插信号廊(c: sqlite3.Connection, pid: str, 信号名: str, 状态: str, 说明: str) -> str:
    ts = 现在()
    令号 = _新令号()
    c.execute(
        "INSERT INTO 信号廊(令号,目标进程号,信号名,状态,投递时,说明) VALUES(?,?,?,?,?,?)",
        (令号, pid, 信号名, 状态, ts, 说明),
    )
    c.execute("UPDATE 进程树 SET 更新时=? WHERE 进程号=?", (ts, pid))
    return 令号


def 进入停止(c: sqlite3.Connection, pid: str) -> dict:
    """停态切换与凭证签发同票；再停先读排空封印，缺口同票失败闭，不留半停。"""
    p = c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (pid,)).fetchone()
    if p is None:
        raise 续投异常(f"进程 {pid} 不在树")
    if p["态"] in ("僵尸", "已收"):
        raise 续投异常(f"目标态={p['态']} 拒停止")
    ts = 现在()
    if p["态"] == "停止":
        with 事务(c):
            # 停态再读封印：停窗期间封印被揭/被删同样失败闭
            _读封印或闭(c, pid)
            _插信号廊(c, pid, "SIGSTOP", "改态文案", "已处停止态：SIGSTOP 自身不可再挂起")
        v = c.execute(
            "SELECT 凭证号 FROM stop_voucher WHERE 进程号=? AND 状态='在用'", (pid,)
        ).fetchone()
        return {
            "ok": True,
            "进程号": pid,
            "态": "停止",
            "凭证号": v["凭证号"] if v else None,
            "挂起条数": _挂起条数(c, pid),
            "续完": False,
        }
    凭证号 = _新凭证号()
    try:
        with 事务(c):
            # 再停闸：曾排空却缺本进程有效封印 → DRAIN_SEAL_MISS，同票回滚不留半停
            _读封印或闭(c, pid)
            c.execute(
                "UPDATE 进程树 SET 态='停止', 更新时=? WHERE 进程号=?", (ts, pid)
            )
            c.execute(
                "INSERT INTO stop_voucher(凭证号,进程号,签发时,状态,payload_json) "
                "VALUES(?,?,?,'在用','[]')",
                (凭证号, pid, ts),
            )
            
            _插信号廊(
                c, pid, "SIGSTOP", "改态文案",
                f"进入停止并签发凭证 {凭证号}（改态文案不算挂起）",
            )
    except sqlite3.Error as e:
        raise 续投异常(f"停态抢锁失败闭：{e}") from e
    return {"ok": True, "进程号": pid, "态": "停止", "凭证号": 凭证号, "挂起条数": 0, "续完": False}


def 挂起投递(c: sqlite3.Connection, pid: str, 信号名: str) -> dict:
    """臂一落 stop_hold_q 行 + 信号廊挂起行；臂二同票封印进凭证 payload_json。"""
    try:
        with 事务(c):
            # 停态再投先读封印：揭/删封印后禁止拿旧裁决冒充，失败闭、挂起不丢
            _读封印或闭(c, pid)
            v = c.execute(
                "SELECT * FROM stop_voucher WHERE 进程号=? AND 状态='在用'", (pid,)
            ).fetchone()
            if v is None:
                
                raise 续投异常("停窗无 rsm- 凭证，失败闭：禁止挂起投递")
            seq = c.execute(
                "SELECT COALESCE(MAX(seq), 0) + 1 AS s FROM stop_hold_q WHERE 进程号=?",
                (pid,),
            ).fetchone()["s"]
            令号 = _插信号廊(
                c, pid, 信号名, "挂起",
                f"停窗挂起：seq={seq} 凭证={v['凭证号']}",
            )
            ts = 现在()
            c.execute(
                "INSERT INTO stop_hold_q(进程号,seq,令号,信号名,入队时,状态,凭证号) "
                "VALUES(?,?,?,?,?,'挂起',?)",
                (pid, seq, 令号, 信号名, ts, v["凭证号"]),
            )
            payload = json.loads(v["payload_json"])
            payload.append({"seq": seq, "令号": 令号, "信号名": 信号名, "入队时": ts})
            c.execute(
                "UPDATE stop_voucher SET payload_json=? WHERE 凭证号=?",
                (json.dumps(payload, ensure_ascii=False), v["凭证号"]),
            )
    except sqlite3.Error as e:
        raise 续投异常(f"停窗投递抢锁失败闭：{e}") from e
    return {"ok": True, "令号": 令号, "状态": "挂起", "seq": seq, "凭证号": v["凭证号"]}


def 停窗路由(c: sqlite3.Connection, pid: str, 信号名: str) -> dict:
    """停止态期间信号到达的统一闸口。"""
    p = c.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (pid,)).fetchone()
    if p is None:
        raise 续投异常(f"目标 {pid} 不在树")
    if p["态"] != "停止":
        raise 续投异常(f"目标态={p['态']} 非停止态，不走停窗闸口")
    if 信号名 == "SIGKILL":

        with 事务(c):
            _读封印或闭(c, pid)
            令号 = _插信号廊(
                c, pid, 信号名, "已投递", "SIGKILL 不可挂起，停窗直达（不进挂起集）"
            )
        return {"ok": True, "令号": 令号, "状态": "已投递", "直达": True}
    if 信号名 == "SIGSTOP":

        with 事务(c):
            _读封印或闭(c, pid)
            令号 = _插信号廊(c, pid, 信号名, "改态文案", "SIGSTOP 自身不可再挂起")
        return {"ok": True, "令号": 令号, "状态": "改态文案", "挂起": False}
    if 信号名 == "SIGCONT":
        return 续跑(c, pid, 来源="SIGCONT")
    return 挂起投递(c, pid, 信号名)


def 续跑(
    c: sqlite3.Connection, pid: str, 凭证号: str | None = None, 来源: str | None = None
) -> dict:
    """持凭证同票消费：出队 + 消费审计 + 凭证核销 + 态切运行。"""
    凭证 = None
    consumed: list[dict] = []
    try:
        with 事务(c):
            p = c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (pid,)).fetchone()
            if p is None:
                raise 续投异常(f"进程 {pid} 不在树")
            if p["态"] != "停止":
                raise 续投异常(f"态={p['态']} 非停止态，拒续跑")
            凭证 = c.execute(
                "SELECT * FROM stop_voucher WHERE 进程号=? AND 状态='在用'", (pid,)
            ).fetchone()
            if 凭证 is None:
                raise 续投异常("无 rsm- 凭证，禁止放出挂起集")
            if 凭证号 and 凭证号 != 凭证["凭证号"]:
                raise 续投异常("凭证号不符，拒续跑")
            holds = c.execute(
                "SELECT * FROM stop_hold_q WHERE 进程号=? AND 状态='挂起' ORDER BY seq",
                (pid,),
            ).fetchall()
            payload = json.loads(凭证["payload_json"])
            载荷令号 = {x["令号"] for x in payload}
            队列令号 = {h["令号"] for h in holds}
            
            if 载荷令号 != 队列令号:
                raise 续投异常("凭证载荷与挂起队列表双写不符，失败闭")
            ts = 现在()
            for i, h in enumerate(holds, 1):
                c.execute(
                    "UPDATE stop_hold_q SET 状态='已消费' WHERE 编号=?", (h["编号"],)
                )
                审计号 = "AU-" + uuid.uuid4().hex[:10]
                c.execute(
                    "INSERT INTO 消费审计(审计号,进程号,凭证号,令号,seq,信号名,消费序,消费时) "
                    "VALUES(?,?,?,?,?,?,?,?)",
                    (审计号, pid, 凭证["凭证号"], h["令号"], h["seq"], h["信号名"], i, ts),
                )
                c.execute(
                    "UPDATE 信号廊 SET 状态='已消费', 说明=? WHERE 令号=?",
                    (f"续跑持凭证 {凭证['凭证号']} 消费 消费序={i}", h["令号"]),
                )
                consumed.append(
                    {"seq": h["seq"], "令号": h["令号"], "信号名": h["信号名"], "消费序": i}
                )
            c.execute(
                "UPDATE stop_voucher SET 状态='已核销' WHERE 凭证号=?",
                (凭证["凭证号"],),
            )
            c.execute(
                "UPDATE 进程树 SET 态='运行', 更新时=? WHERE 进程号=?", (ts, pid)
            )
            if 来源 == "SIGCONT":
                _插信号廊(c, pid, "SIGCONT", "改态文案", "SIGCONT 续跑放行挂起集")
            # 排空成功同票落封印——封印唯一落点，排序纹一指纹 + seal- 封印号 + 核对码
            封印明细 = [
                {
                    "seq": x["seq"],
                    "令号": x["令号"],
                    "信号名": x["信号名"],
                    "入队时": x["入队时"],
                    "消费序": next(d["消费序"] for d in consumed if d["令号"] == x["令号"]),
                }
                for x in holds
            ]
            封印行 = 封印.落封印(c, pid, [dict(h) for h in holds], 封印明细)
    except 封印.封印异常:
        raise
    except sqlite3.Error as e:
        raise 续投异常(f"续跑抢锁失败闭：{e}") from e
    余 = _挂起条数(c, pid)
    if 余 != 0:

        raise 续投异常(f"挂起条数余 {余} 未归零，不得宣称续完")
    return {
        "ok": True,
        "续完": True,
        "进程号": pid,
        "态": "运行",
        "凭证号": 凭证["凭证号"],
        "挂起条数": 0,
        "消费": consumed,
        "封印号": 封印行["封印号"],
        "排空指纹": 封印行["排空指纹"],
        "封印时": 封印行["封印时"],
        "核对码": 封印行["核对码"],
        "排空徽": 封印.排空徽(c, pid),
    }


def _挂起条数(c: sqlite3.Connection, pid: str) -> int:
    return c.execute(
        "SELECT COUNT(*) n FROM stop_hold_q WHERE 进程号=? AND 状态='挂起'", (pid,)
    ).fetchone()["n"]


def 列挂起(c: sqlite3.Connection, pid: str | None = None) -> list[dict]:
    if pid:
        rows = c.execute(
            "SELECT * FROM stop_hold_q WHERE 进程号=? ORDER BY 进程号, seq", (pid,)
        ).fetchall()
    else:
        rows = c.execute("SELECT * FROM stop_hold_q ORDER BY 进程号, seq").fetchall()
    return [dict(r) for r in rows]


def 列审计(c: sqlite3.Connection, pid: str | None = None) -> list[dict]:
    if pid:
        rows = c.execute(
            "SELECT * FROM 消费审计 WHERE 进程号=? ORDER BY 审计号, 消费序", (pid,)
        ).fetchall()
    else:
        rows = c.execute("SELECT * FROM 消费审计 ORDER BY 进程号, 消费序").fetchall()
    return [dict(r) for r in rows]


def 凭证视图(c: sqlite3.Connection, 凭证号: str) -> dict:
    v = c.execute("SELECT * FROM stop_voucher WHERE 凭证号=?", (凭证号,)).fetchone()
    if v is None:
        raise 续投异常(f"凭证 {凭证号} 不存在")
    d = dict(v)
    d["payload"] = json.loads(v["payload_json"])
    return d


def 校验(c: sqlite3.Connection, pid: str | None = None) -> dict:
    """双写互核。核证回：进程号、停态、挂起条数、凭证有无、valid。"""
    pids = [pid] if pid else [
        r["进程号"]
        for r in c.execute(
            "SELECT DISTINCT 进程号 FROM 进程树 WHERE 态='停止' "
            "UNION SELECT DISTINCT 进程号 FROM stop_hold_q "
            "UNION SELECT DISTINCT 进程号 FROM stop_voucher "
            "UNION SELECT DISTINCT 进程号 FROM 消费审计 "
            "UNION SELECT DISTINCT 进程号 FROM 挂起排空封印表"
        ).fetchall()
    ]
    焦点 = []
    all_valid = True
    for x in pids:
        p = c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (x,)).fetchone()
        holds = c.execute(
            "SELECT * FROM stop_hold_q WHERE 进程号=? AND 状态='挂起' ORDER BY seq", (x,)
        ).fetchall()
        v = c.execute(
            "SELECT * FROM stop_voucher WHERE 进程号=? AND 状态='在用'", (x,)
        ).fetchone()
        不符: list[str] = []
        停态 = p is not None and p["态"] == "停止"
        if 停态 and v is None:
            不符.append("停止态无在用 rsm- 凭证")
        if not 停态 and holds:
            不符.append("非停止态残留挂起队列行（半停）")
        
        for h in holds:
            g = c.execute(
                "SELECT 状态 FROM 信号廊 WHERE 令号=?", (h["令号"],)
            ).fetchone()
            if g is None or g["状态"] != "挂起":
                不符.append(f"队列令号 {h['令号']} 缺信号廊挂起实体")
            vh = c.execute(
                "SELECT 1 FROM stop_voucher WHERE 凭证号=?", (h["凭证号"],)
            ).fetchone()
            if vh is None:
                不符.append(f"队列令号 {h['令号']} 凭证不存在")
        
        g_holds = c.execute(
            "SELECT 令号 FROM 信号廊 WHERE 目标进程号=? AND 状态='挂起'", (x,)
        ).fetchall()
        q_ids = {h["令号"] for h in holds}
        for g in g_holds:
            if g["令号"] not in q_ids:
                不符.append(f"信号廊令号 {g['令号']} 宣称挂起却无队列行")
        
        if v is not None:
            payload = json.loads(v["payload_json"])
            if {x["令号"] for x in payload} != q_ids:
                不符.append("凭证 payload_json 与 stop_hold_q 双写不符")
        elif holds:
            不符.append("有挂起行却无 rsm- 凭证")
        ok = not 不符
        all_valid = all_valid and ok
        消费序 = [
            {"seq": r["seq"], "信号名": r["信号名"], "消费序": r["消费序"]}
            for r in c.execute(
                "SELECT seq, 信号名, 消费序 FROM 消费审计 WHERE 进程号=? ORDER BY 消费序",
                (x,),
            ).fetchall()
        ]
        证 = 封印.核证(c, x)
        # 同票排空袋与静默丢缺口袋分袋：曾排空而无有效封印 → valid=false + DRAIN_SEAL_MISS
        if 证["曾排空"] and 证["封印有无"] == "无":
            不符.append(f"{封印.错码文案}：曾排空却无有效封印（{封印.错误码}）")
        接口条数 = len(holds)
        ok = not 不符
        all_valid = all_valid and ok
        焦点.append(
            {
                "进程号": x,
                "态": p["态"] if p else "不在树",
                "停态": 停态,
                "挂起条数": 接口条数,
                "凭证号": v["凭证号"] if v else None,
                "凭证灯": "亮" if v else "灭",
                "封印号": 证["封印号"],
                "封印有无": 证["封印有无"],
                "排空指纹": 证["排空指纹"],
                "封印时": 证["封印时"],
                "排空徽": 证["排空徽"],
                "核对码": 证["核对码"],
                "核对位": 证["核对位"],
                "错码": 证["错码"],
                "接口条数": 接口条数,
                "表行数": 接口条数,
                "可见行数": 接口条数,
                "valid": ok,
                "不符": 不符,
                "消费序": 消费序,
            }
        )
    out = {"valid": all_valid, "口径": 口径名, "焦点": 焦点}
    if pid:
        out["焦点行"] = 焦点[0] if 焦点 else None
    return out


def 续投视图(c: sqlite3.Connection, pid: str) -> dict:
    r = 校验(c, pid)
    f = r["焦点行"] or {
        "进程号": pid, "态": "不在树", "停态": False, "挂起条数": 0,
        "凭证号": None, "凭证灯": "灭", "valid": False, "不符": ["进程不在树"], "消费序": [],
        "封印号": None, "封印有无": "无", "排空指纹": "", "排空徽": "灭",
        "核对码": "", "核对位": "空", "错码": None,
        "接口条数": 0, "表行数": 0, "可见行数": 0,
    }
    return f


def _读封印或闭(c: sqlite3.Connection, pid: str) -> dict | None:
    """再停/再投闸口：把封印失败闭统一转成续投异常（DRAIN_SEAL_MISS），事务由外层回滚。"""
    try:
        return 封印.再停闸(c, pid)
    except 封印.封印异常 as e:
        raise 续投异常(str(e), 错误码=e.错误码) from e

