# 03-stop-pending-resume · 停止态续投夹具

口径：混写队列表与凭证即双写。所有脚本以隔离模式运行：

```bash
python3 -I fixtures/03-stop-pending-resume/stop_then_fire.py
python3 -I fixtures/03-stop-pending-resume/kill_during_stop.py
python3 -I fixtures/03-stop-pending-resume/kill_passthru/run.py
python3 -I fixtures/03-stop-pending-resume/assert_resume_consumes.py
```

## 两臂证据（双写，抹任一臂续跑都交不出停窗信号）

- `hold_q_rows/` —— 臂一「挂起队列表落行臂」快照：停窗投递只写 `stop_hold_q`（pid+seq 入队），缺队列行不得声称已投递，没队列行不准放信号。
- `stop_voucher_blob/` —— 臂二「停态凭证载荷封印臂」快照：进停止即签发 `rsm-` 凭证，停窗信号封进 `payload_json`，没 `rsm-` 不准放出挂起集。

## 脚本

| 脚本 | 作用 |
| --- | --- |
| `stop_then_fire.py` | 停后连投 SIGUSR1→SIGUSR2，落双臂证据，续跑按 seq 消费，挂起条数归零才宣称续完 |
| `kill_during_stop.py` | 停态提交中途 SIGKILL 宿主，重开库核对水位退回停前（不留半停） |
| `kill_passthru/run.py` | 对照臂：SIGKILL 停窗直达，信号廊「已投递」，不进挂起集与凭证载荷 |
| `assert_resume_consumes.py` | 总断言 7 项；抹队列 / 抹凭证两条失败路径分开核，错误码 `RESUME_DROP` |

## 硬约束对应

- 停续动作与挂起证据同票：单 `BEGIN IMMEDIATE` 事务，失败整体回滚。
- SIGKILL 不可挂起仍硬；SIGSTOP 自身不可再挂起；改态文案不算挂起完成。
- 续跑无证静默丢、宣称已投却无队列实体，均判 `valid=false` / `RESUME_DROP`。
- 核证回：进程号、停态、挂起条数、凭证有无（凭证灯）、valid。
