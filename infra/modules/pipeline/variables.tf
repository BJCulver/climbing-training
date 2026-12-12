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

variable "bedrock_model_id" {
  description = "Bedrock model ID for the extraction call."
  type        = string
}

variable "bedrock_resource_arns" {
  description = "ARNs the extract Lambda may invoke. For an inference profile, list the profile ARN AND the foundation-model ARN in every region it routes to — Bedrock checks both."
  type        = list(string)
}
