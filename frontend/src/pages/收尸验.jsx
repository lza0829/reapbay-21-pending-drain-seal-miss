import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

export default function 收尸验() {
  const [v, setV] = useState(null);
  const [封印现场, set封印现场] = useState(null);
  const [err, setErr] = useState("");
  const reload = () => {
    Promise.all([取("/收尸验"), 取("/核证/排空封印")])
      .then(([a, b]) => { setV(a); set封印现场(b); })
      .catch((e) => setErr(String(e.message || e)));
  };
  useEffect(() => {
    reload();
  }, []);
  const 摘要 = v
    ? [
        { 项: "valid", 值: String(v.valid) },
        { 项: "口径", 值: v.口径 },
        { 项: "僵尸数", 值: v.僵尸数 },
        { 项: "待收数", 值: v.待收数 },
      ]
    : [];
  const 幽灵 = (v?.幽灵僵尸无队 || []).map((x) => ({ 进程号: x }));
  const 多队 = (v?.队列无对应僵尸 || []).map((x) => ({ 进程号: x }));
  const 缺口 = (封印现场?.缺口进程 || []).map((x) => ({ 进程号: x }));
  return (
    <div>
      <h1 className="题">收尸验</h1>
      <p className="述">
        核对僵尸态与收割队列同票：幽灵僵尸无队 / 队列无对应僵尸 → valid=false；
        并同步排空封印核证：曾排空却无自洽封印（揭/删/邻进程贴证）→ 错码 DRAIN_SEAL_MISS。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <button className="次" onClick={reload}>刷新</button>
      </div>
      <h2 className="节题">校验摘要</h2>
      <Table
        columns={[
          { key: "项", title: "项" },
          {
            key: "值",
            title: "值",
            className: (r) => (r.项 === "valid" ? (r.值 === "true" ? "通" : "拒") : ""),
          },
        ]}
        rows={摘要}
        empty="尚未校验"
      />
      <h2 className="节题">幽灵僵尸无队</h2>
      <Table columns={[{ key: "进程号", title: "进程号" }]} rows={幽灵} empty="无" />
      <h2 className="节题">队列无对应僵尸</h2>
      <Table columns={[{ key: "进程号", title: "进程号" }]} rows={多队} empty="无" />
      <h2 className="节题">
        排空封印缺口（错码 {封印现场?.错码 ?? "空"}，与排空封印核证同源）
      </h2>
      <Table
        columns={[{ key: "进程号", title: "缺口进程（曾排空却无自洽封印）" }]}
        rows={缺口}
        empty="无缺口"
      />
    </div>
  );
}
