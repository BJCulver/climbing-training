variable "name_prefix" {
  type = string
}

variable "bucket_suffix" {
  description = "Extra suffix for global S3 bucket-name uniqueness (e.g. an AWS account ID or random string)."
  type        = string
}

variable "allowed_origins" {
  description = "Origins allowed to presigned-PUT audio uploads (e.g. the deployed PWA's CloudFront URL, plus http://localhost:5173 for dev)."
  type        = list(string)
}

variable "audio_retention_days" {
  type    = number
  default = 180
}

variable "create_frontend_bucket" {
  description = "The frontend bucket only serves CloudFront, so it exists only when the CDN does."
  type        = bool
  default     = true
}
