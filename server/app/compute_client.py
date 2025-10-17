import os, io
from typing import Dict, Tuple
import numpy as np
import trimesh

# --- MOCK モード：寸法からボックスGLBを生成 ---
def mock_generate_glb(params: Dict[str, float]) -> bytes:
    L = float(params.get("length", 1200.0)) / 1000.0
    W = float(params.get("width",  500.0)) / 1000.0
    H = float(params.get("height", 720.0)) / 1000.0
    box = trimesh.creation.box(extents=(L, W, H))
    buf = io.BytesIO()
    box.export(file_obj=buf, file_type="glb")
    return buf.getvalue()

# --- PROD モード（Rhino Compute 経由 / 雛形） ---
def prod_evaluate_definition(gh_path: str, params: Dict[str, float], base_url: str, api_key: str) -> bytes:
    """
    ここで compute_rhino3d を呼び出して GH 定義を解き、返ってきたジオメトリをGLBに変換する。
    参考: https://github.com/mcneel/compute.rhino3d / Guides
    （最小化のため雛形。まずは MOCK で動作確認→後でここを埋める）
    """
    raise NotImplementedError("Hook up compute_rhino3d. Start with MOCK mode.")
