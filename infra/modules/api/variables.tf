variable "name_prefix" {
  type = string
}

variable "region" {
  type = string
}

variable "source_dir" {
  description = "Path to the built api/ Lambda package directory (see api/build.sh)."
  type        = string
}

variable "table_names" {
  description = "Logical -> physical DynamoDB table names; exposed to the Lambda as TABLE_<LOGICAL> env vars."
  type        = map(string)
}

variable "table_arns" {
  description = "Table + index ARNs the Lambda may read/write."
  type        = list(string)
}

variable "audio_bucket_name" {
  type = string
}

variable "audio_bucket_arn" {
  type = string
}

variable "cognito_user_pool_id" {
  type = string
}

variable "cognito_client_id" {
  type = string
}

variable "lambda_timeout_seconds" {
  type    = number
  default = 15
}

variable "lambda_memory_mb" {
  type    = number
  default = 512
}

variable "cors_allowed_origins" {
  description = "Browser origins allowed to call the API (the web app's URLs)."
  type        = list(string)
}
