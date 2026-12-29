# Architecture

This platform copies a teaching model of maritime cargo into a lake, then makes that lake queryable. Phase 1 stops at raw files and a catalog. Silver Iceberg jobs, gold tables, the plan cube, Step Functions, and the showcase map are later phases.

## Words used on this page

- **AWS** is Amazon Web Services, the cloud account this project uses. The account id is `737334244495`. The region is `eu-north-1` (Stockholm).
- **Amazon S3** is object storage. A **bucket** is a named container of objects. A **prefix** is the folder-like start of an object key, such as `raw/ais_positions/`.
- **Terraform** is the tool that declares those AWS objects as code. **State** is Terraform's record of what it already created. This project keeps state in its own bucket, `ship-737334244495-dev-tfstate`, under the key `maritime-cargo-data-platform/dev/terraform.tfstate`.
- **AWS Glue Data Catalog** is the metadata store. A **database** holds **tables**. A table here is an external table: the rows stay in S3.
- **Amazon Athena** is the SQL engine that reads those tables. A **workgroup** is a named Athena configuration with a results location and a scan cap.
- **IAM** is Identity and Access Management. Phase 1 creates no IAM role. Queries and landing run as the existing IAM user whose access keys are stored as GitHub secrets.
- **GitHub Actions** is the CI runner. A **workflow** is one YAML file. `workflow_dispatch` is the manual Run workflow button.
- **Partition projection** lets Athena invent partition values such as `dt=2026-01-01` from a range, without a crawler.
- **NDJSON** is newline-delimited JSON: one object per line.

## Data flow

```mermaid
flowchart LR
  ports[World Port Index ports]
  rules[Country rules]
  lanes[Sea-lane graph]
  gen[Seeded generator]
  raw[S3 raw NDJSON]
  catalog[Glue tables]
  sql[Athena SQL]

  ports --> gen
  rules --> gen
  lanes --> gen
  gen -->|manual land| raw --> catalog --> sql
```

The generator writes `raw/<stream>/dt=YYYY-MM-DD/` for event streams and `raw/reference/<name>/` for reference tables. The landing workflow copies those files. It does not run on a merge.

## Lake layout

| Prefix | Contents |
| --- | --- |
| `raw/reference/` | Ports, countries, rules, ship types, cargo types, ships, sea-lane nodes and edges |
| `raw/ais_positions/dt=...` | Hourly synthetic pings |
| `raw/voyage_events/dt=...` | Departures, refusals, diversions, cleaning |
| `raw/port_calls/dt=...` | Arrivals |
| `raw/cargo_manifests/dt=...` | Cargo loaded for a voyage |
| `raw/bunkering/dt=...` | Fuel, water, and food taken in port |
| `raw/incidents/dt=...` | Engine, leak, and spoilage events |
| `raw/weather_events/dt=...` | Synthetic weather near a port |
| `raw/chokepoint_status/dt=...` | Daily open or closed status |
| `bronze/`, `silver/`, `gold/` | Empty markers for later phases |
| `athena-results/` | Athena query results. Lifecycle expires them after 7 days |

## What Phase 1 creates

The lake bucket has versioning, SSE-S3 encryption, Block Public Access, a TLS-only bucket policy, and a lifecycle rule for `athena-results/`. SSE-S3 means Amazon S3 encrypts objects with keys that S3 manages. Block Public Access refuses public ACLs and public policies. The TLS-only policy denies requests that are not HTTPS.

The Glue database is `ship_737334244495_dev`. Hyphens in the name prefix become underscores because Glue database names cannot contain hyphens.

The Athena workgroup is `ship-737334244495-dev`. It writes results to `s3://ship-737334244495-dev-lake/athena-results/` with SSE-S3 and cancels a query that would scan more than 5 GiB (`5368709120` bytes). That cap is configurable in `infra/envs/dev/terraform.tfvars`.

Phase 1 creates no Glue job, no crawler, and no IAM role. Least privilege here means the stack only declares the lake, the catalog, and the workgroup.

## Pending decisions

[config/platform.json](../config/platform.json) records placeholders:

- table format: Iceberg default, Parquet option
- sabotage auth: Cognito default
- sanctions realism: simplified model
- scale presets: not locked in

## Separation from the airport project

The airport project uses `ecom-737334244495-*` and state bucket `ecom-737334244495-dev-tfstate`. This project does not read or write that state, that lake, or those Glue names.
