# Infrastructure

Terraform for the Phase 1 lake and catalog. One root module. Dev is the only committed environment.

| Module | Creates |
| --- | --- |
| `data-lake` | Lake bucket, prefix markers, TLS policy, lifecycle for `athena-results/` |
| `analytics` | Glue database, external tables from `tables.json`, Athena workgroup, saved queries. No IAM role |

## Names

| Object | Name |
| --- | --- |
| Lake bucket | `ship-737334244495-dev-lake` |
| Glue database | `ship_737334244495_dev` |
| Athena workgroup | `ship-737334244495-dev` |
| State bucket | `ship-737334244495-dev-tfstate` |
| State key | `maritime-cargo-data-platform/dev/terraform.tfstate` |

The state bucket is not a Terraform resource. [scripts/dev_state_bucket.sh](../scripts/dev_state_bucket.sh) creates it. Locking is the Terraform 1.10+ S3 lock file. There is no DynamoDB lock table.

## Check without AWS

```bash
make validate
```

CI uses `terraform init -backend=false`. There is no apply target in the Makefile.

## Apply gate

[.github/workflows/dev-maritime-lake.yml](../.github/workflows/dev-maritime-lake.yml) plans on a pull request and applies only from `main` with confirm `apply-dev-maritime-lake`. It uses access-key secrets, `force-skip-oidc: true`, and `allowed-account-ids: 737334244495`.
