variable "name_prefix" {
  type = string
}

variable "frontend_bucket_name" {
  type = string
}

variable "frontend_bucket_arn" {
  type = string
}

variable "frontend_bucket_regional_domain_name" {
  type = string
}

variable "price_class" {
  description = "PriceClass_100 = North America + Europe only, cheapest tier."
  type        = string
  default     = "PriceClass_100"
}
