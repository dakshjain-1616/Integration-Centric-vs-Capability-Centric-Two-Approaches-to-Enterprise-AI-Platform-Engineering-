"""
Hash-chained, append-only audit sink (docs/06 §7).

Each record references the prior record's hash, so any tampering breaks the chain and is
detectable. In production this mirrors to WORM storage and streams to the SIEM (docs/10 §7).
"""
from __future__ import annotations

import hashlib
import json
from typing import Any


class AuditLog:
    def __init__(self) -> None:
        self._records: list[dict] = []
        self._prev_hash = "genesis"

    def write(self, record: dict[str, Any]) -> str:
        payload = json.dumps(record, sort_keys=True, default=str)
        chained = hashlib.sha256((self._prev_hash + payload).encode()).hexdigest()
        entry = {**record, "_prev": self._prev_hash, "_hash": chained}
        self._records.append(entry)
        self._prev_hash = chained
        return chained

    def verify(self) -> bool:
        """Re-walk the chain; returns False if any record was altered or reordered."""
        prev = "genesis"
        for entry in self._records:
            record = {k: v for k, v in entry.items() if k not in ("_prev", "_hash")}
            payload = json.dumps(record, sort_keys=True, default=str)
            expect = hashlib.sha256((prev + payload).encode()).hexdigest()
            if entry["_prev"] != prev or entry["_hash"] != expect:
                return False
            prev = entry["_hash"]
        return True

    def __len__(self) -> int:
        return len(self._records)

    @property
    def records(self) -> list[dict]:
        return list(self._records)
