import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

// 停态页挂起表三列顺序锁死：投递时、信号号、态（不得拖拽改列、不得增删列）
const 挂起表列 = [
  { key: "入队时", title: "投递时" },
  { key: "令号", title: "信号号" },
  { key: "状态", title: "态", className: (r) => (r.状态 === "挂起" ? "停" : "通") },
];

function 错码解析(e) {
  const 原文 = String(e?.message || e);
  try {
    const j = JSON.parse(原文);
    return j?.detail?.错误码 ? `${j.detail.错误码}｜${j.detail.信息}` : 原文;
  } catch {
    return 原文;
  }
}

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
      setErr(错码解析(e));
    }
  };

  useEffect(() => {
    reload();
  }, []);

  const 投递 = (信号名) =>
    递("/信号廊/投递", { 目标进程号: pid, 信号名 }).then(reload).catch((e) => { setErr(错码解析(e)); reload(); });
  const 续 = () =>
    递("/stop/resume", { 进程号: pid }).then(reload).catch((e) => { setErr(错码解析(e)); reload(); });
  const 揭 = () =>
    递("/核证/排空封印/揭", { 进程号: pid }).then(reload).catch((e) => { setErr(错码解析(e)); reload(); });
  const 展开 = () =>
    取(`/rsm-payload-viewer/${encodeURIComponent(凭证号)}`)
      .then(setPayload)
      .catch((e) => setErr(错码解析(e)));

  // 接口真条数核对：可见行与接口条数不一致即亮错码（样式藏行不算清空，前端不允许藏行）
  const 可见行数 = holds.filter((r) => r.状态 === "挂起").length;
  const 条数不一致 = v != null && v.接口条数 !== 可见行数;

  return (
    <div>
      <h1 className="题">续投页 · 停止态续投</h1>
      <p className="述">
        停窗可挂起信号只写入挂起队列表并封印进 rsm- 凭证载荷（双写同票）；续跑持凭证按序消费、挂起归零才宣称续完，
        排空成功<strong>同票落封印</strong>。正向路径标签「<strong>排空后再停</strong>」：再进停窗先读本进程封印，核得着才放行；
        反向路径标签「<strong>揭封印后再停</strong>」：拍板臂＝同票失败闭（DRAIN_SEAL_MISS），拒入停窗、挂起不丢、排空徽灭。
        SIGKILL 停窗直达、SIGSTOP 自身不可再挂起。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <input value={pid} onChange={(e) => setPid(e.target.value)} placeholder="进程号" />
        <button className="次" onClick={reload}>刷新只读视图</button>
      </div>
      <div className="行">
        <button className="主钮" onClick={() => 投递("SIGSTOP")}>进入停止 SIGSTOP</button>
        <button className="次" onClick={() => 投递("SIGUSR1")}>停窗投 SIGUSR1</button>
        <button className="次" onClick={() => 投递("SIGUSR2")}>停窗投 SIGUSR2</button>
        <button className="次" onClick={() => 投递("SIGKILL")}>停窗投 SIGKILL（直达）</button>
        <button className="主钮" onClick={续}>SIGCONT 续跑（排空同票落封印）</button>
        <button className="次" onClick={揭}>揭封印（反向例：揭封印后再停）</button>
      </div>

      <h2 className="节题">挂起条数 × 排空徽 × 封印核对（并排）</h2>
      <div className="格">
        <div className="格项">
          <b>{v ? v.挂起条数 : "—"}</b>
          <span>挂起条数（归零才允许宣称续完）</span>
        </div>
        <div className="格项">
          <b className={v?.凭证灯 === "亮" ? "通" : "拒"}>{v ? v.凭证灯 : "—"}</b>
          <span>凭证灯 {v?.凭证号 ? `（${v.凭证号}）` : "（无 rsm- 凭证）"}</span>
        </div>
        <div className="格项">
          <b className={v?.排空徽 === "亮" ? "通" : "拒"}>{v ? v.排空徽 : "—"}</b>
          <span>排空徽（亮＝本进程有效封印+挂起 0+运行）</span>
        </div>
        <div className="格项">
          <b className={v?.封印有无 === "有" ? "通" : "拒"}>{v ? v.封印有无 : "—"}</b>
          <span>封印有无 {v?.封印号 ? `（${v.封印号}）` : "（无有效封印）"}</span>
        </div>
        <div className="格项">
          <b className={v?.错码 ? "拒" : "通"}>{v ? (v.核对位 ?? "—") : "—"}</b>
          <span>核对位{v?.错码 ? `（错码 ${v.错码} 同屏）` : "（排空封印空与核对位同屏）"}</span>
        </div>
        <div className="格项">
          <b>{v ? v.核对码 || "—" : "—"}</b>
          <span>核对码（封印号+进程号+指纹+封印时 sha256 截 12 位）</span>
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
      {v?.错码 && (
        <pre className="码">错码 {v.错码}：{v.核对位}——无封印不得静默丢挂起并维持排空绿</pre>
      )}
      {条数不一致 && (
        <pre className="码">错码 DRAIN_SEAL_MISS：停态页挂起表可见行 {可见行数} 与接口条数 {v?.接口条数} 不一致</pre>
      )}
      {v?.不符?.length > 0 && <pre className="码">{v.不符.join("\n")}</pre>}

      <h2 className="节题">
        停态页挂起表（表头固定三列、顺序锁死：投递时｜信号号｜态）
      </h2>
      <Table
        columns={挂起表列}
        rows={holds}
        empty="无挂起行：没队列行不准放信号（排空成功瞬间为空快照）"
      />
      <p className="述">
        接口真条数：{v ? v.接口条数 : "—"} ＝ 表行数 {v ? v.表行数 : "—"} ＝ 可见行 {可见行数}
        （样式藏行不算清空；廊令与本信号号列同序）
      </p>

      <h2 className="节题">排空指纹（算法名「排序纹一」，折叠名「排序纹」）</h2>
      <pre className="码">{v?.排空指纹 ? v.排空指纹 : "（尚无封印：指纹为空，未排空）"}</pre>

      <h2 className="节题">rsm-payload-viewer · 凭证载荷展开</h2>
      <div className="行">
        <input value={凭证号} onChange={(e) => set凭证号(e.target.value)} placeholder="rsm- 凭证号" />
        <button className="次" onClick={展开}>展开 payload_json</button>
      </div>
      {payload && <pre className="码">{JSON.stringify(payload.payload, null, 2)}</pre>}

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
      <p className="述">
        脚注：排空指纹算法名「排序纹一」——挂起信号号严格按投递时排序的竖线串，
        禁用条数代替、禁令号数值冒充时序；倒计时动画帧号、排空徽色不进入指纹原料。
      </p>
    </div>
  );
}
