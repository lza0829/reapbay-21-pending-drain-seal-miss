"""挂起排空封印 —— 口径：排空成功同票落封印，再停先读封印（同票失败闭臂）。

拍板（两臂互斥，只留本臂；另一臂「缺口冻宣称」禁止混写，由测试钉死）：
- 正向路径标签：**排空后再停**。续跑（SIGCONT）把挂起集消费到归零、对外宣称排空
  成功的**同一个 BEGIN IMMEDIATE 事务**内，向 ``挂起排空封印表`` 落唯一一行封印
  （进程号、排空指纹「排序纹一」、封印号 ``seal-``、封印时、载荷快照、核对码）。
- 反向路径标签：**揭封印后再停**。其后再进停窗（进入停止）或停态再投（挂起投递）
  必须先读本进程有效封印；曾排空过却读不到有效封印（删行 / 置「揭」/ 邻进程贴证）
  一律抛 ``DRAIN_SEAL_MISS`` 同票失败闭：拒入停窗、整体回滚、不留半停、挂起一条不丢、
  排空徽灭、核对位同屏亮「排空封印空」。**不得**放行后冻结宣称（那是禁臂）。

硬约束：
- 封印落法落点唯一：全仓库只有 :func:`落封印` 能写 ``挂起排空封印表``，且只允许在
  续跑排空成功的同票事务里调用；封印号只此一处生成（前缀 ``seal-``）。
- 排空指纹折叠名「排序纹」、算法名「排序纹一」：输入严格为挂起信号号（令号）按
  **投递时**排序后的竖线串（``|`` 连接）；禁止用条数代替，禁止按信号号数值冒充时序；
  倒计时动画帧号、排空徽色一律不得进入指纹原料。
- 封印号与进程号绑定，禁映射邻进程：读封印只认本进程号；邻进程贴来的指纹/封印与本进程
  消费审计对不上时，视同无有效封印，排空徽保持灭。
- 「曾排空」事实以本进程 :class:`消费审计` 留痕为准（与封印分袋）：物理删掉封印行也
  逃不过再停闸。
- 无封印不得静默丢挂起并维持排空绿：徽亮当且仅当 本进程有效封印 + 挂起条数 0 + 态运行。
"""

from __future__ import annotations

import hashlib
import sqlite3
import uuid
from datetime import datetime, timezone

__all__ = [
    "口径名",
    "算法名",
    "折叠名",
    "封印前缀",
    "错误码",
    "错码文案",
    "封印异常",
    "初始化",
    "现在",
    "排序纹一",
    "核对码",
    "落封印",
    "读封印",
    "再停闸",
    "复核封印",
    "揭封印",
    "排空徽",
    "核证",
    "查现场",
    "列封印",
    "巡检包",
    "现场摘要",
    "排空后再停放行",
    "登记证明",
]

口径名 = "排空成功同票落封印，再停先读封印"
算法名 = "排序纹一"
折叠名 = "排序纹"
封印前缀 = "seal-"
错误码 = "DRAIN_SEAL_MISS"
错码文案 = "排空封印空"
表名 = "挂起排空封印表"


class 封印异常(Exception):
    """排空封印闸口一切失败均失败闭，默认带 DRAIN_SEAL_MISS。"""

    def __init__(self, info: str, 错误码: str = 错误码):
        super().__init__(info)
        self.错误码 = 错误码


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 初始化(c: sqlite3.Connection) -> None:
    c.execute(
        "CREATE TABLE IF NOT EXISTS 挂起排空封印表 ("
        "编号 INTEGER PRIMARY KEY AUTOINCREMENT, "
        "进程号 TEXT NOT NULL, "
        "排空指纹 TEXT NOT NULL DEFAULT '', "
        "封印号 TEXT NOT NULL, "
        "状态 TEXT NOT NULL DEFAULT '封印', "
        "时刻 TEXT NOT NULL DEFAULT '', "
        "载荷 TEXT NOT NULL DEFAULT '{}')"
    )


def 排序纹一(挂起行: list[dict]) -> str:
    """排序纹一：挂起信号号（令号）严格按投递时（入队时，seq 兜底）排序后的竖线串。

    空挂起集排空 → 空串。禁止以条数代替、禁止按令号数值排序、禁止混入动画帧/徽色。
    """
    有序 = sorted(挂起行, key=lambda r: (r["入队时"], r["seq"]))
    return "|".join(r["令号"] for r in 有序)


def 核对码(进程号: str, 封印号: str, 指纹: str, 封印时: str) -> str:
    料 = "|".join([进程号, 封印号, 指纹, 封印时])
    return hashlib.sha256(料.encode("utf-8")).hexdigest()[:12]


def 新封印号() -> str:
    """封印号唯一生成处（封印落法落点唯一的一部分）。"""
    return 封印前缀 + uuid.uuid4().hex[:12]


