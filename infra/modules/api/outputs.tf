output "api_endpoint" {
  value = aws_apigatewayv2_api.this.api_endpoint
}

output "api_id" {
  value = aws_apigatewayv2_api.this.id
}

output "lambda_function_name" {
  value = aws_lambda_function.api.function_name
}

output "lambda_execution_role_arn" {
  value = aws_iam_role.lambda_exec.arn
}

output "lambda_package_path" {
  description = "The zip this module built from source_dir — the pipeline module reuses it instead of zipping the same source twice."
  value       = data.archive_file.lambda_package.output_path
}

output "lambda_package_hash" {
  value = data.archive_file.lambda_package.output_base64sha256
}
