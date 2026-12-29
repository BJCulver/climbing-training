output "api_endpoint" {
  value = module.api.api_endpoint
}

output "frontend_url" {
  value = var.enable_cdn ? "https://${module.cdn[0].domain_name}" : null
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

output "table_names" {
  value = module.data.table_names
}

output "alerts_topic_arn" {
  value = module.alerts.topic_arn
}
