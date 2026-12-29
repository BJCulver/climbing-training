# Settings for the whole AWS account rather than the app. Applied by hand, from
# a computer: GitHub's deploy roles have no access to billing.

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.27, < 6.0"
    }
  }
  backend "s3" {}
}

provider "aws" {
  region = "us-east-1"

  default_tags {
    tags = {
      Project   = "climbing-app"
      ManagedBy = "terraform"
    }
  }
}

variable "monthly_budget_usd" {
  description = "Normal use costs well under this. It's an alert, not a cap: nothing gets switched off."
  type        = number
  default     = 5
}

# The app's alert emails (infra/modules/alerts), which also lets Budgets send to it.
data "aws_sns_topic" "alerts" {
  name = "climbing-dev-alerts"
}

resource "aws_budgets_budget" "monthly" {
  name         = "climbing-monthly"
  budget_type  = "COST"
  limit_amount = var.monthly_budget_usd
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  # Count what's used even while credits are paying for it.
  cost_types {
    include_credit = false
    include_refund = false
  }

  # Half spent, all spent, and on course to overspend.
  dynamic "notification" {
    for_each = [
      { type = "ACTUAL", percent = 50 },
      { type = "ACTUAL", percent = 100 },
      { type = "FORECASTED", percent = 100 },
    ]
    content {
      notification_type         = notification.value.type
      comparison_operator       = "GREATER_THAN"
      threshold                 = notification.value.percent
      threshold_type            = "PERCENTAGE"
      subscriber_sns_topic_arns = [data.aws_sns_topic.alerts.arn]
    }
  }
}
