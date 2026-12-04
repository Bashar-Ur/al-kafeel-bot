"""HTTP responses that keep Arabic text as UTF-8, not ``\\u`` escapes."""

from __future__ import annotations

import json
from typing import Any

from starlette.responses import JSONResponse


class UTF8JSONResponse(JSONResponse):
    """JSON response encoded as UTF-8 with unescaped Unicode."""

    media_type = "application/json; charset=utf-8"

    def render(self, content: Any) -> bytes:
        """Dump JSON with ``ensure_ascii=False`` and encode as UTF-8."""
        return json.dumps(
            content,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
            default=str,
        ).encode("utf-8")
