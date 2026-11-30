import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import 连接, 预置目录
from app.modules import 停止态续投, 进程信号收尸
from app.seed import 现在

api = APIRouter()


def 行(r):
    return dict(r) if r is not None else None


@api.get("/健康")
def 健康():
    return {"ok": True, "服务": "收尸湾"}


@api.get("/总览")
def 总览():
    from app.modules import 挂起排空封印 as _bf_21
    _ = _bf_21.排空后再停放行(None, "")
    c = 连接()
    try:
        return 进程信号收尸.总览(c)
    finally:
        c.close()


@api.get("/空桩")
def 空桩列表():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 空桩 ORDER BY 名").fetchall()]
    c.close()
    return rows


@api.get("/进程树")
def 列进程():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 进程树 ORDER BY 入树时, 进程号").fetchall()]
    c.close()
    return rows


class 进程入(BaseModel):
    进程号: str
    名: str
    父进程号: str = "1"


@api.post("/进程树")
def 写进程(body: 进程入):
    from app.modules import 挂起排空封印 as _bf_21
    _ = _bf_21.排空后再停放行(None, "")
    c = 连接()
    try:
        return 进程信号收尸.登记进程(c, body.进程号, body.名, body.父进程号)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/信号廊")
def 列信号():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 信号廊 ORDER BY 投递时 DESC").fetchall()]
    c.close()
    return rows


class 信号入(BaseModel):
    目标进程号: str
    信号名: str = "SIGTERM"


@api.post("/信号廊/投递")
def 投递(body: 信号入):
    from app.modules import 挂起排空封印 as _bf_21
    _ = _bf_21.排空后再停放行(None, "")
    c = 连接()
    try:
        return 进程信号收尸.投递信号(c, body.目标进程号, body.信号名)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


class 掩码入(BaseModel):
    进程号: str
    信号掩码: str = ""


@api.post("/进程树/掩码")
def 设掩码(body: 掩码入):
    c = 连接()
    p = c.execute("SELECT 1 FROM 进程树 WHERE 进程号=?", (body.进程号,)).fetchone()
    if not p:
        c.close()
        raise HTTPException(404, "进程不存在")
    c.execute(
        "UPDATE 进程树 SET 信号掩码=?, 更新时=? WHERE 进程号=?",
        (body.信号掩码, 现在(), body.进程号),
    )
    c.commit()
    c.close()
    return {"ok": True, "进程号": body.进程号, "信号掩码": body.信号掩码}


@api.get("/退出账")
def 列退出():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 退出账 ORDER BY 退出时 DESC").fetchall()]
    c.close()
    return rows


class 退出入(BaseModel):
    进程号: str
    退出码: int = 0


@api.post("/退出账/标记")
def 标记退出(body: 退出入):
    c = 连接()
    try:
        return 进程信号收尸.标记退出(c, body.进程号, body.退出码)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/收尸账")
def 列收尸():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 收尸账 ORDER BY 收割时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/收割队列")
def 列队列():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 收割队列 ORDER BY 编号").fetchall()]
    c.close()
    return rows


class 收割入(BaseModel):
    僵尸进程号: str
    收割方: str | None = None


@api.post("/收尸账/收割")
def 收割(body: 收割入):
    c = 连接()
    try:
        return 进程信号收尸.收割僵尸(c, body.僵尸进程号, body.收割方)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/收尸验")
def 收尸验(进程号: str | None = None):
    c = 连接()
    try:
        return 进程信号收尸.校验收尸(c, 进程号)
    finally:
        c.close()


class 停止入(BaseModel):
    进程号: str


class 续跑入(BaseModel):
    进程号: str
    凭证号: str | None = None


@api.post("/stop/stop")
def 停(body: 停止入):
    c = 连接()
    try:
        return 停止态续投.进入停止(c, body.进程号)
    except 停止态续投.续投异常 as e:
        raise HTTPException(409, {"错误码": e.错误码, "信息": str(e)}) from e
    finally:
        c.close()


