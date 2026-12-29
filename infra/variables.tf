variable "aws_region" {
  description = "Region for every resource in this stack. Keep it aligned with the backend config region."
  type        = string
  default     = "eu-north-1"
}

variable "environment" {
  description = "Deployment environment. Selects naming and the state key you pass at init."
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "name_prefix" {
  description = "Short prefix for resource names. Must stay ship-737334244495 for this account so names do not collide with the airport project."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,21}[a-z0-9]$", var.name_prefix))
    error_message = "Use 3-23 characters: start with a letter, then lowercase letters, digits, or hyphens, and end with a letter or digit."
  }
}

variable "enable_data_lake" {
  description = "Create the S3 lake bucket."
  type        = bool
  default     = true
}

variable "enable_analytics" {
  description = "Create the Glue Data Catalog database, external tables, and the Athena workgroup. Does not create an IAM role, a crawler, or a Glue job."
  type        = bool
  default     = true

  validation {
    condition     = !var.enable_analytics || var.enable_data_lake
    error_message = "enable_analytics requires enable_data_lake."
  }
}

variable "athena_bytes_scanned_cutoff_per_query" {
  description = "Per-query data scanned limit on the Athena workgroup, in bytes. Athena cancels a query that goes past it. Default is 5 GiB. The smallest value the AWS provider accepts is 10485760 (10 MiB)."
  type        = number
  default     = 5368709120

  validation {
    condition     = var.athena_bytes_scanned_cutoff_per_query >= 10485760
    error_message = "athena_bytes_scanned_cutoff_per_query must be at least 10485760 (10 MiB)."
  }
}
