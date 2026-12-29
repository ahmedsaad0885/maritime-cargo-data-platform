provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "maritime-cargo-data-platform"
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}
