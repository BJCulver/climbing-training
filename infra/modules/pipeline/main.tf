# The async AI-logging pipeline: S3 upload -> start a Transcribe job ->
# (on completion, via EventBridge) -> Bedrock extraction -> DB draft
# for the Review page to show.
#
# Both Lambdas reuse the same deployment package the api module already
# built (same api/app source — just different handler entry points),
# so this module takes that zip as an input instead of re-zipping.
#
# Convention: uploaded audio lives under uploads/, Transcribe output
# lives under transcripts/ — the S3 notification is scoped to uploads/
# only, so writing a transcript doesn't re-trigger this same pipeline.

resource "aws_lambda_function" "start_transcribe" {
  function_name = "${var.name_prefix}-start-transcribe"
  role          = aws_iam_role.start_transcribe.arn

  filename         = var.lambda_package_path
  source_code_hash = var.lambda_package_hash

  handler     = "app.services.transcribe.handler"
  runtime     = "python3.12"
  timeout     = 30
  memory_size = 256

  vpc_config {
    subnet_ids         = var.private_subnet_ids
    security_group_ids = [var.lambda_security_group_id]
  }

  environment {
    variables = {
      DB_SECRET_ARN = var.db_secret_arn
      DB_ENDPOINT   = var.db_endpoint
      DB_NAME       = var.db_name
      AUDIO_BUCKET  = var.audio_bucket_name
    }
  }
}

resource "aws_lambda_permission" "s3_invoke_start_transcribe" {
  statement_id  = "AllowS3Invoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.start_transcribe.function_name
  principal     = "s3.amazonaws.com"
  source_arn    = var.audio_bucket_arn
}

resource "aws_s3_bucket_notification" "audio_upload" {
  bucket = var.audio_bucket_name

  lambda_function {
    lambda_function_arn = aws_lambda_function.start_transcribe.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = var.upload_prefix
  }

  depends_on = [aws_lambda_permission.s3_invoke_start_transcribe]
}

resource "aws_lambda_function" "extract" {
  function_name = "${var.name_prefix}-extract"
  role          = aws_iam_role.extract.arn

  filename         = var.lambda_package_path
  source_code_hash = var.lambda_package_hash

  handler     = "app.services.extract.handler"
  runtime     = "python3.12"
  timeout     = 60
  memory_size = 512

  vpc_config {
    subnet_ids         = var.private_subnet_ids
    security_group_ids = [var.lambda_security_group_id]
  }

  environment {
    variables = {
      DB_SECRET_ARN     = var.db_secret_arn
      DB_ENDPOINT       = var.db_endpoint
      DB_NAME           = var.db_name
      AUDIO_BUCKET      = var.audio_bucket_name
      BEDROCK_MODEL_ID  = var.bedrock_model_id
    }
  }
}

resource "aws_cloudwatch_event_rule" "transcribe_job_complete" {
  name = "${var.name_prefix}-transcribe-job-complete"

  event_pattern = jsonencode({
    source      = ["aws.transcribe"]
    "detail-type" = ["Transcribe Job State Change"]
    detail = {
      TranscriptionJobStatus = ["COMPLETED", "FAILED"]
    }
  })
}

resource "aws_cloudwatch_event_target" "invoke_extract" {
  rule = aws_cloudwatch_event_rule.transcribe_job_complete.name
  arn  = aws_lambda_function.extract.arn
}

resource "aws_lambda_permission" "events_invoke_extract" {
  statement_id  = "AllowEventBridgeInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.extract.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.transcribe_job_complete.arn
}
