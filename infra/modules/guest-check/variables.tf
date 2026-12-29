variable "name_prefix" {
  type = string
}

variable "bucket_suffix" {
  type = string
}

variable "web_url" {
  type = string
}

variable "alerts_topic_arn" {
  type = string
}

variable "every_hours" {
  type    = number
  default = 6

  validation {
    condition     = var.every_hours >= 2 && var.every_hours <= 24
    error_message = "Must be 2 to 24: AWS spells one hour differently, and an alarm can look back a day at most."
  }
}

variable "log_retention_days" {
  type    = number
  default = 90
}
