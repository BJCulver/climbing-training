# What lets .github/workflows/deploy.yml into AWS. GitHub proves which repo and
# branch a run belongs to with a short-lived token (OIDC); no AWS keys exist.
#
#   plan   - any run on main. Reads the setup, can't change the app.
#   deploy - only runs approved in the "production" environment. Updates the
#            app's code and settings. On purpose it can't create or delete
#            anything, read your data, or change permissions: for that, run
#            Terraform from a computer (docs/runbook.md).
#
# Applied by hand, from a computer, since it grants the access itself.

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

variable "state_bucket" {
  type = string
}

variable "github_subject_prefix" {
  description = "From: gh api repos/<owner>/<repo>/actions/oidc/customization/sub. The numbers are permanent IDs, so a renamed or re-registered account can't pass as this repo."
  type        = string
  default     = "repo:BJCulver@96892036/climbing-training@1515806025"
}

data "aws_caller_identity" "current" {}

locals {
  name     = "climbing-dev"
  account  = data.aws_caller_identity.current.account_id
  regional = "us-east-1:${local.account}"
  state    = "arn:aws:s3:::${var.state_bucket}"

  roles = {
    plan   = "ref:refs/heads/main"
    deploy = "environment:production"
  }

  read_setup = [
    {
      Sid    = "ReadAppSetup"
      Effect = "Allow"
      Action = [
        "dynamodb:Describe*", "dynamodb:ListTagsOfResource",
        "lambda:GetFunction*", "lambda:GetPolicy", "lambda:ListVersionsByFunction", "lambda:ListTags",
        "events:DescribeRule", "events:ListTargetsByRule", "events:ListTagsForResource",
        "iam:GetRole", "iam:GetRolePolicy", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies",
      ]
      Resource = [
        "arn:aws:dynamodb:${local.regional}:table/${local.name}-*",
        "arn:aws:lambda:${local.regional}:function:${local.name}-*",
        "arn:aws:events:${local.regional}:rule/${local.name}-*",
        "arn:aws:iam::${local.account}:role/${local.name}-*",
      ]
    },
    {
      # Settings only: s3:GetObject (the recordings) is not in this list.
      Sid    = "ReadBucketSettings"
      Effect = "Allow"
      Action = [
        "s3:ListBucket", "s3:GetBucket*", "s3:GetEncryptionConfiguration", "s3:GetLifecycleConfiguration",
        "s3:GetAccelerateConfiguration", "s3:GetReplicationConfiguration",
      ]
      Resource = "arn:aws:s3:::${local.name}-*"
    },
    {
      # Neither includes listing the users who can sign in.
      Sid    = "ReadSignInAndApiSetup"
      Effect = "Allow"
      Action = [
        "cognito-idp:DescribeUserPool", "cognito-idp:DescribeUserPoolClient",
        "cognito-idp:GetUserPoolMfaConfig", "cognito-idp:DescribeUserPoolDomain",
        "apigateway:GET",
      ]
      Resource = "*"
    },
    {
      Sid    = "ReadAlertSetup"
      Effect = "Allow"
      Action = ["sns:GetTopicAttributes", "sns:ListTagsForResource", "cloudwatch:ListTagsForResource", "logs:DescribeMetricFilters", "logs:ListTagsForResource", "logs:ListTagsLogGroup", "synthetics:GetCanary", "synthetics:ListTagsForResource"]
      Resource = [
        "arn:aws:sns:${local.regional}:${local.name}-*",
        "arn:aws:cloudwatch:${local.regional}:alarm:${local.name}-*",
        "arn:aws:logs:${local.regional}:log-group:/aws/lambda/${local.name}-*",
        "arn:aws:logs:${local.regional}:log-group:/aws/lambda/cwsyn-${local.name}-*",
        "arn:aws:synthetics:${local.regional}:canary:${local.name}-*",
      ]
    },
    {
      # Names and settings only, not what the logs say.
      Sid      = "ReadAlarmsAndLogGroups"
      Effect   = "Allow"
      Action   = ["cloudwatch:DescribeAlarms", "logs:DescribeLogGroups"]
      Resource = "*"
    },
    {
      Sid      = "FindState"
      Effect   = "Allow"
      Action   = "s3:ListBucket"
      Resource = local.state
    },
    {
      Sid      = "ReadState"
      Effect   = "Allow"
      Action   = "s3:GetObject"
      Resource = "${local.state}/climbing-app/dev/*"
    },
    {
      # The lock, and the reviewed plan handed from one job to the next.
      Sid    = "LockAndPlans"
      Effect = "Allow"
      Action = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
      Resource = [
        "${local.state}/climbing-app/dev/terraform.tfstate.tflock",
        "${local.state}/climbing-app/plans/*",
      ]
    },
  ]

  update_app = [
    {
      Sid      = "WriteState"
      Effect   = "Allow"
      Action   = "s3:PutObject"
      Resource = "${local.state}/climbing-app/dev/terraform.tfstate"
    },
    {
      Sid    = "UpdateFunctions"
      Effect = "Allow"
      Action = [
        "lambda:UpdateFunctionCode", "lambda:UpdateFunctionConfiguration", "lambda:InvokeFunction",
      ]
      Resource = "arn:aws:lambda:${local.regional}:function:${local.name}-*"
    },
    {
      Sid       = "KeepFunctionRoles"
      Effect    = "Allow"
      Action    = "iam:PassRole"
      Resource  = "arn:aws:iam::${local.account}:role/${local.name}-*-lambda"
      Condition = { StringEquals = { "iam:PassedToService" = "lambda.amazonaws.com" } }
    },
    {
      Sid      = "UpdateApiSettings"
      Effect   = "Allow"
      Action   = "apigateway:PATCH"
      Resource = "arn:aws:apigateway:us-east-1::/apis/*"
    },
    {
      Sid      = "UpdateSignInAddresses"
      Effect   = "Allow"
      Action   = "cognito-idp:UpdateUserPoolClient"
      Resource = "arn:aws:cognito-idp:${local.regional}:userpool/*"
    },
    {
      Sid      = "UpdateAudioBucketSettings"
      Effect   = "Allow"
      Action   = ["s3:PutBucketCORS", "s3:PutLifecycleConfiguration"]
      Resource = "arn:aws:s3:::${local.name}-audio-*"
    },
  ]
}

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

# Not named climbing-dev-*, so the deploy role's own rules never cover these.
resource "aws_iam_role" "github" {
  for_each = local.roles

  name                 = "climbing-github-${each.key}"
  max_session_duration = 3600

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "${var.github_subject_prefix}:${each.value}"
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "github" {
  for_each = local.roles

  name = "climbing-github-${each.key}"
  role = aws_iam_role.github[each.key].id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = concat(local.read_setup, [for s in local.update_app : s if each.key == "deploy"])
  })
}
