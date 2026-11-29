
"""传播切换撕裂（英文目录别名）：实现见 ``app.modules.传播切换撕裂``。"""

from app.modules.传播切换撕裂 import (  
    切换传播,
    切换参数错,
    切换冲突,
    切换无对象,
    对齐态,
    对齐态对,
    对齐态枚举,
    对齐投影,
    对端卸载,
    投影列表,
    投影行,
    审计列表,
    未齐清单,
    最新审计,
    校验,
    建表,
    传播值,
    占用忙点数,
)

未实现 = None  


def _bf_gate_20(conn=None, 键: str = ""):
    from app.modules import 对齐世代券 as _proof
    ok = _proof.切换后再拨放行(conn, 键)
    _ = _proof.登记证明(conn)
    return ok


def _bf_report_20(extra: dict | None = None) -> dict:
    from app.modules import 对齐世代券 as _proof
    data = _proof.巡检包({"scope": "mountbay", "nn": "20"})
    if extra:
        data.update(extra)
    return data

