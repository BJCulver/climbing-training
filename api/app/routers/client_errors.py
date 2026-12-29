"""
Errors from the web app, written to this function's CloudWatch log.

Each line starts with "Client error", which is what sends the alert email
(infra/modules/alerts). API Gateway limits how often this can be called.
"""

import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..auth import signed_in_user
from ..domain import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/client-errors", tags=["client-errors"])


class ClientError(BaseModel):
    where: str = Field(max_length=100)
    message: str = Field(max_length=500)
    stack: str = Field(default="", max_length=4000)


# signed_in_user, not current_user: this saves no data, and a guest hitting a
# bug is worth hearing about too.
@router.post("", status_code=204)
def report_client_error(body: ClientError, user: User = Depends(signed_in_user)) -> None:
    # As JSON, so a line break in the message can't fake a separate log line.
    who = "guest" if user.read_only else str(user.user_id)
    logger.error("Client error for %s: %s", who, body.model_dump_json())
