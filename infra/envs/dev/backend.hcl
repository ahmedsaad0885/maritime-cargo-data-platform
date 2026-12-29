# Dev remote state. Names only; no secrets.
# Locking is the Terraform 1.10+ S3 lock file (use_lockfile), not DynamoDB.
# This bucket is separate from the airport project's state bucket.
bucket       = "ship-737334244495-dev-tfstate"
key          = "maritime-cargo-data-platform/dev/terraform.tfstate"
region       = "eu-north-1"
encrypt      = true
use_lockfile = true
