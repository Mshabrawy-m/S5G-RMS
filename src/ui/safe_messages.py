"""User-safe error messages.

User-facing widgets never receive raw exception text, file paths, or tracebacks.
Details are logged server-side only, with common secret patterns redacted.
"""
from __future__ import annotations

import logging
import re
from typing import Union

_LOG = logging.getLogger("s5g.safe_errors")

_SECRET = re.compile(r"(?:gsk_|sk-)[A-Za-z0-9_-]{8,}", re.IGNORECASE)


def _redact(text: str, limit: int = 300) -> str:
    return _SECRET.sub("[redacted]", str(text))[:limit]


def report_internal(context: str, detail: Union[BaseException, str]) -> None:
    """Log a server-side diagnostic; never return it to the UI.

    Only the exception type and a redacted, truncated detail are logged.
    """
    if isinstance(detail, BaseException):
        _LOG.warning("%s: %s: %s", context, type(detail).__name__, _redact(str(detail)))
    else:
        _LOG.warning("%s: %s", context, _redact(detail))
