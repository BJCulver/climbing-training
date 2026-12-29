# A synthetic visitor: signs in to the live app as the guest every few hours,
# reads something, and makes sure it still can't change anything. The other
# alarms need an error to happen; this one also notices when nobody can get in.
#
# AWS calls this a canary. The steps are in canary/check.mjs.

locals {
  name = "${var.name_prefix}-guest"

  # In the file name because Terraform only notices a new package by its path.
  code_hash = substr(sha256(join("", [for f in sort(fileset("${path.module}/canary", "*")) : filesha256("${path.module}/canary/${f}")])), 0, 12)
}

data "archive_file" "canary" {
  type        = "zip"
  source_dir  = "${path.module}/canary"
  output_path = "${path.module}/.build/guest-check-${local.code_hash}.zip"
}

resource "aws_synthetics_canary" "guest" {
  name                 = local.name
  runtime_version      = "syn-nodejs-playwright-9.1"
  handler              = "index.handler"
  zip_file             = data.archive_file.canary.output_path
  execution_role_arn   = aws_iam_role.canary.arn
  artifact_s3_location = "s3://${aws_s3_bucket.results.bucket}/"
  start_canary         = true
  delete_lambda        = true

  success_retention_period = 30
  failure_retention_period = 30

  schedule {
    expression = "rate(${var.every_hours} hours)"
  }

  run_config {
    timeout_in_seconds    = 180
    memory_in_mb          = 1024
    environment_variables = { WEB_URL = var.web_url }
  }

  depends_on = [aws_iam_role_policy.canary]
}

resource "aws_cloudwatch_metric_alarm" "guest_check_failing" {
  alarm_name        = "${var.name_prefix}-guest-check-failing"
  alarm_description = "A scheduled sign-in as the guest failed, or stopped running. Which step, with a screenshot: CloudWatch > Synthetics canaries > ${local.name}. To repeat it: npm run check:live in web/."
  alarm_actions     = [var.alerts_topic_arn]

  namespace           = "CloudWatchSynthetics"
  metric_name         = "SuccessPercent"
  dimensions          = { CanaryName = aws_synthetics_canary.guest.name }
  statistic           = "Average"
  period              = var.every_hours * 3600
  evaluation_periods  = 1
  comparison_operator = "LessThanThreshold"
  threshold           = 100
  treat_missing_data  = "breaching" # a check that quietly stops is a failure too
}

# AWS names the check's function itself. Its role can't create a log group, so
# this is the only one and its logs expire like the others.
resource "aws_cloudwatch_log_group" "canary" {
  name              = "/aws/lambda/${split(":", aws_synthetics_canary.guest.engine_arn)[6]}"
  retention_in_days = var.log_retention_days
}

# Reports, and a screenshot when a step fails.
resource "aws_s3_bucket" "results" {
  bucket        = "${var.name_prefix}-guest-check-${var.bucket_suffix}"
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "results" {
  bucket                  = aws_s3_bucket.results.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "results" {
  bucket = aws_s3_bucket.results.id

  rule {
    id     = "expire-old-results"
    status = "Enabled"
    filter {}

    expiration {
      days = 30
    }
  }
}

resource "aws_iam_role" "canary" {
  name = "${var.name_prefix}-guest-check"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

data "aws_region" "current" {}
data "aws_caller_identity" "current" {}

# What AWS says a canary needs, and nothing in the app: it only visits the site.
resource "aws_iam_role_policy" "canary" {
  name = "${var.name_prefix}-guest-check"
  role = aws_iam_role.canary.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:PutObject", "s3:GetObject"]
        Resource = "${aws_s3_bucket.results.arn}/*"
      },
      {
        Effect   = "Allow"
        Action   = "s3:GetBucketLocation"
        Resource = aws_s3_bucket.results.arn
      },
      {
        Effect   = "Allow"
        Action   = "s3:ListAllMyBuckets"
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "arn:aws:logs:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:log-group:/aws/lambda/cwsyn-${local.name}-*"
      },
      {
        Effect    = "Allow"
        Action    = "cloudwatch:PutMetricData"
        Resource  = "*"
        Condition = { StringEquals = { "cloudwatch:namespace" = "CloudWatchSynthetics" } }
      },
    ]
  })
}
