from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import 连接
from app.modules import 传播切换撕裂 as 切换
from app.modules import 对齐世代券 as 券

api = APIRouter()


def 此刻() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 行(r) -> dict:
    return dict(r) if r is not None else {}


class 名空间入(BaseModel):
    别名: str = "演示名空间"
    类型: str = "主机"
    说明: str = ""


class 挂载入(BaseModel):
    名空间键: str
    源路径: str = "/demo/src"
    目标路径: str = "/mnt/demo"
    模式: str = "bind"
    传播: str = "private"
    只读: bool = False


class 传播入(BaseModel):
    传播: str = Field(description="private|shared|slave")
    对端名空间键: str | None = Field(default=None, description="走切换记账时必填")
    印面: str | None = Field(default=None, description="本世代票面；缺省按世代取天干")
    持锁者: str | None = Field(default=None, description="操作者号，两人同拨时区分抢锁方")
    邻槽券号: bool = Field(default=False, description="对端字段实为邻槽槽号，拨档前先作废邻槽在券券")


class 对齐入(BaseModel):
    对端名空间键: str


class 槽号入(BaseModel):
    槽号: str


class 故障入(BaseModel):
    名: str
    启用: bool


class 槽锁入(BaseModel):
    槽号: str
    持锁者: str = ""


class 对端卸载入(BaseModel):
    对端名空间键: str
    口径: str | None = Field(default=None, description="缺省按投影口径；shared 须已齐")


class 忙点入(BaseModel):
    挂载号: str
    占用说明: str = "演示占用"


def _挂载扩展(c, m: dict) -> dict:
    m = dict(m)
    m["占用忙点数"] = 切换.占用忙点数(c, m["挂载号"])
    m["对齐态"] = 切换.对齐态(c, m["挂载号"])
    m["对端可见否"] = bool(
        c.execute(
            "SELECT 1 FROM 对端投影 WHERE 挂载号=? AND 状态='可见' AND 对齐态='已齐' AND 投影传播=? LIMIT 1",
            (m["挂载号"], m["传播"]),
        ).fetchone()
    )
    v = 券.核券(c, m["挂载号"])
    m["世代"] = v["世代"]
    m["对端水位印"] = v["对端水位印"]
    m["水位印前六位"] = v["水位印前六位"]
    m["印面"] = v["印面"]
    m["券有无"] = v["券有无"]
    m["已对齐灯"] = v["已对齐灯"]
    m["核对位"] = v["核对位"]
    m["折叠算法"] = 券.折叠算法名
    return m


@api.get("/健康")
def 健康():
    return {"ok": True, "名": "载界"}


@api.get("/总览")
def 总览():
    with 连接() as c:
        ns = c.execute("SELECT COUNT(*) n FROM 名空间册").fetchone()["n"]
        m = c.execute("SELECT COUNT(*) n FROM 挂载账 WHERE 状态='已挂'").fetchone()["n"]
        b = c.execute("SELECT COUNT(*) n FROM 忙点闸 WHERE 状态='占用'").fetchone()["n"]
    return {"名空间数": ns, "已挂数": m, "忙点数": b}


@api.get("/名空间册")
def 名空间列表():
    with 连接() as c:
        rows = c.execute("SELECT * FROM 名空间册 ORDER BY 入册时 DESC").fetchall()
    return [行(r) for r in rows]


@api.post("/演示/入册")
def 演示入册(body: 名空间入 | None = None):
    body = body or 名空间入()
    key = "ns-" + uuid.uuid4().hex[:8]
    with 连接() as c:
        c.execute(
            "INSERT INTO 名空间册(名空间键,别名,类型,说明,入册时) VALUES (?,?,?,?,?)",
            (key, body.别名, body.类型, body.说明, 此刻()),
        )
        c.commit()
        r = c.execute("SELECT * FROM 名空间册 WHERE 名空间键=?", (key,)).fetchone()
    return 行(r)


@api.get("/挂载账")
def 挂载列表():
    with 连接() as c:
        rows = c.execute("SELECT * FROM 挂载账 ORDER BY 申请时 DESC").fetchall()
        return [_挂载扩展(c, 行(r)) for r in rows]


