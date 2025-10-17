import hashlib, json
from typing import Dict, Any

def variant_id(def_id: str, params: Dict[str, float]) -> str:
    s = json.dumps({"def": def_id, "p": dict(sorted(params.items()))}, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]

def etag_for_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
