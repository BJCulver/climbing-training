variable "name_prefix" {
  type = string
}

variable "hosted_ui_domain_prefix" {
  description = "Globally-unique prefix for the Cognito Hosted UI domain (becomes <prefix>.auth.<region>.amazoncognito.com)."
  type        = string
}

variable "callback_urls" {
  description = "Allowed OAuth redirect URLs after login (e.g. the PWA's /callback route, for both localhost dev and the deployed CloudFront URL)."
  type        = list(string)
}

variable "logout_urls" {
  type = list(string)
}
