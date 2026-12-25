from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any


def sse_frame(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, separators=(',', ':'), default=str)}\n\n"


def split_deltas(content: str, width: int = 96) -> Iterable[str]:
    for start in range(0, len(content), width):
        yield content[start : start + width]


__all__ = ["sse_frame", "split_deltas"]
