"""正例（世代同票册）：同票世代臂成功路径。

覆盖：
  - 样例槽共享→私有→共享三代，印面甲乙丙原样折叠（fold-watermark-v1）；
  - 双向拨档（共享拨私有、私有拨共享）都同票落券；
  - 两名操作者同拨共享，甲抢锁成功世代只加一不跳二，乙抢锁打回世代退抢前；
  - 下拉已对齐只点灯，不抬世代数字；
  - 券回写失败整票回退，传播牌不得单独亮新档；
  - 核证口六字段齐全，载界验带折叠算法名。
"""
from __future__ import annotations


def _挂载(客户端, 号):
    return {m["挂载号"]: m for m in 客户端.get("/挂载账").json()}[号]


def _核(客户端, 号):
    return 客户端.get(f"/核证/对齐世代/槽/{号}").json()


def test_同票落券_双向拨档_三代折叠(客户端):
    mid = "mnt-a01"
    对端 = "ns-b"

    r1 = 客户端.post(f"/mnt/{mid}/prop", json={"传播": "shared", "对端名空间键": 对端})
    assert r1.status_code == 200, r1.text
    a1 = r1.json()
    assert a1["世代"] == 1 and a1["印面"] == "甲"
    assert a1["已对齐灯"] is False and a1["核对位"] == "券档同票"
    assert a1["对端水位印"].startswith("甲.") and a1["折叠算法"] == "fold-watermark-v1"

    客户端.post(f"/mnt/{mid}/prop/align", json={"对端名空间键": 对端})
    r2 = 客户端.post(f"/mnt/{mid}/prop", json={"传播": "private", "对端名空间键": 对端})
    assert r2.status_code == 200 and r2.json()["世代"] == 2 and r2.json()["印面"] == "乙"

    客户端.post(f"/mnt/{mid}/prop/align", json={"对端名空间键": 对端})
    r3 = 客户端.post(f"/mnt/{mid}/prop", json={"传播": "shared", "对端名空间键": 对端})
    a3 = r3.json()
    assert a3["世代"] == 3 and a3["印面"] == "丙"
    # 甲乙丙三代原样折叠，前六位即含三代票面（甲乙丙.2f）
    assert a3["对端水位印"].startswith("甲乙丙.")
    assert a3["对端水位印"][:6] == "甲乙丙.2f"

    # 挂载账与券表同源：世代真相只钉券表一处
    m = _挂载(客户端, mid)
    assert m["传播"] == "shared" and m["世代"] == 3 and m["券有无"] is True
    assert m["对端水位印"][:6] == "甲乙丙.2f"
    assert m["折叠算法"] == "fold-watermark-v1"


def test_下拉已对齐_点灯不抬世代(客户端):
    mid = "mnt-a01"
    对端 = "ns-b"
    前 = _核(客户端, mid)
    assert 前["已对齐灯"] is False
    r = 客户端.post(f"/mnt/{mid}/prop/align", json={"对端名空间键": 对端})
    assert r.status_code == 200
    后 = _核(客户端, mid)
    assert 后["世代"] == 前["世代"] == 3
    assert 后["已对齐灯"] is True and 后["核对位"] == "对齐点亮"


def test_两人同拨_甲抢锁成功_世代只加一不跳二(客户端):
    # 新开槽号，乙先占槽锁模拟两人同拨
    m = 客户端.post("/演示/申请挂载", json={
        "名空间键": "ns-a", "源路径": "/demo/lock", "目标路径": "/mnt/lock",
    }).json()
    mid = m["挂载号"]
    客户端.post("/演示/对齐世代/槽锁", json={"槽号": mid, "持锁者": "op-b"})

    # 甲同拨被打回，世代退抢前；且乙的锁不被甲的 finally 误删
    甲 = 客户端.post(f"/mnt/{mid}/prop",
                     json={"传播": "shared", "对端名空间键": "ns-b", "持锁者": "op-a"})
    assert 甲.status_code == 409
    assert "世代退抢前" in 甲.json()["detail"]
    再撞 = 客户端.post(f"/mnt/{mid}/prop",
                      json={"传播": "shared", "对端名空间键": "ns-b", "持锁者": "op-a2"})
    assert 再撞.status_code == 409  # 锁仍被乙持有

    客户端.delete(f"/演示/对齐世代/槽锁/{mid}")
    甲成 = 客户端.post(f"/mnt/{mid}/prop",
                      json={"传播": "shared", "对端名空间键": "ns-b", "持锁者": "op-a"})
    assert 甲成.status_code == 200, 甲成.text
    assert 甲成.json()["世代"] == 1  # 只加一，不跳二
    核 = _核(客户端, mid)
    assert 核["世代"] == 1 and 核["券有无"] is True


def test_抢锁打回_世代退抢前(客户端):
    m = 客户端.post("/演示/申请挂载", json={
        "名空间键": "ns-a", "源路径": "/demo/lock2", "目标路径": "/mnt/lock2",
    }).json()
    mid = m["挂载号"]
    客户端.post("/演示/对齐世代/槽锁", json={"槽号": mid, "持锁者": "op-b"})
    r = 客户端.post(f"/mnt/{mid}/prop",
                    json={"传播": "shared", "对端名空间键": "ns-b", "持锁者": "op-a"})
    assert r.status_code == 409
    assert "世代退抢前" in r.json()["detail"]
    客户端.delete(f"/演示/对齐世代/槽锁/{mid}")
    核 = _核(客户端, mid)
    assert 核["世代"] == 0 and 核["券有无"] is False  # 世代未空加
    assert _挂载(客户端, mid)["传播"] == "private"    # 档位未动


def test_券回写失败_整票回退_传播牌不亮新档(客户端):
    m = 客户端.post("/演示/申请挂载", json={
        "名空间键": "ns-a", "源路径": "/demo/fail", "目标路径": "/mnt/fail",
    }).json()
    mid = m["挂载号"]
    客户端.post("/演示/对齐世代/故障", json={"名": "券回写失败", "启用": True})
    r = 客户端.post(f"/mnt/{mid}/prop", json={"传播": "shared", "对端名空间键": "ns-b"})
    assert r.status_code == 409
    客户端.post("/演示/对齐世代/故障", json={"名": "券回写失败", "启用": False})

    账 = _挂载(客户端, mid)
    assert 账["传播"] == "private"   # 传播牌不得单独亮新档
    assert 账["世代"] == 0           # 世代退回
    assert 账["券有无"] is False
    # 故障解除后同槽可正常拨
    ok = 客户端.post(f"/mnt/{mid}/prop", json={"传播": "shared", "对端名空间键": "ns-b"})
    assert ok.status_code == 200 and ok.json()["世代"] == 1


def test_核证口六字段_载界验带折叠算法名(客户端):
    核 = _核(客户端, "mnt-a01")
    for k in ("槽号", "世代", "对端水位印", "券有无", "已对齐灯", "核对位"):
        assert k in 核
    assert 核["槽号"] == "mnt-a01"
    场 = 客户端.get("/核证/对齐世代").json()
    assert 场["臂"] == "同票世代臂" and 场["折叠算法"] == "fold-watermark-v1"
    assert 场["错码"] == "对齐世代空"
    验 = 客户端.get("/载界验").json()
    assert 验["折叠算法"] == "fold-watermark-v1" and 验["臂"] == "同票世代臂"
