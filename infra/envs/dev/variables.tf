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

variable "enable_cdn" {
  description = "Host the web app on CloudFront instead of Cloudflare. Off by default; requires a CloudFront-verified AWS account."
  type        = bool
  default     = false
}

variable "claude" {
  description = "Workload Identity Federation IDs for Anthropic's API. Set in claude.auto.tfvars; null turns AI extraction off. Each rule matches one Lambda's IAM role."
  type = object({
    organization_id    = string
    service_account_id = string
    workspace_id       = string
    notes_rule_id      = optional(string)
    voice_rule_id      = optional(string)
  })
  default = null
}
