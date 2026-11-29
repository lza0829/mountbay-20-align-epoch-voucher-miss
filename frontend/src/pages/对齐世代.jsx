import React, {useEffect, useState} from "react";
import {get, post, del} from "../api.js";

const 灯色 = (v) => (v ? "ok" : "pending");

export default function 页对齐世代() {
  const [rows, setRows] = useState(null);
  const [槽号, set槽号] = useState("mnt-a01");
  const [单槽, set单槽] = useState(null);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const reload = () => {
    get("/核证/对齐世代").then(setRows).catch((e) => setErr(String(e.message || e)));
    get(`/核证/对齐世代/槽/${encodeURIComponent(槽号)}`)
      .then(set单槽)
      .catch(() => set单槽(null));
  };
  useEffect(() => { reload(); }, [槽号]);

  const 报 = (p) => p.then((r) => { setMsg("操作完成：" + JSON.stringify(r).slice(0, 120)); reload(); })
    .catch((e) => setMsg("被拒：" + String(e.message || e)));

  return (
    <div>
      <h1 className="题">对齐世代核证 · 同票世代臂</h1>
      {err && <pre className="码">{err}</pre>}
      <div className="牌">
        <h2>收口拍板（钉死一套，禁双写）</h2>
        <p>
          臂：<b className="ok">{rows?.臂 || "同票世代臂"}</b>｜折叠算法：
          <b className="path">{rows?.折叠算法 || "fold-watermark-v1"}</b>｜错码：
          <b className="bad">{rows?.错码 || "对齐世代空"}</b>
        </p>
        <p>
          拨档与券同票同事务；抽券 / 无在券券后再拨一律整拒（非灯灭可拨），
          世代只随成功切换加一，点灯不抬世代。
        </p>
        <div className="行">
          <input value={槽号} onChange={(e) => set槽号(e.target.value)} placeholder="槽号（挂载号）" />
          <button className="次" onClick={reload}>刷新</button>
        </div>
      </div>

      {单槽 && (
        <div className="牌">
          <h2>单槽核证口 · {单槽.槽号}</h2>
          <div className="格网">
            <div className="格"><span className="静">槽号</span><b className="path">{单槽.槽号}</b></div>
            <div className="格"><span className="静">世代</span><b>{单槽.世代}</b></div>
            <div className="格">
              <span className="静">对端水位印（前六位）</span>
              <b className="path">{单槽.水位印前六位 || "—"}</b>
            </div>
            <div className="格">
              <span className="静">券有无</span>
              <b className={单槽.券有无 ? "ok" : "bad"}>{单槽.券有无 ? "在券" : "空"}</b>
            </div>
            <div className="格">
              <span className="静">已对齐灯</span>
              <b className={灯色(单槽.已对齐灯)}>{单槽.已对齐灯 ? "亮" : "灭"}</b>
            </div>
            <div className="格">
              <span className="静">核对位</span>
              <b className={单槽.核对位 === "对齐世代空" ? "bad" : ""}>{单槽.核对位}</b>
            </div>
          </div>
          <p className="静">完整水位印：{单槽.对端水位印 || "—"}</p>
          <div className="行">
            <button onClick={() => 报(post("/演示/对齐世代/抽券", {槽号}))}>抽券（负例）</button>
            <button onClick={() => 报(post("/演示/对齐世代/槽锁", {槽号, 持锁者: "op-b"}))}>
              乙占槽锁
            </button>
            <button onClick={() => 报(del(`/演示/对齐世代/槽锁/${encodeURIComponent(槽号)}`))}>
              放槽锁
            </button>
            <button onClick={() => 报(post("/演示/对齐世代/故障", {名: "券回写失败", 启用: true}))}>
              开券回写故障
            </button>
            <button onClick={() => 报(post("/演示/对齐世代/故障", {名: "券回写失败", 启用: false}))}>
              关故障
            </button>
          </div>
          {msg && <p className="静">{msg}</p>}
        </div>
      )}

      <div className="牌">
        <h2>世代缺口（对齐世代空，与水位印前六位同框）</h2>
        <table className="表">
          <thead>
          <tr><th>槽号</th><th>世代</th><th>水位印前六位</th><th>已对齐灯</th><th>核对位</th><th>错码</th></tr>
          </thead>
          <tbody>
          {(rows?.世代缺口 || []).map((g) => (
            <tr key={g.槽号}>
              <td className="path">{g.槽号}</td>
              <td>{g.世代}</td>
              <td className="path">{g.水位印前六位 || "—"}</td>
              <td className="pending">灭</td>
              <td className="bad">{g.核对位}</td>
              <td className="bad">{g.错码}</td>
            </tr>
          ))}
          {!(rows?.世代缺口?.length) && (
            <tr><td colSpan={6} className="静">无缺口，全部槽号在券。</td></tr>
          )}
          </tbody>
        </table>
      </div>

      <div className="牌">
        <h2>现场 · 各槽券态</h2>
        <table className="表">
          <thead>
          <tr><th>槽号</th><th>世代</th><th>印面</th><th>水位印前六位</th><th>券有无</th><th>已对齐灯</th><th>核对位</th><th>状态</th></tr>
          </thead>
          <tbody>
          {(rows?.现场 || []).map((x) => (
            <tr key={x.槽号}>
              <td className="path">{x.槽号}</td>
              <td>{x.世代}</td>
              <td>{x.印面}</td>
              <td className="path">{x.水位印前六位 || "—"}</td>
              <td className={x.券有无 ? "ok" : "bad"}>{x.券有无 ? "在券" : "空"}</td>
              <td className={灯色(x.已对齐灯)}>{x.已对齐灯 ? "亮" : "灭"}</td>
              <td className={x.核对位 === "对齐世代空" ? "bad" : ""}>{x.核对位}</td>
              <td>{x.状态 || "—"}</td>
            </tr>
          ))}
          {!(rows?.现场?.length) && <tr><td colSpan={8} className="静">尚无券史。</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
