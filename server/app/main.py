import os
from pathlib import Path
from typing import Dict, Optional

from dotenv import load_dotenv
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .compute_client import mock_generate_glb, prod_evaluate_definition
from .store import JobStore, VariantState
from .utils import etag_for_bytes, variant_id

# --- Environment -----------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")


def _env_list(name: str) -> list[str]:
    raw = os.getenv(name, "")
    return [item.strip() for item in raw.split(",") if item.strip()]


ALLOWED_ORIGINS = _env_list("ALLOWED_ORIGINS") or ["*"]
AUTH_TOKENS = set(_env_list("AUTH_TOKENS"))
AUTH_REQUIRED = os.getenv("AUTH_REQUIRED", "false").lower() == "true"
COMPUTE_MODE = os.getenv("COMPUTE_MODE", "mock").lower()
ASSET_CACHE_DIR = Path(os.getenv("ASSET_CACHE_DIR", BASE_DIR / "assets" / "cache")).resolve()
ASSET_CACHE_DIR.mkdir(parents=True, exist_ok=True)

# --- App Init --------------------------------------------------------------
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STORE = JobStore(str(ASSET_CACHE_DIR))
VARIANT_META: Dict[str, Dict] = {}

# --- Definitions -----------------------------------------------------------
DEFINITIONS: Dict[str, Dict] = {
    "cabinet": {
        "id": "cabinet",
        "name": "Parametric Cabinet",
        "description": "Configurable cabinet carcass for demo purposes.",
        "processing": "async",
        "parameters": [
            {"name": "length", "min": 400, "max": 2000, "step": 10, "default": 1200, "unit": "mm"},
            {"name": "width", "min": 300, "max": 900, "step": 10, "default": 500, "unit": "mm"},
            {"name": "height", "min": 300, "max": 1200, "step": 10, "default": 720, "unit": "mm"},
        ],
        "gh_file": BASE_DIR / "gh" / "cabinet.gh",
    }
}


class ParamPayload(BaseModel):
    parameters: Dict[str, float]
    format: str = "glb"


# --- Helpers ---------------------------------------------------------------
def require_auth(request: Request) -> None:
    if not AUTH_TOKENS:
        return
    header = request.headers.get("Authorization")
    if not header:
        if AUTH_REQUIRED:
            raise HTTPException(status_code=401, detail="Missing bearer token")
        return
    if not header.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = header.split(" ", 1)[1].strip()
    if token not in AUTH_TOKENS:
        raise HTTPException(status_code=403, detail="Invalid token")


def normalize_parameters(definition: Dict, raw_params: Dict[str, float]) -> Dict[str, float]:
    params: Dict[str, float] = {}
    for spec in definition.get("parameters", []):
        name = spec["name"]
        value = raw_params.get(name, spec.get("default"))
        if value is None:
            raise HTTPException(status_code=400, detail=f"Missing parameter: {name}")
        try:
            value = float(value)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid value for {name}") from exc
        min_val = spec.get("min")
        max_val = spec.get("max")
        if min_val is not None and value < float(min_val):
            raise HTTPException(status_code=400, detail=f"{name} below minimum ({min_val})")
        if max_val is not None and value > float(max_val):
            raise HTTPException(status_code=400, detail=f"{name} above maximum ({max_val})")
        params[name] = value
    return params


def definition_or_404(def_id: str) -> Dict:
    definition = DEFINITIONS.get(def_id)
    if not definition:
        raise HTTPException(status_code=404, detail="Definition not found")
    return definition


def variant_document(vid: str, state: VariantState) -> Dict:
    meta = VARIANT_META.get(vid, {})
    body: Dict[str, Optional[Dict]] = {
        "variantId": vid,
        "definitionId": meta.get("definitionId"),
        "parameters": meta.get("parameters"),
        "state": state.state,
    }
    if state.error:
        body["error"] = state.error
    if state.state == "completed" and state.etag:
        body["links"] = {"mesh": f"/variants/{vid}/mesh"}
        body["etag"] = state.etag
    return body


