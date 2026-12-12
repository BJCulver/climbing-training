variable "name_prefix" {
  type = string
}

variable "lambda_package_path" {
  type = string
}

variable "lambda_package_hash" {
  type = string
}

variable "private_subnet_ids" {
  type = list(string)
}

variable "lambda_security_group_id" {
  type = string
}

variable "db_secret_arn" {
  type = string
}

variable "db_endpoint" {
  type = string
}

variable "db_name" {
  type = string
}

variable "audio_bucket_name" {
  type = string
}

variable "audio_bucket_arn" {
  type = string
}

variable "upload_prefix" {
  description = "S3 key prefix for uploaded audio — scopes the trigger so writing transcripts doesn't re-trigger this pipeline."
  type        = string
  default     = "uploads/"
}

variable "bedrock_model_id" {
  description = "Bedrock model ID for the extraction call, e.g. \"anthropic.claude-...\"."
  type        = string
}

variable "bedrock_model_arn" {
  description = "ARN (or ARN pattern) to scope the extract Lambda's bedrock:InvokeModel permission to."
  type        = string
}
