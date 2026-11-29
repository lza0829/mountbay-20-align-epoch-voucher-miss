"""对齐世代券（题 20）——同票世代臂（钉死的唯一收口，禁双写）。

拍板：两套世代收口只钉「同票世代臂」，不实现「缺口水位臂」。

不变量：
  1. 同票——拨档（挂载账传播变更）与对齐世代券必须同一事务同笔落库；
     券补登 / 抢锁任一步失败，整票回滚到切换前，世代不得空加。
  2. 抽券后再拨整拒——槽号存在券史却无在券券时，任何再拨档一律 409，
     错码「对齐世代空」；不存在「可拨但已对齐灯灭」的第二套写法。
  3. 世代真相唯一——世代数字只存本模块的对齐世代券表，挂载账不设世代列，
     其他模块不得自行累加世代。
  4. 对端水位印——同票写入切换前对端可见票面的折叠印（fold-watermark-v1）；
     世代抬高而水位印仍为空，整票退。
  5. 已对齐灯——券落库即灭（未齐），仅由对齐动作点亮；下拉已对齐不抬世代。
"""

from __future__ import annotations

import hashlib
import uuid

启用 = True
题号 = "20"
kind = "align-epoch"
臂名 = "同票世代臂"
折叠算法名 = "fold-watermark-v1"
错码_对齐世代空 = "对齐世代空"

天干 = "甲乙丙丁戊己庚辛壬癸"
券状态 = ("在券", "已作废", "抽券")
核对位枚举 = ("待核", "券档同票", "对齐点亮", "对齐世代空", "整票回退")

建表 = """
CREATE TABLE IF NOT EXISTS 对齐世代券表 (
  编号 INTEGER PRIMARY KEY AUTOINCREMENT,
  券号 TEXT NOT NULL UNIQUE,
  槽号 TEXT NOT NULL,
  对端名空间键 TEXT NOT NULL DEFAULT '',
  世代 INTEGER NOT NULL,
  印面 TEXT NOT NULL DEFAULT '',
  对端水位印 TEXT NOT NULL DEFAULT '',
  状态 TEXT NOT NULL DEFAULT '在券',
  已对齐灯 INTEGER NOT NULL DEFAULT 0,
  核对位 TEXT NOT NULL DEFAULT '券档同票',
  落券时刻 TEXT NOT NULL DEFAULT '',
  时刻 TEXT NOT NULL DEFAULT '',
  载荷 TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS 槽锁表 (
  槽号 TEXT PRIMARY KEY,
  持锁者 TEXT NOT NULL,
  加锁时刻 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 故障闸 (
  名 TEXT PRIMARY KEY,
  启用 INTEGER NOT NULL DEFAULT 0
);
"""


class 对齐世代空(Exception):
    """409：抽券 / 无有效券后再拨档，整拒。携带槽号、世代、水位印前六位同框。"""

    def __init__(self, 槽号: str, 世代: int, 水位印前六位: str):
        self.槽号 = 槽号
        self.世代 = 世代
        self.水位印前六位 = 水位印前六位
        super().__init__(
            f"{错码_对齐世代空}：槽号={槽号} 世代={世代} 水位印前六位={水位印前六位}"
        )


class 对齐世代冲突(Exception):
    """409：槽锁抢占失败 / 写入争用，抢锁打回，世代退抢前。"""


class _券回写失败(Exception):
    """故障注入：券回写断点触发，整票回退。"""


def 表名() -> str:
    return "对齐世代券表"


def _新号(前缀: str) -> str:
    return f"{前缀}-{uuid.uuid4().hex[:8]}"


def 折叠印(印面列: list[str]) -> str:
    """fold-watermark-v1：世代票面原样串联，再附 sha256 摘要前 12 位。

    印面甲乙丙三代原样折叠后形如 ``甲乙丙.<digest>``，前六位即含三代票面。
    """
    面 = "".join(印面列)
    digest = hashlib.sha256(面.encode("utf-8")).hexdigest()[:12]
    return f"{面}.{digest}"


def 初始化(conn) -> None:
    conn.executescript(建表)


def _行(r) -> dict | None:
    return dict(r) if r is not None else None


def 券史(conn, 槽号: str) -> list[dict]:
    """槽号全量券史（含作废 / 抽券），按世代升序。世代真相唯一出处。"""
    rows = conn.execute(
        "SELECT * FROM 对齐世代券表 WHERE 槽号=? ORDER BY 世代 ASC, 编号 ASC",
        (槽号,),
    ).fetchall()
    return [dict(r) for r in rows]


def 当前券(conn, 槽号: str) -> dict | None:
    return _行(
        conn.execute(
            "SELECT * FROM 对齐世代券表 WHERE 槽号=? AND 状态='在券' "
            "ORDER BY 世代 DESC, 编号 DESC LIMIT 1",
            (槽号,),
        ).fetchone()
    )


def 当前世代(conn, 槽号: str) -> int:
    r = conn.execute(
        "SELECT MAX(世代) g FROM 对齐世代券表 WHERE 槽号=?", (槽号,)
    ).fetchone()
    return int(r["g"] or 0)


