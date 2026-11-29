"""失败路径：切换与占忙并发 → 失败闭，整笔回滚到切换前快照，记回滚审计行。

只放失败回滚样本；成功样本在 test_切换成功对齐.py，不同文件。
"""
from __future__ import annotations


def test_切换失败_占忙并发_整笔回滚(客户端, 交错占忙):
    账 = {m["挂载号"]: m for m in 客户端.get("/挂载账").json()}
    assert 账["mnt-a01"]["传播"] == "private"
    assert 账["mnt-a01"]["状态"] == "已挂"

    b = 客户端.post("/演示/占忙点", json=交错占忙).json()
    assert b["状态"] == "占用"

    r = 客户端.post("/mnt/mnt-a01/prop", json={"传播": "shared", "对端名空间键": "ns-b"})
    assert r.status_code == 409

    账 = {m["挂载号"]: m for m in 客户端.get("/挂载账").json()}
    m = 账["mnt-a01"]
    assert m["传播"] == "private" and m["状态"] == "已挂"
    assert m["对齐态"] == "已齐" and m["对端可见否"] is False

    可见投影 = [
        p
        for p in 客户端.get("/对端投影", params={"挂载号": "mnt-a01"}).json()
        if p["状态"] == "可见"
    ]
    assert 可见投影 == []

    v = 客户端.get("/mnt/mnt-a01/prop-check", params={"对端名空间键": "ns-b"}).json()
    assert v["切换前传播"] == "private" and v["切换后传播"] == "private"
    assert v["对齐态"] == "已齐" and v["对端可见否"] is False
    assert v["valid"] is True

    y = 客户端.get("/载界验").json()
    assert y["对齐态"] == "已齐" and y["未齐"] == [] and y["valid"] is True

    审 = 客户端.get("/切换审计", params={"挂载号": "mnt-a01"}).json()
    assert len(审) == 1
    a = 审[0]
    assert a["结果"] == "已回滚"
    assert a["前传播"] == "private" and a["后传播"] == "private"
    assert a["对端名空间键"] == "ns-b" and a["提交时刻"]
    assert "回滚" in a["说明"] and "shared" in a["说明"]

    客户端.post(f"/busy/{b['忙点号']}/release")
    r = 客户端.post("/mnt/mnt-a01/umount")
    assert r.status_code == 200 and r.json()["状态"] == "已卸"
