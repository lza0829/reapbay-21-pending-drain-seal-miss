import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

export default function 续投页() {
  const [pid, setPid] = useState("301");
  const [v, setV] = useState(null);
  const [holds, setHolds] = useState([]);
  const [audit, setAudit] = useState([]);
  const [凭证号, set凭证号] = useState("");
  const [payload, setPayload] = useState(null);
  const [err, setErr] = useState("");

  const reload = async () => {
    setErr("");
    try {
      const [视图, 队列, 审计] = await Promise.all([
        取(`/stop/resume/${encodeURIComponent(pid)}`),
        取(`/stop/hold_q?进程号=${encodeURIComponent(pid)}`),
        取(`/stop/audit?进程号=${encodeURIComponent(pid)}`),
      ]);
      setV(视图);
      setHolds(队列);
      setAudit(审计);
      if (视图.凭证号) set凭证号(视图.凭证号);
    } catch (e) {
      setErr(String(e.message || e));
    }
  };

  useEffect(() => {
    reload();
  }, []);

  const 投递 = (信号名) =>
    递("/信号廊/投递", { 目标进程号: pid, 信号名 }).then(reload);
  const 续 = () => 递("/stop/resume", { 进程号: pid }).then(reload);
  const 展开 = () =>
    取(`/rsm-payload-viewer/${encodeURIComponent(凭证号)}`)
      .then(setPayload)
      .catch((e) => setErr(String(e.message || e)));

  return (
    <div>
      <h1 className="题">续投页 · 停止态续投</h1>
      <p className="述">
        停窗可挂起信号只写入挂起队列表并封印进 rsm- 凭证载荷（双写同票）；续跑持凭证按序消费，挂起条数归零才宣称续完。
        SIGKILL 停窗直达、SIGSTOP 自身不可再挂起。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <input value={pid} onChange={(e) => setPid(e.target.value)} placeholder="进程号" />
        <button className="次" onClick={reload}>
          刷新只读视图
        </button>
      </div>
      <div className="行">
        <button className="主钮" onClick={() => 投递("SIGSTOP")}>
          进入停止 SIGSTOP
        </button>
        <button className="次" onClick={() => 投递("SIGUSR1")}>
          停窗投 SIGUSR1
        </button>
        <button className="次" onClick={() => 投递("SIGUSR2")}>
          停窗投 SIGUSR2
        </button>
        <button className="次" onClick={() => 投递("SIGKILL")}>
          停窗投 SIGKILL（直达）
        </button>
        <button className="次" onClick={() => 投递("SIGSTOP")}>
          再投 SIGSTOP（不可挂起）
        </button>
        <button className="主钮" onClick={续}>
          SIGCONT 续跑消费
        </button>
      </div>

      <h2 className="节题">挂起条数 × 凭证灯（并排）</h2>
      <div className="格">
        <div className="格项">
          <b>{v ? v.挂起条数 : "—"}</b>
          <span>挂起条数（归零才允许宣称续完）</span>
        </div>
        <div className="格项">
          <b className={v?.凭证灯 === "亮" ? "通" : "拒"}>
            {v ? v.凭证灯 : "—"}
          </b>
          <span>凭证灯 {v?.凭证号 ? `（${v.凭证号}）` : "（无 rsm- 凭证）"}</span>
        </div>
        <div className="格项">
          <b className={v?.valid ? "通" : "拒"}>{v ? String(v.valid) : "—"}</b>
          <span>双写 valid（停态：{v ? String(v.停态) : "—"}）</span>
        </div>
        <div className="格项">
          <b>{v ? v.态 : "—"}</b>
          <span>进程态</span>
        </div>
      </div>
      {v?.不符?.length > 0 && <pre className="码">{v.不符.join("\n")}</pre>}

      <h2 className="节题">挂起队列表 stop_hold_q（pid+seq 入队）</h2>
      <Table
        columns={[
          { key: "编号", title: "编号" },
          { key: "进程号", title: "进程号" },
          { key: "seq", title: "seq" },
          { key: "令号", title: "令号" },
          { key: "信号名", title: "信号名" },
          { key: "状态", title: "状态", className: (r) => (r.状态 === "挂起" ? "僵" : "通") },
          { key: "凭证号", title: "凭证号" },
          { key: "入队时", title: "入队时" },
        ]}
        rows={holds}
        empty="无挂起队列行：没队列行不准放信号"
      />

      <h2 className="节题">rsm-payload-viewer · 凭证载荷展开</h2>
      <div className="行">
        <input value={凭证号} onChange={(e) => set凭证号(e.target.value)} placeholder="rsm- 凭证号" />
        <button className="次" onClick={展开}>
          展开 payload_json
        </button>
      </div>
      {payload && (
        <pre className="码">{JSON.stringify(payload.payload, null, 2)}</pre>
      )}

      <h2 className="节题">消费审计 · 续跑消费序（可复算）</h2>
      <Table
        columns={[
          { key: "消费序", title: "消费序" },
          { key: "seq", title: "seq" },
          { key: "信号名", title: "信号名" },
          { key: "令号", title: "令号" },
          { key: "凭证号", title: "凭证号" },
          { key: "消费时", title: "消费时" },
        ]}
        rows={audit}
        empty="尚未续跑消费"
      />
    </div>
  );
}