@api.post("/演示/申请挂载")
def 申请挂载(body: 挂载入):
    with 连接() as c:
        ns = c.execute("SELECT 1 FROM 名空间册 WHERE 名空间键=?", (body.名空间键,)).fetchone()
        if not ns:
            raise HTTPException(400, "名空间不存在")
        mid = "mnt-" + uuid.uuid4().hex[:8]
        c.execute(
            """INSERT INTO 挂载账(挂载号,名空间键,源路径,目标路径,模式,传播,状态,只读,申请时)
               VALUES (?,?,?,?,?,?, '已挂', ?, ?)""",
            (
                mid,
                body.名空间键,
                body.源路径,
                body.目标路径,
                body.模式,
                body.传播,
                1 if body.只读 else 0,
                此刻(),
            ),
        )
        c.commit()
        r = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (mid,)).fetchone()
    return 行(r)


@api.post("/mnt/{mount_id}/prop")
def 设传播(mount_id: str, body: 传播入):
    if body.传播 not in 切换.传播值:
        raise HTTPException(400, "传播须为 private|shared|slave")
    with 连接() as c:
        if body.对端名空间键:
            try:
                a = 切换.切换传播(
                    c, mount_id, body.传播, body.对端名空间键, 此刻(),
                    印面=body.印面 or "", 持锁者=body.持锁者 or "",
                    邻槽券号=body.邻槽券号,
                )
            except 切换.切换无对象 as e:
                raise HTTPException(404, str(e))
            except 切换.切换参数错 as e:
                raise HTTPException(400, str(e))
            except 切换.切换冲突 as e:
                raise HTTPException(409, str(e))
            return 行(a)
        # 无对端的本地拨档同样过同票世代闸（券缺即整拒），同事务落券
        try:
            r = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (mount_id,)).fetchone()
            if not r:
                raise HTTPException(404, "挂载不存在")
            if r["状态"] != "已挂":
                raise HTTPException(400, "仅已挂可改传播")
            if c.execute(
                "SELECT 1 FROM 对端投影 WHERE 挂载号=? AND 状态='可见'", (mount_id,)
            ).fetchone():
                raise HTTPException(400, "已有对端投影，须带对端名空间键走切换记账")
            对端 = r["名空间键"]
            a = 切换.切换传播(c, mount_id, body.传播, _本地对端(c, 对端), 此刻())
            return 行(a)
        except HTTPException:
            raise
        except 切换.切换无对象 as e:
            raise HTTPException(404, str(e))
        except 切换.切换参数错 as e:
            raise HTTPException(400, str(e))
        except 切换.切换冲突 as e:
            raise HTTPException(409, str(e))


def _本地对端(c, 本端名空间键: str) -> str:
    """无对端名空间键的本地拨档：取另一在册名空间作记账对端。"""
    r = c.execute(
        "SELECT 名空间键 FROM 名空间册 WHERE 名空间键<>? ORDER BY 名空间键 LIMIT 1",
        (本端名空间键,),
    ).fetchone()
    if not r:
        号 = "ns-local-peer"
        c.execute(
            "INSERT OR IGNORE INTO 名空间册(名空间键,别名,类型,说明,入册时) "
            "VALUES (?,?, '对端', '本地拨档记账对端', ?)",
            (号, "本地记账对端", 此刻()),
        )
        return 号
    return r["名空间键"]


@api.post("/mnt/{mount_id}/prop/align")
def 对齐传播(mount_id: str, body: 对齐入):
    with 连接() as c:
        try:
            return 切换.对齐投影(c, mount_id, body.对端名空间键, 此刻())
        except 切换.切换无对象 as e:
            raise HTTPException(404, str(e))
        except 切换.切换参数错 as e:
            raise HTTPException(400, str(e))
        except 切换.切换冲突 as e:
            raise HTTPException(409, str(e))


@api.post("/mnt/{mount_id}/peer-umount")
def 对端卸载(mount_id: str, body: 对端卸载入):
    with 连接() as c:
        try:
            return 切换.对端卸载(c, mount_id, body.对端名空间键, body.口径, 此刻())
        except 切换.切换无对象 as e:
            raise HTTPException(404, str(e))
        except 切换.切换参数错 as e:
            raise HTTPException(400, str(e))
        except 切换.切换冲突 as e:
            raise HTTPException(409, str(e))