def generate_variant_asset(def_id: str, vid: str, params: Dict[str, float], mesh_format: str) -> None:
    definition = definition_or_404(def_id)
    try:
        if COMPUTE_MODE == "mock":
            data = mock_generate_glb(params)
        elif COMPUTE_MODE == "prod":
            gh_file = definition.get("gh_file")
            base_url = os.getenv("COMPUTE_URL", "")
            api_key = os.getenv("COMPUTE_KEY", "")
            if not gh_file or not Path(gh_file).exists():
                raise RuntimeError("Grasshopper definition not found for production mode")
            data = prod_evaluate_definition(str(gh_file), params, base_url, api_key)
        else:
            raise RuntimeError(f"Unsupported COMPUTE_MODE: {COMPUTE_MODE}")

        mesh_path = ASSET_CACHE_DIR / f"{vid}.{mesh_format}"
        mesh_path.write_bytes(data)
        STORE.set_completed(vid, str(mesh_path), etag_for_bytes(data))
    except Exception as exc:  # noqa: BLE001 - propagate error state to clients
        STORE.set_failed(vid, str(exc))
        raise


# --- Routes ----------------------------------------------------------------
@app.get("/definitions")
def list_definitions():
    items = []
    for definition in DEFINITIONS.values():
        items.append(
            {
                "id": definition["id"],
                "name": definition.get("name"),
                "description": definition.get("description", ""),
                "processing": definition.get("processing", "async"),
            }
        )
    return {"items": items}


@app.get("/definitions/{def_id}/parameters")
def get_parameters(def_id: str):
    definition = definition_or_404(def_id)
    return {"definitionId": def_id, "parameters": definition["parameters"]}


@app.post("/definitions/{def_id}/variants")
def create_variant(
    def_id: str,
    payload: ParamPayload,
    background_tasks: BackgroundTasks,
    _: None = Depends(require_auth),
):
    definition = definition_or_404(def_id)
    params = normalize_parameters(definition, payload.parameters)
    vid = variant_id(def_id, params)

    meta = VARIANT_META.setdefault(
        vid,
        {
            "definitionId": def_id,
            "parameters": dict(params),
            "format": payload.format,
        },
    )
    meta.update({"parameters": dict(params), "format": payload.format})

    state = STORE.get(vid)
    if state and state.state == "completed":
        return JSONResponse(variant_document(vid, state))
    if state and state.state == "processing":
        return JSONResponse(
            {"variantId": vid, "state": state.state},
            status_code=202,
            headers={"Location": f"/variants/{vid}"},
        )

    STORE.set_processing(vid)
    processing_mode = definition.get("processing", "async")

    if processing_mode == "sync":
        try:
            generate_variant_asset(def_id, vid, dict(params), payload.format)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        completed = STORE.get(vid)
        if not completed:
            raise HTTPException(status_code=500, detail="Variant state unavailable")
        return JSONResponse(variant_document(vid, completed), status_code=201)

    background_tasks.add_task(generate_variant_asset, def_id, vid, dict(params), payload.format)
    return JSONResponse(
        {"variantId": vid, "state": "processing"},
        status_code=202,
        headers={"Location": f"/variants/{vid}"},
    )


@app.get("/variants/{vid}")
def get_variant(vid: str):
    state = STORE.get(vid)
    if not state:
        raise HTTPException(status_code=404, detail="Variant not found")
    return variant_document(vid, state)


@app.get("/variants/{vid}/mesh")
def get_mesh(vid: str, request: Request):
    state = STORE.get(vid)
    if not state or state.state != "completed" or not state.path:
        raise HTTPException(status_code=404, detail="Variant not ready")

    inm = request.headers.get("If-None-Match")
    if inm:
        candidate = inm.strip().strip('"')
        if candidate == state.etag:
            return Response(status_code=304)

    mesh_path = Path(state.path)
    if not mesh_path.exists():
        raise HTTPException(status_code=404, detail="Mesh not found")

    data = mesh_path.read_bytes()
    headers = {"ETag": f'"{state.etag}"'} if state.etag else {}
    return Response(content=data, media_type="application/octet-stream", headers=headers)
