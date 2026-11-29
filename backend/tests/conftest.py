"""测试公共夹具：每测试文件独立数据目录，启动时载入 fixtures/ 下 ns-a/ns-b 分文件。"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

后端目录 = Path(__file__).resolve().parents[1]
夹具目录 = 后端目录.parent / "fixtures"
sys.path.insert(0, str(后端目录))


@pytest.fixture(scope="module")
def 客户端(tmp_path_factory):
    数据 = tmp_path_factory.mktemp("数据")
    os.environ["数据目录"] = str(数据)
    os.environ["预置目录"] = str(夹具目录)
    for 名 in list(sys.modules):
        if 名 == "app" or 名.startswith("app."):
            del sys.modules[名]
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def 交错占忙():
    数据 = json.loads((夹具目录 / "ns-b.json").read_text(encoding="utf-8"))
    return 数据["交错占忙"]
