"""Reproduction of Richmond's MSSQL ODBC issue.

This pipeline uses pyodbc (ODBC-based) to connect to MSSQL — exactly what
Richmond's dlthub.sources.mssql CDC pipeline does.

Locally on a Mac with unixODBC installed: works.
On the dltHub platform runtime (no libodbc.so.2): fails with
    ImportError: libodbc.so.2: cannot open shared object file: No such file or directory
    MissingDependencyException: ... needs sqlalchemy, pyodbc and odbc binary driver for MSSQL

Run against the local Docker MSSQL seeded with Jaffle Shop data:
    uv run python pipeline_mssql_odbc_repro.py
"""

import dlt
from dlt.sources.sql_database import sql_database

# Uses FreeTDS ODBC driver (locally available via brew install freetds)
# On the dltHub platform runtime: fails with ImportError: libodbc.so.2
MSSQL_CONN = "mssql+pyodbc://sa:Richmond1234!@localhost:1433/jaffle_shop?driver=FreeTDS&TDS_Version=7.4"


def mssql_source():
    return sql_database(
        credentials=MSSQL_CONN,
        schema="dbo",
        table_names=["customers", "orders", "items", "products"],
    )


if __name__ == "__main__":
    pipeline = dlt.pipeline(
        pipeline_name="richmond_mssql_odbc_repro",
        destination="playground",
        dataset_name="jaffle_shop_from_mssql",
    )

    load_info = pipeline.run(mssql_source())
    print(load_info)
