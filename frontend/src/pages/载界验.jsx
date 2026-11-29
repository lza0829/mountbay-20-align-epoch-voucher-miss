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
          {v.未齐?.length > 0 && (
            <table className="表" style={{ marginTop: "0.9rem" }}>
              <thead><tr><th>挂载号</th><th>对端名空间键</th><th>投影传播</th><th>提交时</th><th>徽标</th></tr></thead>
              <tbody>
                {v.未齐.map((x) => (
                  <tr key={`${x.挂载号}-${x.对端名空间键}`}>
                    <td className="path">{x.挂载号}</td>
                    <td className="path">{x.对端名空间键}</td>
                    <td>{x.投影传播}</td>
                    <td className="静">{x.提交时}</td>
                    <td className="pending">未齐 · pending</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}
    </div>
  );
}
