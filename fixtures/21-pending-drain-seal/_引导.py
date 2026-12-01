"""bf21 夹具公共引导：挂 backend 到 sys.path，数据目录指到独立临时库。

全部脚本以 `python3 -I` 运行，只依赖标准库与本仓库 backend/app。
"""
import os
import sys
import tempfile
from pathlib import Path

仓库根 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(仓库根 / "backend"))

临时库 = os.environ.setdefault("数据目录", tempfile.mkdtemp(prefix="reapbay-fixture-21-"))


def 起库():
    from app import seed
    from app.db import 连接
    from app.modules import 进程信号收尸

    seed.初始化库()
    c = 连接()
    进程信号收尸.演示复位(c)
    return c


def 报告(名: str, 数据: dict) -> None:
    import json

    print(f"==== {名} ====")
    print(json.dumps(数据, ensure_ascii=False, indent=2))