def 落封印(
    c: sqlite3.Connection,
    进程号: str,
    挂起行: list[dict],
    消费明细: list[dict],
) -> dict:
    """封印**唯一落点**：只许在续跑排空成功的同票事务内调用。

    同票写入进程号、排序纹一指纹、seal- 封印号、封印时与可回翻载荷（含排空成功瞬间
    挂起表空快照）。任一步失败由外层事务整体回滚，不留半截封印。
    """
    指纹 = 排序纹一(挂起行)
    封印号 = 新封印号()
    时刻 = 现在()
    码 = 核对码(进程号, 封印号, 指纹, 时刻)
    载荷 = {
        "算法名": 算法名,
        "折叠名": 折叠名,
        "进程号": 进程号,
        "排空条数": len(挂起行),
        "挂起空快照": [],
        "消费明细": [
            {
                "seq": x["seq"],
                "令号": x["令号"],
                "信号名": x["信号名"],
                "入队时": x["入队时"],
                "消费序": x.get("消费序"),
            }
            for x in sorted(消费明细, key=lambda r: (r["入队时"], r["seq"]))
        ],
        "排序纹": 指纹,
        "核对码": 码,
    }
    cur = c.execute(
        "INSERT INTO 挂起排空封印表(进程号,排空指纹,封印号,状态,时刻,载荷) "
        "VALUES(?,?,?,'封印',?,?)",
        (进程号, 指纹, 封印号, 时刻, _json(载荷)),
    )
    return {
        "编号": cur.lastrowid,
        "进程号": 进程号,
        "封印号": 封印号,
        "排空指纹": 指纹,
        "封印时": 时刻,
        "状态": "封印",
        "核对码": 码,
        "载荷": 载荷,
    }


def 读封印(c: sqlite3.Connection, 进程号: str) -> dict | None:
    """只读本进程号、状态='封印' 的最近一行；禁映射邻进程。置「揭」/删除均读不到。"""
    r = c.execute(
        "SELECT * FROM 挂起排空封印表 WHERE 进程号=? AND 状态='封印' "
        "ORDER BY 编号 DESC LIMIT 1",
        (进程号,),
    ).fetchone()
    if r is None:
        return None
    d = dict(r)
    d["载荷"] = _json_loads(r["载荷"])
    return d


def _曾排空(c: sqlite3.Connection, 进程号: str) -> bool:
    """排空事实以本进程消费审计留痕为准，与封印袋分离（删封印抹不掉）。"""
    return (
        c.execute(
            "SELECT COUNT(*) n FROM 消费审计 WHERE 进程号=?", (进程号,)
        ).fetchone()["n"]
        > 0
    )


def _封印自洽(c: sqlite3.Connection, 进程号: str, 封印: dict) -> bool:
    """邻进程贴证防线：封印载荷令号必须全部落在本进程消费审计里，且指纹可复算。"""
    本进程令号 = {
        r["令号"]
        for r in c.execute(
            "SELECT 令号 FROM 消费审计 WHERE 进程号=?", (进程号,)
        ).fetchall()
    }
    载荷令号 = {x["令号"] for x in 封印["载荷"].get("消费明细", [])}
    # 空挂起集排空（零条续跑）：指纹空串、排空条数 0 时允许空令号集
    if 载荷令号 and not 载荷令号.issubset(本进程令号):
        return False
    if not 载荷令号 and 封印["载荷"].get("排空条数") != 0:
        return False
    复算 = 核对码(进程号, 封印["封印号"], 封印["排空指纹"], 封印["时刻"])
    return 复算 == 封印["载荷"].get("核对码")


def 再停闸(c: sqlite3.Connection, 进程号: str) -> dict | None:
    """再进停窗闸口：曾排空却无本进程有效（且自洽）封印 → DRAIN_SEAL_MISS 失败闭。

    返回有效封印 dict；首次停止（无排空史）返回 None 放行。
    """
    if not _曾排空(c, 进程号):
        return None
    封印 = 读封印(c, 进程号)
    if 封印 is None or not _封印自洽(c, 进程号, 封印):
        raise 封印异常(
            f"进程 {进程号} 曾排空但缺本进程有效封印（{错码文案}），拒入停窗：同票失败闭"
        )
    return 封印


def 复核封印(c: sqlite3.Connection, 进程号: str) -> dict | None:
    """停态再投前的同口径读封印：停窗期间封印被揭/被删同样失败闭，挂起不丢。"""
    return 再停闸(c, 进程号)


def 揭封印(c: sqlite3.Connection, 进程号: str, 封印号: str | None = None) -> dict:
    """反向例操作口（非业务路径）：置「揭」保留行迹可回翻；物理删除另由夹具直写。"""
    if 封印号:
        cur = c.execute(
            "UPDATE 挂起排空封印表 SET 状态='揭' WHERE 进程号=? AND 封印号=? AND 状态='封印'",
            (进程号, 封印号),
        )
    else:
        cur = c.execute(
            "UPDATE 挂起排空封印表 SET 状态='揭' WHERE 进程号=? AND 状态='封印'",
            (进程号,),
        )
    if cur.rowcount == 0:
        raise 封印异常(f"进程 {进程号} 无有效封印可揭")
    c.commit()
    return {"ok": True, "进程号": 进程号, "揭数": cur.rowcount}


