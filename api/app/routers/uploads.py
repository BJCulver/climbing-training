import uuid
from datetime import date

import boto3
from fastapi import APIRouter, Depends, HTTPException

from ..auth import current_user
from ..config import Settings, get_settings
from ..domain import User
from ..schemas import UploadUrlRequest, UploadUrlResponse

router = APIRouter(prefix="/uploads", tags=["uploads"])

EXTENSION_BY_CONTENT_TYPE = {
    "audio/webm": "webm",
    "audio/mp4": "m4a",
    "audio/x-m4a": "m4a",
    "audio/mpeg": "mp3",
    "audio/wav": "wav",
}


def base_content_type(content_type: str) -> str:
    """'audio/webm;codecs=opus' (what browsers' MediaRecorder reports) -> 'audio/webm'."""
    return content_type.split(";", 1)[0].strip().lower()


def build_upload_key(user_id: uuid.UUID, content_type: str, *, today: date | None = None) -> str:
    """
    uploads/<user_id>/<YYYY-MM-DD>/<uuid>.<ext> — see
    app/services/transcribe.py, which parses this same shape back out
    on the S3-triggered side of the pipeline.
    """
    ext = EXTENSION_BY_CONTENT_TYPE[base_content_type(content_type)]
    day = (today or date.today()).isoformat()
    return f"uploads/{user_id}/{day}/{uuid.uuid4()}.{ext}"


@router.post("/presign", response_model=UploadUrlResponse)
def presign_upload(
    body: UploadUrlRequest,
    user: User = Depends(current_user),
    settings: Settings = Depends(get_settings),
) -> UploadUrlResponse:
    if base_content_type(body.content_type) not in EXTENSION_BY_CONTENT_TYPE:
        # Reject here rather than accept audio Transcribe can't read.
        raise HTTPException(status_code=422, detail=f"Unsupported audio type: {body.content_type}")
    # The key embeds the *authenticated* user's id — the transcribe Lambda
    # trusts it to attribute the recording, so it must never come from input.
    key = build_upload_key(user.user_id, body.content_type, today=body.session_date)
    s3_client = boto3.client("s3", region_name=settings.aws_region)
    url = s3_client.generate_presigned_url(
        "put_object",
        Params={"Bucket": settings.audio_bucket, "Key": key, "ContentType": body.content_type},
        ExpiresIn=300,
    )
    return UploadUrlResponse(upload_url=url, s3_key=key)
