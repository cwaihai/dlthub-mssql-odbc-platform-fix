"""Solution for Richmond's MSSQL ODBC issue — use pymssql instead of pyodbc.

The problem:
  pyodbc wraps ODBC via a C extension that loads libodbc.so.2 (unixODBC) at
  runtime. The dltHub platform runtime doesn't have unixODBC installed, so:
    ImportError: libodbc.so.2: cannot open shared object file

The fix:
  pymssql bundles FreeTDS and ships as a pre-built manylinux wheel — no system
  packages required. On the dltHub platform runtime, `uv add pymssql` just works.

Changes Richmond needs to make:
  1. pyproject.toml: replace `pyodbc==5.3.0` with `pymssql>=2.2.0`
  2. Connection string: `mssql+pyodbc://...` → `mssql+pymssql://...`
     (drop the ?driver=... query params — not needed with pymssql)

Run against the local Docker MSSQL seeded with Jaffle Shop data:
    uv run python pipeline_mssql_pymssql_solution.py
"""

import dlt
from dlt.sources.sql_database import sql_database

MSSQL_CONN = "mssql+pymssql://sa:Richmond1234!@localhost:1433/jaffle_shop"


def mssql_source():
    return sql_database(
        credentials=MSSQL_CONN,
        schema="dbo",
        table_names=["customers", "orders", "items", "products"],
    )


if __name__ == "__main__":
    pipeline = dlt.pipeline(
        pipeline_name="richmond_mssql_pymssql_solution",
        destination="duckdb",
        dataset_name="jaffle_shop_from_mssql",
    )

    load_info = pipeline.run(mssql_source())
    print(load_info)
