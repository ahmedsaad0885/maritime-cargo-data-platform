# Phase 1 creates the lake and the catalog only. No IAM role, no Glue job,
# and no crawler. Later phases can add those behind their own flags.

module "data_lake" {
  count  = var.enable_data_lake ? 1 : 0
  source = "./modules/data-lake"

  name = local.name
}

module "analytics" {
  count  = var.enable_analytics ? 1 : 0
  source = "./modules/analytics"

  name                           = local.name
  lake_bucket_name               = var.enable_data_lake ? module.data_lake[0].bucket_name : "lake-disabled"
  bytes_scanned_cutoff_per_query = var.athena_bytes_scanned_cutoff_per_query
}
