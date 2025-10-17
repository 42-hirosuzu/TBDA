import os, json, asyncio
from typing import Dict, Any, Optional
from fastapi import FastAPI, Request, HTTPException, Depends, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi.responses import PlainTextResponse, StreamingResponse

from .utils import variant_id, etag_for_bytes
from .store import JobStore
from .compute_client import mock_generate_glb, prod_evaluate_definition

ASSET_CACHE_DIR = os.getenv("ASSET_CACHE_DIR", "./assets/cache")
DEFINITIONS_DIR = os.getenv("DEFINITIONS_DIR", "./gh")
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
TOKENS = set([t for t in os.getenv("AUTH_TOKENS","").split(",") if t])
COMPUTE_MODE = os.getenv("COMPUTE_MODE","mock")
COMPUTE_URL = os.getenv("COMPUTE_URL","")
COMPUTE_KEY = os.getenv("COMPUTE_KEY","")
RATE_LIMIT_STORAGE = os.getenv("RATE_LIMIT_STORAGE","memory://")

os.makedirs(ASSET_CACHE_DIR, exist_ok=True)

app = FastAPI(title="Parametric 3D Variants API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET","POST","HEAD","OPTIONS"],
    allow_headers=["Authorization","Content-Type","If-None-Match","Accept"],
)

limiter = Limiter(key_func=get_remote_address, storage_uri=RATE_LIMIT_STORAGE)
app.state.limiter = limiter

@app.exception_handler(RateLimitExceeded)
def _rate_limit_handler(request, exc):
    return PlainTextResponse("Too Many Requests", status_code=429)

def require_auth(request: Request):
    if not TOKENS:
        return
    auth = request.headers.get("Authorization","")
    if not auth.startswith("Bearer ") or auth.split(" ",1)[1] not in TOKENS:
        raise HTTPException(status_code=401, detail="Unauthorized")

# --- 簡易定義（必要なら JSON 化や Hops 自動抽出に差し替え） ---
DEFINITIONS: Dict[str, Dict[str, Any]] = {
    "example": {
        "name": "Example Box",
        "gh_path": os.path.join(DEFINITIONS_DIR, "example.gh"),
        "parameters": [
            {"name":"length","type":"number","min":300,"max":2000,"step":1,"default":1200,"unit":"mm"},
            {"name":"width","type":"number","min":200,"max":900,"step":1,"default":500,"unit":"mm"},
            {"name":"height","type":"number","min":300,"max":1200,"step":1,"default":720,"unit":"mm"},
        ],
        "format_default": "glb"
    },
    "cabinet": {
        "name": "Param Cabinet",
        "gh_path": os.path.join(DEFINITIONS_DIR, "cabinet.gh"),
        "parameters": [
            {"name":"length","type":"number","min":300,"max":2000,"step":1,"default":1200,"unit":"mm"},
            {"name":"width","type":"number","min":200,"max":900,"step":1,"default":500,"unit":"mm"},
            {"name":"height","type":"number","min":300,"max":1200,"step":1,"default":720,"unit":"mm"}
        ],
        "format_default": "glb"
    }
}

@app.get("/definitions/{defId}/parameters")
def get_parameters(defId: str):
    d = DEFINITIONS.get(defId)
    if not d: raise HTTPException(404)
    return {
        "definitionId": defId,
        "parameters": d["parameters"],
        "links": {"createVariant": f"/definitions/{defId}/variants"}
    }

jobstore = JobStore(ASSET_CACHE_DIR)

class CreateVariantBody(BaseModel):
    parameters: Dict[str, float]
    format: Optional[str] = Field(default="glb")

@app.get("/definitions")
def list_definitions():
    return {"items": [{"id": k, "name": v["name"]} for k,v in DEFINITIONS.items()]}

@app.get("/definitions/{defId}")
def get_definition(defId: str):
    d = DEFINITIONS.get(defId)
    if not d: raise HTTPException(404)
    return {"id": defId, "name": d["name"]}

@app.get("/definitions/{defId}/parameters")
def get_parameters(defId: str):
    d = DEFINITIONS.get(defId)
    if not d: raise HTTPException(404)
    return {
        "definitionId": defId,
        "parameters": d["parameters"],
        "links": {"createVariant": f"/definitions/{defId}/variants"}
    }

