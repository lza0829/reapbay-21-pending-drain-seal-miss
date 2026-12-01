import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

function 错码解析(e) {
  const 原文 = String(e?.message || e);
  try {
    const j = JSON.parse(原文);
    return j?.detail?.错误码 ? `${j.detail.错误码}｜${j.detail.信息}` : 原文;
  } catch {
    return 原文;
  }
}

export default function 页排空封印() {
  const [现场, set现场] = useState(null);
  const [pid, setPid] = useState("301");
  const [核, set核] = useState(null);
  const [err, setErr] = useState("");

  const 刷新现场 = () =>
    取("/核证/排空封印").then(set现场).catch((e) => setErr(错码解析(e)));
  const 核进程 = () =>
    取(`/核证/排空封印?进程号=${encodeURIComponent(pid)}`)
      .then(set核)
      .catch((e) => setErr(错码解析(e)));
  const 揭 = () =>
    递("/核证/排空封印/揭", { 进程号: pid })
      .then(() => { 刷新现场(); 核进程(); })
      .catch((e) => setErr(错码解析(e)));

  useEffect(() => { 刷新现场(); }, []);

  return (
    <div>
      <h1 className="题">排空封印核证 · nn=21</h1>
      <p className="述">
        口径：{现场?.口径 ?? "排空成功同票落封印，再停先读封印"}。封印落法落点唯一（续跑同票事务、seal- 封印号唯一处生成）；
        再进停窗/停态再投先读本进程封印，曾排空却无有效封印（揭/删/邻进程贴证）同票失败闭，错码 DRAIN_SEAL_MISS。
        指纹算法名「排序纹一」：挂起信号号按投递时排序的竖线串。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <button className="次" onClick={刷新现场}>刷新现场</button>
      </div>

      <h2 className="节题">全局现场 · 缺口与错码（排空封印空与核对位同屏）</h2>
      <div className="格">
        <div className="格项">
          <b className={现场?.valid ? "通" : "拒"}>{现场 ? String(现场.valid) : "—"}</b>
          <span>现场 valid</span>
        </div>
        <div className="格项">
          <b className={现场?.错码 ? "拒" : "通"}>{现场?.错码 ?? "空"}</b>
          <span>错码（无缺口为空）</span>
        </div>
        <div className="格项">
          <b>{现场?.缺口进程?.length ?? 0}</b>
          <span>缺口进程数（曾排空却无自洽封印）</span>
        </div>
        <div className="格项">
          <b>{现场?.证明?.length ?? 0}</b>
          <span>封印表在册行数</span>
        </div>
      </div>
      <Table
        columns={[{ key: "进程号", title: "缺口进程（同票排空袋与静默丢缺口袋分袋）" }]}
        rows={(现场?.缺口进程 ?? []).map((x) => ({ 进程号: x }))}
        empty="无缺口：所有曾排空进程均有自洽有效封印"
      />

      <h2 className="节题">单进程核证（回传：进程号、排空指纹、封印有无、排空徽、核对码）</h2>
      <div className="行">
        <input value={pid} onChange={(e) => setPid(e.target.value)} placeholder="进程号" />
        <button className="主钮" onClick={核进程}>核证</button>
        <button className="次" onClick={揭}>揭封印（反向例：揭封印后再停）</button>
      </div>
      {核 && (
        <div className="格">
          <div className="格项"><b>{核.进程号}</b><span>进程号（封印号禁映射邻进程）</span></div>
          <div className="格项">
            <b className={核.排空徽 === "亮" ? "通" : "拒"}>{核.排空徽}</b>
            <span>排空徽（色不入指纹原料）</span>
          </div>
          <div className="格项">
            <b className={核.封印有无 === "有" ? "通" : "拒"}>{核.封印有无}</b>
            <span>封印有无{核.封印号 ? `（${核.封印号}）` : ""}</span>
          </div>
          <div className="格项"><b>{核.封印时 ?? "—"}</b><span>封印时</span></div>
          <div className="格项">
            <b className={核.错码 ? "拒" : "通"}>{核.核对位}</b>
            <span>核对位{核.错码 ? `（错码 ${核.错码}）` : ""}</span>
          </div>
          <div className="格项"><b>{核.核对码 || "—"}</b><span>核对码</span></div>
          <div className="格项"><b>{核.接口条数}</b><span>接口真条数（藏行不算清空）</span></div>
        </div>
      )}
      {核 && <pre className="码">排空指纹（排序纹一）：{核.排空指纹 || "（空）"}</pre>}

      <h2 className="节题">挂起排空封印表（封印唯一落点，状态：封印/揭）</h2>
      <Table
        columns={[
          { key: "编号", title: "编号" },
          { key: "进程号", title: "进程号" },
          { key: "封印号", title: "封印号" },
          { key: "状态", title: "状态", className: (r) => (r.状态 === "封印" ? "通" : "拒") },
          { key: "排空指纹", title: "排空指纹（排序纹一）" },
          { key: "时刻", title: "封印时" },
        ]}
        rows={现场?.证明 ?? []}
        empty="封印表空：尚无排空成功同票封印"
      />
    </div>
  );
}