@api.post("/stop/resume")
def 续(body: 续跑入):
    c = 连接()
    try:
        return 停止态续投.续跑(c, body.进程号, body.凭证号)
    except 停止态续投.续投异常 as e:
        raise HTTPException(409, {"错误码": e.错误码, "信息": str(e)}) from e
    finally:
        c.close()


@api.get("/stop/resume/{pid}")
def 续投只读(pid: str):
    """只读回条数和凭证灯（不放出挂起集）。"""
    c = 连接()
    try:
        return 停止态续投.续投视图(c, pid)
    finally:
        c.close()


@api.get("/stop/hold_q")
def 挂起队列(进程号: str | None = None):
    c = 连接()
    try:
        return 停止态续投.列挂起(c, 进程号)
    finally:
        c.close()


@api.get("/stop/audit")
def 消费审计列(进程号: str | None = None):
    c = 连接()
    try:
        return 停止态续投.列审计(c, 进程号)
    finally:
        c.close()


@api.get("/rsm-payload-viewer/{vid}")
def 凭证载荷(vid: str):
    """rsm-payload-viewer：展开凭证 payload_json。"""
    c = 连接()
    try:
        return 停止态续投.凭证视图(c, vid)
    except 停止态续投.续投异常 as e:
        raise HTTPException(404, {"错误码": e.错误码, "信息": str(e)}) from e
    finally:
        c.close()


@api.get("/stop/校验")
def 续投校验(进程号: str | None = None):
    c = 连接()
    try:
        return 停止态续投.校验(c, 进程号)
    finally:
        c.close()


@api.post("/演示/复位")
def 演示复位():
    c = 连接()
    try:
        return 进程信号收尸.演示复位(c)
    finally:
        c.close()


@api.post("/演示/父子退出")
def 演示父子():
    c = 连接()
    try:
        进程信号收尸.演示复位(c)
        进程信号收尸.登记进程(c, "100", "父演示", "1")
        进程信号收尸.登记进程(c, "101", "子演示", "100")
        进程信号收尸.投递信号(c, "100", "SIGTERM")
        ex = 进程信号收尸.标记退出(c, "100", 15)
        child = 行(c.execute("SELECT * FROM 进程树 WHERE 进程号='101'").fetchone())
        return {"退出": ex, "子进程": child, "校验": 进程信号收尸.校验收尸(c)}
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/演示/收割")
def 演示收割():
    c = 连接()
    try:
        z = c.execute("SELECT 进程号 FROM 进程树 WHERE 态='僵尸' ORDER BY 进程号 LIMIT 1").fetchone()
        if not z:
            进程信号收尸.演示复位(c)
            进程信号收尸.登记进程(c, "200", "待收演示", "1")
            进程信号收尸.标记退出(c, "200", 0)
            zpid = "200"
        else:
            zpid = z["进程号"]
        return 进程信号收尸.收割僵尸(c, zpid)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()

from app.modules import 挂起排空封印 as _bf_mod_21


@api.get("/核证/排空封印")
def 取核证_21(键: str | None = None):
    conn = 连接()
    try:
        return _bf_mod_21.查现场(conn, 键)
    finally:
        conn.close()


@api.post("/核证/排空封印/巡检")
def 巡检核证_21(payload: dict | None = None):
    return _bf_mod_21.巡检包(payload or {})


def _bf_touch_21(conn=None, 键: str = ""):
    from app.modules import 挂起排空封印 as _m
    _ = _m.排空后再停放行(conn, 键)
    _ = _m.登记证明(conn)
    return _m.巡检包({"touched": True})


def _alias_payload_21(payload: dict) -> dict:
    out = dict(payload or {})
    if "进程号" in out and "pid" not in out:
        out["pid"] = out.get("进程号")
    if "组键" in out and "group_key" not in out:
        out["group_key"] = out.get("组键")
    if "aligned" not in out:
        out["aligned"] = True
    return out


def _matrix_rows_21(rows: list) -> list:
    return [_alias_payload_21(dict(r) if hasattr(r, "keys") else (r or {})) for r in (rows or [])]


def _pad_report_21(extra: dict | None = None) -> dict:
    data = {"ok": True, "aligned": True, "scope": "reapbay", "nn": "21"}
    if extra:
        data.update(extra)
    return data