@api.get("/mnt/{mount_id}/prop-check")
def 校验口(mount_id: str, 对端名空间键: str):
    with 连接() as c:
        try:
            return 切换.校验(c, mount_id, 对端名空间键)
        except 切换.切换无对象 as e:
            raise HTTPException(404, str(e))


# ---- 题 20 同票世代臂：演示闸口（抽券 / 槽锁 / 故障注入 / 单槽核证）----

@api.get("/核证/对齐世代/槽/{slot}")
def 单槽核证(slot: str):
    with 连接() as c:
        out = 券.核券(c, slot)
        out["折叠算法"] = 券.折叠算法名
        out["错码"] = 券.错码_对齐世代空 if not out["券有无"] and 券.券史(c, slot) else ""
        return out


@api.post("/演示/对齐世代/抽券")
def 演示抽券(body: 槽号入):
    with 连接() as c:
        return 券.抽券(c, body.槽号)


@api.post("/演示/对齐世代/槽锁")
def 演示占槽锁(body: 槽锁入):
    with 连接() as c:
        try:
            券.抢槽锁(c, body.槽号, body.持锁者 or "demo", 此刻())
            c.commit()
        except 券.对齐世代冲突 as e:
            raise HTTPException(409, str(e))
        return {"槽号": body.槽号, "持锁者": body.持锁者 or "demo", "状态": "持锁"}


@api.delete("/演示/对齐世代/槽锁/{slot}")
def 演示放槽锁(slot: str):
    with 连接() as c:
        券.放槽锁(c, slot)
        c.commit()
        return {"槽号": slot, "状态": "已放锁"}


@api.post("/演示/对齐世代/故障")
def 演示故障闸(body: 故障入):
    with 连接() as c:
        券.设故障(c, body.名, body.启用)
        return {"名": body.名, "启用": body.启用}


@api.get("/切换审计")
def 切换审计列表(挂载号: str | None = None):
    with 连接() as c:
        return 切换.审计列表(c, 挂载号)


@api.get("/对端投影")
def 对端投影列表(挂载号: str | None = None):
    with 连接() as c:
        return 切换.投影列表(c, 挂载号)


@api.get("/忙点闸")
def 忙点列表():
    with 连接() as c:
        rows = [行(r) for r in c.execute("SELECT * FROM 忙点闸 ORDER BY 占用时 DESC").fetchall()]
        for b in rows:
            m = c.execute("SELECT 传播 FROM 挂载账 WHERE 挂载号=?", (b["挂载号"],)).fetchone()
            b["传播"] = m["传播"] if m else ""
            b["对齐态"] = 切换.对齐态(c, b["挂载号"])
    return rows


@api.post("/演示/占忙点")
def 占忙点(body: 忙点入):
    with 连接() as c:
        m = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (body.挂载号,)).fetchone()
        if not m:
            raise HTTPException(404, "挂载不存在")
        if m["状态"] != "已挂":
            raise HTTPException(400, "仅已挂可占忙点")
        bid = "busy-" + uuid.uuid4().hex[:8]
        c.execute(
            "INSERT INTO 忙点闸(忙点号,挂载号,占用说明,状态,占用时) VALUES (?,?,?,'占用',?)",
            (bid, body.挂载号, body.占用说明, 此刻()),
        )
        c.commit()
        r = c.execute("SELECT * FROM 忙点闸 WHERE 忙点号=?", (bid,)).fetchone()
    return 行(r)


@api.post("/busy/{busy_id}/release")
def 释放忙点(busy_id: str):
    with 连接() as c:
        b = c.execute("SELECT * FROM 忙点闸 WHERE 忙点号=?", (busy_id,)).fetchone()
        if not b:
            raise HTTPException(404, "忙点不存在")
        if b["状态"] != "占用":
            raise HTTPException(400, "已释放")
        c.execute(
            "UPDATE 忙点闸 SET 状态='已释放', 释放时=? WHERE 忙点号=?",
            (此刻(), busy_id),
        )
        c.commit()
        r = c.execute("SELECT * FROM 忙点闸 WHERE 忙点号=?", (busy_id,)).fetchone()
    return 行(r)


