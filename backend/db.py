"""Run `python -m backend.db` to create the tables."""

import os
from functools import cache
from pathlib import Path

from psycopg import Connection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import ConnectionPool

SCHEMA = Path(__file__).with_name("schema.sql")


@cache
def pool() -> ConnectionPool[Connection[DictRow]]:
    return ConnectionPool(
        os.environ["DATABASE_URL"],
        min_size=0,
        max_size=5,
        # Neon's pooled address can't keep prepared statements between transactions.
        kwargs={"row_factory": dict_row, "prepare_threshold": None},
        # Neon closes idle connections when it sleeps.
        check=ConnectionPool.check_connection,
        open=True,
    )


def create_tables() -> None:
    with pool().connection() as connection:
        connection.execute(SCHEMA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    if "DATABASE_URL" in os.environ:
        create_tables()
        pool().close()
        print("The tables are ready.")
    else:
        print("DATABASE_URL is not set, so no tables were created.")
