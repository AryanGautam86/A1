"""Tools of the Data Insight agent. All numbers come from code, never from the model."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.files.query import QueryError, Result
from app.tools.base import Artifact, Tool, ToolContext, ToolError, ToolOutput

MODEL_ROWS = 30  # rows the model sees
CARD_ROWS = 200  # rows the user sees
SQL_HELP = (
    "One DuckDB SELECT statement, with no semicolon. Use the table and column names from the "
    "profile. For months use strftime(column, '%Y-%m'); to_char and DATE_FORMAT do not exist."
)


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file: str = Field(title="File", min_length=1, max_length=150, description="File or table name.")


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sql: str = Field(title="Query", min_length=8, max_length=4000, description=SQL_HELP)
    title: str = Field(
        title="Title", min_length=3, max_length=100,
        description="What it shows, in plain words, with the unit.",
    )


class Chart(Query):
    kind: Literal["bar", "line"] = Field(
        title="Type", description="line for change over time, bar for comparing groups."
    )
    x: str = Field(
        title="Labels", max_length=100, description="Result column with the dates or group names."
    )
    y: list[str] = Field(
        title="Values", min_length=1, max_length=5,
        description="Result columns with the numbers, all in the same unit.",
    )


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(title="Search for", min_length=2, max_length=300)
    file: str | None = Field(default=None, title="File", max_length=150)


def _find(context: ToolContext, name: str) -> dict:
    files = context.services.files
    file = files.find(name)
    if file is None:
        known = "; ".join(files.describe()) or "none"
        raise ToolError(f"There is no file called '{name}'. Files: {known}")
    return file


async def read_dataset_profile(value: Profile, context: ToolContext) -> str:
    file = _find(context, value.file)
    if file["type"] == "pdf":
        notes = " ".join(file.get("notes", []))
        return (
            f"{file['name']}: PDF, {file['pages']} pages. {notes} Use search_documents to read it. "
            f"It starts with:\n{file['start']}"
        )
    wanted = value.file.strip().lower()
    tables = [t for t in file["tables"] if t["name"] == wanted] or file["tables"]
    lines = []
    for table in tables:
        lines.append(
            f"Table {table['name']}: {table['rows']} rows, {table['repeated_rows']} exact repeats."
        )
        for column in table["columns"][:40]:
            gaps = f", {column['missing']} missing" if column["missing"] else ""
            lines.append(
                f"- {column['name']} ({column['type']}{gaps}, {column['distinct']} different): "
                f"{column['detail']}"
            )
        if len(table["columns"]) > 40:
            rest = ", ".join(c["name"] for c in table["columns"][40:])
            lines.append(f"- more columns: {rest}")
        lines += [f"Note: {note}" for note in table["notes"]]
    return "\n".join(lines)


async def _query(sql: str, context: ToolContext, limit: int) -> Result:
    try:
        result = await context.services.files.query(sql, limit)
    except QueryError as error:
        raise ToolError(f"The query failed: {error}") from error
    if not result.rows:
        raise ToolError("The query returned no rows. Check the filters and the spelling.")
    return result


def _text(result: Result) -> str:
    def show(value: object) -> str:
        if isinstance(value, float):
            value = f"{value:.4f}".rstrip("0").rstrip(".")
        return "missing" if value is None else str(value)[:80]

    lines = [" | ".join(result.columns)]
    lines += [" | ".join(show(v) for v in row) for row in result.rows[:MODEL_ROWS]]
    if len(result.rows) > MODEL_ROWS or result.more:
        lines.append(f"(Only the first {MODEL_ROWS} rows are listed here. Do not add these up.)")
    return "\n".join(lines)


async def run_readonly_sql(value: Query, context: ToolContext) -> ToolOutput:
    result = await _query(value.sql, context, CARD_ROWS)
    data = {"columns": result.columns, "rows": result.rows, "more": result.more, "sql": value.sql}
    return ToolOutput(_text(result), [Artifact("table", value.title, data)])


def _facts(labels: list[str], series: list[dict], kind: str) -> str:
    """The shape of the chart in words, so that the model does not have to judge it."""
    lines = []
    for item in series:
        known = [(n, at) for n, at in zip(item["values"], labels, strict=True) if n is not None]
        (high, top), (low, bottom) = max(known), min(known)
        line = f"{item['name']}: highest {high:,} at {top}, lowest {low:,} at {bottom}"
        if kind == "line":
            steps = [b[0] - a[0] for a, b in zip(known, known[1:], strict=False)]
            up, down = sum(s > 0 for s in steps), sum(s < 0 for s in steps)
            line += f". From one point to the next it went up {up} times and down {down} times"
            if up and down:
                line += ", so do not call it steady"
        lines.append(line + ".")
    return "\n".join(lines)


async def build_chart(value: Chart, context: ToolContext) -> ToolOutput:
    limit = 30 if value.kind == "bar" else 400
    result = await _query(value.sql, context, limit)
    columns = {name.lower(): i for i, name in enumerate(result.columns)}
    missing = [name for name in [value.x, *value.y] if name.lower() not in columns]
    if missing:
        raise ToolError(f"The result has no column {missing}. It has {result.columns}.")
    if result.more:
        raise ToolError(
            f"A {value.kind} chart can show {limit} points. Group the data more, or use ORDER BY "
            "and LIMIT and say in the title that it is only the top ones."
        )
    if len(result.rows) < 2:
        raise ToolError("One value does not need a chart. Just say the number.")
    x = columns[value.x.lower()]
    picked = [columns[name.lower()] for name in dict.fromkeys(value.y)]
    kind = value.kind
    if all(re.match(r"\d{4}-\d\d", str(row[x])) for row in result.rows):
        # Dates are always shown in order, and as a line once there are enough of them.
        result.rows.sort(key=lambda row: row[x])
        kind = "line" if len(result.rows) >= 6 else kind
    labels = [str(row[x]) if row[x] is not None else "(missing)" for row in result.rows]
    if len(set(labels)) < len(labels):
        raise ToolError(f"{value.x} repeats. Return one row for each {value.x}, with GROUP BY.")
    series = []
    for i in picked:
        numbers = [row[i] for row in result.rows]
        if any(isinstance(n, bool | str) for n in numbers) or all(n is None for n in numbers):
            raise ToolError(f"{result.columns[i]} does not hold numbers.")
        series.append({"name": result.columns[i], "values": numbers})
    sizes = [max(abs(n) for n in s["values"] if n is not None) for s in series]
    if min(sizes) and max(sizes) / min(sizes) > 50:
        raise ToolError("These values have very different sizes. Make one chart for each.")
    data = {"chart": kind, "x": result.columns[x], "labels": labels, "series": series,
            "sql": value.sql}
    return ToolOutput(
        f"The {kind} chart is on the screen. It shows:\n"
        f"{_facts(labels, series, kind)}\n{_text(result)}",
        [Artifact("chart", value.title, data)],
    )


async def search_documents(value: Search, context: ToolContext) -> str:
    file = _find(context, value.file) if value.file else None
    if file and file["type"] != "pdf":
        raise ToolError("That file is a table. Use run_readonly_sql for it.")
    found = await context.services.files.search(value.query, file)
    if not found:
        raise ToolError("No PDF has been uploaded.")
    return "\n\n".join(f"[{r['filename']}, page {r['page_no']}]\n{r['content']}" for r in found)


TOOLS = [
    Tool(
        name="read_dataset_profile",
        title="Look at a file",
        description="Shows a file's tables, columns, value ranges, missing data and warnings. "
        "Use it before writing SQL.",
        input_model=Profile,
        run=read_dataset_profile,
        untrusted_output=True,
    ),
    Tool(
        name="run_readonly_sql",
        title="Calculate from a file",
        description="Runs a SELECT on the uploaded tables, returns exact numbers and shows the "
        "table on the screen.",
        input_model=Query,
        run=run_readonly_sql,
        untrusted_output=True,
    ),
    Tool(
        name="build_chart",
        title="Draw a chart",
        description="Runs a SELECT and draws the result as a chart. Return one row per label.",
        input_model=Chart,
        run=build_chart,
        untrusted_output=True,
    ),
    Tool(
        name="search_documents",
        title="Search in PDFs",
        description="Finds the parts of uploaded PDFs that best match a question, with page numbers.",
        input_model=Search,
        run=search_documents,
        untrusted_output=True,
    ),
]
