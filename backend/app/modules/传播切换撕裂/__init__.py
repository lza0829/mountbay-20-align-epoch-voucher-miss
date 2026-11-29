
"""传播切换撕裂：切换记账后异步对齐。

口径（贯彻其一之异步对齐）：
  1. 切换记账——本端先落新传播，同事务写入对端投影（停在切换前值，标未齐）
     与切换审计行（前传播/后传播/对端名空间键/提交时刻）。
  2. 异步对齐——对端投影随后由对齐动作推进到本端值；对齐完成前载界验标未齐，
     对端忙点闸不得把目标当已共享卸对端挂。
  3. 失败闭——切换与占忙/卸载并发时整笔回滚到切换前快照，并记回滚审计行，
     不留一端 shared 一端 private 的无账半截。

同源约定：载界验未齐徽标与校验口对齐态都读本模块的对端投影账。
对齐态枚举里的 ``pending`` 是「未齐」窗的线上别名，前端徽标与「未齐」同色码。
"""

from __future__ import annotations

import uuid

from app.modules import 对齐世代券 as 券

传播值 = ("private", "shared", "slave")


对齐态枚举 = ("已齐", "未齐", "pending")

建表 = """
CREATE TABLE IF NOT EXISTS 对端投影 (
  投影号 TEXT PRIMARY KEY,
  挂载号 TEXT NOT NULL,
  对端名空间键 TEXT NOT NULL,
  投影传播 TEXT NOT NULL,
  对齐态 TEXT NOT NULL DEFAULT '未齐',
  状态 TEXT NOT NULL DEFAULT '可见',
  提交时 TEXT NOT NULL,
  对齐时 TEXT NOT NULL DEFAULT '',
  卸载时 TEXT NOT NULL DEFAULT '',
  UNIQUE(挂载号, 对端名空间键)
);
CREATE TABLE IF NOT EXISTS 切换审计 (
  审计号 TEXT PRIMARY KEY,
  挂载号 TEXT NOT NULL,
  前传播 TEXT NOT NULL,
  后传播 TEXT NOT NULL,
  对端名空间键 TEXT NOT NULL,
  提交时刻 TEXT NOT NULL,
  结果 TEXT NOT NULL,
  说明 TEXT NOT NULL DEFAULT ''
);
"""


class 切换无对象(Exception):
    """404：挂载、名空间或投影不存在。"""


class 切换参数错(Exception):
    """400：请求参数不合法。"""


class 切换冲突(Exception):
    """409：与占忙/卸载/在途切换并发，失败闭。"""


class _占忙交错(Exception):
    """事务内复核忙点闸命中，触发整笔回滚。"""


def _新号(前缀: str) -> str:
    return f"{前缀}-{uuid.uuid4().hex[:8]}"


def _行(r) -> dict | None:
    return dict(r) if r is not None else None


def 挂载或空(c, 挂载号: str):
    return _行(c.execute("SELECT * FROM 挂载账 WHERE 挂载号=?", (挂载号,)).fetchone())


def 占用忙点数(c, 挂载号: str) -> int:
    return c.execute(
        "SELECT COUNT(*) n FROM 忙点闸 WHERE 挂载号=? AND 状态='占用'",
        (挂载号,),
    ).fetchone()["n"]


def 投影行(c, 挂载号: str, 对端名空间键: str):
    return _行(
        c.execute(
            "SELECT * FROM 对端投影 WHERE 挂载号=? AND 对端名空间键=?",
            (挂载号, 对端名空间键),
        ).fetchone()
    )


def 对齐态(c, 挂载号: str) -> str:
    """挂载级对齐态：任一可见投影未齐则未齐。载界验徽标同源。"""
    n = c.execute(
        "SELECT COUNT(*) n FROM 对端投影 WHERE 挂载号=? AND 状态='可见' AND 对齐态='未齐'",
        (挂载号,),
    ).fetchone()["n"]
    return "未齐" if n else "已齐"


def 对齐态对(c, 挂载号: str, 对端名空间键: str) -> str:
    """（挂载号, 对端）级对齐态：校验口同源。"""
    p = 投影行(c, 挂载号, 对端名空间键)
    if p and p["状态"] == "可见" and p["对齐态"] == "未齐":
        return "未齐"
    return "已齐"