def _variant_links(vid: str, fmt: str):
    return {
        "self": f"/variants/{vid}",
        "mesh": f"/variants/{vid}/mesh?format={fmt}",
        "preview": f"/variants/{vid}/preview"
    }

def _mesh_path(vid: str, fmt: str) -> str:
    ext = "glb" if fmt=="glb" else "bin"
    return os.path.join(ASSET_CACHE_DIR, f"{vid}.{ext}")

def _produce_glb(def_id: str, params: Dict[str,float]) -> bytes:
    if COMPUTE_MODE == "mock":
        return mock_generate_glb(params)
    else:
        gh_path = DEFINITIONS[def_id]["gh_path"]
        return prod_evaluate_definition(gh_path, params, base_url=COMPUTE_URL, api_key=COMPUTE_KEY)

@app.post("/definitions/{defId}/variants")
@limiter.limit("10/minute")
def create_variant(request: Request, defId: str, body: CreateVariantBody, _=Depends(require_auth)):
    if defId not in DEFINITIONS: raise HTTPException(404)
    fmt = (body.format or DEFINITIONS[defId].get("format_default","glb")).lower()
    vid = variant_id(defId, body.parameters)
    path = _mesh_path(vid, fmt)

    # 軽い定義は同期で
    try:
        data = _produce_glb(defId, body.parameters)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f: f.write(data)
        et = etag_for_bytes(data)
        jobstore.set_completed(vid, path, et)
        return {"variantId": vid, "state": "completed", "links": _variant_links(vid, fmt)}
    except NotImplementedError:
        # 非同期処理（雛形）：バックグラウンドで生成
        jobstore.set_processing(vid)
        async def worker():
            try:
                data = _produce_glb(defId, body.parameters)
                with open(path, "wb") as f: f.write(data)
                et = etag_for_bytes(data)
                jobstore.set_completed(vid, path, et)
            except Exception as e:
                jobstore.set_failed(vid, str(e))
        asyncio.create_task(worker())
        return Response(
            content=json.dumps({"variantId": vid, "state":"processing", "links": {"self": f"/variants/{vid}"}}),
            status_code=202, media_type="application/json",
            headers={"Location": f"/variants/{vid}"}
        )

@app.get("/variants/{variantId}")
def get_variant(variantId: str):
    st = jobstore.get(variantId)
    if not st: raise HTTPException(404)
    return {
        "variantId": variantId,
        "state": st.state,
        "links": _variant_links(variantId, "glb")
    }

@app.get("/variants/{variantId}/mesh")
def get_mesh(variantId: str, request: Request, format: str = "glb"):
    st = jobstore.get(variantId)
    if not st or st.state != "completed" or not st.path: raise HTTPException(404)
    if not os.path.exists(st.path): raise HTTPException(404)

    inm = request.headers.get("If-None-Match")
    if inm and st.etag and inm.strip('"') == st.etag:
        return Response(status_code=304)

    def iterfile():
        with open(st.path, "rb") as f:
            yield from iter(lambda: f.read(1024*64), b"")

    media = "model/gltf-binary" if format=="glb" else "application/octet-stream"
    headers = {"ETag": f"\"{st.etag}\"", "Cache-Control": "public, max-age=3600"}
    return StreamingResponse(iterfile(), media_type=media, headers=headers)

@app.head("/variants/{variantId}/mesh")
def head_mesh(variantId: str, request: Request, format: str = "glb"):
    # 簡易版: GET と同じ前半だけ（304 判定まで）
    st = jobstore.get(variantId)
    if not st or st.state != "completed" or not st.path: raise HTTPException(404)
    inm = request.headers.get("If-None-Match")
    if inm and st.etag and inm.strip('"') == st.etag:
        return Response(status_code=304)
    return Response(headers={"ETag": f"\"{st.etag}\"", "Cache-Control": "public, max-age=3600"})

@app.get("/variants/{variantId}/preview")
def preview_placeholder(variantId: str):
    raise HTTPException(404, "preview not implemented")
