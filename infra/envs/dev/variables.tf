variable "region" {
  type    = string
  default = "us-east-1"
}

variable "name_prefix" {
  type    = string
  default = "climbing-dev"
}

variable "bucket_suffix" {
  description = "Extra suffix for globally-unique S3 bucket names — e.g. your AWS account ID. No default on purpose: pick something you know is yours."
  type        = string
}

variable "cognito_hosted_ui_domain_prefix" {
  description = "Globally-unique Cognito Hosted UI domain prefix, e.g. \"climbing-app-dev-<yourname>\"."
  type        = string
}

# http://localhost:5173 = local dev server; https://localhost = the Android
# app (Capacitor serves the bundle from that origin inside its WebView).
variable "callback_urls" {
  type    = list(string)
  default = ["http://localhost:5173/callback", "https://localhost/callback"]
}

variable "logout_urls" {
  type    = list(string)
  default = ["http://localhost:5173/", "https://localhost/"]
}

variable "cors_allowed_origins" {
  description = "Origins allowed to presigned-PUT audio uploads."
  type        = list(string)
  default     = ["http://localhost:5173", "https://localhost"]
}

variable "web_origin" {
  description = "Origin the web app is served from; added to the callback, logout and CORS lists. Set in web.auto.tfvars."
  type        = string
  default     = null

  validation {
    condition     = var.web_origin == null || can(regex("^https://[^/]+$", var.web_origin))
    error_message = "Must be https:// and a host, with no path or trailing slash."
  }
}

variable "bedrock_model_id" {
  description = "Bedrock model ID for the extraction call. Pick a current Claude model available in your region/account — check `aws bedrock list-foundation-models` once credentials exist, don't assume a specific ID here."
  type        = string
}

variable "bedrock_resource_arns" {
  description = "ARNs the extract Lambda may invoke. For an inference profile, list the profile ARN AND the foundation-model ARN in every region it routes to — Bedrock checks both."
  type        = list(string)
}

variable "enable_cdn" {
  description = "Create the CloudFront distribution for the web app. Requires a CloudFront-verified AWS account."
  type        = bool
  default     = false
}
