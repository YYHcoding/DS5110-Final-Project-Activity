REPO := YYHcoding/DS5110-Final-Project-Activity
URL  := https://data.insideairbnb.com/united-states/ma/boston
RELEASE_URL := https://github.com/$(REPO)/releases/download/data-v1
SHA := $(shell command -v sha256sum >/dev/null 2>&1 && echo sha256sum || echo shasum -a 256)

# get(snapshot, folder, file): download from the portal, fall back to the GitHub release
get = mkdir -p data/raw/$(1) && \
      (curl -fsSL -o data/raw/$(1)/$(3) $(URL)/$(1)/$(2)/$(3) || \
       curl -fsSL -o data/raw/$(1)/$(3) $(RELEASE_URL)/$(1)_$(3))

.PHONY: data
data:
	$(call get,2026-03-28,data,listings.csv.gz)
	$(call get,2026-03-28,data,calendar.csv.gz)
	$(call get,2026-03-28,data,reviews.csv.gz)
	$(call get,2026-03-28,visualisations,neighbourhoods.geojson)
	$(call get,2026-06-15,data,listings.csv.gz)
	$(call get,2026-06-15,data,calendar.csv.gz)
	$(call get,2026-06-15,data,reviews.csv.gz)
	$(call get,2026-06-15,visualisations,neighbourhoods.geojson)
	$(call get,2026-09-19,data,listings.csv.gz)
	$(call get,2026-09-19,data,calendar.csv.gz)
	$(call get,2026-09-19,data,reviews.csv.gz)
	$(call get,2026-09-19,visualisations,neighbourhoods.geojson)
	cd data/raw && $(SHA) -c ../../MANIFEST.sha256

# Build the SQLite database from data/raw and run the validation suite.
# Fails (non-zero exit) when a validation rule is broken.
PYTHON ?= python3

.PHONY: audit features
audit:
	$(PYTHON) src/load.py
	$(PYTHON) src/validate.py
	$(PYTHON) -m pytest -q tests/

# Build the modeling table (data/derived/model_table.parquet) from the SQLite database.
features:
	$(PYTHON) src/features.py

# The whole project, from the raw files to the website and the report.
.PHONY: all model eda site report

model:
	$(PYTHON) src/model.py

all:
	$(MAKE) data
	$(MAKE) audit
	$(MAKE) features
	$(MAKE) eda
	$(MAKE) model
	$(MAKE) site
	$(MAKE) report

eda:
	$(PYTHON) src/eda.py
	$(PYTHON) src/final_data_checks.py

# Website in docs/ (GitHub Pages), filled in from results/metrics.json.
site:
	$(PYTHON) src/build_site.py

# PDF version of reports/final_report.md.
report:
	$(PYTHON) src/build_report.py
