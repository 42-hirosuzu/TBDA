from fastapi import FastAPI, Response, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import hashlib, json, time

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 開発用
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ParamPayload(BaseModel):
    parameters: dict
    format: str = "glb"

VARIANTS: dict[str, dict] = {}

@app.get("/definitions/{def_id}/parameters")
def get_parameters(def_id: str):
    return {
        "definitionId": def_id,
        "parameters": [
            {"name": "width",  "min": 300, "max": 900, "step": 10, "default": 600, "unit": "mm"},
            {"name": "height", "min": 300, "max": 900, "step": 10, "default": 600, "unit": "mm"},
            {"name": "depth",  "min": 200, "max": 600, "step": 10, "default": 400, "unit": "mm"},
        ]
    }

def variant_id_for(def_id: str, params: dict) -> str:
    key = json.dumps({"def": def_id, "p": params}, sort_keys=True, separators=(",",":"))
    return hashlib.sha1(key.encode()).hexdigest()[:12]

@app.post("/definitions/{def_id}/variants")
def create_variant(def_id: str, payload: ParamPayload):
    vid = variant_id_for(def_id, payload.parameters)
    VARIANTS[vid] = {
        "variantId": vid,
        "state": "completed",
        "links": {"mesh": f"/variants/{vid}/mesh"},
        "parameters": payload.parameters,
        "ts": time.time(),
    }
    return Response(
        content=json.dumps({"variantId": vid}),
        media_type="application/json",
        status_code=202,
        headers={"Location": f"/variants/{vid}"}
    )

@app.get("/variants/{vid}")
def get_variant(vid: str):
    v = VARIANTS.get(vid)
    if not v:
        return Response(status_code=404)
    return v

@app.get("/variants/{vid}/mesh")
def get_mesh(vid: str, request: Request):
    v = VARIANTS.get(vid)
    if not v:
        return Response(status_code=404)
    etag = hashlib.sha1(vid.encode()).hexdigest()
    inm = request.headers.get("If-None-Match")
    if inm and inm.strip('"') == etag:
        return Response(status_code=304)
    content = f"mesh-for-{vid}".encode()
    return Response(
        content=content,
        media_type="application/octet-stream",
        headers={"ETag": f'"{etag}"'}
    )
