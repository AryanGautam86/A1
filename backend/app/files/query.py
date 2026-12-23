"""Runs the model's SQL on the uploaded tables. It can only read those tables.

Each query gets its own empty database. The needed files are attached read-only,
then files, network, extensions and settings are switched off and locked.
"""

import math
import re
import threading
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import duckdb

from app.files.load import literal, quote

MAX_SECONDS = 15


class QueryError(Exception):
    pass


@dataclass
class Result:
    columns: list[str]
    rows: list[list]
    more: bool  # True if there were more rows than the limit


def _plain(value: object) -> object:
    """A value that JSON can hold."""
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, int) and not isinstance(value, bool) and abs(value) > 2**53:
        return str(value)
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, datetime):
        return value.isoformat(sep=" ", timespec="minutes") if value.hour or value.minute else (
            value.date().isoformat()
        )
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def run_select(sql: str, tables: dict[str, Path], limit: int) -> Result:
    """`tables` gives the DuckDB file that holds each table."""
    try:
        statements = duckdb.extract_statements(sql)
    except duckdb.Error as error:
        raise QueryError(str(error)[:400]) from error
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise QueryError("Only one SELECT statement is allowed.")

    used = {n: p for n, p in tables.items() if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", sql, re.I)}
    con = duckdb.connect(config={"threads": 2, "memory_limit": "1GB"})
    timer = threading.Timer(MAX_SECONDS, con.interrupt)
    try:
        for i, path in enumerate(dict.fromkeys(used.values())):
            con.execute(f"ATTACH {literal(str(path))} AS file_{i} (READ_ONLY)")
            for name in (n for n, p in used.items() if p == path):
                con.execute(f"CREATE VIEW {quote(name)} AS SELECT * FROM file_{i}.{quote(name)}")
        con.execute("SET enable_external_access = false")
        con.execute("SET lock_configuration = true")
        timer.start()
        cursor = con.execute(statements[0])
        columns = [c[0] for c in cursor.description]
        rows = cursor.fetchmany(limit + 1)
    except duckdb.InterruptException as error:
        raise QueryError("The query took too long. Make it simpler.") from error
    except duckdb.Error as error:
        raise QueryError(str(error)[:400]) from error
    finally:
        timer.cancel()
        con.close()
    return Result(columns, [[_plain(v) for v in row] for row in rows[:limit]], len(rows) > limit)
