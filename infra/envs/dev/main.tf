locals {
  web_origins     = var.web_origin == null ? [] : [var.web_origin]
  callback_urls   = concat(var.callback_urls, [for o in local.web_origins : "${o}/callback"])
  logout_urls     = concat(var.logout_urls, [for o in local.web_origins : "${o}/"])
  allowed_origins = concat(var.cors_allowed_origins, local.web_origins)

  # Env vars for each Lambda that calls Claude; none for one without a rule.
  claude_env = {
    for name, rule_id in { notes = try(var.claude.notes_rule_id, null), voice = try(var.claude.voice_rule_id, null) } :
    name => rule_id == null ? {} : {
      ANTHROPIC_FEDERATION_RULE_ID = rule_id
      ANTHROPIC_ORGANIZATION_ID    = var.claude.organization_id
      ANTHROPIC_SERVICE_ACCOUNT_ID = var.claude.service_account_id
      ANTHROPIC_WORKSPACE_ID       = var.claude.workspace_id
    }
  }
}

module "data" {
  source = "../../modules/data"

  name_prefix = var.name_prefix
}

module "auth" {
  source = "../../modules/auth"

  name_prefix             = var.name_prefix
  hosted_ui_domain_prefix = var.cognito_hosted_ui_domain_prefix
  callback_urls           = local.callback_urls
  logout_urls             = local.logout_urls
}

module "storage" {
  source = "../../modules/storage"

  name_prefix     = var.name_prefix
  bucket_suffix   = var.bucket_suffix
  allowed_origins = local.allowed_origins

  create_frontend_bucket = var.enable_cdn
}

module "cdn" {
  source = "../../modules/cdn"
  # Off: Cloudflare hosts the web app (docs/runbook.md). Kept as an alternative.
  count = var.enable_cdn ? 1 : 0

  name_prefix                          = var.name_prefix
  frontend_bucket_name                 = module.storage.frontend_bucket_name
  frontend_bucket_arn                  = module.storage.frontend_bucket_arn
  frontend_bucket_regional_domain_name = module.storage.frontend_bucket_regional_domain_name
}

module "api" {
  source = "../../modules/api"

  name_prefix          = var.name_prefix
  region               = var.region
  source_dir           = "${path.module}/../../../api/build" # run api/build.sh first — see api/README.md
  table_names          = module.data.table_names
  table_arns           = module.data.table_arns
  audio_bucket_name    = module.storage.audio_bucket_name
  audio_bucket_arn     = module.storage.audio_bucket_arn
  cognito_user_pool_id = module.auth.user_pool_id
  cognito_client_id    = module.auth.client_id
  cors_allowed_origins = local.allowed_origins
  claude_env           = local.claude_env.notes
}

module "pipeline" {
  source = "../../modules/pipeline"

  name_prefix         = var.name_prefix
  lambda_package_path = module.api.lambda_package_path
  lambda_package_hash = module.api.lambda_package_hash
  table_names         = module.data.table_names
  table_arns          = module.data.table_arns
  audio_bucket_name   = module.storage.audio_bucket_name
  audio_bucket_arn    = module.storage.audio_bucket_arn
  claude_env          = local.claude_env.voice
}

module "alerts" {
  source = "../../modules/alerts"

  name_prefix       = var.name_prefix
  api_id            = module.api.api_id
  api_function_name = module.api.lambda_function_name
  background_function_names = {
    start-transcribe = module.pipeline.start_transcribe_function_name
    extract          = module.pipeline.extract_function_name
  }
}

module "guest_check" {
  source = "../../modules/guest-check"
  count  = var.web_origin == null ? 0 : 1 # needs a live site to visit

  name_prefix      = var.name_prefix
  bucket_suffix    = var.bucket_suffix
  web_url          = var.web_origin
  alerts_topic_arn = module.alerts.topic_arn
}

# Lambda made these log groups itself, before Terraform managed them. In a new
# AWS account they won't exist yet: delete this block there.
import {
  for_each = toset(["api", "start-transcribe", "extract"])
  to       = module.alerts.aws_cloudwatch_log_group.functions[each.key]
  id       = "/aws/lambda/${var.name_prefix}-${each.key}"
}