def 券有无(conn, 槽号: str) -> bool:
    return 当前券(conn, 槽号) is not None


def _前六位(印: str) -> str:
    return (印 or "")[:6]


def 核券(conn, 槽号: str) -> dict:
    """核证口单槽视图：槽号、世代、对端水位印、券有无、已对齐灯、核对位。"""
    史 = 券史(conn, 槽号)
    券 = 当前券(conn, 槽号)
    if 券:
        return {
            "槽号": 槽号,
            "世代": 券["世代"],
            "印面": 券["印面"],
            "对端水位印": 券["对端水位印"],
            "水位印前六位": _前六位(券["对端水位印"]),
            "券号": 券["券号"],
            "券有无": True,
            "已对齐灯": bool(券["已对齐灯"]),
            "核对位": 券["核对位"],
            "落券时刻": 券["落券时刻"],
            "状态": 券["状态"],
        }
    末代 = 史[-1] if 史 else None
    return {
        "槽号": 槽号,
        "世代": 末代["世代"] if 末代 else 0,
        "印面": 末代["印面"] if 末代 else "",
        "对端水位印": 末代["对端水位印"] if 末代 else "",
        "水位印前六位": _前六位(末代["对端水位印"]) if 末代 else "",
        "券号": 末代["券号"] if 末代 else "",
        "券有无": False,
        "已对齐灯": False,
        "核对位": "对齐世代空" if 史 else "待核",
        "落券时刻": 末代["落券时刻"] if 末代 else "",
        "状态": 末代["状态"] if 末代 else "",
    }


def 世代缺口(conn) -> list[dict]:
    """有券史但无在券券的槽号——抽券 / 作废后未补登，再拨必被整拒。"""
    rows = conn.execute(
        "SELECT 槽号, MAX(世代) g FROM 对齐世代券表 GROUP BY 槽号 "
        "HAVING SUM(CASE WHEN 状态='在券' THEN 1 ELSE 0 END)=0"
    ).fetchall()
    out = []
    for r in rows:
        末 = conn.execute(
            "SELECT * FROM 对齐世代券表 WHERE 槽号=? ORDER BY 世代 DESC LIMIT 1",
            (r["槽号"],),
        ).fetchone()
        out.append(
            {
                "槽号": r["槽号"],
                "世代": r["g"],
                "错码": 错码_对齐世代空,
                "对端水位印": 末["对端水位印"],
                "水位印前六位": _前六位(末["对端水位印"]),
                "核对位": "对齐世代空",
                "已对齐灯": False,
            }
        )
    return out


def 核再拨(conn, 槽号: str) -> None:
    """再拨档闸：有券史却无在券券 → 对齐世代空整拒。"""
    史 = 券史(conn, 槽号)
    if 史 and not 当前券(conn, 槽号):
        末 = 史[-1]
        raise 对齐世代空(槽号, 末["世代"], _前六位(末["对端水位印"]))


def 抢槽锁(conn, 槽号: str, 持锁者: str, 时刻: str) -> None:
    """同票事务内抢槽锁；锁被占即 IntegrityError/OperationalError → 抢锁打回。"""
    try:
        conn.execute(
            "INSERT INTO 槽锁表(槽号,持锁者,加锁时刻) VALUES (?,?,?)",
            (槽号, 持锁者, 时刻),
        )
    except Exception as e:  # sqlite3.IntegrityError / OperationalError
        raise 对齐世代冲突(f"槽号 {槽号} 抢锁失败，世代退抢前：{e}") from e


def 放槽锁(conn, 槽号: str) -> None:
    conn.execute("DELETE FROM 槽锁表 WHERE 槽号=?", (槽号,))


def 设故障(conn, 名: str, 启用: bool) -> None:
    conn.execute(
        "INSERT INTO 故障闸(名,启用) VALUES (?,?) "
        "ON CONFLICT(名) DO UPDATE SET 启用=excluded.启用",
        (名, 1 if 启用 else 0),
    )
    conn.commit()


def _故障开(conn, 名: str) -> bool:
    r = conn.execute("SELECT 启用 FROM 故障闸 WHERE 名=?", (名,)).fetchone()
    return bool(r and r["启用"])


def 抽券(conn, 槽号: str) -> dict:
    """演示 / 负例：抽走槽号券系——全部在券券钉状态为抽券（不删行）。

    券系一断即无在券券，再拨档被 核再拨 整拒（对齐世代空）。
    """
    史 = 券史(conn, 槽号)
    if not 史:
        raise 对齐世代空(槽号, 0, "")
    conn.execute(
        "UPDATE 对齐世代券表 SET 状态='抽券', 核对位='对齐世代空', 已对齐灯=0 "
        "WHERE 槽号=? AND 状态='在券'",
        (槽号,),
    )
    conn.commit()
    return 核券(conn, 槽号)


