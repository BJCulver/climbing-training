module "network" {
  source = "../../modules/network"

  name_prefix = var.name_prefix
  region      = var.region
}

module "database" {
  source = "../../modules/database"

  name_prefix            = var.name_prefix
  private_subnet_ids     = module.network.private_subnet_ids
  rds_security_group_id  = module.network.rds_security_group_id
}

module "auth" {
  source = "../../modules/auth"

  name_prefix              = var.name_prefix
  hosted_ui_domain_prefix  = var.cognito_hosted_ui_domain_prefix
  callback_urls            = var.callback_urls
  logout_urls              = var.logout_urls
}

module "storage" {
  source = "../../modules/storage"

  name_prefix      = var.name_prefix
  bucket_suffix    = var.bucket_suffix
  allowed_origins  = var.cors_allowed_origins
}

module "cdn" {
  source = "../../modules/cdn"

  name_prefix                           = var.name_prefix
  frontend_bucket_name                  = module.storage.frontend_bucket_name
  frontend_bucket_arn                   = module.storage.frontend_bucket_arn
  frontend_bucket_regional_domain_name  = module.storage.frontend_bucket_regional_domain_name
}

module "api" {
  source = "../../modules/api"

  name_prefix               = var.name_prefix
  region                     = var.region
  source_dir                 = "${path.module}/../../../api"
  private_subnet_ids         = module.network.private_subnet_ids
  lambda_security_group_id   = module.network.lambda_security_group_id
  db_secret_arn               = module.database.master_user_secret_arn
  db_endpoint                 = module.database.endpoint
  db_name                     = module.database.db_name
  audio_bucket_name           = module.storage.audio_bucket_name
  audio_bucket_arn             = module.storage.audio_bucket_arn
  cognito_user_pool_id         = module.auth.user_pool_id
  cognito_client_id            = module.auth.client_id
}

module "pipeline" {
  source = "../../modules/pipeline"

  name_prefix               = var.name_prefix
  lambda_package_path        = module.api.lambda_package_path
  lambda_package_hash        = module.api.lambda_package_hash
  private_subnet_ids         = module.network.private_subnet_ids
  lambda_security_group_id   = module.network.lambda_security_group_id
  db_secret_arn               = module.database.master_user_secret_arn
  db_endpoint                 = module.database.endpoint
  db_name                     = module.database.db_name
  audio_bucket_name           = module.storage.audio_bucket_name
  audio_bucket_arn             = module.storage.audio_bucket_arn
  bedrock_model_id             = var.bedrock_model_id
  bedrock_model_arn             = var.bedrock_model_arn
}
