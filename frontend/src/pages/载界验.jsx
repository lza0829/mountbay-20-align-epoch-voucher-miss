import React, { useEffect, useState } from "react";
import { get } from "../api.js";

export default function 载界验() {
  const [v, setV] = useState(null);
  const [err, setErr] = useState("");
  const load = () => get("/载界验").then(setV).catch((e) => setErr(String(e)));
  useEffect(() => { load(); }, []);
  return (
    <div className="牌">
      <h2>载界验</h2>
      <p>核对名空间、挂载与忙点账是否自洽；未齐徽标读对端投影账。</p>
      <div className="行"><button onClick={load}>重新核对</button></div>
      {err && <p className="bad">{err}</p>}
      {v && (
        <>
          <p className={v.valid ? "ok" : "bad"}>{v.valid ? "通过" : "未过"} · {v.说明}</p>
          <div className="格网">
            <div className="格"><span className="静">名空间</span><b>{v.名空间数}</b></div>
            <div className="格"><span className="静">已挂</span><b>{v.已挂数}</b></div>
            <div className="格"><span className="静">忙点</span><b>{v.忙点数}</b></div>
            <div className="格">
              <span className="静">对齐态</span>
              <b className={v.对齐态 === "已齐" ? "ok" : "pending"}>{v.对齐态}</b>
            </div>
            <div className="格">
              <span className="静">未齐</span>
              <b className={v.未齐数 ? "pending" : "ok"}>{v.未齐数}</b>
            </div>
          </div>
          {v.世代缺口?.length > 0 && (
            <table className="表" style={{ marginTop: "0.9rem" }}>
              <thead>
              <tr><th>槽号</th><th>世代</th><th>水位印前六位</th><th>已对齐灯</th><th>错码</th></tr>
              </thead>
              <tbody>
              {v.世代缺口.map((g) => (
                <tr key={g.槽号}>
                  <td className="path">{g.槽号}</td>
                  <td>{g.世代}</td>
                  <td className="path">{g.水位印前六位 || "—"}</td>
                  <td className="pending">灭</td>
                  <td className="bad">{g.错码}</td>
                </tr>
              ))}
              </tbody>
            </table>
          )}
          <p className="静" style={{ marginTop: "0.8rem" }}>
            臂：{v.臂}｜折叠算法：{v.折叠算法}｜错码：{v.错码}
          </p>
        </>
      )}
    </div>
  );
}
