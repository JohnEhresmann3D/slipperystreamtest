"""In-memory buffer store keyed by session_id:buffer_id, with idle eviction."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field

import numpy as np

from . import WORKING_RATE

IDLE_EVICT_SECONDS = 15 * 60


@dataclass
class Buffer:
    data: np.ndarray
    sample_rate: int = WORKING_RATE
    last_used: float = field(default_factory=time.monotonic)


class BufferStore:
    def __init__(self) -> None:
        self._buffers: dict[str, Buffer] = {}

    @staticmethod
    def _key(session_id: str, buffer_id: str) -> str:
        return f"{session_id}:{buffer_id}"

    def put(self, session_id: str, data: np.ndarray, sample_rate: int = WORKING_RATE) -> str:
        self._evict_idle()
        buffer_id = uuid.uuid4().hex[:8]
        self._buffers[self._key(session_id, buffer_id)] = Buffer(data, sample_rate)
        return buffer_id

    def get(self, session_id: str, buffer_id: str) -> Buffer:
        key = self._key(session_id, buffer_id)
        buf = self._buffers.get(key)
        if buf is None:
            raise KeyError(f"no buffer {buffer_id!r} in session {session_id!r}")
        buf.last_used = time.monotonic()
        return buf

    def drop(self, session_id: str, buffer_id: str) -> None:
        self._buffers.pop(self._key(session_id, buffer_id), None)

    def _evict_idle(self) -> None:
        cutoff = time.monotonic() - IDLE_EVICT_SECONDS
        for key in [k for k, b in self._buffers.items() if b.last_used < cutoff]:
            del self._buffers[key]
