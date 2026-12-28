locals {
  lambda_assume_role = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })

  table_access = {
    Sid      = "AppTables"
    Effect   = "Allow"
    Action   = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:Query"]
    Resource = var.table_arns
  }
}

resource "aws_iam_role" "start_transcribe" {
  name               = "${var.name_prefix}-start-transcribe-lambda"
  assume_role_policy = local.lambda_assume_role
}

resource "aws_iam_role_policy_attachment" "start_transcribe_basic" {
  role       = aws_iam_role.start_transcribe.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "start_transcribe_permissions" {
  name = "${var.name_prefix}-start-transcribe-permissions"
  role = aws_iam_role.start_transcribe.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      local.table_access,
      {
        Sid      = "ReadUploadedAudio"
        Effect   = "Allow"
        Action   = "s3:GetObject"
        Resource = "${var.audio_bucket_arn}/*"
      },
      {
        Sid      = "WriteTranscribeOutput"
        Effect   = "Allow"
        Action   = "s3:PutObject"
        Resource = "${var.audio_bucket_arn}/transcripts/*"
      },
      {
        Sid      = "StartTranscriptionJobs"
        Effect   = "Allow"
        Action   = ["transcribe:StartTranscriptionJob", "transcribe:GetTranscriptionJob"]
        Resource = "*" # Transcribe jobs aren't ARN-scopable at creation time
      }
    ]
  })
}

resource "aws_iam_role" "extract" {
  name               = "${var.name_prefix}-extract-lambda"
  assume_role_policy = local.lambda_assume_role
}

resource "aws_iam_role_policy_attachment" "extract_basic" {
  role       = aws_iam_role.extract.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "extract_permissions" {
  name = "${var.name_prefix}-extract-permissions"
  role = aws_iam_role.extract.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      local.table_access,
      {
        Sid      = "ReadTranscribeOutput"
        Effect   = "Allow"
        Action   = "s3:GetObject"
        Resource = "${var.audio_bucket_arn}/transcripts/*"
      },
      {
        # Lets Anthropic's API verify it's this function calling, so there's no
        # API key. Good for nothing else: the token only works for that audience.
        Sid       = "IdentifyToClaude"
        Effect    = "Allow"
        Action    = "sts:GetWebIdentityToken"
        Resource  = "*"
        Condition = { "ForAllValues:StringEquals" = { "sts:IdentityTokenAudience" = ["https://api.anthropic.com"] } }
      }
    ]
  })
}
