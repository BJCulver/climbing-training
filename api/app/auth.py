"""
Who is making this request.

Deployed: API Gateway's JWT authorizer has already verified the Cognito
token (signature, expiry, audience) before the Lambda runs, and Mangum
exposes the original API Gateway event — verified claims included — as
request.scope["aws.event"]. The client can't forge that; it isn't read
from anything the client sends.

Local dev (no API Gateway): set DEV_AUTH_USER_SUB to act as that Cognito
user. It's ignored whenever an API Gateway event is present, so it can't
take effect in Lambda even if the env var were set there by mistake.

Routes get their user from current_user, so that is also where a read-only account is
stopped from changing anything or starting work that costs money.
"""

from fastapi import Depends, HTTPException, Request

from .config import Settings, get_settings
from .domain import User
from .repositories import users as users_repo

READ_METHODS = {"GET", "HEAD", "OPTIONS"}


def _claims_from_api_gateway(request: Request) -> dict | None:
    event = request.scope.get("aws.event")
    if event is None:
        return None
    try:
        return event["requestContext"]["authorizer"]["jwt"]["claims"]
    except (KeyError, TypeError):
        # Behind API Gateway but no verified claims: the route wasn't
        # authorized. Never fall back to the dev override in this case.
        raise HTTPException(status_code=401, detail="Not authenticated") from None


def signed_in_user(request: Request, settings: Settings = Depends(get_settings)) -> User:
    """Who is calling. Routes want current_user, which also stops read-only accounts."""
    claims = _claims_from_api_gateway(request)
    if claims is None:
        if not settings.dev_auth_user_sub:
            raise HTTPException(status_code=401, detail="Not authenticated")
        claims = {"sub": settings.dev_auth_user_sub}

    sub = claims.get("sub")
    if not sub:
        raise HTTPException(status_code=401, detail="Token has no subject")

    user = users_repo.get_by_cognito_sub(sub)
    if user is None:
        # Sign-up is admin-only (see infra/modules/auth), so a verified
        # token means an account we created — provision its record on
        # first use rather than requiring a separate setup step.
        user = users_repo.put(User(cognito_sub=sub, email=claims.get("email", "")))
    return user


def current_user(request: Request, user: User = Depends(signed_in_user)) -> User:
    if user.read_only and request.method not in READ_METHODS:
        raise HTTPException(
            status_code=403, detail="This is a read-only demo account, so nothing was changed."
        )
    return user
