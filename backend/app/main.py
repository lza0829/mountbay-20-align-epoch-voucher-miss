from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import seed
from app.modules import 对齐世代券 as 券
from app.routers import api

app = FastAPI(title="载界", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(券.对齐世代空)
def _对齐世代空处理器(_: Request, exc: 券.对齐世代空) -> JSONResponse:
    """错码「对齐世代空」与对端水位印前六位同框，全站唯一收口。"""
    return JSONResponse(
        status_code=409,
        content={
            "detail": {
                "错码": 券.错码_对齐世代空,
                "槽号": exc.槽号,
                "世代": exc.世代,
                "水位印前六位": exc.水位印前六位,
                "说明": str(exc),
            }
        },
    )


@app.on_event("startup")
def _启动():
    seed.初始化库()


app.include_router(api)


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

