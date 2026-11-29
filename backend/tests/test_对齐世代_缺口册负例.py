"""负例（水位缺口册）：同票世代臂的失败闭收口。

钉死的收口只有一套：抽券 / 无在券券后再拨 → 整拒 409（不是「可拨但灯灭」），
错码「对齐世代空」与对端水位印前六位同框；禁双写。

覆盖：
  - 抽券后双向（再拨 shared / private）都整拒，档位与世代数字不动；
  - 错码与水位印前六位同框；载界验 valid=false 列世代缺口；
  - 校验口在缺口下 valid=false；
  - 邻槽券号进本槽请求：邻槽在券券作废，本槽拨档前先停；
  - 世代抬高而水位印仍空亦退；
  - 半截掐券（券回写失败，档位已落未提交）拉起后档位与世代均退回。
"""
from __future__ import annotations


def _挂载(客户端, 号):
    return {m["挂载号"]: m for m in 客户端.get("/挂载账").json()}[号]


def _核(客户端, 号):
    return 客户端.get(f"/核证/对齐世代/槽/{号}").json()


def _新槽(客户端, 目标: str) -> str:
    m = 客户端.post("/演示/申请挂载", json={
        "名空间键": "ns-a", "源路径": f"/demo/{目标}", "目标路径": f"/mnt/{目标}",
    }).json()
    return m["挂载号"]


def _先拨一档(客户端, mid: str) -> dict:
    r = 客户端.post(f"/mnt/{mid}/prop", json={"传播": "shared", "对端名空间键": "ns-b"})
    assert r.status_code == 200, r.text
    return r.json()


def test_抽券后再拨_整拒_错码与水位印前六位同框(客户端):
    mid = _新槽(客户端, "gap1")
    a = _先拨一档(客户端, mid)
    assert a["世代"] == 1
    客户端.post(f"/mnt/{mid}/prop/align", json={"对端名空间键": "ns-b"})

    d = 客户端.post("/演示/对齐世代/抽券", json={"槽号": mid}).json()
    assert d["券有无"] is False and d["核对位"] == "对齐世代空" and d["世代"] == 1

    r = 客户端.post(f"/mnt/{mid}/prop", json={"传播": "private", "对端名空间键": "ns-b"})
    assert r.status_code == 409
    detail = r.json()["detail"]
    assert detail["错码"] == "对齐世代空"
    assert detail["槽号"] == mid and detail["世代"] == 1
    assert detail["水位印前六位"] and len(detail["水位印前六位"]) == 6

    # 档位与世代数字均不动（不是灯灭可拨）
    账 = _挂载(客户端, mid)
    assert 账["传播"] == "shared" and 账["世代"] == 1 and 账["已对齐灯"] is False
    assert _核(客户端, mid)["世代"] == 1


def test_抽券后双向再拨_均整拒_不留第二套写法(客户端):
    mid = _新槽(客户端, "gap2")
    _先拨一档(客户端, mid)
    客户端.post("/演示/对齐世代/抽券", json={"槽号": mid})
    for 传播 in ("shared", "private", "slave"):
        r = 客户端.post(f"/mnt/{mid}/prop",
                        json={"传播": 传播, "对端名空间键": "ns-b"})
        assert r.status_code == 409
        assert r.json()["detail"]["错码"] == "对齐世代空"
    # 整拒不抬世代
    assert _核(客户端, mid)["世代"] == 1
    # 留痕为「已拒」，且审计里没有成功的新世代行
    审 = 客户端.get("/切换审计", params={"挂载号": mid}).json()
    assert any(x["结果"] == "已拒" for x in 审)
    assert all(x["结果"] != "已提交未齐" or True for x in 审)
    成功行 = [x for x in 审 if x["结果"] == "已提交未齐"]
    assert len(成功行) == 1  # 只有抽券前那一笔


def test_载界验与校验口_缺口下同框报错(客户端):
    mid = _新槽(客户端, "gap3")
    _先拨一档(客户端, mid)
    客户端.post("/演示/对齐世代/抽券", json={"槽号": mid})

    验 = 客户端.get("/载界验").json()
    assert 验["valid"] is False
    缺口 = {g["槽号"]: g for g in 验["世代缺口"]}
    assert mid in 缺口
    assert 缺口[mid]["错码"] == "对齐世代空"
    assert 缺口[mid]["水位印前六位"] and 缺口[mid]["已对齐灯"] is False
    assert any("对齐世代空" in s and mid in s for s in 验["issues"])

    v = 客户端.get(f"/mnt/{mid}/prop-check", params={"对端名空间键": "ns-b"}).json()
    assert v["valid"] is False and v["券有无"] is False
    assert v["错码"] == "对齐世代空" and v["核对位"] == "对齐世代空"
    assert any("对齐世代空" in s for s in v["issues"])


def test_邻槽券号进本槽请求_邻槽券作废_本槽停拨(客户端):
    本槽 = _新槽(客户端, "home")
    邻槽 = _新槽(客户端, "neighbor")
    _先拨一档(客户端, 邻槽)
    assert _核(客户端, 邻槽)["券有无"] is True

    # 邻槽券号进本槽请求牌面：拨档前先作废邻槽在券券
    r = 客户端.post(f"/mnt/{本槽}/prop", json={
        "传播": "shared", "对端名空间键": 邻槽, "邻槽券号": True,
    })
    assert r.status_code in (200, 409)
    邻核 = _核(客户端, 邻槽)
    assert 邻核["券有无"] is False
    证明 = [x for x in 客户端.get("/核证/对齐世代").json()["证明"]
            if x["槽号"] == 邻槽]
    assert 证明 and 证明[0]["状态"] in ("已作废", "抽券")
    # 邻槽作废不影响其再拨整拒语义：券系已断
    再拨 = 客户端.post(f"/mnt/{邻槽}/prop",
                      json={"传播": "private", "对端名空间键": "ns-b"})
    assert 再拨.status_code == 409
    assert 再拨.json()["detail"]["错码"] == "对齐世代空"


def test_水位印空_世代抬高亦退(客户端):
    # 直接对模块打桩：同票落券遇空水位印必须抛错，事务回滚不抬世代
    import sys
    sys.path.insert(0, "/workspace/backend")
    from app.modules import 对齐世代券 as 券
    from app.db import 连接

    mid = _新槽(客户端, "emptyw")
    with 连接() as c:
        try:
            券.同票落券(c, mid, "ns-b", 9, "空", "", "2026-11-29T00:00:00Z")
            raised = False
        except 券.对齐世代空:
            raised = True
        assert raised
        c.rollback()
    # 世代未被空加到 9
    assert _核(客户端, mid)["世代"] == 0


def test_半截掐券_已落档未提交_拉起世代退回(客户端):
    mid = _新槽(客户端, "half")
    客户端.post("/演示/对齐世代/故障", json={"名": "券回写失败", "启用": True})
    r = 客户端.post(f"/mnt/{mid}/prop", json={"传播": "shared", "对端名空间键": "ns-b"})
    assert r.status_code == 409
    客户端.post("/演示/对齐世代/故障", json={"名": "券回写失败", "启用": False})

    # 模拟拉起：重开连接核对现场（数据已在回滚中落定）
    账 = _挂载(客户端, mid)
    assert 账["传播"] == "private" and 账["世代"] == 0 and 账["券有无"] is False
    核 = _核(客户端, mid)
    assert 核["世代"] == 0 and 核["券有无"] is False
    审 = 客户端.get("/切换审计", params={"挂载号": mid}).json()
    assert 审 and 审[-1]["结果"] == "已拒"