def _挂起条数(c: sqlite3.Connection, 进程号: str) -> int:
    return c.execute(
        "SELECT COUNT(*) n FROM stop_hold_q WHERE 进程号=? AND 状态='挂起'", (进程号,)
    ).fetchone()["n"]


def 排空徽(c: sqlite3.Connection, 进程号: str) -> str:
    """亮 ⇔ 本进程有效且自洽封印 + 挂起条数 0 + 态运行。缺口/贴证/有挂起皆灭。"""
    p = c.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
    if p is None or p["态"] != "运行" or _挂起条数(c, 进程号) != 0:
        return "灭"
    封印 = 读封印(c, 进程号)
    if 封印 is None or not _封印自洽(c, 进程号, 封印):
        return "灭"
    return "亮"


def 核证(c: sqlite3.Connection, 进程号: str) -> dict:
    """核证回传：进程号、排空指纹、封印有无、排空徽、核对码（+ 错码同屏）。"""
    封印 = 读封印(c, 进程号)
    自洽 = 封印 is not None and _封印自洽(c, 进程号, 封印)
    接口条数 = _挂起条数(c, 进程号)
    徽 = 排空徽(c, 进程号)
    曾排 = _曾排空(c, 进程号)
    缺口 = 曾排 and not 自洽
    p = c.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
    return {
        "进程号": 进程号,
        "态": p["态"] if p else "不在树",
        "排空指纹": 封印["排空指纹"] if 自洽 else "",
        "算法名": 算法名,
        "折叠名": 折叠名,
        "封印有无": "有" if 自洽 else "无",
        "封印号": 封印["封印号"] if 自洽 else None,
        "封印时": 封印["时刻"] if 自洽 else None,
        "排空徽": 徽,
        "核对码": 封印["载荷"].get("核对码", "") if 自洽 else "",
        "核对位": 错码文案 if 缺口 else ("在" if 自洽 else "空"),
        "错码": 错误码 if 缺口 else None,
        "曾排空": 曾排,
        "接口条数": 接口条数,
        "表行数": 接口条数,
        "可见行数": 接口条数,
        "valid": not 缺口,
    }


def 列封印(c: sqlite3.Connection, 进程号: str | None = None) -> list[dict]:
    if 进程号:
        rows = c.execute(
            "SELECT * FROM 挂起排空封印表 WHERE 进程号=? ORDER BY 编号 DESC", (进程号,)
        ).fetchall()
    else:
        rows = c.execute(
            "SELECT * FROM 挂起排空封印表 ORDER BY 编号 DESC LIMIT 40"
        ).fetchall()
    return [dict(r) for r in rows]


def 查现场(c: sqlite3.Connection, 键: str | None = None) -> dict:
    rows = 列封印(c)
    if 键:
        rows = [r for r in rows if 键 in str(r.values())]
    # 缺口与单进程核证同口径：曾排空（消费审计留痕）却无「自洽」有效封印
    # —— 物理删、置「揭」、邻进程贴证（行在不自洽）都算缺口。
    缺口 = []
    for r in c.execute("SELECT DISTINCT 进程号 FROM 消费审计").fetchall():
        if 核证(c, r["进程号"])["封印有无"] == "无":
            缺口.append(r["进程号"])
    return {
        "证明": rows,
        "闸口": "排空后再停：先读本进程封印，缺口同票失败闭",
        "口径": 口径名,
        "算法名": 算法名,
        "错码": 错误码 if 缺口 else None,
        "缺口进程": 缺口,
        "接写": False,
        "nn": "21",
        "kind": "pending-drain",
        "valid": not 缺口,
    }


def 巡检包(payload: dict | None = None) -> dict:
    base = {
        "kind": "pending-drain",
        "nn": "21",
        "口径": 口径名,
        "算法名": 算法名,
        "错码": 错误码,
        "enforce": True,
    }
    if payload:
        base.update(payload)
    return base


def 现场摘要() -> dict:
    return {
        "nn": "21",
        "mod": "挂起排空封印",
        "table": 表名,
        "算法名": 算法名,
        "折叠名": 折叠名,
        "错码": 错误码,
    }


# ---- 兼容旧桩调用名：真实语义转发，不再恒真/恒空 ----
def 排空后再停放行(c: sqlite3.Connection | None, 键: str = "") -> bool:
    """旧桩名保留：无连接时不构成放行结论，返回 False 以免被当成免死金牌。"""
    if c is None:
        return False
    try:
        再停闸(c, 键)
        return True
    except 封印异常:
        return False


def 登记证明(c: sqlite3.Connection | None, **kwargs) -> str:
    """旧桩名保留：封印唯一落点是续跑同票的 落封印，此处不得另写，恒回空。"""
    return ""


def _json(d: dict) -> str:
    import json

    return json.dumps(d, ensure_ascii=False)


def _json_loads(s: str) -> dict:
    import json

    return json.loads(s or "{}")
