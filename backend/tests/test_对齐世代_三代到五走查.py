"""走查（世代同票册）：共享甲槽世代三 → 私有四 → 共享五。

种子券把槽号预置到世代三（印面甲乙丙已折叠），随后两笔同票切换
分别抬到世代四（丁）、世代五（戊），水位印按 fold-watermark-v1
把甲乙丙丁戊五代票面原样折叠。专核世代数字与折叠指纹，不翻对端可见旧账。
"""
from __future__ import annotations


def _新槽(客户端, 目标: str) -> str:
    m = 客户端.post("/演示/申请挂载", json={
        "名空间键": "ns-a", "源路径": f"/demo/{目标}", "目标路径": f"/mnt/{目标}",
    }).json()
    return m["挂载号"]


def test_共享甲槽_世代三到五_五代票面折叠(客户端):
    # 夹具按模块重导入 app，库路径须在夹具启动后再取
    from app.db import 连接
    from app.modules import 对齐世代券 as 券

    mid = _新槽(客户端, "walk345")
    t0 = "2026-11-29T00:00:00Z"
    with 连接() as c:
        # 预置世代一/二/三：三代票面甲乙丙，世代三停在 shared
        c.execute("UPDATE 挂载账 SET 传播='shared' WHERE 挂载号=?", (mid,))
        for 世 in (1, 2, 3):
            面 = 券.天干[世 - 1]
            券.补登种子券(
                c, 槽号=mid, 对端名空间键="ns-b", 世代=世, 印面=面,
                时刻=t0, 水位印=券.折叠印(券.天干[:世]),
                已对齐灯=True,
            )
        c.commit()

    核0 = 客户端.get(f"/核证/对齐世代/槽/{mid}").json()
    assert 核0["世代"] == 3 and 核0["券有无"] is True and 核0["已对齐灯"] is True
    assert 核0["对端水位印"].startswith("甲乙丙.")

    # 世代三 shared → 世代四 private
    r4 = 客户端.post(f"/mnt/{mid}/prop",
                     json={"传播": "private", "对端名空间键": "ns-b"})
    assert r4.status_code == 200, r4.text
    a4 = r4.json()
    assert a4["世代"] == 4 and a4["印面"] == "丁"
    assert a4["对端水位印"].startswith("甲乙丙丁.")
    assert a4["已对齐灯"] is False  # 同票落券即灭，待对齐点亮

    客户端.post(f"/mnt/{mid}/prop/align", json={"对端名空间键": "ns-b"})

    # 世代四 private → 世代五 shared
    r5 = 客户端.post(f"/mnt/{mid}/prop",
                     json={"传播": "shared", "对端名空间键": "ns-b"})
    a5 = r5.json()
    assert a5["世代"] == 5 and a5["印面"] == "戊"
    assert a5["折叠算法"] == "fold-watermark-v1"
    # 五代票面原样进折叠印，前六位即五代票面加折叠分隔点
    assert a5["对端水位印"].startswith("甲乙丙丁戊.")
    assert a5["对端水位印"][:6] == "甲乙丙丁戊."

    # 世代真相唯一出处：挂载账不设世代列，读数全来自券表
    账 = {m["挂载号"]: m for m in 客户端.get("/挂载账").json()}[mid]
    assert 账["世代"] == 5 and 账["传播"] == "shared"
    assert 账["对端水位印"] == a5["对端水位印"]

    # 审计只记成功两笔切换（另有对齐行），世代没有空加
    审 = 客户端.get("/切换审计", params={"挂载号": mid}).json()
    切换行 = [x for x in 审 if x["结果"] == "已提交未齐"]
    assert len(切换行) == 2
    assert [x["后传播"] for x in 切换行] == ["private", "shared"]
    现场 = 客户端.get("/核证/对齐世代", params={"键": mid}).json()
    assert 现场["折叠算法"] == "fold-watermark-v1"
    assert 现场["valid"] is True and 现场["世代缺口"] == []
