resource "aws_iam_role" "start_transcribe" {
  name = "${var.name_prefix}-start-transcribe-lambda"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "start_transcribe_vpc" {
  role       = aws_iam_role.start_transcribe.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

resource "aws_iam_role_policy" "start_transcribe_permissions" {
  name = "${var.name_prefix}-start-transcribe-permissions"
  role = aws_iam_role.start_transcribe.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ReadDbSecret"
        Effect   = "Allow"
        Action   = "secretsmanager:GetSecretValue"
        Resource = var.db_secret_arn
      },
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
  name = "${var.name_prefix}-extract-lambda"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "extract_vpc" {
  role       = aws_iam_role.extract.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

resource "aws_iam_role_policy" "extract_permissions" {
  name = "${var.name_prefix}-extract-permissions"
  role = aws_iam_role.extract.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ReadDbSecret"
        Effect   = "Allow"
        Action   = "secretsmanager:GetSecretValue"
        Resource = var.db_secret_arn
      },
      {
        Sid      = "ReadTranscribeOutput"
        Effect   = "Allow"
        Action   = "s3:GetObject"
        Resource = "${var.audio_bucket_arn}/transcripts/*"
      },
      {
        Sid      = "InvokeBedrockClaude"
        Effect   = "Allow"
        Action   = "bedrock:InvokeModel"
        Resource = var.bedrock_model_arn
      }
    ]
  })
}
