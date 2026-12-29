"""
The real API for the browser tests in web/e2e: moto's in-memory AWS, Cycle 1
seeded, one signed-in user. Nothing persists and no real AWS account is used.

    python -m scripts.e2e_server [port]
"""

import os
import sys

import boto3
import uvicorn
from fastapi.middleware.cors import CORSMiddleware
from moto import mock_aws

USER_SUB = "e2e-user"


def main(port: int) -> None:
    # Fake credentials first, so nothing here can ever reach a real account.
    os.environ.pop("AWS_PROFILE", None)
    os.environ.update(
        AWS_ACCESS_KEY_ID="testing",
        AWS_SECRET_ACCESS_KEY="testing",
        AWS_SESSION_TOKEN="testing",
        AWS_DEFAULT_REGION="us-east-1",
        DEV_AUTH_USER_SUB=USER_SUB,
        AWS_ENDPOINT_URL_DYNAMODB="",  # wins over a .env file
    )
    with mock_aws():
        from app.domain import User
        from app.main import app
        from app.repositories import users
        from scripts.local_tables import create_tables
        from scripts.seed_cycle_1 import seed

        create_tables(boto3.resource("dynamodb", region_name="us-east-1"))
        user = users.put(User(email="e2e@example.com", cognito_sub=USER_SUB))
        seed(user.user_id)
        # API Gateway answers CORS when deployed; there's no gateway here.
        app.add_middleware(
            CORSMiddleware,
            allow_origin_regex=r"http://localhost:\d+",
            allow_methods=["*"],
            allow_headers=["*"],
        )
        uvicorn.run(app, port=port, log_level="warning")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8000)