def 未齐清单(c):
    rows = c.execute(
        "SELECT 挂载号,对端名空间键,投影传播,提交时 FROM 对端投影 "
        "WHERE 状态='可见' AND 对齐态='未齐' ORDER BY 提交时"
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        v = 券.当前券(c, d["挂载号"])
        if v:
            d["世代"] = v["世代"]
            d["对端水位印"] = v["对端水位印"]
            d["已对齐灯"] = bool(v["已对齐灯"])
            d["核对位"] = v["核对位"]
        out.append(d)
    return out


def 最新审计(c, 挂载号: str, 对端名空间键: str):
    return _行(
        c.execute(
            "SELECT * FROM 切换审计 WHERE 挂载号=? AND 对端名空间键=? ORDER BY rowid DESC LIMIT 1",
            (挂载号, 对端名空间键),
        ).fetchone()
    )


def 审计列表(c, 挂载号: str | None = None):
    if 挂载号:
        rows = c.execute("SELECT * FROM 切换审计 WHERE 挂载号=? ORDER BY rowid", (挂载号,)).fetchall()
    else:
        rows = c.execute("SELECT * FROM 切换审计 ORDER BY rowid").fetchall()
    return [dict(r) for r in rows]


def 投影列表(c, 挂载号: str | None = None):
    if 挂载号:
        rows = c.execute("SELECT * FROM 对端投影 WHERE 挂载号=? ORDER BY rowid", (挂载号,)).fetchall()
    else:
        rows = c.execute("SELECT * FROM 对端投影 ORDER BY rowid").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        v = 券.当前券(c, d["挂载号"])
        if v:
            d["世代"] = v["世代"]
            d["印面"] = v["印面"]
            d["对端水位印"] = v["对端水位印"]
            d["水位印前六位"] = (v["对端水位印"] or "")[:6]
            d["已对齐灯"] = bool(v["已对齐灯"])
            d["核对位"] = v["核对位"]
            d["折叠算法"] = 券.折叠算法名
        else:
            d["已对齐灯"] = False
            d["核对位"] = "对齐世代空" if 券.券史(c, d["挂载号"]) else "待核"
        out.append(d)
    return out


def _记审计(c, 挂载号, 前传播, 后传播, 对端名空间键, 提交时刻, 结果, 说明):
    c.execute(
        "INSERT INTO 切换审计(审计号,挂载号,前传播,后传播,对端名空间键,提交时刻,结果,说明) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (_新号("aud-"), 挂载号, 前传播, 后传播, 对端名空间键, 提交时刻, 结果, 说明),
    )


def 切换传播(c, 挂载号: str, 新传播: str, 对端名空间键: str, 时刻: str,
             印面: str = "", 持锁者: str = "", 邻槽券号: bool = False):
    """切换记账（同票世代臂）：本端落新传播 + 对端投影 + 审计行 + 对齐世代券，同一事务。

    世代真相只在对齐世代券表；再拨先核券，抽券 / 无在券券 → 对齐世代空整拒。
    事务内抢槽锁、邻槽券作废、fold-watermark-v1 水位印、同票落券；
    券补登 / 抢锁任一失败闭整票回滚到切换前，世代不得空加。
    """
    if 新传播 not in 传播值:
        raise 切换参数错("传播须为 private|shared|slave")
    m = 挂载或空(c, 挂载号)
    if not m:
        raise 切换无对象("挂载不存在")
    if m["状态"] != "已挂":
        raise 切换参数错("仅已挂可改传播")
    if not 对端名空间键:
        raise 切换参数错("缺对端名空间键")
    if 对端名空间键 == m["名空间键"]:
        raise 切换参数错("对端不得为本端名空间")
    if not 邻槽券号 and not c.execute(
        "SELECT 1 FROM 名空间册 WHERE 名空间键=?", (对端名空间键,)
    ).fetchone():
        raise 切换参数错("对端名空间不存在")
    前 = m["传播"]

    # 再拨闸（最高优先）：有券史却无在券券 → 对齐世代空整拒，不进事务、不动世代
    try:
        券.核再拨(c, 挂载号)
    except 券.对齐世代空:
        _记拒账(c, 挂载号, 前, 新传播, 对端名空间键, 时刻,
                f"{券.错码_对齐世代空}：抽券 / 无在券券后再拨，整拒不抬世代")
        raise

    if 前 == 新传播:
        raise 切换参数错("传播未变，无需切换")
    if 对齐态(c, 挂载号) == "未齐":
        raise 切换冲突("上一笔切换未齐，禁止并发切换")

    老券 = 券.当前券(c, 挂载号)
    新世代 = 券.当前世代(c, 挂载号) + 1
    面 = 印面 or 券.天干[(新世代 - 1) % len(券.天干)]
    持锁者 = 持锁者 or _新号("op-")

    # 邻槽券号进本槽请求牌面：拨档前先独立作废邻槽在券券（不随本票回滚）
    if 邻槽券号 and 对端名空间键 != 挂载号 and 券.券史(c, 对端名空间键):
        券.作废邻槽券(c, 挂载号, 对端名空间键)
        c.commit()

    c.execute("BEGIN IMMEDIATE")
    持锁成功 = False
    try:
        券.抢槽锁(c, 挂载号, 持锁者, 时刻)
        持锁成功 = True
        c.execute("UPDATE 挂载账 SET 传播=? WHERE 挂载号=?", (新传播, 挂载号))
        旧投影 = 投影行(c, 挂载号, 对端名空间键)
        if 旧投影:
            c.execute(
                "UPDATE 对端投影 SET 投影传播=?, 对齐态='未齐', 状态='可见', 提交时=?, 对齐时='', 卸载时='' "
                "WHERE 挂载号=? AND 对端名空间键=?",
                (前, 时刻, 挂载号, 对端名空间键),
            )
        else:
            c.execute(
                "INSERT INTO 对端投影(投影号,挂载号,对端名空间键,投影传播,对齐态,状态,提交时) "
                "VALUES (?,?,?,?,'未齐','可见',?)",
                (_新号("prj-"), 挂载号, 对端名空间键, 前, 时刻),
            )
        # 对端水位印：切换前票面（含本槽全部历史印面）fold-watermark-v1 折叠
        印面列 = [r["印面"] for r in 券.券史(c, 挂载号)] + [面]
        水位印 = 券.折叠印(印面列)
        券视图 = 券.同票落券(c, 挂载号, 对端名空间键, 新世代, 面, 水位印, 时刻)
        _记审计(
            c,
            挂载号,
            前,
            新传播,
            对端名空间键,
            时刻,
            "已提交未齐",
            f"同票世代臂：世代{老券['世代'] if 老券 else 0}→{新世代}，"
            f"对端水位印停在切换前票面（{券.折叠算法名}）",
        )
        n = 占用忙点数(c, 挂载号)
        if n:
            raise _占忙交错(n)
        c.commit()
    except 券.对齐世代冲突 as e:
        c.rollback()
        raise 切换冲突(f"抢锁打回，世代退抢前（世代仍为 {券.当前世代(c, 挂载号)}）：{e}") from e
    except 券._券回写失败 as e:
        c.rollback()
        _记拒账(c, 挂载号, 前, 新传播, 对端名空间键, 时刻, f"{e}；整票回退到切换前")
        raise 切换冲突(f"{券.错码_对齐世代空}：券回写失败，整票回退到切换前，传播牌不得单独亮新档") from e
    except _占忙交错 as e:
        c.rollback()
        _记审计(
            c,
            挂载号,
            前,
            前,
            对端名空间键,
            时刻,
            "已回滚",
            f"尝试切到 {新传播}；占忙/卸载并发（忙点 {e.args[0]} 个），整笔回滚到切换前快照",
        )
        c.commit()
        raise 切换冲突(f"切换与占忙/卸载并发，失败闭：已整笔回滚到切换前快照（忙点 {e.args[0]} 个）")
    finally:
        # 仅持锁者本人放锁；抢锁失败时不得误删他人持有的槽锁
        if 持锁成功:
            try:
                券.放槽锁(c, 挂载号)
                c.commit()
            except Exception:
                pass
    a = 最新审计(c, 挂载号, 对端名空间键)
    a.update({
        "世代": 券视图["世代"],
        "印面": 券视图["印面"],
        "对端水位印": 券视图["对端水位印"],
        "券号": 券视图["券号"],
        "已对齐灯": 券视图["已对齐灯"],
        "核对位": 券视图["核对位"],
        "折叠算法": 券.折叠算法名,
    })
    return a


def _记拒账(c, 挂载号, 前传播, 后传播, 对端名空间键, 时刻, 说明):
    """整拒留痕（独立事务，不抬世代、不动档位）。"""
    try:
        _记审计(c, 挂载号, 前传播, 后传播, 对端名空间键, 时刻, "已拒", 说明)
        c.commit()
    except Exception:
        c.rollback()


def 对齐投影(c, 挂载号: str, 对端名空间键: str, 时刻: str):
    """异步对齐：对端投影推进到本端传播值，记已对齐审计行。"""
    m = 挂载或空(c, 挂载号)
    if not m:
        raise 切换无对象("挂载不存在")
    p = 投影行(c, 挂载号, 对端名空间键)
    if not p or p["状态"] != "可见":
        raise 切换无对象("对端无可见投影")
    if p["对齐态"] != "未齐":
        raise 切换冲突("投影已齐，无需对齐")
    if m["状态"] != "已挂":
        raise 切换冲突("挂载已卸，投影无法对齐，失败闭")
    c.execute(
        "UPDATE 对端投影 SET 投影传播=?, 对齐态='已齐', 对齐时=? WHERE 投影号=?",
        (m["传播"], 时刻, p["投影号"]),
    )
    # 点灯口：已对齐灯仅在此点亮；下拉已对齐不抬世代数字
    券.点亮对齐灯(c, 挂载号)
    _记审计(
        c,
        挂载号,
        p["投影传播"],
        m["传播"],
        对端名空间键,
        时刻,
        "已对齐",
        "对端投影对齐到本端传播，对端可见新传播；已对齐灯亮，世代不变",
    )
    c.commit()
    out = 投影行(c, 挂载号, 对端名空间键)
    v = 券.当前券(c, 挂载号)
    if v:
        out["世代"] = v["世代"]
        out["对端水位印"] = v["对端水位印"]
        out["已对齐灯"] = bool(v["已对齐灯"])
        out["核对位"] = v["核对位"]
        out["折叠算法"] = 券.折叠算法名
    return out


def 对端卸载(c, 挂载号: str, 对端名空间键: str, 口径: str | None, 时刻: str):
    """对端忙点闸：按投影口径卸对端挂；未齐时禁止把目标当已共享卸。"""
    m = 挂载或空(c, 挂载号)
    if not m:
        raise 切换无对象("挂载不存在")
    p = 投影行(c, 挂载号, 对端名空间键)
    if not p or p["状态"] != "可见":
        raise 切换无对象("对端无可见投影")
    if 口径 and 口径 not in 传播值:
        raise 切换参数错("口径须为 private|shared|slave")
    已共享 = p["对齐态"] == "已齐" and p["投影传播"] == "shared"
    if 口径 == "shared" and not 已共享:
        raise 切换冲突("投影未齐或非 shared，禁止把目标当已共享卸对端挂")
    n = 占用忙点数(c, 挂载号)
    if n:
        raise 切换冲突(f"忙点占用中({n})，拒绝对端卸载")
    实际口径 = 口径 or p["投影传播"]
    c.execute("UPDATE 对端投影 SET 状态='已卸', 卸载时=? WHERE 投影号=?", (时刻, p["投影号"]))
    c.commit()
    return {
        "挂载号": 挂载号,
        "对端名空间键": 对端名空间键,
        "实际口径": 实际口径,
        "投影状态": "已卸",
        "卸载时": 时刻,
    }


def 校验(c, 挂载号: str, 对端名空间键: str):
    """校验口：切换前传播、切换后传播、对端可见否、对齐态、valid。"""
    m = 挂载或空(c, 挂载号)
    if not m:
        raise 切换无对象("挂载不存在")
    a = 最新审计(c, 挂载号, 对端名空间键)
    p = 投影行(c, 挂载号, 对端名空间键)
    前 = a["前传播"] if a else m["传播"]
    后 = a["后传播"] if a else m["传播"]
    态 = 对齐态对(c, 挂载号, 对端名空间键)
    可见 = bool(p and p["状态"] == "可见" and p["对齐态"] == "已齐" and p["投影传播"] == 后)
    issues = []
    if m["传播"] != 后:
        issues.append("挂载账传播与审计后传播不符")
    if a and a["结果"] == "已回滚" and m["传播"] != a["前传播"]:
        issues.append("回滚后未回到切换前快照")
    if p and p["状态"] == "可见":
        if not a:
            issues.append("投影无审计，无账半截")
        if p["对齐态"] == "未齐" and p["投影传播"] != 前:
            issues.append("未齐投影未停在切换前值，半截共享")
        if p["对齐态"] == "已齐" and p["投影传播"] != m["传播"]:
            issues.append("已齐投影与本端传播不符")
    券视图 = 券.核券(c, 挂载号)
    if not 券视图["券有无"] and 券.券史(c, 挂载号):
        issues.append(f"{券.错码_对齐世代空}：再拨档整拒，不得宣称档位与对端印已对齐")
    return {
        "挂载号": 挂载号,
        "对端名空间键": 对端名空间键,
        "切换前传播": 前,
        "切换后传播": 后,
        "对端可见否": 可见,
        "对齐态": 态,
        "槽号": 挂载号,
        "世代": 券视图["世代"],
        "印面": 券视图["印面"],
        "对端水位印": 券视图["对端水位印"],
        "水位印前六位": 券视图["水位印前六位"],
        "券有无": 券视图["券有无"],
        "已对齐灯": 券视图["已对齐灯"],
        "核对位": 券视图["核对位"],
        "折叠算法": 券.折叠算法名,
        "错码": 券.错码_对齐世代空 if not 券视图["券有无"] and 券.券史(c, 挂载号) else "",
        "valid": not issues,
        "issues": issues,
    }
