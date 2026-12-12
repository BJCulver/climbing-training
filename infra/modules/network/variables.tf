variable "name_prefix" {
  description = "Prefix for resource names/tags (e.g. \"climbing-dev\")."
  type        = string
}

variable "region" {
  description = "AWS region (needed to build VPC endpoint service names)."
  type        = string
}

variable "vpc_cidr" {
  description = "CIDR block for the VPC."
  type        = string
  default     = "10.20.0.0/16"
}

variable "private_subnet_cidrs" {
  description = "CIDR blocks for the private subnets, one per AZ."
  type        = list(string)
  default     = ["10.20.1.0/24", "10.20.2.0/24"]
}
