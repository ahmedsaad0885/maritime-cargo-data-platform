# GNU make on Linux/macOS: make check
# Windows (Ahmed): mingw32-make check
# Python: python3 on Linux, py -3.10 on Windows.
# Override with: make pipeline PYTHON="py -3.10"

.PHONY: fmt validate check pipeline dataset dataset-small dataset-sample land-dry-run graph ports

PYTHON ?= python3
TF_DIR := infra
DATASET_SEED ?= 42
MARITIME_SCALE ?= small

fmt:
	terraform fmt -recursive

validate:
	terraform -chdir=$(TF_DIR) init -backend=false -input=false
	terraform -chdir=$(TF_DIR) validate

check: fmt validate
	$(PYTHON) scripts/check_repo.py
	$(PYTHON) -m compileall -q pipelines scripts
	npx --yes markdownlint-cli2

pipeline:
	$(PYTHON) -m pip install -e ".[dev]"
	$(PYTHON) -m pytest pipelines/tests -q
	$(PYTHON) -m pipelines.datasets maritime --scale small --seed $(DATASET_SEED) --all-days --output data/generated/maritime-small

dataset: dataset-small

dataset-small:
	$(PYTHON) -m pipelines.datasets maritime --scale $(MARITIME_SCALE) --seed $(DATASET_SEED) --all-days --output data/generated/maritime

# Committed snapshot. Seed 42 and the small preset.
dataset-sample:
	$(PYTHON) -m pipelines.datasets maritime --scale small --seed 42 --all-days --output data/samples/maritime

# Print the lake keys for a small 2-day land. No AWS calls.
land-dry-run:
	$(PYTHON) scripts/land_dev_maritime.py dates --start 2026-01-01 --days 2
	$(PYTHON) scripts/land_dev_maritime.py self-test

# Rebuild the committed sea-lane graph. Needs: pip install -e ".[graph]"
graph:
	$(PYTHON) scripts/build_sealane_graph.py

# Rebuild the curated ports CSV from a World Port Index file.
#   make ports WPI=data/reference/raw/UpdatedPub150.csv
ports:
	$(PYTHON) scripts/build_ports.py --wpi $(WPI) --limit 200 --output data/reference/ports.csv
