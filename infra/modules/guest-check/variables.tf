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
    condition     = contains([1, 2, 3, 4, 6, 8, 12], var.every_hours)
    error_message = "Must divide the day evenly, so runs stay the same distance apart."
  }
}
