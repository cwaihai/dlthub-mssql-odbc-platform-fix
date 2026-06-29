# dlthub-mssql-odbc-platform-fix

**Problem:** MSSQL pipelines using `pyodbc` fail on the dltHub platform runtime with:

```
ImportError: libodbc.so.2: cannot open shared object file: No such file or directory
MissingDependencyException: needs sqlalchemy, pyodbc and odbc binary driver for MSSQL
```

**Fix:** Replace `pyodbc` with `pymssql`. It ships with a bundled FreeTDS in its manylinux wheel — no system packages required on the dltHub platform runtime.

---

## Contents

```
├── docker-compose.yml                         # Local MSSQL 2022 for testing
├── seed_mssql.py                              # Seeds Jaffle Shop data into MSSQL
└── playground/
    ├── pyproject.toml                         # Project dependencies
    ├── pipeline_mssql_odbc_repro.py           # Reproduces the pyodbc failure
    └── pipeline_mssql_pymssql_solution.py     # Working solution using pymssql
```

---

## 1 — Setup

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) (for local MSSQL)
- [uv](https://docs.astral.sh/uv/getting-started/installation/) (Python package manager)
- macOS: `brew install freetds krb5` (needed to build pymssql from source on Python 3.13)

### Start local MSSQL

```bash
docker compose up -d
# Wait ~30 s for MSSQL to become healthy
docker compose ps   # Health: healthy
```

### Install dependencies

```bash
cd playground
uv sync
```

### Seed Jaffle Shop data

```bash
uv run python ../seed_mssql.py
```

Expected output:

```
Fetching customers...   →  935 rows fetched  ✓ seeded customers
Fetching orders...      → 61948 rows fetched  ✓ seeded orders
Fetching items...       → 90900 rows fetched  ✓ seeded items
Fetching products...    →    10 rows fetched  ✓ seeded products

Done! Jaffle Shop data loaded into jaffle_shop on localhost:1433
```

---

## 2 — Reproducing the issue

`pipeline_mssql_odbc_repro.py` uses `mssql+pyodbc` — the same driver configuration that fails on the dltHub platform runtime.

```bash
cd playground
uv run python pipeline_mssql_odbc_repro.py
```

**Locally on macOS** (with `brew install freetds`): runs successfully because unixODBC and FreeTDS are pre-installed.

**On the dltHub platform runtime** (Linux, no system ODBC packages): fails with:

```
ImportError: libodbc.so.2: cannot open shared object file: No such file or directory
MissingDependencyException: dlt.sources.sql_database needs sqlalchemy, pyodbc
  and odbc binary driver for MSSQL
```

### Root cause

`pyodbc` is a C extension that wraps the ODBC API. At import time it dynamically loads:

1. `libodbc.so.2` — provided by `unixODBC` (system package, not pip-installable)
2. The MSSQL ODBC driver — `msodbcsql18` (system package)

Neither is present on the dltHub platform runtime. Adding `pyodbc` to `pyproject.toml` installs the Python wrapper but **not** the required system libraries.

---

## 3 — Solution

Replace `pyodbc` with `pymssql`. Unlike `pyodbc`, `pymssql` bundles FreeTDS directly in its pre-built manylinux wheel — **zero system packages required**.

### Changes

**`pyproject.toml`**

```toml
# Before — fails on dltHub platform (libodbc.so.2 missing)
"pyodbc==5.3.0",

# After — works on dltHub platform (FreeTDS bundled in wheel)
"pymssql>=2.2.0",
```

**Connection string**

```python
# Before
conn = "mssql+pyodbc://user:pass@host:1433/db?driver=FreeTDS&TDS_Version=7.4"

# After — simpler, no query params needed
conn = "mssql+pymssql://user:pass@host:1433/db"
```

### Verify locally

```bash
cd playground
uv run python pipeline_mssql_pymssql_solution.py
```

Expected output:

```
Pipeline richmond_mssql_pymssql_solution load step completed in 7.01 seconds
1 load package(s) were loaded to destination duckdb and into dataset jaffle_shop_from_mssql
Load package is LOADED and contains no failed jobs
```

---

## 4 — Successful deploy to dltHub

The solution was deployed to the dltHub platform and run successfully. The platform build logs confirm `pymssql` installs from a pre-built wheel with no system dependencies:

```
[setup]  => Step 3: RUN uv pip install --python ... --requirements requirements.txt
[setup]  Downloading pymssql (3.0MiB)
[setup]   Downloaded pymssql
[setup]   + pymssql==2.3.13          ← installed cleanly, no apt/system packages
[setup]  Installed 151 packages in 1.99s

[program] Pipeline sample_shop_pipeline load step completed in 4.72 seconds
[program] 1 load package(s) were loaded to destination playground
[program] Load package is LOADED and contains no failed jobs

Run #1 of job load_sample_shop finished with status: completed (duration: 38s)
```

No `libodbc.so.2` error. No `MissingDependencyException`. Clean install and successful run.

---

## Summary

| | `pyodbc` | `pymssql` |
|---|---|---|
| Python package | ✅ pip-installable | ✅ pip-installable |
| System dependency | ❌ `unixODBC` + `msodbcsql18` | ✅ none (FreeTDS bundled) |
| Works on dltHub platform runtime | ❌ | ✅ |
| Works on macOS (local dev) | ✅ (brew freetds) | ✅ (brew krb5 for Python 3.13 build) |
| SQLAlchemy dialect | `mssql+pyodbc` | `mssql+pymssql` |
