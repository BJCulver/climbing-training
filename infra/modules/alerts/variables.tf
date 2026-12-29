variable "name_prefix" {
  type = string
}

variable "api_id" {
  type = string
}

variable "api_function_name" {
  type = string
}

variable "background_function_names" {
  description = "Functions nobody waits on, by short name. Needs an \"extract\" entry."
  type        = map(string)
}

variable "log_retention_days" {
  type    = number
  default = 90
}
