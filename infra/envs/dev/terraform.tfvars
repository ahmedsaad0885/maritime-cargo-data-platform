# Dev lake, Glue catalog, and Athena workgroup.
# Account 737334244495, region eu-north-1.
# Lake bucket: ship-737334244495-dev-lake
aws_region  = "eu-north-1"
environment = "dev"
name_prefix = "ship-737334244495"

enable_data_lake = true
enable_analytics = true

# 5 GiB. Configurable. Athena cancels a query that would scan more than this.
athena_bytes_scanned_cutoff_per_query = 5368709120
