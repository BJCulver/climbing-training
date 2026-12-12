provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project     = "climbing-app"
      Environment = "dev"
      ManagedBy   = "terraform"
    }
  }
}
