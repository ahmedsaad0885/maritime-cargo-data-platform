# Maritime cargo data platform

A maritime cargo big-data ETL platform on AWS. Ports are real. Ships are synthetic. Phase 1 builds the lake, the catalog, the reference data, and a deterministic generator. Later phases add silver and gold jobs, a plan cube, orchestration, and a light showcase map.

This repository reuses the layout of [aws-ecommerce-data-platform](https://github.com/ahmedsaad0885/aws-ecommerce-data-platform): Terraform modules, a separate state key, a bootstrap of the state bucket, pull-request CI, and manual applies on `main`. It uses its own name prefix, `ship-737334244495`, so nothing collides with that airport project.

Pull requests and merges do not create AWS resources. See [docs/runbook.md](docs/runbook.md).

## Architecture

```mermaid
flowchart TB
  subgraph local [Local Phase 1]
    ref[Reference data]
    gen[Synthetic generator]
    ndjson[NDJSON shards by day]
  end

  subgraph aws [AWS eu-north-1]
    lake[S3 lake bucket]
    glue[Glue Data Catalog]
    athena[Athena workgroup]
  end

  ref --> gen --> ndjson
  ndjson -->|manual land on main| lake
  lake --> glue --> athena
```

Amazon S3 is object storage. The lake bucket is `ship-737334244495-dev-lake`. AWS Glue Data Catalog is the table metadata store. Amazon Athena is the SQL engine that reads those tables. A longer map is in [docs/architecture.md](docs/architecture.md).

## Roadmap

| Phase | What "done" means |
| --- | --- |
| 1 Lake and generator | Lake bucket, Glue database, Athena workgroup, raw tables, reference data, synthetic NDJSON, manual landing. |
| 2 Silver | Cleaned Iceberg tables. Parquet stays an option until that choice is confirmed. |
| 3 Gold and plan cube | Analytics tables and a precomputed plan cube of baseline and alternate routes. |
| 4 Optimizer and orchestration | Batch cargo optimizer and Step Functions. |
| 5 Showcase | Light map with a sabotage button. Auth defaults to Amazon Cognito until that choice is confirmed. |

Scale presets `small`, `medium`, and `mega` stay configurable. Mega is about 5,000 ships, about 200 ports, and 2 years, and is not locked in.

## Repository layout

```text
infra/                 Terraform root, modules, and the committed dev names
pipelines/             Synthetic generator and tests
data/reference/        Ports, countries, rules, ship and cargo matrices, sea-lane graph
data/schemas/json/     JSON Schema contracts
docs/                  Architecture, sources, generator, and the runbook
.github/workflows/     CI, pipeline tests, PR plan, manual apply, manual land
```

## Run checks locally

Install Terraform 1.10 or newer (CI uses 1.17.1) and Python 3.10 or newer.

Linux or macOS:

```bash
make check
make pipeline
```

Windows, with mingw32-make and the Python launcher:

```bat
mingw32-make check PYTHON="py -3.10"
mingw32-make pipeline PYTHON="py -3.10"
```

`make check` formats Terraform, runs `terraform init -backend=false` and `terraform validate`, and checks the repository. It does not need AWS credentials.

`make pipeline` installs pytest, runs the tests, and writes the small preset under `data/generated/maritime-small`.

## AWS names

| Object | Name |
| --- | --- |
| Lake bucket | `ship-737334244495-dev-lake` |
| Glue database | `ship_737334244495_dev` |
| Athena workgroup | `ship-737334244495-dev` |
| State bucket | `ship-737334244495-dev-tfstate` |
| State key | `maritime-cargo-data-platform/dev/terraform.tfstate` |

Account `737334244495`, region `eu-north-1`. The airport project keeps `ecom-737334244495-*`. Do not reuse those names here.
