import React, { useEffect, useState } from "react";
import { get, post } from "../api.js";

const 对齐态色 = (态) => (态 === "已齐" ? "ok" : "pending");

export default function 传播切换() {
  const [mounts, setMounts] = useState([]);
  const [ns, setNs] = useState([]);
  const [挂载号, set挂载号] = useState("mnt-a01");
  const [对端, set对端] = useState("ns-b");
  const [持锁者, set持锁者] = useState("op-a");
  const [校验, set校验] = useState(null);
  const [审计, set审计] = useState([]);
  const [投影, set投影] = useState([]);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const load = async () => {
    const [m, n] = await Promise.all([get("/挂载账"), get("/名空间册")]);
    setMounts(m);
    setNs(n);
    if (!n.find((x) => x.名空间键 === 对端) && n.length) set对端(n[0].名空间键);
  };

  const 同票 = async () => {
    if (!挂载号 || !对端) return;
    const q = `挂载号=${encodeURIComponent(挂载号)}`;
    set审计(await get(`/切换审计?${q}`));
    set投影(await get(`/对端投影?${q}`));
    try {
      set校验(await get(`/mnt/${挂载号}/prop-check?对端名空间键=${encodeURIComponent(对端)}`));
    } catch (e) {
      set校验(null);
      setErr("校验口：" + String(e));
    }
  };

  useEffect(() => {
    load().catch((e) => setErr(String(e)));
  }, []);
  useEffect(() => {
    同票().catch((e) => setErr(String(e)));
  }, [挂载号, 对端]);

  async function 切换(传播) {
    setMsg("");
    setErr("");
    try {
      const a = await post(`/mnt/${挂载号}/prop`, {
        传播, 对端名空间键: 对端, 持锁者: 持锁者 || undefined,
      });
      setMsg(`同票落券：${a.前传播} → ${a.后传播}｜世代${a.世代} 印面${a.印面}｜${a.结果}`);
    } catch (e) {
      setMsg("切换失败闭（整拒/回退）：" + String(e));
    }
    await 同票();
    await load();
  }
  async function 对齐() {
    try {
      const p = await post(`/mnt/${挂载号}/prop/align`, { 对端名空间键: 对端 });
      setMsg(`对齐完成：${p.投影传播} @ ${p.对齐时}`);
    } catch (e) {
      setMsg("对齐被拒：" + String(e));
    }
    await 同票();
  }
  async function 对端卸载() {
    try {
      const r = await post(`/mnt/${挂载号}/peer-umount`, { 对端名空间键: 对端, 口径: "shared" });
      setMsg(`对端卸载：口径 ${r.实际口径} → ${r.投影状态}`);
    } catch (e) {
      setMsg("对端卸载被拒：" + String(e));
    }
    await 同票();
  }

  const 当前 = mounts.find((m) => m.挂载号 === 挂载号);

  return (
    <div>
      <div className="牌">
        <h2>传播切换 · 撕裂</h2>
        <p>
          private → shared 先落「未齐」投影并记切换审计；对端占忙则整笔回滚。
          未齐徽标与 pending 同色码，未齐期间不许当已共享卸挂。
        </p>
        <div className="行">
          <select value={挂载号} onChange={(e) => set挂载号(e.target.value)}>
            {mounts.map((m) => (
              <option key={m.挂载号} value={m.挂载号}>
                {m.挂载号} · {m.传播} · {m.状态}
              </option>
            ))}
          </select>
          <select value={对端} onChange={(e) => set对端(e.target.value)}>
            {ns.map((n) => (
              <option key={n.名空间键} value={n.名空间键}>
                {n.名空间键} · {n.别名}
              </option>
            ))}
          </select>
          <input
            value={持锁者}
            onChange={(e) => set持锁者(e.target.value)}
            placeholder="持锁者（两人同拨区分甲乙）"
            style={{ minWidth: "11rem" }}
          />
          <button onClick={() => 切换("shared")}>切 shared</button>
          <button onClick={() => 切换("private")}>切 private</button>
          <button onClick={对齐}>对齐对端投影</button>
          <button onClick={对端卸载}>对端卸载（shared 口径）</button>
        </div>
        {msg && <p className="静">{msg}</p>}
        {err && <p className="bad">{err}</p>}
        {当前 && (
          <>
            <div className="格网">
              <div className="格"><span className="静">当前档（传播）</span><b>{当前.传播}</b></div>
              <div className="格">
                <span className="静">世代</span>
                <b className="path">{当前.世代 ?? 0}</b>
              </div>
              <div className="格">
                <span className="静">对端水位印（前六位）</span>
                <b className="path">{当前.水位印前六位 || "—"}</b>
              </div>
              <div className="格">
                <span className="静">已对齐灯</span>
                <b className={当前.已对齐灯 ? "ok" : "pending"}>{当前.已对齐灯 ? "亮" : "灭"}</b>
              </div>
              <div className="格">
                <span className="静">核对位</span>
                <b className={当前.核对位 === "对齐世代空" ? "bad" : ""}>{当前.核对位}</b>
              </div>
              <div className="格">
                <span className="静">券有无</span>
                <b className={当前.券有无 ? "ok" : "bad"}>{当前.券有无 ? "在券" : "空"}</b>
              </div>
            </div>
            <p className="静">
              折叠算法：{当前.折叠算法}｜同票世代臂：拨档与券同笔，抽券后再拨整拒，点灯不抬世代。
            </p>
            <div className="格网">
              <div className="格"><span className="静">本端传播</span><b>{当前.传播}</b></div>
              <div className="格">
                <span className="静">对齐态</span>
                <b className={对齐态色(当前.对齐态)}>{当前.对齐态}</b>
              </div>
              <div className="格">
                <span className="静">对端可见否</span>
                <b>{当前.对端可见否 ? "可见" : "不可见"}</b>
              </div>
              <div className="格"><span className="静">占用忙点</span><b>{当前.占用忙点数}</b></div>
            </div>
          </>
        )}
      </div>

      <div className="牌">
        <h2>校验口 · 同票</h2>
        <p>切换前传播、切换后传播、对端可见否、对齐态与 valid 与下方两账同挂载号。</p>
        {校验 ? (
          <>
            <p className={校验.valid ? "ok" : "bad"}>
              {校验.valid ? "valid" : "未过"} · {校验.挂载号} ↔ {校验.对端名空间键}
            </p>
            <div className="格网">
              <div className="格"><span className="静">切换前传播</span><b>{校验.切换前传播}</b></div>
              <div className="格"><span className="静">切换后传播</span><b>{校验.切换后传播}</b></div>
              <div className="格"><span className="静">对端可见否</span><b>{校验.对端可见否 ? "可见" : "不可见"}</b></div>
              <div className="格">
                <span className="静">对齐态</span>
                <b className={对齐态色(校验.对齐态)}>{校验.对齐态}</b>
              </div>
              <div className="格"><span className="静">世代</span><b>{校验.世代 ?? 0}</b></div>
              <div className="格">
                <span className="静">水位印前六位</span>
                <b className="path">{校验.水位印前六位 || "—"}</b>
              </div>
              <div className="格">
                <span className="静">券有无</span>
                <b className={校验.券有无 ? "ok" : "bad"}>{校验.券有无 ? "在券" : "空"}</b>
              </div>
              <div className="格">
                <span className="静">已对齐灯</span>
                <b className={校验.已对齐灯 ? "ok" : "pending"}>{校验.已对齐灯 ? "亮" : "灭"}</b>
              </div>
              <div className="格">
                <span className="静">核对位</span>
                <b className={校验.核对位 === "对齐世代空" ? "bad" : ""}>{校验.核对位}</b>
              </div>
            </div>
            {校验.错码 && <p className="bad">错码：{校验.错码}｜折叠算法：{校验.折叠算法}</p>}
            {校验.issues?.length > 0 && <p className="bad">{校验.issues.join("；")}</p>}
          </>
        ) : (
          <p className="静">尚无对齐态（该挂载/对端组合还没有切换审计）。</p>
        )}
      </div>

      <div className="牌">
        <h2>切换审计</h2>
        <table className="表">
          <thead>
            <tr><th>审计号</th><th>挂载号</th><th>前传播</th><th>后传播</th><th>对端名空间键</th><th>结果</th><th>提交时刻</th><th>说明</th></tr>
          </thead>
          <tbody>
            {审计.map((a) => (
              <tr key={a.审计号}>
                <td className="path">{a.审计号}</td>
                <td className="path">{a.挂载号}</td>
                <td>{a.前传播}</td>
                <td>{a.后传播}</td>
                <td className="path">{a.对端名空间键}</td>
                <td className={a.结果 === "已回滚" ? "bad" : ""}>{a.结果}</td>
                <td className="静">{a.提交时刻}</td>
                <td className="静">{a.说明}</td>
              </tr>
            ))}
            {!审计.length && <tr><td colSpan={8} className="静">无审计行</td></tr>}
          </tbody>
        </table>
      </div>

      <div className="牌">
        <h2>对端投影 · 对端画面</h2>
        <table className="表">
          <thead>
            <tr>
              <th>投影号</th><th>挂载号</th><th>对端名空间键</th><th>投影传播</th>
              <th>对齐态</th><th>世代</th><th>水位印前六位</th><th>已对齐灯</th><th>核对位</th>
              <th>状态</th><th>提交时</th><th>对齐时</th>
            </tr>
          </thead>
          <tbody>
            {投影.map((p) => (
              <tr key={p.投影号}>
                <td className="path">{p.投影号}</td>
                <td className="path">{p.挂载号}</td>
                <td className="path">{p.对端名空间键}</td>
                <td>{p.投影传播}</td>
                <td className={对齐态色(p.对齐态)}>{p.对齐态}</td>
                <td>{p.世代 ?? "—"}</td>
                <td className="path">{p.水位印前六位 || "—"}</td>
                <td className={p.已对齐灯 ? "ok" : "pending"}>{p.已对齐灯 ? "亮" : "灭"}</td>
                <td className={p.核对位 === "对齐世代空" ? "bad" : ""}>{p.核对位}</td>
                <td>{p.状态}</td>
                <td className="静">{p.提交时}</td>
                <td className="静">{p.对齐时 || "—"}</td>
              </tr>
            ))}
            {!投影.length && <tr><td colSpan={12} className="静">无对端投影（回滚后不留可见投影）</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
