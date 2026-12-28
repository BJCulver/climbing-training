"""What the app needs to know about the signed-in account itself."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..auth import current_user
from ..domain import User

router = APIRouter(prefix="/me", tags=["me"])


class Me(BaseModel):
    read_only: bool


@router.get("", response_model=Me)
def get_me(user: User = Depends(current_user)) -> Me:
    return Me(read_only=user.read_only)
