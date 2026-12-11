"""Day-1 structured JSONL observability tracer for NOP V0.1."""

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, List


class NOPTracer:
    """Append-only structured event trace (Filesystem State + Observability)."""

    def __init__(self, trace_path: str) -> None:
        self.trace_path = trace_path
        parent = os.path.dirname(trace_path)
        if parent:
            os.makedirs(parent, exist_ok=True)

    def record(self, event_type: str, frame_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        entry = {
            "ts": round(time.time(), 4),
            "event": event_type,
            "frame_id": frame_id,
            "payload": payload,
        }
        with open(self.trace_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def read_recent(self, limit: int = 50) -> List[Dict[str, Any]]:
        if not os.path.exists(self.trace_path):
            return []
        with open(self.trace_path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()[-limit:]
        return [json.loads(line) for line in lines if line.strip()]
