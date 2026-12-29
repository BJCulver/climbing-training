# Emails when something breaks. Three kinds of alarm, because the app hides
# most failures from Lambda's own error count: the API turns a crash into a
# 500 response, and a failed AI draft is saved for the user to fill in.
#
# The email address is subscribed by hand (docs/runbook.md), not here: this
# repo is public, and so are its deploy logs.

resource "aws_sns_topic" "alerts" {
  name = "${var.name_prefix}-alerts"
}

locals {
  notify = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "api_failing" {
  alarm_name        = "${var.name_prefix}-api-failing"
  alarm_description = "The API answered a request with a server error. Logs: aws logs tail /aws/lambda/${var.api_function_name} --since 1h"
  alarm_actions     = local.notify

  namespace           = "AWS/ApiGateway"
  metric_name         = "5xx"
  dimensions          = { ApiId = var.api_id }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  treat_missing_data  = "notBreaching"
}

# Crashes and timeouts in the functions no one is waiting on.
resource "aws_cloudwatch_metric_alarm" "voice_notes_failing" {
  for_each = var.background_function_names

  alarm_name        = "${var.name_prefix}-${each.key}-failing"
  alarm_description = "A voice note's background step crashed or timed out. Logs: aws logs tail /aws/lambda/${each.value} --since 1h"
  alarm_actions     = local.notify

  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  dimensions          = { FunctionName = each.value }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  treat_missing_data  = "notBreaching"
}

# Failures the code handles itself. api/app/services/extract.py starts each of
# these log lines with "Draft failed"; a test there checks the two still match.
# Lambda creates a function's log group the first time it runs.
resource "aws_cloudwatch_log_metric_filter" "drafts_failed" {
  for_each = toset([var.api_function_name, var.background_function_names["extract"]])

  name           = "${each.value}-draft-failed"
  log_group_name = "/aws/lambda/${each.value}"
  pattern        = "\"Draft failed\""

  metric_transformation {
    namespace = var.name_prefix
    name      = "DraftsFailed"
    value     = "1"
  }
}

resource "aws_cloudwatch_metric_alarm" "drafts_failing" {
  alarm_name        = "${var.name_prefix}-drafts-failing"
  alarm_description = "A note couldn't be turned into a draft (Claude, Transcribe or sign-in to Claude). The note itself is saved. Search both logs for \"Draft failed\": ${join(", ", [for f in aws_cloudwatch_log_metric_filter.drafts_failed : f.log_group_name])}"
  alarm_actions     = local.notify

  namespace           = var.name_prefix
  metric_name         = "DraftsFailed"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  treat_missing_data  = "notBreaching"
}
