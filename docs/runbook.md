# Runbook

These steps are for Ahmed. Nothing in this list is done by merging the pull request. Do not run `terraform apply` from a laptop unless you are deliberately replacing the GitHub workflow. This runbook uses the GitHub buttons.

Account `737334244495`. Region `eu-north-1`. Free plan.

## 1. Add the GitHub secrets

The workflows sign in with IAM user access keys. IAM is AWS Identity and Access Management. An access key is a pair of strings: an access key id and a secret access key. Do not create root user keys. Do not create an OIDC provider. OIDC is OpenID Connect, a different login path this project does not use.

1. Open [https://github.com/ahmedsaad0885/maritime-cargo-data-platform](https://github.com/ahmedsaad0885/maritime-cargo-data-platform).
2. Click **Settings**.
3. In the left sidebar, click **Secrets and variables**, then **Actions**.
4. Click **New repository secret**.
5. Name: `AWS_ACCESS_KEY_ID`. Value: the access key id of the existing IAM user in account `737334244495`. Click **Add secret**.
6. Click **New repository secret** again.
7. Name: `AWS_SECRET_ACCESS_KEY`. Value: the matching secret access key. Click **Add secret**.

If a pull-request plan job fails and the log says to add those two secrets, add them and re-run the failed job. Do not work around a missing secret.

The same IAM user already used by the airport project is enough, as long as it can create this project's own bucket and catalog names. This project never writes the airport state bucket `ecom-737334244495-dev-tfstate`.

## 2. Merge, then apply the lake

Wait until the pull request is merged to `main`. Merging still creates nothing in AWS.

1. Click **Actions**.
2. In the left list, click **Dev maritime lake**.
3. Click **Run workflow**.
4. Branch: `main`.
5. Confirm: type `apply-dev-maritime-lake`.
6. Click **Run workflow**.

That run creates the state bucket `ship-737334244495-dev-tfstate` if it is missing, then creates:

- lake bucket `ship-737334244495-dev-lake`
- Glue database `ship_737334244495_dev`
- Athena workgroup `ship-737334244495-dev`
- the raw Glue tables

Any other confirm value plans only. The same confirm on a branch other than `main` is refused.

## 3. Land two days first

1. Click **Actions**.
2. Click **Dev maritime land**.
3. Click **Run workflow**.
4. Branch: `main`.
5. Confirm: type `land-dev-maritime`.
6. Start date: leave `2026-01-01`.
7. Days: leave `2`.
8. Click **Run workflow**.

The first landing uses the small preset: 12 ships, 16 ports, 2 days. That is intentional. Mega is not confirmed.

The job checks `aws s3api head-bucket` with `--expected-bucket-owner 737334244495` before it deletes a prefix. `aws s3 cp` and `aws s3 rm` do not accept that flag. After the copy, `aws s3api head-object` checks each file size.

## 4. Verify in Athena

Athena is the SQL query service. Always filter event tables on `dt`. A query without `dt` can scan every landed day.

1. Open the AWS console.
2. Confirm the region menu says **Europe (Stockholm) eu-north-1**.
3. Search for **Athena** and open it.
4. If Athena asks for a query result location, set it to `s3://ship-737334244495-dev-lake/athena-results/`.
5. Open **Workgroups** and choose `ship-737334244495-dev`.
6. Open the query editor. Database: `ship_737334244495_dev`.

Safe queries:

```sql
SELECT unlocode, name, country_iso2
FROM raw_ports
LIMIT 20;
```

```sql
SELECT ship_id, occurred_at, status, fuel_t
FROM raw_ais_positions
WHERE dt = '2026-01-01'
LIMIT 20;
```

```sql
SELECT event_type, ship_id, port_unlocode, reason, alternate_unlocode
FROM raw_voyage_events
WHERE dt = '2026-01-01'
LIMIT 20;
```

```sql
SELECT chokepoint, status, detour
FROM raw_chokepoint_status
WHERE dt = '2026-01-02'
LIMIT 20;
```

You should see the Iranian-flag refusal on 2026-01-01 and Suez closed on 2026-01-02.

The workgroup cancels a query that would scan more than 5 GiB. Saved queries in the workgroup already include `LIMIT 20` and, for event tables, a `dt` filter.

## Cost notes

Glue Data Catalog: the first million metadata objects and the first million requests each month are free. Phase 1 registers one database, 16 tables, and no crawler partitions because projection is used. That stays inside the free catalog tier.

Athena in `eu-north-1` is $5.00 per TB scanned, with a 10 MB minimum per query. The 2-day small land is far below 1 GB, so a handful of partition-filtered previews costs cents at most, usually the 10 MB minimum.

S3 charges for stored bytes and requests. The small land is a few megabytes.
