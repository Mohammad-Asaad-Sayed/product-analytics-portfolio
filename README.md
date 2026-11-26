# NordicFlow CRM — Product Analytics Portfolio Project

An end-to-end product analytics case built from the YouTube playlist
[Data Analyst Portfolio Project (Product Analysis) with Power BI, SQL & Python](https://youtube.com/playlist?list=PLMfXakCUhXsH05d9TJ0VeoFW53vFKySB4)
by Ali Ahmad. All original course files are preserved unchanged in `reference/`.

**Business case:** NordicFlow CRM is a European B2B SaaS company. Signups are
growing, but activation is inconsistent, surface-level activity is mistaken for
engagement, early churn is appearing in smaller accounts, and teams report
conflicting numbers. The analysis defines trusted metrics and shows where
onboarding and product usage break down.

## Structure

```
.
├── data/
│   ├── source/               # original DuckDB database + geography Excel file
│   └── processed/            # generated lakehouse DB, gold CSV exports, dim_date
├── sql/
│   ├── bronze/01_bronze.sql  # landing zone: copy source tables
│   ├── silver/02_silver.sql  # cleaning, standardisation, joins, flags
│   └── gold/03_gold.sql      # dimensions, facts, aggregate, activation model
├── python/                   # build_lakehouse.py, validate.py, run_pipeline.py
├── power_bi/                 # original dim_date DAX, reconstructed measures, model docs
├── app.py                    # Streamlit frontend (4 report pages)
├── presentation/             # written executive summary / portfolio narrative
├── reference/                # all 8 original course files, unchanged
├── tests/
├── requirements.txt
├── requirements_app.txt
└── Makefile
```

## Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
make all          # build lakehouse -> validate
make test
make app          # http://localhost:8501
```

`make all` copies the source DuckDB file into `data/processed/`, runs the bronze,
silver and gold SQL scripts, generates `dim_date`, and exports the gold tables as
CSV for Power BI. The Streamlit app rebuilds the lakehouse automatically on first
run, so it also works on Streamlit Cloud without generated files.

## Architecture: raw → bronze → silver → gold

| Layer | Purpose | Tables |
|---|---|---|
| Raw | Source system extract (untouched) | `raw__accounts`, `raw__users`, `raw__deals`, `raw__product_events` + geography Excel |
| Bronze | Landing zone, no business logic | 5 `bronze__*` tables |
| Silver | Cleaning and augmentation | 5 `silver__*` tables |
| Gold | Business-ready star schema | 3 dimensions, 2 facts, 1 daily aggregate, 1 activation table, `dim_date` |

### Data-quality work in silver

- Trim/upper country codes, normalise status/event-name casing, de-duplicate the
  geography file (duplicate FR row), fill the missing UK market as `UKI`.
- Derive `EventDate` where the source column is null (24,752 rows) from
  `event_timestamp`; filter test events (1,195 rows removed).
- Extract `FeatureName` and `HasDealContext` from `event_properties`, and derive
  `EventCategory` (Core Workflow / Access & Discovery / Collaboration).
- Compute account/deal/user ages and recency buckets against a **snapshot date**
  (latest product event) so the synthetic 2026–2029 dates never yield negative
  durations.

### Gold model

Dimensions: `dim_accounts`, `dim_users`, `dim_geography`, `dim_date`.  
Facts: `fact_deals`, `fact_product_events`, `fact_product_events_daily`,
`fact_advanced_activation`.

Activation has two explicit definitions:

- **Strict** (`IsActivated`): a deal-context core event **and** a deal within 14
  days of signup.
- **Dashboard** (`IsActivatedDax`): either signal within 14 days. The course adds
  this as a DAX calculated column because the strict flag was too aggressive;
  here it lives in gold so there is one definition.

## Frontend

Streamlit pages mirror the Power BI report from Module 5:

1. **Executive Overview** — accounts, events, users, deals; trends and by-market split.
2. **Product Usage & Adoption** — events, unique users, active accounts, events per
   active account, event-category and feature views.
3. **Activation & Time-to-Value** — activated accounts, activation rate, average TTV.
4. **Activation Funnel & Health** — active L14/L30, inactive accounts, activation
   funnel and at-risk account list.

Sidebar filters (year, market, segment, event category) apply across all pages.
`power_bi/measures.dax` contains the equivalent DAX measures for the native
Power BI report; `power_bi/DATA_MODEL.md` documents relationships.

## Deploy

```bash
# Streamlit Cloud
# Main file: app.py
# Requirements file: requirements_app.txt
```

Connect the GitHub repo at <https://share.streamlit.io>. No secrets are needed.

## Tests

`make test` checks layer row counts, geography fixes, test-event filtering,
event-name normalisation and activation logic.

## Provenance

`reference/` contains the 8 files from the course repository
(`aliahmadportfoliostack/portfolio-project-product-analytics`): the five module
PDFs, the geography workbook, the activation Python script and the original DAX
date script. `data/source/` holds the same database and workbook used by the
pipeline.
