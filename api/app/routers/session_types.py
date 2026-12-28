"""
The user's own list of session types. Keys are fixed once created (sessions
and plan targets store them); everything else about a type can be edited.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, StringConstraints

from ..auth import current_user
from ..domain import SessionTypeDef, User
from ..repositories import plans as plans_repo
from ..repositories import sessions as sessions_repo
from ..repositories import users as users_repo
from ..session_types import key_for_label, types_for

router = APIRouter(prefix="/session-types", tags=["session-types"])

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
Abbr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4)]


class SessionTypeCreate(BaseModel):
    label: Label
    abbr: Abbr
    tracked: bool = True


class SessionTypeUpdate(BaseModel):
    """Only the fields sent (and not null) change."""

    label: Label | None = None
    abbr: Abbr | None = None
    tracked: bool | None = None
    archived: bool | None = None


def fresh_user(user: User = Depends(current_user)) -> User:
    """
    Re-read by primary key. current_user comes from the cognito_sub index,
    which lags writes, and saving a stale list would undo the previous edit.
    """
    return users_repo.get(user.user_id) or user


def _find(types: list[SessionTypeDef], key: str) -> SessionTypeDef:
    found = next((t for t in types if t.key == key), None)
    if found is None:
        raise HTTPException(status_code=404, detail="Session type not found")
    return found


def _require_unused_label(types: list[SessionTypeDef], label: str, own_key: str | None) -> None:
    clash = next(
        (t for t in types if t.key != own_key and t.label.casefold() == label.casefold()), None
    )
    if clash:
        hidden = " (hidden)" if clash.archived else ""
        raise HTTPException(
            status_code=409, detail=f'You already have a type called "{clash.label}"{hidden}'
        )


def _save(user: User, types: list[SessionTypeDef]) -> None:
    user.session_types = types
    users_repo.put(user)


@router.get("", response_model=list[SessionTypeDef])
def list_types(user: User = Depends(fresh_user)) -> list[SessionTypeDef]:
    """Every type, archived ones included — past sessions still need their labels."""
    return types_for(user)


@router.post("", response_model=SessionTypeDef, status_code=201)
def add_type(body: SessionTypeCreate, user: User = Depends(fresh_user)) -> SessionTypeDef:
    types = types_for(user)
    _require_unused_label(types, body.label, own_key=None)
    key = key_for_label(body.label, {t.key for t in types})
    created = SessionTypeDef(key=key, **body.model_dump())
    _save(user, [*types, created])
    return created


@router.patch("/{key}", response_model=SessionTypeDef)
def edit_type(
    key: str, body: SessionTypeUpdate, user: User = Depends(fresh_user)
) -> SessionTypeDef:
    types = types_for(user)
    _find(types, key)
    if body.label is not None:
        _require_unused_label(types, body.label, own_key=key)
    changes = body.model_dump(exclude_none=True)
    types = [t.model_copy(update=changes) if t.key == key else t for t in types]
    _save(user, types)
    return _find(types, key)


@router.delete("/{key}", status_code=204)
def delete_type(key: str, user: User = Depends(fresh_user)) -> Response:
    """Only for types nothing refers to; hide (archive) a type that's been used."""
    types = types_for(user)
    _find(types, key)
    in_sessions = any(key in s.all_types for s in sessions_repo.list_for_user(user.user_id))
    in_plan = any(
        target.session_type == key
        for template in plans_repo.list_templates(user.user_id)
        for week in template.weeks
        for target in week.prescription.targets
    )
    if in_sessions or in_plan:
        where = " and ".join(
            name for name, used in (("sessions", in_sessions), ("your plan", in_plan)) if used
        )
        raise HTTPException(status_code=409, detail=f"Used in {where} — hide it instead")
    _save(user, [t for t in types if t.key != key])
    return Response(status_code=204)
