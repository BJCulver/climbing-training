variable "name_prefix" {
  type = string
}

variable "lambda_package_path" {
  type = string
}

variable "lambda_package_hash" {
  type = string
}

variable "table_names" {
  type = map(string)
}

variable "table_arns" {
  type = list(string)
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

variable "claude_env" {
  description = "ANTHROPIC_* env vars for app/services/claude.py; empty when AI extraction isn't set up."
  type        = map(string)
}
