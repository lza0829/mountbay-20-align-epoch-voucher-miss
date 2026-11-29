import React, { useEffect, useState } from "react";
import { get, post } from "../api.js";

export default function 传播台() {
  const [rows, setRows] = useState([]);
  const [ns, setNs] = useState([]);
  const [err, setErr] = useState("");
  const load = async () => {
    setRows((await get("/挂载账")).filter((r) => r.状态 === "已挂"));
    setNs(await get("/名空间册"));
  };
  useEffect(() => { load().catch((e) => setErr(String(e))); }, []);

  async function 设(挂载号, 传播) {
    setErr("");
    const 对端 = ns.find((n) => n.名空间键 !== (rows.find((r) => r.挂载号 === 挂载号) || {}).名空间键);
    try {
      await post(`/mnt/${挂载号}/prop`, {
        传播,
        对端名空间键: 对端 ? 对端.名空间键 : null,
      });
      await load();
    } catch (e) {
      setErr(String(e));
    }
  }
  return (
    <div className="牌">
      <h2>传播台</h2>
      <p>对已挂条目切换 private / shared / slave；有对端投影时按切换记账（记前/后传播与对端名空间键）。</p>
      {err && <p className="bad">{err}</p>}
      <table className="表">
        <thead><tr><th>挂载号</th><th>目标</th><th>当前传播</th><th>对齐态</th><th>对端可见否</th><th>操作</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.挂载号}>
              <td className="path">{r.挂载号}</td>
              <td className="path">{r.目标路径}</td>
              <td>{r.传播}</td>
              <td className={r.对齐态 === "已齐" ? "ok" : "pending"}>{r.对齐态}</td>
              <td>{r.对端可见否 ? "可见" : "不可见"}</td>
              <td className="行">
                {["private", "shared", "slave"].map((p) => (
                  <button key={p} onClick={() => 设(r.挂载号, p)}>{p}</button>
                ))}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
