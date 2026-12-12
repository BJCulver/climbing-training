output "api_endpoint" {
  value = module.api.api_endpoint
}

output "frontend_url" {
  value = "https://${module.cdn.domain_name}"
}

output "cognito_user_pool_id" {
  value = module.auth.user_pool_id
}

output "cognito_client_id" {
  value = module.auth.client_id
}

output "cognito_hosted_ui_domain" {
  value = module.auth.hosted_ui_domain
}

output "db_endpoint" {
  value = module.database.endpoint
}
