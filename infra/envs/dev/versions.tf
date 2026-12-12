terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.27, < 6.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = ">= 2.4"
    }
  }

  # Partial configuration — bucket/key/region/dynamodb_table are supplied
  # at `terraform init` time via -backend-config=backend.hcl (see
  # backend.hcl.example), not hardcoded here, since they depend on
  # infra/bootstrap's output and shouldn't be duplicated in two places.
  backend "s3" {}
}
