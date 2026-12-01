"""挂起排空封印（nn=21）测试 —— 刀口：排空成功后再停闸。

拍板臂：同票失败闭（DRAIN_SEAL_MISS）。反向路径标签「揭封印后再停」按失败闭收口；
禁臂「缺口冻宣称」由 test_禁混写_无缺口冻宣称臂 钉死，两臂不可并存。

覆盖：
- 正向「排空后再停」：同票落封印（进程号/排序纹一/seal- 封印号/封印时/核对码/空快照），
  再停先读封印；核证回传五字段；零挂起排空；封印可回翻排空成功瞬间。
- 反向「揭封印后再停」：揭/删/邻进程贴证均失败闭，挂起不丢、排空徽灭、错码同屏。
- 对撞：再停与再投双线程（单线程假装并发直接废），败方挂起表退回排空后水位。
- 半截封印：触发器炸落封印 → 整体回滚，拉起后退回排空成功后水位。
- 排序纹一：令号按投递时排序竖线串，禁条数、禁令号数值、禁动画帧/徽色入料。
- 封印唯一落点、封印号禁映射邻进程、接口真条数（藏行不算清空）、廊令与挂起表同序。
"""

import ast
import inspect
import os
import tempfile
import threading
import unittest
from pathlib import Path

os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-test-seal-")

from app import seed
from app.db import 连接
from app.modules import 停止态续投 as 续投
from app.modules import 进程信号收尸
from app.modules import 挂起排空封印 as 封印

仓库根 = Path(__file__).resolve().parents[2]
后端根 = 仓库根 / "backend"


