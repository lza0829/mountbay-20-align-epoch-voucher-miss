"""成功路径：切换记账 → 未齐窗（交错占忙）→ 异步对齐 → 对端可见共享目标。

只放成功样本；失败回滚样本在 test_切换失败回滚.py，不同文件。
"""
from __future__ import annotations


def test_夹具就位(客户端):
    ns = {r["名空间键"] for r in 客户端.get("/名空间册").json()}
    assert {"ns-a", "ns-b"} <= ns
    账 = {m["挂载号"]: m for m in 客户端.get("/挂载账").json()}
    m = 账["mnt-a01"]
    assert m["名空间键"] == "ns-a" and m["传播"] == "private" and m["状态"] == "已挂"
    assert m["对齐态"] == "已齐" and m["对端可见否"] is False


def test_切换成功_记账未齐_交错占忙_对齐后对端可见(客户端, 交错占忙):
    r = 客户端.post("/mnt/mnt-a01/prop", json={"传播": "shared", "对端名空间键": "ns-b"})
    assert r.status_code == 200
    a = r.json()
    assert a["结果"] == "已提交未齐"
    assert a["前传播"] == "private" and a["后传播"] == "shared"
    assert a["对端名空间键"] == "ns-b" and a["提交时刻"]

    v = 客户端.get("/mnt/mnt-a01/prop-check", params={"对端名空间键": "ns-b"}).json()
    assert v["切换前传播"] == "private" and v["切换后传播"] == "shared"
    assert v["对齐态"] == "未齐" and v["对端可见否"] is False
    assert v["valid"] is True

    y = 客户端.get("/载界验").json()
    assert y["对齐态"] == "未齐"
    assert any(
        x["挂载号"] == "mnt-a01" and x["对端名空间键"] == "ns-b" for x in y["未齐"]
    )

    assert 客户端.post("/mnt/mnt-a01/umount").status_code == 409
    assert (
        客户端.post(
            "/mnt/mnt-a01/peer-umount",
            json={"对端名空间键": "ns-b", "口径": "shared"},
        ).status_code
        == 409
    )

    b = 客户端.post("/演示/占忙点", json=交错占忙).json()
    assert b["状态"] == "占用" and b["挂载号"] == "mnt-a01"
    闸 = {x["忙点号"]: x for x in 客户端.get("/忙点闸").json()}
    assert 闸[b["忙点号"]]["对齐态"] == "未齐"
    assert 闸[b["忙点号"]]["传播"] == "shared"

    p = 客户端.post("/mnt/mnt-a01/prop/align", json={"对端名空间键": "ns-b"}).json()
    assert p["对齐态"] == "已齐" and p["投影传播"] == "shared" and p["对齐时"]

    v = 客户端.get("/mnt/mnt-a01/prop-check", params={"对端名空间键": "ns-b"}).json()
    assert v["对齐态"] == "已齐" and v["对端可见否"] is True and v["valid"] is True

    y = 客户端.get("/载界验").json()
    assert y["对齐态"] == "已齐" and y["未齐"] == []

    assert (
        客户端.post(
            "/mnt/mnt-a01/peer-umount", json={"对端名空间键": "ns-b"}
        ).status_code
        == 409
    )

    客户端.post(f"/busy/{b['忙点号']}/release")
    r = 客户端.post(
        "/mnt/mnt-a01/peer-umount",
        json={"对端名空间键": "ns-b", "口径": "shared"},
    )
    assert r.status_code == 200
    assert r.json()["实际口径"] == "shared"

    审 = 客户端.get("/切换审计", params={"挂载号": "mnt-a01"}).json()
    结果列 = [x["结果"] for x in 审]
    assert 结果列 == ["已提交未齐", "已对齐"]
    for x in 审:
        assert x["前传播"] and x["后传播"]
        assert x["对端名空间键"] == "ns-b" and x["提交时刻"]
    assert 审[0]["前传播"] == "private" and 审[0]["后传播"] == "shared"
    assert 审[1]["前传播"] == "private" and 审[1]["后传播"] == "shared"

    assert 客户端.get("/载界验").json()["valid"] is True
