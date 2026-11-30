import os
import tempfile
import unittest

os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-test-stop-")

from app import seed
from app.db import 连接
from app.modules import 停止态续投 as 续投
from app.modules import 进程信号收尸


class T(unittest.TestCase):
    def setUp(self):
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        c.close()

    def test_停窗双写续跑按序消费(self):
        c = 连接()
        进程信号收尸.登记进程(c, "30", "w", "1")
        r = 续投.进入停止(c, "30")
        self.assertEqual(r["态"], "停止")
        self.assertTrue(r["凭证号"].startswith("rsm-"))
        
        续投.停窗路由(c, "30", "SIGUSR1")
        续投.停窗路由(c, "30", "SIGUSR2")
        v = 续投.续投视图(c, "30")
        self.assertEqual(v["挂起条数"], 2)
        self.assertEqual(v["凭证灯"], "亮")
        self.assertTrue(v["valid"])
        
        holds = 续投.列挂起(c, "30")
        self.assertEqual([h["seq"] for h in holds], [1, 2])
        pv = 续投.凭证视图(c, holds[0]["凭证号"])
        self.assertEqual([x["信号名"] for x in pv["payload"]], ["SIGUSR1", "SIGUSR2"])
        out = 续投.续跑(c, "30")
        self.assertTrue(out["续完"])
        self.assertEqual([x["信号名"] for x in out["消费"]], ["SIGUSR1", "SIGUSR2"])
        self.assertEqual(续投.续投视图(c, "30")["挂起条数"], 0)
        self.assertEqual(进程信号收尸.总览(c)["停止"], 0)
        self.assertTrue(续投.校验(c, "30")["valid"])
        c.close()

    def test_sigkill停窗直达不进挂起集(self):
        c = 连接()
        进程信号收尸.登记进程(c, "31", "k", "1")
        续投.进入停止(c, "31")
        r = 续投.停窗路由(c, "31", "SIGKILL")
        self.assertTrue(r["直达"])
        self.assertEqual(续投.续投视图(c, "31")["挂起条数"], 0)
        rows = c.execute(
            "SELECT 状态 FROM 信号廊 WHERE 目标进程号='31' AND 信号名='SIGKILL'"
        ).fetchall()
        self.assertEqual([x["状态"] for x in rows], ["已投递"])
        c.close()

    def test_sigstop自身不可再挂起(self):
        c = 连接()
        进程信号收尸.登记进程(c, "32", "s", "1")
        续投.进入停止(c, "32")
        r = 续投.停窗路由(c, "32", "SIGSTOP")
        self.assertFalse(r["挂起"])
        self.assertEqual(续投.续投视图(c, "32")["挂起条数"], 0)
        c.close()

    def test_抹队列续跑失败闭(self):
        c = 连接()
        进程信号收尸.登记进程(c, "33", "q", "1")
        续投.进入停止(c, "33")
        续投.停窗路由(c, "33", "SIGUSR1")
        c.execute("DELETE FROM stop_hold_q WHERE 进程号='33'")
        c.commit()
        with self.assertRaises(续投.续投异常) as cm:
            续投.续跑(c, "33")
        self.assertEqual(cm.exception.错误码, "RESUME_DROP")
        
        self.assertEqual(c.execute("SELECT 态 FROM 进程树 WHERE 进程号='33'").fetchone()["态"], "停止")
        c.close()

    def test_抹凭证续跑失败闭(self):
        c = 连接()
        进程信号收尸.登记进程(c, "34", "v", "1")
        续投.进入停止(c, "34")
        续投.停窗路由(c, "34", "SIGUSR1")
        c.execute("DELETE FROM stop_voucher WHERE 进程号='34'")
        c.commit()
        with self.assertRaises(续投.续投异常):
            续投.续跑(c, "34")
        self.assertEqual(续投.续投视图(c, "34")["valid"], False)
        c.close()

    def test_半停回滚(self):
        
        c = 连接()
        进程信号收尸.登记进程(c, "35", "h", "1")
        c.execute(
            "CREATE TRIGGER 炸停态 AFTER INSERT ON stop_voucher BEGIN "
            "SELECT RAISE(ABORT, 'kill_during_stop'); END"
        )
        try:
            with self.assertRaises(续投.续投异常):
                续投.进入停止(c, "35")
            self.assertEqual(c.execute("SELECT 态 FROM 进程树 WHERE 进程号='35'").fetchone()["态"], "运行")
            self.assertEqual(c.execute("SELECT COUNT(*) n FROM stop_voucher").fetchone()["n"], 0)
            self.assertEqual(c.execute("SELECT COUNT(*) n FROM 信号廊").fetchone()["n"], 0)
        finally:
            c.execute("DROP TRIGGER IF EXISTS 炸停态")
            c.commit()
        c.close()

    def test_投递信号路由(self):
        c = 连接()
        进程信号收尸.登记进程(c, "36", "r", "1")
        进程信号收尸.投递信号(c, "36", "SIGSTOP")
        r = 进程信号收尸.投递信号(c, "36", "SIGTERM")
        self.assertEqual(r["状态"], "挂起")
        r2 = 进程信号收尸.投递信号(c, "36", "SIGCONT")
        self.assertTrue(r2["续完"])
        c.close()


if __name__ == "__main__":
    unittest.main()
