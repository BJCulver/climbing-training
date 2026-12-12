variable "name_prefix" {
  type = string
}

variable "region" {
  type = string
}

variable "source_dir" {
  description = "Path to the api/ Python source to zip and deploy as the Lambda package."
  type        = string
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