class T(unittest.TestCase):
    def setUp(self):
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        c.close()

    # ---------------- 工具 ----------------
    def 登记停窗(self, pid, 信号序列=()):
        c = 连接()
        进程信号收尸.登记进程(c, pid, "case", "1")
        续投.进入停止(c, pid)
        for s in 信号序列:
            续投.停窗路由(c, pid, s)
        return c

    def 挂起态条数(self, c, pid):
        return c.execute(
            "SELECT COUNT(*) n FROM stop_hold_q WHERE 进程号=? AND 状态='挂起'", (pid,)
        ).fetchone()["n"]

    def 抢锁连接(self):
        """对撞专用连接：busy_timeout=0，抢锁立刻失败闭，不许排队假装串行成功。"""
        c = 连接()
        c.execute("PRAGMA busy_timeout = 0")
        return c

    # ---------------- 正向：排空后再停 ----------------
    def test_正向_排空后再停_同票落封印再停读得着(self):
        c = self.登记停窗("701", ["SIGUSR1", "SIGUSR2", "SIGTERM"])
        holds = 续投.列挂起(c, "701")
        期望指纹 = "|".join(
            h["令号"] for h in sorted(holds, key=lambda r: (r["入队时"], r["seq"]))
        )
        out = 续投.续跑(c, "701")
        # 同票落封印：seal- 封印号、排序纹一、封印时、核对码
        self.assertTrue(out["封印号"].startswith("seal-"))
        self.assertEqual(out["排空指纹"], 期望指纹)
        self.assertTrue(out["封印时"])
        self.assertEqual(len(out["核对码"]), 12)
        self.assertEqual(out["排空徽"], "亮")
        # 排空后挂起归零（断言脚本「排空后挂起归零」口径）
        self.assertEqual(续投.续投视图(c, "701")["挂起条数"], 0)
        证 = 封印.核证(c, "701")
        self.assertEqual(证["进程号"], "701")
        self.assertEqual(证["排空指纹"], 期望指纹)
        self.assertEqual(证["封印有无"], "有")
        self.assertEqual(证["排空徽"], "亮")
        self.assertEqual(证["核对码"], out["核对码"])
        self.assertIsNone(证["错码"])
        # 再停先读封印：读得着即放行
        r = 续投.进入停止(c, "701")
        self.assertEqual(r["态"], "停止")
        self.assertEqual(封印.读封印(c, "701")["封印号"], out["封印号"])
        c.close()

    def test_零挂起续跑_空指纹封印仍同票落(self):
        c = self.登记停窗("702")
        out = 续投.续跑(c, "702")
        self.assertEqual(out["排空指纹"], "")
        证 = 封印.核证(c, "702")
        self.assertEqual(证["封印有无"], "有")
        self.assertEqual(证["排空徽"], "亮")
        self.assertEqual(证["排空指纹"], "")
        # 空指纹封印同样撑得住再停闸
        self.assertEqual(续投.进入停止(c, "702")["态"], "停止")
        c.close()

    def test_封印可回翻排空成功瞬间_空快照与消费明细(self):
        c = self.登记停窗("703", ["SIGUSR1", "SIGUSR2"])
        续投.续跑(c, "703")
        行 = 封印.读封印(c, "703")
        载荷 = 行["载荷"]
        # 排空成功瞬间挂起表空快照
        self.assertEqual(载荷["挂起空快照"], [])
        self.assertEqual(载荷["排空条数"], 2)
        self.assertEqual([x["seq"] for x in 载荷["消费明细"]], [1, 2])
        # 由消费明细按投递时可复算回指纹
        复算 = 封印.排序纹一(载荷["消费明细"])
        self.assertEqual(复算, 行["排空指纹"])
        self.assertEqual(载荷["算法名"], "排序纹一")
        self.assertEqual(载荷["折叠名"], "排序纹")
        c.close()

    def test_首次停止无排空史_闸口放行(self):
        c = 连接()
        进程信号收尸.登记进程(c, "704", "case", "1")
        self.assertIsNone(封印.再停闸(c, "704"))
        self.assertEqual(续投.进入停止(c, "704")["态"], "停止")
        c.close()

    # ---------------- 反向：揭封印后再停（同票失败闭） ----------------
    def test_反向_揭封印后再停_失败闭挂起不丢徽灭错码同屏(self):
        c = self.登记停窗("710", ["SIGUSR1", "SIGUSR2"])
        续投.续跑(c, "710")
        self.assertEqual(封印.排空徽(c, "710"), "亮")
        封印.揭封印(c, "710")
        证 = 封印.核证(c, "710")
        self.assertEqual(证["封印有无"], "无")
        self.assertEqual(证["排空徽"], "灭")
        self.assertEqual(证["核对位"], 封印.错码文案)  # 排空封印空与核对位同屏
        self.assertEqual(证["错码"], 封印.错误码)
        self.assertFalse(证["valid"])
        # 再停同票失败闭：拒入停窗、态仍运行、不留半停
        with self.assertRaises(续投.续投异常) as cm:
            续投.进入停止(c, "710")
        self.assertEqual(cm.exception.错误码, "DRAIN_SEAL_MISS")
        self.assertEqual(
            c.execute("SELECT 态 FROM 进程树 WHERE 进程号='710'").fetchone()["态"], "运行"
        )
        # 挂起一条不丢（排空后本就归零，维持归零而非静默造数）
        self.assertEqual(self.挂起态条数(c, "710"), 0)
        # 停态再投闸口同样失败闭
        with self.assertRaises(续投.续投异常):
            续投.挂起投递(c, "710", "SIGUSR1")
        c.close()

    def test_物理删封印_消费审计留痕仍失败闭(self):
        c = self.登记停窗("711", ["SIGUSR1"])
        续投.续跑(c, "711")
        c.execute("DELETE FROM 挂起排空封印表 WHERE 进程号='711'")
        c.commit()
        # 同票排空袋（消费审计）与静默丢缺口袋（封印表）分袋：删封印抹不掉排空史
        self.assertGreater(
            c.execute("SELECT COUNT(*) n FROM 消费审计 WHERE 进程号='711'").fetchone()["n"], 0
        )
        with self.assertRaises(续投.续投异常) as cm:
            续投.进入停止(c, "711")
        self.assertEqual(cm.exception.错误码, "DRAIN_SEAL_MISS")
        c.close()

    def test_停态期间揭封印_再投失败闭挂起不丢(self):
        c = self.登记停窗("712", ["SIGUSR1"])
        续投.续跑(c, "712")
        续投.进入停止(c, "712")  # 正向再停成功
        封印.揭封印(c, "712")
        with self.assertRaises(续投.续投异常) as cm:
            续投.停窗路由(c, "712", "SIGUSR2")
        self.assertEqual(cm.exception.错误码, "DRAIN_SEAL_MISS")
        # 败方无半行：挂起表退回排空后水位（0 挂起），凭证仍在用、态仍停止
        self.assertEqual(self.挂起态条数(c, "712"), 0)
        self.assertEqual(
            c.execute(
                "SELECT 状态 FROM stop_voucher WHERE 进程号='712' AND 状态='在用'"
            ).fetchone()["状态"],
            "在用",
        )
        self.assertEqual(
            c.execute("SELECT 态 FROM 进程树 WHERE 进程号='712'").fetchone()["态"], "停止"
        )
        c.close()

    # ---------------- 邻进程贴证 / 封印号禁映射 ----------------
    def test_邻进程贴证_甲排空徽保持灭_封印号不映射(self):
        ca = self.登记停窗("720", ["SIGUSR1"])
        cb = self.登记停窗("721", ["SIGUSR2"])
        续投.续跑(ca, "720")
        续投.续跑(cb, "721")
        甲封 = 封印.读封印(ca, "720")
        乙封 = 封印.读封印(cb, "721")
        self.assertNotEqual(甲封["封印号"], 乙封["封印号"])
        # 把乙的指纹/载荷贴到甲名下（邻进程贴证）
        ca.execute(
            "UPDATE 挂起排空封印表 SET 排空指纹=?, 载荷=? WHERE 进程号='720'",
            (乙封["排空指纹"], cb.execute(
                "SELECT 载荷 FROM 挂起排空封印表 WHERE 进程号='721'"
            ).fetchone()["载荷"]),
        )
        ca.commit()
        证甲 = 封印.核证(ca, "720")
        self.assertEqual(证甲["封印有无"], "无")  # 贴证不自洽 → 视同无有效封印
        self.assertEqual(证甲["排空徽"], "灭")
        self.assertEqual(证甲["错码"], "DRAIN_SEAL_MISS")
        with self.assertRaises(封印.封印异常):
            封印.再停闸(ca, "720")
        # 乙不受牵连
        self.assertEqual(封印.核证(cb, "721")["排空徽"], "亮")
        ca.close()
        cb.close()

    def test_灌指纹_被灌方指纹停在自身排空前(self):
        ca = self.登记停窗("730", ["SIGUSR1"])  # 甲停窗挂着未排空
        cb = self.登记停窗("731", ["SIGUSR2"])
        乙out = 续投.续跑(cb, "731")  # 乙先排空
        甲out = 续投.续跑(ca, "730")  # 甲后排空
        甲令号 = {h["令号"] for h in 续投.列挂起(ca, "730")}
        乙令号 = {h["令号"] for h in 续投.列挂起(cb, "731")}
        self.assertTrue(甲令号.isdisjoint(乙令号))
        # 甲指纹只由自身令号构成，不混入乙的排空指纹
        self.assertEqual(set(甲out["排空指纹"].split("|")), 甲令号)
        self.assertNotIn(乙out["排空指纹"], 甲out["排空指纹"])
        ca.close()
        cb.close()

    # ---------------- 对撞：双线程再停 vs 再投 ----------------
    def test_对撞_再停与再投双线程_败方退回排空后水位(self):
        pid = "740"
        c = self.登记停窗(pid, ["SIGUSR1", "SIGUSR2"])
        续投.续跑(c, pid)
        c.close()

        结果 = {}
        屏障 = threading.Barrier(2)
        线号 = []

        def 再停臂():
            cc = self.抢锁连接()
            线号.append(threading.get_ident())
            屏障.wait()
            try:
                结果["再停"] = ("ok", 续投.进入停止(cc, pid))
            except Exception as e:  # noqa: BLE001 - 对撞败方必须带错浮出，不许吞
                结果["再停"] = ("err", getattr(e, "错误码", str(e)))
            finally:
                cc.close()

        def 再投臂():
            cc = self.抢锁连接()
            线号.append(threading.get_ident())
            屏障.wait()
            try:
                结果["再投"] = ("ok", 续投.挂起投递(cc, pid, "SIGUSR1"))
            except Exception as e:  # noqa: BLE001
                结果["再投"] = ("err", getattr(e, "错误码", str(e)))
            finally:
                cc.close()

        t1, t2 = threading.Thread(target=再停臂), threading.Thread(target=再投臂)
        t1.start(); t2.start(); t1.join(); t2.join()
        # 双线程实证：单线程假装并发直接废
        self.assertEqual(len(set(线号)), 2)
        self.assertEqual(set(结果), {"再停", "再投"})
        # 再停与再投同窗：再投永远不得胜出——
        #   再停拿锁 → 态停止+旧凭证核销，再投即便后拿锁也因无在用 rsm- 凭证失败闭；
        #   再投先拿锁 → 运行态无凭证同样失败闭；抢锁撞车则 database is locked 失败闭。
        self.assertEqual(结果["再投"][0], "err")
        self.assertEqual(结果["再投"][1], "RESUME_DROP")
        self.assertIn(结果["再停"][0], ("ok", "err"))
        if 结果["再停"][0] == "err":
            self.assertEqual(结果["再停"][1], "RESUME_DROP")
        cc = 连接()
        # 败方挂起表退回排空后：0 挂起行、无半行；封印在册且自洽
        self.assertEqual(self.挂起态条数(cc, pid), 0)
        self.assertEqual(封印.核证(cc, pid)["封印有无"], "有")
        # 再停成功→停止；再停同败→回滚保持运行（不留半停）
        self.assertEqual(
            cc.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (pid,)).fetchone()["态"],
            "停止" if 结果["再停"][0] == "ok" else "运行",
        )
        cc.close()

    def test_对撞_停态双再投_败方回滚只剩一挂起(self):
        pid = "741"
        c = self.登记停窗(pid)
        屏障 = threading.Barrier(2)
        结果 = {}

        def 投(名, 信号):
            cc = self.抢锁连接()
            屏障.wait()
            try:
                续投.挂起投递(cc, pid, 信号)
                结果[名] = "ok"
            except Exception as e:  # noqa: BLE001
                结果[名] = getattr(e, "错误码", str(e))
            finally:
                cc.close()

        t1 = threading.Thread(target=投, args=("甲投", "SIGUSR1"))
        t2 = threading.Thread(target=投, args=("乙投", "SIGUSR2"))
        t1.start(); t2.start(); t1.join(); t2.join()
        self.assertEqual(sorted(结果.values()), ["RESUME_DROP", "ok"])
        # 败方整体回滚：挂起表只剩赢方一行
        self.assertEqual(self.挂起态条数(c, pid), 1)
        # 续跑排空后水位正确：指纹只含赢方令号，封印亮
        out = 续投.续跑(c, pid)
        self.assertEqual(len(out["排空指纹"].split("|")), 1)
        self.assertEqual(封印.排空徽(c, pid), "亮")
        c.close()

    # ---------------- 半截封印：失败闭回滚 ----------------
    def test_半截封印_炸落封印整体回滚_拉起退回成功水位(self):
        pid = "750"
        c = self.登记停窗(pid, ["SIGUSR1", "SIGUSR2"])
        c.execute(
            "CREATE TRIGGER 炸封印 AFTER INSERT ON 挂起排空封印表 BEGIN "
            "SELECT RAISE(ABORT, 'kill_seal_write'); END"
        )
        c.commit()
        try:
            with self.assertRaises(续投.续投异常) as cm:
                续投.续跑(c, pid)
            self.assertEqual(cm.exception.错误码, "RESUME_DROP")
            # 同票回滚：不留半截封印、无消费审计、挂起仍在、态仍停止、凭证在用
            self.assertEqual(
                c.execute("SELECT COUNT(*) n FROM 挂起排空封印表").fetchone()["n"], 0
            )
            self.assertEqual(
                c.execute("SELECT COUNT(*) n FROM 消费审计 WHERE 进程号=?", (pid,)).fetchone()["n"], 0
            )
            self.assertEqual(self.挂起态条数(c, pid), 2)
            self.assertEqual(
                c.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (pid,)).fetchone()["态"], "停止"
            )
        finally:
            c.execute("DROP TRIGGER IF EXISTS 炸封印")
            c.commit()
        # 拉起重试：退回排空成功后水位——挂起归零、封印在册、徽亮
        out = 续投.续跑(c, pid)
        self.assertTrue(out["封印号"].startswith("seal-"))
        self.assertEqual(self.挂起态条数(c, pid), 0)
        self.assertEqual(封印.排空徽(c, pid), "亮")
        c.close()

    # ---------------- 排序纹一 ----------------
    def test_排序纹一_按投递时排序_禁令号数值禁条数(self):
        行 = [
            {"令号": "SIG-zzz", "seq": 1, "入队时": "2026-01-01T00:00:03Z"},
            {"令号": "SIG-aaa", "seq": 2, "入队时": "2026-01-01T00:00:01Z"},
            {"令号": "SIG-mmm", "seq": 3, "入队时": "2026-01-01T00:00:02Z"},
        ]
        纹 = 封印.排序纹一(行)
        # 投递时序：aaa(01) → mmm(02) → zzz(03)，而非令号字典序
        self.assertEqual(纹, "SIG-aaa|SIG-mmm|SIG-zzz")
        self.assertNotEqual(纹, "3")  # 禁止用条数代替
        self.assertEqual(封印.排序纹一([]), "")

    def test_指纹原料禁入_动画帧号徽色条数(self):
        # 剥掉 docstring 只查函数体，禁词只允许出现在禁令注释里，不允许成为原料表达式
        fn = ast.parse(inspect.getsource(封印.排序纹一)).body[0]
        体源 = ast.get_source_segment(inspect.getsource(封印.排序纹一), fn.body[1])
        for 禁词 in ("帧", "倒计时", "徽", "色", "条数", "COUNT"):
            self.assertNotIn(禁词, 体源, f"指纹原料混入禁词：{禁词}")

    # ---------------- 封印唯一落点 / 禁混写 ----------------
    def test_封印落法落点唯一_只许落封印一处(self):
        def 可执行字符串常量(路径: Path) -> list[str]:
            """只收可执行位置的字符串常量，剔除模块/类/函数 docstring（说明文字不算落点）。"""
            tree = ast.parse(路径.read_text(encoding="utf-8"))
            doc节点 = set()
            for n in ast.walk(tree):
                if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    if not n.body:
                        continue
                    首 = n.body[0]
                    if (
                        isinstance(首, ast.Expr)
                        and isinstance(首.value, ast.Constant)
                        and isinstance(首.value.value, str)
                    ):
                        doc节点.add(id(首.value))
            return [
                n.value
                for n in ast.walk(tree)
                if isinstance(n, ast.Constant)
                and isinstance(n.value, str)
                and id(n) not in doc节点
            ]

        续投常量 = "\n".join(可执行字符串常量(
            后端根 / "app" / "modules" / "停止态续投" / "__init__.py"
        ))
        self.assertNotIn("INSERT INTO 挂起排空封印表", 续投常量)
        self.assertNotIn("seal-", 续投常量)  # docstring 提及不算，可执行常量里不许私造
        封印源码 = (后端根 / "app" / "modules" / "挂起排空封印" / "__init__.py").read_text(encoding="utf-8")
        self.assertEqual(封印源码.count("INSERT INTO 挂起排空封印表"), 1)
        self.assertEqual(封印源码.count('封印前缀 = "seal-"'), 1)
        # 全后端除封印模块外，无第二处写封印表、无第二处造 seal- 号
        for p in (后端根 / "app").rglob("*.py"):
            if "挂起排空封印" in str(p):
                continue
            t = "\n".join(可执行字符串常量(p))
            self.assertNotIn("INSERT INTO 挂起排空封印表", t, f"{p} 出现第二落点")
            self.assertNotIn("seal-", t, f"{p} 私造封印号")

    def test_禁混写_无缺口冻宣称臂(self):
        # 行为臂：缺口时闸口必须抛错（失败闭），绝不返回放行结构（冻宣称臂）
        c = self.登记停窗("760", ["SIGUSR1"])
        续投.续跑(c, "760")
        封印.揭封印(c, "760")
        with self.assertRaises(封印.封印异常):
            封印.再停闸(c, "760")
        # 模块内不得存在冻宣称放行函数
        for 名 in dir(封印):
            self.assertNotIn("冻宣称", 名)
        for 名 in dir(续投):
            self.assertNotIn("冻宣称", 名)
        c.close()

    # ---------------- 核证 / 真条数 / 同源同序 ----------------
    def test_核证回传五字段_核对码可复算(self):
        c = self.登记停窗("770", ["SIGUSR1"])
        out = 续投.续跑(c, "770")
        证 = 封印.核证(c, "770")
        for 字段 in ("进程号", "排空指纹", "封印有无", "排空徽", "核对码"):
            self.assertIn(字段, 证)
        行 = 封印.读封印(c, "770")
        self.assertEqual(
            证["核对码"],
            封印.核对码("770", 行["封印号"], 行["排空指纹"], 行["时刻"]),
        )
        self.assertEqual(out["核对码"], 证["核对码"])
        c.close()

    def test_接口报真条数_藏行不算清空(self):
        c = self.登记停窗("771", ["SIGUSR1", "SIGUSR2", "SIGUSR2"])
        证 = 封印.核证(c, "771")
        # 未排空：无封印但不算缺口；接口条数必须是真条数
        self.assertEqual(证["接口条数"], 3)
        self.assertEqual(证["表行数"], 3)
        self.assertEqual(证["可见行数"], 3)
        self.assertIsNone(证["错码"])
        视图 = 续投.续投视图(c, "771")
        self.assertEqual(视图["挂起条数"], 3)
        self.assertEqual(视图["接口条数"], 3)
        c.close()

    def test_廊令与挂起表信号号同序(self):
        c = self.登记停窗("772", ["SIGUSR1", "SIGUSR2", "SIGTERM"])
        廊令 = [
            r["令号"]
            for r in c.execute(
                "SELECT 令号 FROM 信号廊 WHERE 目标进程号='772' AND 状态='挂起' ORDER BY 投递时"
            ).fetchall()
        ]
        表令 = [
            r["令号"]
            for r in c.execute(
                "SELECT 令号 FROM stop_hold_q WHERE 进程号='772' AND 状态='挂起' "
                "ORDER BY 入队时, seq"
            ).fetchall()
        ]
        self.assertEqual(廊令, 表令)
        c.close()

    def test_查现场缺口_贴证行在不自洽也算缺口_总览同口径(self):
        ca = self.登记停窗("780", ["SIGUSR1"])
        cb = self.登记停窗("781", ["SIGUSR2"])
        续投.续跑(ca, "780")
        续投.续跑(cb, "781")
        乙载荷 = cb.execute(
            "SELECT 载荷, 排空指纹 FROM 挂起排空封印表 WHERE 进程号='781'"
        ).fetchone()
        # 邻进程贴证：甲的封印行仍在、状态仍「封印」，但载荷不再自洽
        ca.execute(
            "UPDATE 挂起排空封印表 SET 排空指纹=?, 载荷=? WHERE 进程号='780'",
            (乙载荷["排空指纹"], 乙载荷["载荷"]),
        )
        ca.commit()
        现场 = 封印.查现场(ca)
        self.assertIn("780", 现场["缺口进程"])
        self.assertEqual(现场["错码"], "DRAIN_SEAL_MISS")
        self.assertFalse(现场["valid"])
        self.assertNotIn("781", 现场["缺口进程"])
        总览 = 进程信号收尸.总览(ca)
        self.assertEqual(总览["排空封印缺口"], 1)
        ca.close()
        cb.close()


if __name__ == "__main__":
    unittest.main()
