"""
Each user's own list of session types. Until they edit it, they get the
defaults below — the set the app shipped with, so data logged before types
were definable keeps the same keys.
"""

import re
from collections.abc import Iterable

from fastapi import HTTPException

from .domain import SessionTypeDef, User

DEFAULT_SESSION_TYPES: tuple[SessionTypeDef, ...] = (
    SessionTypeDef(key="aerobic_arc", label="ARC", abbr="ARC"),
    SessionTypeDef(key="rope_day", label="Rope day", abbr="RD"),
    SessionTypeDef(key="limit_boulder", label="Limit boulder", abbr="LB"),
    SessionTypeDef(key="strength_board", label="Board / strength", abbr="SB"),
    SessionTypeDef(key="power_endurance", label="Power endurance", abbr="PE"),
    SessionTypeDef(key="fingerboard", label="Fingerboard", abbr="FB"),
    SessionTypeDef(key="prehab", label="Prehab", abbr="PH"),
    SessionTypeDef(key="rest", label="Rest", abbr="RST", tracked=False),
    SessionTypeDef(key="other", label="Other", abbr="OTH", tracked=False),
)


def types_for(user: User) -> list[SessionTypeDef]:
    """The user's types (copies — callers may mutate and save them)."""
    source = user.session_types if user.session_types is not None else DEFAULT_SESSION_TYPES
    return [t.model_copy() for t in source]


def require_known(user: User, keys: Iterable[str | None]) -> None:
    """422 if any key isn't one of the user's types (archived ones still count)."""
    known = {t.key for t in types_for(user)}
    unknown = sorted({k for k in keys if k is not None and k not in known})
    if unknown:
        raise HTTPException(status_code=422, detail=f"Unknown session type: {', '.join(unknown)}")


def key_for_label(label: str, taken: set[str]) -> str:
    """A stable key from a label: "Campus board!" -> "campus_board" (deduped)."""
    base = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:36] or "type"
    key, n = base, 2
    while key in taken:
        key, n = f"{base}_{n}", n + 1
    return key