def 作废邻槽券(conn, 本槽号: str, 邻槽号: str) -> None:
    """邻槽券号进本槽请求：拨档前先把邻槽在券券作废，且不得写入本槽。"""
    if not 邻槽号 or 邻槽号 == 本槽号:
        return
    conn.execute(
        "UPDATE 对齐世代券表 SET 状态='已作废', 核对位='整票回退' "
        "WHERE 槽号=? AND 状态='在券'",
        (邻槽号,),
    )


def 同票落券(
    conn,
    槽号: str,
    对端名空间键: str,
    新世代: int,
    印面: str,
    水位印: str,
    时刻: str,
) -> dict:
    """与拨档同事务调用：世代抬高 + 券落库。水位印空即退，故障点可掐断。"""
    if not 水位印:
        raise 对齐世代空(槽号, 新世代, "")
    if _故障开(conn, "券回写失败"):
        raise _券回写失败("券回写断点注入：传播牌不得单独亮新档")
    券号 = _新号("vch-")
    conn.execute(
        "INSERT INTO 对齐世代券表"
        "(券号,槽号,对端名空间键,世代,印面,对端水位印,状态,已对齐灯,核对位,落券时刻,时刻) "
        "VALUES (?,?,?,?,?,?,'在券',0,'券档同票',?,?)",
        (券号, 槽号, 对端名空间键, 新世代, 印面, 水位印, 时刻, 时刻),
    )
    return 核券(conn, 槽号)


def 点亮对齐灯(conn, 槽号: str) -> None:
    """对齐动作唯一点灯口；下拉已对齐走这里，不抬世代数字。"""
    券 = 当前券(conn, 槽号)
    if not 券:
        return
    conn.execute(
        "UPDATE 对齐世代券表 SET 已对齐灯=1, 核对位='对齐点亮' WHERE 券号=?",
        (券["券号"],),
    )


def 补登种子券(conn, 槽号: str, 对端名空间键: str, 世代: int, 印面: str, 时刻: str,
               水位印: str = "", 状态: str = "在券", 已对齐灯: bool = True) -> None:
    """夹具预置：显式券史（世代真相仍只入本表）。"""
    conn.execute(
        "INSERT INTO 对齐世代券表"
        "(券号,槽号,对端名空间键,世代,印面,对端水位印,状态,已对齐灯,核对位,落券时刻,时刻) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (
            _新号("vch-seed-"), 槽号, 对端名空间键, 世代, 印面,
            水位印 or 折叠印([印面]), 状态, 1 if 已对齐灯 else 0,
            "对齐点亮" if 已对齐灯 else "券档同票", 时刻, 时刻,
        ),
    )


def 查现场(conn, 键: str | None = None) -> dict:
    if conn is None:
        return _空现场()
    槽号列 = [
        r["槽号"]
        for r in conn.execute(
            "SELECT DISTINCT 槽号 FROM 对齐世代券表 ORDER BY 槽号"
        ).fetchall()
    ]
    if 键:
        槽号列 = [s for s in 槽号列 if 键 in s]
    现场 = [核券(conn, s) for s in 槽号列]
    证明 = [dict(r) for r in conn.execute(
        "SELECT * FROM 对齐世代券表 ORDER BY 编号 DESC LIMIT 40"
    ).fetchall()]
    if 键:
        证明 = [r for r in 证明 if 键 in str(r.values())]
    return {
        "nn": 题号,
        "kind": kind,
        "臂": 臂名,
        "折叠算法": 折叠算法名,
        "错码": 错码_对齐世代空,
        "现场": 现场,
        "世代缺口": [g for g in 世代缺口(conn) if not 键 or 键 in g["槽号"]],
        "证明": 证明,
        "闸口": "抽券后再拨整拒（同票世代臂）",
        "接写": True,
        "valid": not 世代缺口(conn),
    }


def _空现场() -> dict:
    return {
        "nn": 题号,
        "kind": kind,
        "臂": 臂名,
        "折叠算法": 折叠算法名,
        "错码": 错码_对齐世代空,
        "现场": [],
        "世代缺口": [],
        "证明": [],
        "闸口": "抽券后再拨整拒（同票世代臂）",
        "接写": True,
        "valid": True,
    }


def 切换后再拨放行(conn, 键: str = "") -> bool:
    """遗留接口：真闸在 传播切换撕裂.切换传播 内调 核再拨；conn 为空时不拦。"""
    if conn is None or not 键:
        return True
    核再拨(conn, 键)
    return True


def 登记证明(conn, **kwargs) -> str:
    """遗留接口：真登记在 同票落券，与拨档同事务。"""
    return ""


def 巡检包(payload: dict | None = None) -> dict:
    base = {
        "kind": kind,
        "nn": 题号,
        "臂": 臂名,
        "折叠算法": 折叠算法名,
        "错码": 错码_对齐世代空,
        "linked": True,
        "enforce": True,
        "收口": ["同票落券", "核再拨整拒", "点灯不抬世代"],
    }
    if payload:
        base.update(payload)
    return base


def 现场摘要() -> dict:
    return {
        "nn": 题号,
        "mod": "对齐世代券",
        "臂": 臂名,
        "table": "对齐世代券表",
        "折叠算法": 折叠算法名,
    }
