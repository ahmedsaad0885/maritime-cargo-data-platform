output "lake_bucket_name" {
  description = "Lake bucket."
  value       = var.enable_data_lake ? module.data_lake[0].bucket_name : null
}

output "glue_database_name" {
  description = "Glue Data Catalog database for lake tables."
  value       = var.enable_analytics ? module.analytics[0].database_name : null
}

output "athena_workgroup_name" {
  description = "Athena workgroup. Results expire under athena-results/ in the lake bucket."
  value       = var.enable_analytics ? module.analytics[0].workgroup_name : null
}

output "glue_table_names" {
  description = "Glue tables registered from the repository contracts."
  value       = var.enable_analytics ? module.analytics[0].table_names : null
}

output "athena_bytes_scanned_cutoff_per_query" {
  description = "Per-query bytes scanned cutoff on the Athena workgroup."
  value       = var.enable_analytics ? module.analytics[0].bytes_scanned_cutoff_per_query : null
}

output "athena_results_location" {
  description = "S3 prefix where this workgroup writes query results."
  value       = var.enable_analytics ? module.analytics[0].results_location : null
}
