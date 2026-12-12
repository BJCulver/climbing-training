# Two buckets: raw voice-memo audio (private, short-lived), and the
# PWA's static build (private — served only through CloudFront via
# Origin Access Control, configured in the cdn module which owns the
# bucket policy granting that access).

resource "aws_s3_bucket" "audio" {
  bucket = "${var.name_prefix}-audio-${var.bucket_suffix}"
}

resource "aws_s3_bucket_public_access_block" "audio" {
  bucket                  = aws_s3_bucket.audio.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "audio" {
  bucket = aws_s3_bucket.audio.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_cors_configuration" "audio" {
  bucket = aws_s3_bucket.audio.id

  cors_rule {
    allowed_methods = ["PUT"]
    allowed_origins = var.allowed_origins
    allowed_headers = ["*"]
    max_age_seconds = 3000
  }
}

# Raw audio doesn't need to live forever once it's transcribed —
# transcripts/extracted data are what actually matter long-term.
resource "aws_s3_bucket_lifecycle_configuration" "audio" {
  bucket = aws_s3_bucket.audio.id

  rule {
    id     = "expire-old-audio"
    status = "Enabled"
    filter {}

    expiration {
      days = var.audio_retention_days
    }
  }
}

resource "aws_s3_bucket" "frontend" {
  count = var.create_frontend_bucket ? 1 : 0

  bucket = "${var.name_prefix}-web-${var.bucket_suffix}"
}

resource "aws_s3_bucket_public_access_block" "frontend" {
  count = var.create_frontend_bucket ? 1 : 0

  bucket                  = aws_s3_bucket.frontend[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "frontend" {
  count = var.create_frontend_bucket ? 1 : 0

  bucket = aws_s3_bucket.frontend[0].id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
