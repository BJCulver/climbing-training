import uuid
from datetime import date

import boto3
from fastapi import APIRouter, Depends

from ..config import Settings, get_settings
from ..schemas import UploadUrlRequest, UploadUrlResponse

router = APIRouter(prefix="/uploads", tags=["uploads"])

EXTENSION_BY_CONTENT_TYPE = {
    "audio/webm": "webm",
    "audio/mp4": "m4a",
    "audio/mpeg": "mp3",
}


def build_upload_key(user_id: uuid.UUID, content_type: str, *, today: date | None = None) -> str:
    """
    uploads/<user_id>/<YYYY-MM-DD>/<uuid>.<ext> — see
    app/services/transcribe.py, which parses this same shape back out
    on the S3-triggered side of the pipeline.
    """
    ext = EXTENSION_BY_CONTENT_TYPE.get(content_type, "bin")
    day = (today or date.today()).isoformat()
    return f"uploads/{user_id}/{day}/{uuid.uuid4()}.{ext}"


@router.post("/presign", response_model=UploadUrlResponse)
def presign_upload(
    body: UploadUrlRequest,
    # TODO(Phase 1): replace with the real authenticated-user dependency
    # once the Cognito JWT -> User lookup exists; a request shouldn't be
    # able to claim an arbitrary user_id for itself.
    user_id: uuid.UUID,
    settings: Settings = Depends(get_settings),
) -> UploadUrlResponse:
    key = build_upload_key(user_id, body.content_type)
    s3_client = boto3.client("s3", region_name=settings.aws_region)
    url = s3_client.generate_presigned_url(
        "put_object",
        Params={"Bucket": settings.audio_bucket, "Key": key, "ContentType": body.content_type},
        ExpiresIn=300,
    )
    return UploadUrlResponse(upload_url=url, s3_key=key)
