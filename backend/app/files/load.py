"""Turns an uploaded CSV or Excel file into exact, typed tables, or a PDF into pages.

Wrong numbers usually start here, so nothing is guessed silently: every choice
that could change an answer is written to the table's `notes`.
"""

import csv
import io
import itertools
import re
import tempfile
import unicodedata
import zipfile
from collections.abc import Iterable, Iterator
from datetime import date, datetime, time
from pathlib import Path

import duckdb

MAX_SHEETS = 10
MAX_COLUMNS = 200
MAX_PAGES = 500
MAX_UNZIPPED = 500 * 1024 * 1024


class FileError(Exception):
    """A problem the user can understand and fix."""


_AMOUNT = r"(\d+|\d{1,3}(,\d{2,3})*,\d{3})(\.\d*)?|\.\d+"  # 1200, 1,20,000 and 1,200,000
_CURRENCY = r"₹|\$|€|£|Rs|INR"
NUMBER = rf"\(?[-+]?\s*(({_CURRENCY})\.?)?\s*[-+]?({_AMOUNT})([eE][-+]?\d+)?\s*%?\)?"
MISSING = ("na", "n/a", "#n/a", "null", "none", "nan", "-", "--")
TOTAL = re.compile(r"(grand |sub[ -]?)?totals?:?", re.I)

# Day first is tried before month first, because that is how dates are written in India.
DATES = [
    "%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%m-%d-%Y", "%d.%m.%Y",
    "%d/%m/%y", "%m/%d/%y", "%d-%m-%y", "%m-%d-%y", "%d %b %Y", "%d-%b-%Y", "%d-%b-%y",
    "%d %B %Y", "%b %d, %Y", "%B %d, %Y",
]
TIMES = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S.%f"] + [
    f"{day} {clock}"
    for day in ("%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%m-%d-%Y")
    for clock in ("%H:%M", "%H:%M:%S", "%I:%M %p")
]


def quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def literal(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


# ---------- Rows ----------


def csv_rows(path: Path) -> Iterator[list[str]]:
    data = path.read_bytes()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = data.decode("utf-16", errors="replace")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace")
    if "\0" in text[:10_000]:
        raise FileError("This does not look like a CSV file.")
    csv.field_size_limit(10_000_000)

    def score(delimiter: str) -> tuple[int, int]:
        """The right separator gives the same number of columns on most lines."""
        rows = itertools.islice(csv.reader(io.StringIO(text[:200_000]), delimiter=delimiter), 50)
        widths = [len(row) for row in rows if len(row) > 1]
        common = max(set(widths), key=widths.count, default=0)
        return widths.count(common), common

    return csv.reader(io.StringIO(text, newline=""), delimiter=max(",;\t|", key=score))


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() and abs(value) < 1e15 else repr(value)
    if isinstance(value, datetime):
        return (value.date() if value.time() == time() else value).isoformat(
            **({} if value.time() == time() else {"sep": " "})
        )
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def excel_sheets(path: Path) -> Iterator[tuple[str, Iterator[list[str]]]]:
    import openpyxl

    try:
        with zipfile.ZipFile(path) as archive:
            if sum(item.file_size for item in archive.infolist()) > MAX_UNZIPPED:
                raise FileError("This Excel file is too large once opened.")
        book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except FileError:
        raise
    except Exception as error:
        raise FileError("This Excel file could not be opened. Is it protected?") from error
    try:
        for sheet in book.worksheets:
            # Some programs save a wrong size, which would hide rows.
            sheet.reset_dimensions()
            yield sheet.title, ([_cell(v) for v in row] for row in sheet.iter_rows(values_only=True))
    finally:
        book.close()


# ---------- Tables ----------


def _is_total(row: list[str]) -> bool:
    # The quick check first, because this runs for every row.
    return "total" in "".join(row).lower() and any(TOTAL.fullmatch(cell) for cell in row)


def _is_value(text: str) -> bool:
    """True for a number or date, but not for a year, which is often a heading."""
    text = text.strip()
    if re.fullmatch(r"(19|20)\d\d", text):
        return False
    return bool(re.fullmatch(NUMBER, text, re.I) or re.match(r"\d{1,4}[-/.]\d{1,2}[-/.]\d", text))


def _identifier(text: str) -> str:
    """Letters, digits and underscores. Keeps the vowel signs of Hindi and similar scripts."""
    kept = "".join(
        c if c.isalnum() or unicodedata.category(c).startswith("M") else "_" for c in text
    )
    return re.sub("_+", "_", kept).strip("_").lower()


def _trim(row: list[str]) -> list[str]:
    """Strips every cell and removes empty cells on the right."""
    row = [cell.strip().replace("\0", "") for cell in row]
    while row and not row[-1]:
        row.pop()
    return row


def _names(header: list[str], width: int, reserved: set[str]) -> list[str]:
    """Short names that need no quotes in SQL."""
    names: list[str] = []
    for i in range(width):
        text = header[i] if i < len(header) else ""
        name = _identifier(text)[:60] or f"column_{i + 1}"
        if name[0].isdigit():
            name = f"c_{name}"
        if name in reserved:
            name += "_"
        base, n = name, 2
        while name in names:
            name, n = f"{base}_{n}", n + 1
        names.append(name)
    return names


def _pad(path: Path, width: int) -> None:
    """Gives every row the same number of cells. Needed only for untidy files."""
    wide = path.with_suffix(".wide")
    with path.open(encoding="utf-8", newline="") as old, wide.open(
        "w", encoding="utf-8", newline=""
    ) as new:
        out = csv.writer(new, quoting=csv.QUOTE_ALL, lineterminator="\n")
        out.writerows(row + [""] * (width - len(row)) for row in csv.reader(old))
    wide.replace(path)


def _write(rows: Iterable[list[str]], path: Path) -> tuple[list[str], int, list[str]] | None:
    """Writes clean rows to `path`. Returns the header, the width and notes."""
    rows = (row for row in map(_trim, rows) if row)
    first = list(itertools.islice(rows, 20))
    if not first:
        return None
    filled = [sum(map(bool, row)) for row in first]
    start = next(i for i, n in enumerate(filled) if n >= max(filled) * 0.6)
    notes = []
    if start:
        notes.append(f"{start} line(s) above the table were left out.")
    header = first[start]
    if any(_is_value(cell) for cell in header):
        header = []
        notes.append("The file has no column names, so they are column_1, column_2 and so on.")
    else:
        start += 1

    width = padded = max(len(header), *(len(row) for row in first))
    longer, totals, held = 0, 0, None
    with path.open("w", encoding="utf-8", newline="") as file:
        out = csv.writer(file, quoting=csv.QUOTE_ALL, lineterminator="\n")
        for row in itertools.chain(first[start:], rows):
            if header and len(row) > len(header) and any(row[len(header):]):
                longer += 1
            row += [""] * (padded - len(row))
            width = max(width, len(row))
            if held is not None:
                totals += _is_total(held)
                out.writerow(held)
            held = row
        if held is not None:
            if _is_total(held):
                notes.append("The last row was a total, so it was left out.")
            else:
                out.writerow(held)
    if width > padded:
        _pad(path, width)
    if longer:
        notes.append(f"{longer} row(s) have more values than there are column names. Check them.")
    if totals:
        notes.append(f"{totals} row(s) inside the table are labelled as totals. Exclude them.")
    if width > MAX_COLUMNS:
        raise FileError(f"The table has {width} columns. The limit is {MAX_COLUMNS}.")
    return header, width, notes


def _column(con: duckdb.DuckDBPyConnection, name: str) -> tuple[str, list[str]]:
    """Returns the SQL that gives this column its type, and notes."""
    col = quote(name)
    missing = ", ".join(literal(m) for m in MISSING)
    value = f"(CASE WHEN lower({col}) IN ({missing}) THEN NULL ELSE nullif({col}, '') END)"
    as_text = f"nullif({col}, '')"

    matches = f"regexp_full_match({value}, {literal(NUMBER)}, 'i')"
    sample = f"(SELECT {col} FROM raw WHERE {value} IS NOT NULL LIMIT 500)"
    seen, numeric = con.execute(
        f"SELECT count(*), count(*) FILTER ({matches}) FROM {sample}"
    ).fetchone()
    if not seen:
        return as_text, []
    # "Rs.500.50" has a dot that is not a decimal point.
    bare = f"regexp_replace({value}, '(Rs|INR)\\.?|[₹$€£,+%()\\s]', '', 'gi')"
    if numeric < seen * 0.5:
        count, numbers = seen, 0
    else:
        unit = f"regexp_extract({value}, {literal(_CURRENCY)}, 0, 'i')"
        (
            count, numbers, percent, zeros, currencies, currency, exponent, whole, decimals,
        ) = con.execute(
            f"""SELECT count(v), count(*) FILTER (ok), count(*) FILTER (ok AND v LIKE '%\\%%' ESCAPE '\\'),
              count(*) FILTER (v LIKE '0%' AND regexp_full_match(v, '0\\d+')),
              count(DISTINCT unit) FILTER (ok AND unit <> ''), max(unit) FILTER (ok),
              count(*) FILTER (ok AND contains(lower(number), 'e')),
              max(length(split_part(number, '.', 1))) FILTER (ok),
              max(length(split_part(number, '.', 2))) FILTER (ok)
            FROM (
              SELECT {value} AS v, {matches} AS ok, ltrim({bare}, '-') AS number,
                CASE WHEN lower({unit}) IN ('rs', 'inr') THEN '₹' ELSE {unit} END AS unit
              FROM raw)"""
        ).fetchone()
    if numbers == count:
        if zeros:
            return as_text, [f"{name} is kept as text because of its leading zeros."]
        if percent not in (0, count) or currencies > 1:
            return as_text, [f"{name} mixes units, such as different currencies, so it is text."]
        if whole <= 18 or exponent:
            clean = f"(CASE WHEN {value} LIKE '(%' THEN '-' ELSE '' END || {bare})"
            if exponent or decimals > 4 or whole > 14 and decimals:
                kind = "DOUBLE"
            else:
                # DECIMAL adds up exactly. DOUBLE can be off by tiny amounts.
                kind = f"DECIMAL(18,{decimals})" if decimals else "BIGINT"
            notes = [f"{name} is in percent: 12 means 12%."] if percent else []
            if currency:
                notes.append(f"{name} is an amount in {currency}.")
            return f"CAST({clean} AS {kind})", notes
        return as_text, [f"{name} is kept as text because its numbers are too long."]
    if numbers >= count * 0.8:
        example = con.execute(
            f"SELECT {value} FROM raw WHERE {value} IS NOT NULL AND NOT {matches} LIMIT 1"
        ).fetchone()[0]
        return as_text, [
            f"{name} is text because {count - numbers} of {count} values are not numbers, "
            f"such as '{example[:30]}'. TRY_CAST it to calculate, and say what was left out."
        ]

    def parses(formats: list[str], source: str) -> list[str]:
        """The formats that fit every value, with believable years."""
        if not formats:
            return []
        checks = ", ".join(
            f"count(CASE WHEN year(try_strptime({value}, '{f}')) BETWEEN 1800 AND 2200 "
            "THEN 1 END)" for f in formats
        )
        total, *fits = con.execute(f"SELECT count({value}), {checks} FROM {source}").fetchone()
        return [f for f, n in zip(formats, fits, strict=True) if n == total]

    fits = parses(parses(DATES + TIMES, sample), "raw")
    if fits:
        kind = "TIMESTAMP" if "%H" in fits[0] or "%I" in fits[0] else "DATE"
        notes = []
        if fits[0].startswith("%d") and any(f.startswith("%m") for f in fits):
            notes = [
                f"The dates in {name} could be day/month or month/day. They were read as day/month."
            ]
        return f"CAST(strptime({value}, '{fits[0]}') AS {kind})", notes
    return as_text, []


def _number(value: object) -> str:
    return f"{value:,.2f}".removesuffix(".00") if value is not None else "none"


def _profile(con: duckdb.DuckDBPyConnection, table: str, labels: list[str]) -> dict:
    name = quote(table)
    described = con.execute(f"DESCRIBE {name}").fetchall()
    rows = con.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
    columns = []
    for i, (column, kind, *_) in enumerate(described):
        col = quote(column)
        missing, distinct = con.execute(
            f"SELECT count(*) - count({col}), count(DISTINCT {col}) FROM {name}"
        ).fetchone()
        if kind.startswith(("BIGINT", "DECIMAL", "DOUBLE")):
            low, high, mean = con.execute(
                f"SELECT min({col}), max({col}), avg({col}) FROM {name}"
            ).fetchone()
            detail = f"{_number(low)} to {_number(high)}, average {_number(mean)}"
        elif kind in ("DATE", "TIMESTAMP"):
            low, high = con.execute(f"SELECT min({col}), max({col}) FROM {name}").fetchone()
            detail = f"{low} to {high}"
        else:
            top = con.execute(
                f"SELECT {col}, count(*) FROM {name} WHERE {col} IS NOT NULL "
                "GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 4"
            ).fetchall()
            detail = "for example " + ", ".join(f"'{str(v)[:40]}'" for v, _ in top)
        columns.append(
            {
                "name": column,
                "label": labels[i] if i < len(labels) and labels[i] else column,
                "type": "text" if kind == "VARCHAR" else kind.split("(")[0].lower(),
                "missing": missing,
                "distinct": distinct,
                "detail": detail if distinct else "empty",
            }
        )
    repeated = con.execute(
        f"SELECT {rows} - count(*) FROM (SELECT DISTINCT * FROM {name})"
    ).fetchone()[0]
    return {"name": table, "rows": rows, "repeated_rows": repeated, "columns": columns}


def table_name(text: str, taken: set[str]) -> str:
    name = _identifier(text)[:50] or "data"
    if name[0].isdigit():
        name = f"t_{name}"
    base, n = name, 2
    while name in taken:
        name, n = f"{base}_{n}", n + 1
    taken.add(name)
    return name


def build_tables(source: Path, kind: str, title: str, database: Path, taken: set[str]) -> list[dict]:
    """Loads the file into a new DuckDB file and returns a profile of each table."""
    con = duckdb.connect(str(database), config={"threads": 4, "memory_limit": "1GB"})
    try:
        reserved = {
            row[0] for row in con.execute(
                "SELECT keyword_name FROM duckdb_keywords() WHERE keyword_category <> 'unreserved'"
            ).fetchall()
        }
        taken = taken | reserved
        sheets = excel_sheets(source) if kind == "xlsx" else [("", csv_rows(source))]
        tables: list[dict] = []
        skipped = 0
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            for sheet, rows in sheets:
                clean = Path(folder) / f"rows{len(tables)}.csv"
                try:
                    written = _write(rows, clean)
                except csv.Error as error:
                    raise FileError("This CSV file is damaged and could not be read.") from error
                if written is None:
                    continue
                if len(tables) == MAX_SHEETS:
                    skipped += 1
                    continue
                header, width, notes = written
                names = _names(header, width, reserved)
                columns = ", ".join(f"{literal(n)}: 'VARCHAR'" for n in names)
                con.execute(
                    f"CREATE TEMP TABLE raw AS SELECT * FROM read_csv({literal(str(clean))}, "
                    f"header=false, delim=',', quote='\"', escape='\"', "
                    f"new_line='\\n', auto_detect=false, parallel=false, max_line_size=20000000, "
                    f"columns={{{columns}}})"
                )
                casts = []
                for column in names:
                    sql, column_notes = _column(con, column)
                    casts.append(f"{sql} AS {quote(column)}")
                    notes += column_notes
                name = table_name(f"{title} {sheet}" if tables and sheet else title, taken)
                con.execute(f"CREATE TABLE {quote(name)} AS SELECT {', '.join(casts)} FROM raw")
                con.execute("DROP TABLE raw")
                tables.append(
                    {**_profile(con, name, [h.strip() for h in header]), "sheet": sheet, "notes": notes}
                )
        if not any(t["rows"] for t in tables):
            raise FileError("This file has no rows of data.")
        if skipped:
            tables[0]["notes"].append(f"{skipped} more sheet(s) were not loaded.")
        return tables
    finally:
        con.close()


# ---------- PDF ----------


def read_pdf(path: Path) -> tuple[int, list[tuple[int, str]]]:
    """Returns the number of pages and the text of each page that has any."""
    from pypdf import PdfReader

    try:
        reader = PdfReader(path)
        if reader.is_encrypted and not reader.decrypt(""):
            raise FileError("This PDF has a password. Remove it and upload the file again.")
        count = len(reader.pages)
        if count > MAX_PAGES:
            raise FileError(f"This PDF has {count} pages. The limit is {MAX_PAGES}.")
        pages = [(i, page.extract_text() or "") for i, page in enumerate(reader.pages, 1)]
    except FileError:
        raise
    except Exception as error:
        raise FileError("This PDF could not be read.") from error
    pages = [(i, re.sub(r"[ \t]+", " ", text.replace("\0", "")).strip()) for i, text in pages]
    pages = [(i, text) for i, text in pages if text]
    if not pages:
        raise FileError("This PDF has no text. It is probably a scan, which A1 cannot read yet.")
    return count, pages


def split_pages(pages: list[tuple[int, str]], size: int = 600, overlap: int = 100) -> list[tuple[int, str]]:
    """Cuts pages into pieces short enough for the search model."""
    pieces = []
    for number, text in pages:
        start = 0
        while start < len(text):
            end = min(start + size, len(text))
            if end < len(text):
                # Prefer to cut at the end of a line, a sentence or at least a word.
                for mark in ("\n", ". ", " "):
                    cut = text.rfind(mark, start + size // 2, end)
                    if cut > 0:
                        end = cut + len(mark)
                        break
            piece = text[start:end].strip()
            if piece:
                pieces.append((number, piece))
            if end >= len(text):
                break
            start = end - overlap
    return pieces
