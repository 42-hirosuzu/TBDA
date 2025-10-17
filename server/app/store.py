import os, json, time, threading
from dataclasses import dataclass, field
from typing import Dict, Optional

@dataclass
class VariantState:
    state: str = "processing"  # processing | completed | failed
    path: Optional[str] = None
    etag: Optional[str] = None
    error: Optional[str] = None
    updated_at: float = field(default_factory=time.time)

class JobStore:
    """極薄いインメモリ管理（実運用はRedis/DBへ）"""
    def __init__(self, cache_dir: str):
        self.cache_dir = cache_dir
        self.lock = threading.Lock()
        self.variants: Dict[str, VariantState] = {}

    def get(self, vid: str) -> Optional[VariantState]:
        with self.lock:
            return self.variants.get(vid)

    def set_processing(self, vid: str):
        with self.lock:
            self.variants[vid] = VariantState(state="processing")

    def set_completed(self, vid: str, path: str, etag: str):
        with self.lock:
            st = self.variants.get(vid, VariantState())
            st.state, st.path, st.etag, st.updated_at = "completed", path, etag, time.time()
            self.variants[vid] = st

    def set_failed(self, vid: str, error: str):
        with self.lock:
            st = self.variants.get(vid, VariantState())
            st.state, st.error, st.updated_at = "failed", error, time.time()
            self.variants[vid] = st