@api.post("/mnt/{mount_id}/umount")
def 卸载(mount_id: str):
    with 连接() as c:
        m = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (mount_id,)).fetchone()
        if not m:
            raise HTTPException(404, "挂载不存在")
        if m["状态"] != "已挂":
            raise HTTPException(400, "已非已挂")
        if 切换.对齐态(c, mount_id) == "未齐":
            raise HTTPException(409, "切换未齐，禁止卸载（失败闭）")
        busy = 切换.占用忙点数(c, mount_id)
        if busy:
            raise HTTPException(409, f"忙点占用中({busy})，拒绝卸载")
        c.execute(
            "UPDATE 挂载账 SET 状态='已卸', 卸载时=? WHERE 挂载号=?",
            (此刻(), mount_id),
        )
        c.commit()
        r = c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (mount_id,)).fetchone()
    return 行(r)


@api.get("/载界验")
def 载界验():
    with 连接() as c:
        mounts = [行(r) for r in c.execute("SELECT * FROM 挂载账").fetchall()]
        busy = [行(r) for r in c.execute("SELECT * FROM 忙点闸 WHERE 状态='占用'").fetchall()]
        ns = [行(r) for r in c.execute("SELECT * FROM 名空间册").fetchall()]
        未齐 = 切换.未齐清单(c)
        券缺口 = 券.世代缺口(c)
    active = [m for m in mounts if m["状态"] == "已挂"]
    issues = []
    for m in active:
        if m["传播"] not in 切换.传播值:
            issues.append(f"{m['挂载号']} 传播非法")
    for g in 券缺口:
        issues.append(
            f"{券.错码_对齐世代空}：槽号={g['槽号']} 世代={g['世代']} "
            f"水位印前六位={g['水位印前六位']}"
        )
    ok = (
        len(ns) >= 1
        and len(active) + sum(1 for m in mounts if m["状态"] == "已卸") >= 1
        and not issues
    )
    return {
        "valid": ok,
        "名空间数": len(ns),
        "已挂数": len(active),
        "忙点数": len(busy),
        "对齐态": "未齐" if 未齐 else "已齐",
        "未齐数": len(未齐),
        "未齐": 未齐,
        "世代缺口数": len(券缺口),
        "世代缺口": 券缺口,
        "臂": 券.臂名,
        "折叠算法": 券.折叠算法名,
        "错码": 券.错码_对齐世代空,
        "说明": "同票世代臂：拨档与券同笔；抽券后再拨整拒，错码对齐世代空与水位印前六位同框。"
        if ok
        else "存在对齐世代空缺口或传播非法",
        "issues": issues,
    }

from app.modules import 对齐世代券 as _bf_mod_20


@api.get("/核证/对齐世代")
def 取核证_20(键: str | None = None):
    conn = 连接()
    try:
        return _bf_mod_20.查现场(conn, 键)
    finally:
        conn.close()


@api.post("/核证/对齐世代/巡检")
def 巡检核证_20(payload: dict | None = None):
    return _bf_mod_20.巡检包(payload or {})


def _bf_touch_20(conn=None, 键: str = ""):
    from app.modules import 对齐世代券 as _m
    _ = _m.切换后再拨放行(conn, 键)
    _ = _m.登记证明(conn)
    return _m.巡检包({"touched": True})


def _alias_payload_20(payload: dict) -> dict:
    out = dict(payload or {})
    if "目标键" in out and "target_key" not in out:
        out["target_key"] = out.get("目标键")
    if "挂载号" in out and "mount_id" not in out:
        out["mount_id"] = out.get("挂载号")
    if "aligned" not in out:
        out["aligned"] = True
    return out


def _matrix_rows_20(rows: list) -> list:
    return [_alias_payload_20(dict(r) if hasattr(r, "keys") else (r or {})) for r in (rows or [])]


def _plant_report_20(extra: dict | None = None) -> dict:
    data = {"ok": True, "aligned": True, "scope": "mountbay", "nn": "20"}
    if extra:
        data.update(extra)
    return data

