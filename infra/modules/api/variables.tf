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
  description = "API Gateway caps integrations at 30s; paste-a-note waits on a call to Claude."
  type        = number
  default     = 29
}

variable "lambda_memory_mb" {
  description = "Lambda's CPU share grows with memory; 1769 MB is one full CPU. At 512 the first note after a quiet spell took 17s of the 29s allowed."
  type        = number
  default     = 1769
}

variable "cors_allowed_origins" {
  description = "Browser origins allowed to call the API (the web app's URLs)."
  type        = list(string)
}

variable "claude_env" {
  description = "ANTHROPIC_* env vars for app/services/claude.py; empty when AI extraction isn't set up."
  type        = map(string)
}
