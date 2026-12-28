resource "aws_iam_role" "lambda_exec" {
  name = "${var.name_prefix}-api-lambda"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

# CloudWatch Logs only — no VPC, so no ENI permissions needed.
resource "aws_iam_role_policy_attachment" "basic_execution" {
  role       = aws_iam_role.lambda_exec.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "api_permissions" {
  name = "${var.name_prefix}-api-lambda-permissions"
  role = aws_iam_role.lambda_exec.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "AppTables"
        Effect = "Allow"
        Action = [
          "dynamodb:GetItem",
          "dynamodb:PutItem",
          "dynamodb:UpdateItem",
          "dynamodb:DeleteItem",
          "dynamodb:Query",
        ]
        Resource = var.table_arns
      },
      {
        Sid      = "PresignAudioUploads"
        Effect   = "Allow"
        Action   = "s3:PutObject"
        Resource = "${var.audio_bucket_arn}/uploads/*"
      },
      {
        # Deleting a session also removes its audio + transcript.
        Sid    = "DeleteSessionAudio"
        Effect = "Allow"
        Action = "s3:DeleteObject"
        Resource = [
          "${var.audio_bucket_arn}/uploads/*",
          "${var.audio_bucket_arn}/transcripts/*",
        ]
      },
      {
        # POST /sessions/from-note extracts a draft synchronously.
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
