variable "name_prefix" {
  type = string
}

variable "private_subnet_ids" {
  type = list(string)
}

variable "rds_security_group_id" {
  type = string
}

variable "engine_version" {
  description = "Postgres major.minor version."
  type        = string
  default     = "16.4"
}

variable "instance_class" {
  description = "A small instance is the default on purpose — this is a personal-scale app. See docs/decisions/0004."
  type        = string
  default     = "db.t4g.micro"
}

variable "allocated_storage_gb" {
  type    = number
  default = 20
}

variable "database_name" {
  type    = string
  default = "climbing"
}

variable "master_username" {
  type    = string
  default = "climbing_app"
}

variable "backup_retention_days" {
  type    = number
  default = 7
}

variable "skip_final_snapshot" {
  description = "true for dev (fast, cheap teardown); set false for an environment you care about not losing on destroy."
  type        = bool
  default     = true
}

variable "deletion_protection" {
  type    = bool
  default = false
}
