import json
from datetime import datetime, timezone

from app.db import 连接, 预置目录
from app.modules import 传播切换撕裂

STUBS = [
    "绑定递归",
    "忙点半截卸载",
    "跨名空间窥视",
    "只读叠写",
    "卸载序闸",
    "循环挂载检出",
    "延迟卸载",
    "挂载命名冲突",
    "根转移可见性",
    "叠挂覆盖裁决",
    "传播涟漪拒卸",
    "名空间冻结写闸",
    "挂载快照钉",
    "忙点继承",
    "卸载回声账",
    "只读升格窗",
    "窥视审计链",
]

建表 = """
CREATE TABLE IF NOT EXISTS 对齐世代券表 (
  编号 INTEGER PRIMARY KEY AUTOINCREMENT,
  槽号 TEXT, 世代 TEXT, 对端水位印 TEXT, 券号 TEXT, 状态 TEXT,
  时刻 TEXT NOT NULL DEFAULT '',
  载荷 TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS 名空间册 (
  名空间键 TEXT PRIMARY KEY,
  别名 TEXT NOT NULL,
  类型 TEXT NOT NULL DEFAULT '主机',
  说明 TEXT NOT NULL DEFAULT '',
  入册时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 挂载账 (
  挂载号 TEXT PRIMARY KEY,
  名空间键 TEXT NOT NULL,
  源路径 TEXT NOT NULL,
  目标路径 TEXT NOT NULL,
  模式 TEXT NOT NULL DEFAULT 'bind',
  传播 TEXT NOT NULL DEFAULT 'private',
  状态 TEXT NOT NULL DEFAULT '已挂',
  只读 INTEGER NOT NULL DEFAULT 0,
  申请时 TEXT NOT NULL,
  卸载时 TEXT NOT NULL DEFAULT '',
  说明 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 忙点闸 (
  忙点号 TEXT PRIMARY KEY,
  挂载号 TEXT NOT NULL,
  占用说明 TEXT NOT NULL DEFAULT '',
  状态 TEXT NOT NULL DEFAULT '占用',
  占用时 TEXT NOT NULL,
  释放时 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 空桩 (
  名 TEXT PRIMARY KEY,
  状态 TEXT NOT NULL DEFAULT '空桩'
);
""" + 传播切换撕裂.建表


def _此刻() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 载入夹具(c) -> None:
    """启动时按文件名顺序载入 fixtures/*.json 的名空间 / 挂载 / 忙点。

    夹具按名空间分文件（ns-a.json / ns-b.json），本端与对端各占一份；
    重复启动用 INSERT OR IGNORE，不会覆盖运行期已改的账。
    """
    if not 预置目录.exists():
        return
    for f in sorted(预置目录.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        ns = data.get("名空间")
        if ns:
            c.execute(
                "INSERT OR IGNORE INTO 名空间册(名空间键,别名,类型,说明,入册时) VALUES (?,?,?,?,?)",
                (
                    ns["名空间键"],
                    ns.get("别名", ns["名空间键"]),
                    ns.get("类型", "主机"),
                    ns.get("说明", ""),
                    ns.get("入册时") or _此刻(),
                ),
            )
        for m in data.get("挂载", []):
            c.execute(
                "INSERT OR IGNORE INTO 挂载账(挂载号,名空间键,源路径,目标路径,模式,传播,状态,只读,申请时,说明) "
                "VALUES (?,?,?,?,?,?, '已挂', ?, ?, ?)",
                (
                    m["挂载号"],
                    m.get("名空间键") or (ns or {}).get("名空间键", ""),
                    m["源路径"],
                    m["目标路径"],
                    m.get("模式", "bind"),
                    m.get("传播", "private"),
                    1 if m.get("只读") else 0,
                    m.get("申请时") or _此刻(),
                    m.get("说明", ""),
                ),
            )
        for b in data.get("忙点", []):
            c.execute(
                "INSERT OR IGNORE INTO 忙点闸(忙点号,挂载号,占用说明,状态,占用时) VALUES (?,?,?, '占用', ?)",
                (
                    b["忙点号"],
                    b["挂载号"],
                    b.get("占用说明", ""),
                    b.get("占用时") or _此刻(),
                ),
            )


def 初始化库() -> None:
    with 连接() as c:
        c.executescript(建表)
        for n in STUBS:
            c.execute("INSERT OR IGNORE INTO 空桩(名) VALUES (?)", (n,))
        载入夹具(c)
        c.commit()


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

