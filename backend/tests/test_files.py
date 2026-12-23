"""Reading files, running SQL on them, and the tools of the Data Insight agent."""

import asyncio
from datetime import date
from uuid import uuid4

import openpyxl
import pytest
from pydantic import ValidationError

from app.agents.data_insight.tools import (
    Chart, Profile, Query, build_chart, read_dataset_profile, run_readonly_sql,
)
from app.files.load import FileError, build_tables, read_pdf, split_pages
from app.files.query import QueryError, run_select
from app.files.store import FileStore, check_name
from app.tools.base import Services, ToolContext, ToolError

SALES = """Sales report 2025

Date,Region,Order,Pin code,Amount (₹),Margin,Units
05/01/2025,North,A1,011001,"₹1,20,000.50",12%,3
06/02/2025,South,A2,560001,rs.80000,8.5%,1
07/02/2025,"East, far",A3,700001,"(₹1,000.25)",1%,n/a
08/02/2025,North,A4,110002,Rs. 0.10,1%,2
09/02/2025,North,A5,110003,0.20,1%,2
Total,,,,"₹1,99,000.55",,8
"""


def load(tmp_path, text, name="sales", encoding="utf-8", taken=()):
    source, database = tmp_path / f"{name}.csv", tmp_path / f"{name}.duckdb"
    source.write_bytes(text.encode(encoding))
    tables = build_tables(source, "csv", name, database, set(taken))
    return tables[0], lambda sql, limit=50: run_select(
        sql, {t["name"]: database for t in tables}, limit
    )


def types(table):
    return {c["name"]: c["type"] for c in table["columns"]}


def test_totals_match_a_hand_checked_answer(tmp_path):
    table, ask = load(tmp_path, SALES)
    # 120000.50 + 80000 - 1000.25 + 0.10 + 0.20, worked out by hand.
    assert ask("SELECT sum(amount), count(*), sum(units), count(units) FROM sales").rows == [
        [199000.55, 5, 8, 4]
    ]
    by_region = ask("SELECT region, sum(amount) AS s FROM sales GROUP BY 1 ORDER BY s DESC").rows
    assert by_region == [["North", 120000.80], ["South", 80000], ["East, far", -1000.25]]
    assert ask("SELECT max(date) FROM sales WHERE month(date) = 2").rows == [["2025-02-09"]]
    assert types(table)["pin_code"] == "text" and "order_" in types(table)
    notes = " ".join(table["notes"])
    for expected in ("last row was a total", "read as day/month", "leading zeros", "in percent"):
        assert expected in notes


@pytest.mark.parametrize(
    ("values", "kind", "total"),
    [
        (["1,20,000", "5"], "bigint", 120005),
        (["1,200,000", "5"], "bigint", 1200005),
        (["0.1", "0.2"], "decimal", 0.3),
        (["-5", "(3)", "+2"], "bigint", -6),
        (["1.5e3", "2"], "double", 1502),
        (["Rs.500", "INR 20", "₹ 1.50"], "decimal", 521.5),
        (["$5", "₹5"], "text", None),  # different currencies must not be added
        (["1,5", "2,5"], "text", None),  # a decimal comma must not become 15
        (["007", "12"], "text", None),
        (["10%", "0.1"], "text", None),
        (["12345678901234567890", "1"], "text", None),
    ],
)
def test_numbers_are_read_exactly_or_not_at_all(tmp_path, values, kind, total):
    rows = "\n".join(f'x,"{v}"' for v in values)
    table, ask = load(tmp_path, f"name,amount\n{rows}\n")
    assert types(table)["amount"] == kind
    if total is not None:
        assert ask("SELECT sum(amount) FROM sales").rows == [[total]]


def test_dates_say_when_they_are_unclear(tmp_path):
    clear, ask = load(tmp_path, "day,n\n13/01/2025,1\n02/03/2025,2\n", "clear")
    assert not clear["notes"]
    assert ask("SELECT day FROM clear ORDER BY 1").rows == [["2025-01-13"], ["2025-03-02"]]
    american, ask = load(tmp_path, "day,n\n01/13/2025,1\n02/03/2025,2\n", "american")
    assert not american["notes"]
    assert ask("SELECT day FROM american ORDER BY 1").rows == [["2025-01-13"], ["2025-02-03"]]


def test_mostly_numbers_is_explained(tmp_path):
    rows = "".join(f"{i}\n" for i in range(10, 19))
    table, _ = load(tmp_path, f"amount\n{rows}unknown\n")
    assert types(table)["amount"] == "text" and "such as 'unknown'" in table["notes"][0]


def test_other_separators_encodings_and_missing_headings(tmp_path):
    table, ask = load(tmp_path, "naïve;qty\ncafé;2\nthé;3\n", "a", "cp1252")
    assert ask("SELECT sum(qty) FROM a WHERE naïve = 'café'").rows == [[2]]
    table, ask = load(tmp_path, "शहर\tसंख्या\nपुणे\t4\n", "b", "utf-16")
    assert ask("SELECT शहर, संख्या FROM b").rows == [["पुणे", 4]]
    table, ask = load(tmp_path, "Asha,31\nRavi,29\n", "c")
    assert table["rows"] == 2 and "no column names" in table["notes"][0]
    table, _ = load(tmp_path, "a,b\n1,2\n3,4,5\n", "d")
    assert "1 row(s) have more values" in table["notes"][0]


def test_line_breaks_inside_a_cell(tmp_path):
    _, ask = load(tmp_path, 'name,n\n"two\nlines, ""quoted""",1\nb,2\n')
    assert ask("SELECT name, n FROM sales").rows == [['two\nlines, "quoted"', 1], ["b", 2]]


def test_excel_sheets(tmp_path):
    book = openpyxl.Workbook()
    book.active.title = "Orders"
    for row in (["City", "When", "Amount"], ["Pune", date(2025, 1, 5), 10.5], ["Goa", date(2025, 2, 1), 2]):
        book.active.append(row)
    book.create_sheet("Empty")
    second = book.create_sheet("Staff 2025")
    second.append(["Name", "City"])
    second.append(["Asha", "Pune"])
    source, database = tmp_path / "x.xlsx", tmp_path / "x.duckdb"
    book.save(source)
    tables = build_tables(source, "xlsx", "Shop", database, {"shop"})
    assert [t["name"] for t in tables] == ["shop_2", "shop_staff_2025"]
    assert types(tables[0]) == {"city": "text", "when_": "date", "amount": "decimal"}
    joined = run_select(
        "SELECT s.name, o.amount FROM shop_2 o JOIN shop_staff_2025 s USING (city)",
        {t["name"]: database for t in tables}, 10,
    )
    assert joined.rows == [["Asha", 10.5]]


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE sales",
        "SELECT 1; SELECT 2",
        "INSERT INTO sales SELECT * FROM sales",
        "COPY sales TO 'out.csv'",
        "ATTACH 'other.db'",
        "SET enable_external_access = true",
        "SELECT * FROM read_text('{secret}')",
        "SELECT * FROM read_csv('{secret}')",
        "SELECT * FROM '{secret}'",
        "SELECT * FROM glob('*')",
        "SELECT * FROM read_csv('https://example.com/a.csv')",
    ],
)
def test_sql_can_only_read_the_uploaded_tables(tmp_path, sql):
    secret = tmp_path / "secret.csv"
    secret.write_text("a\nb\n")
    _, ask = load(tmp_path, SALES)
    with pytest.raises(QueryError):
        ask(sql.format(secret=secret.as_posix()))
    assert ask("SELECT count(*) FROM sales").rows == [[5]]


def test_slow_queries_are_stopped(tmp_path, monkeypatch):
    monkeypatch.setattr("app.files.query.MAX_SECONDS", 0.5)
    _, ask = load(tmp_path, SALES)
    with pytest.raises(QueryError, match="too long"):
        ask("SELECT sum(sqrt(a.range * b.range)) FROM range(10000000) a, range(1000000) b")


def test_bad_files_get_a_clear_message(tmp_path):
    for name in ("a.exe", "noending", "old.xls"):
        with pytest.raises(FileError):
            check_name(name)
    assert check_name("..\\..\\x/My Sales.CSV") == ("My Sales.CSV", "csv")
    broken = tmp_path / "x"
    broken.write_bytes(b"not really")
    with pytest.raises(FileError):
        build_tables(broken, "xlsx", "x", tmp_path / "x.duckdb", set())
    with pytest.raises(FileError):
        read_pdf(broken)
    with pytest.raises(FileError, match="no rows"):
        load(tmp_path, "a,b\n", "empty")


def test_pages_are_split_without_losing_text():
    text = " ".join(f"word{i}" for i in range(500))
    pieces = split_pages([(3, text)])
    assert all(page == 3 and len(piece) <= 600 for page, piece in pieces)
    assert {w for _, p in pieces for w in p.split()} >= set(text.split())


def tools_for(tmp_path):
    table, _ = load(tmp_path, SALES)
    files = FileStore(None, None, None, tmp_path)
    (tmp_path / "sales.duckdb").rename(tmp_path / "f1.duckdb")
    files.files = [{"id": "f1", "name": "Sales.csv", "type": "table", "tables": [table]}]
    context = ToolContext(Services(None, None, None, files), uuid4(), None)
    return lambda tool, value: asyncio.run(tool(value, context))


def test_chart_numbers_come_from_the_query(tmp_path):
    use = tools_for(tmp_path)
    sql = "SELECT region, sum(amount) AS total, count(*) AS orders FROM sales GROUP BY 1 ORDER BY 2 DESC"
    chart = {"sql": sql, "title": "Sales by region", "kind": "bar", "x": "Region"}
    data = use(build_chart, Chart(**chart, y=["total"])).artifacts[0].data
    assert data["labels"] == ["North", "South", "East, far"]
    assert data["series"] == [{"name": "total", "values": [120000.80, 80000, -1000.25]}]
    with pytest.raises(ToolError, match="no column"):
        use(build_chart, Chart(**chart, y=["profit"]))
    with pytest.raises(ToolError, match="different sizes"):
        use(build_chart, Chart(**chart, y=["total", "orders"]))
    repeated = {**chart, "sql": "SELECT region, amount AS total FROM sales"}
    with pytest.raises(ToolError, match="repeats"):
        use(build_chart, Chart(**repeated, y=["total"]))
    with pytest.raises(ValidationError):
        Chart(**{**chart, "kind": "pie"}, y=["total"])


def test_profile_and_table(tmp_path):
    use = tools_for(tmp_path)
    for name in ("Sales.csv", "sales"):
        assert "units (bigint, 1 missing" in use(read_dataset_profile, Profile(file=name))
    with pytest.raises(ToolError, match="Sales.csv: sales"):
        use(read_dataset_profile, Profile(file="budget"))
    out = use(run_readonly_sql, Query(sql="SELECT sum(amount) AS total FROM sales", title="Total"))
    assert out.text == "total\n199000.55" and out.artifacts[0].data["rows"] == [[199000.55]]
    with pytest.raises(ToolError, match="no rows"):
        use(run_readonly_sql, Query(sql="SELECT * FROM sales WHERE region = 'x'", title="None"))


def test_a_longer_row_far_down_the_file(tmp_path):
    rows = "".join(f"{i},1\n" for i in range(50))
    table, ask = load(tmp_path, f"a,b\n{rows}50,1,extra\n")
    assert ask("SELECT count(*), sum(b), max(column_3) FROM sales").rows == [[51, 51, "extra"]]
    assert "1 row(s) have more values" in table["notes"][0]


def test_dates_on_a_chart_are_in_order(tmp_path):
    rows = "".join(f"2025-{month:02}-01,{month}\n" for month in (7, 3, 1, 5, 2, 6, 4))
    load(tmp_path, f"day,n\n{rows}", "f2")
    files = FileStore(None, None, None, tmp_path)
    files.files = [{"id": "f2", "name": "f2.csv", "type": "table", "tables": [{"name": "f2"}]}]
    context = ToolContext(Services(None, None, None, files), uuid4(), None)
    value = Chart(sql="SELECT day, n FROM f2", title="By day", kind="bar", x="day", y=["n"])
    output = asyncio.run(build_chart(value, context))
    assert "highest 7 at 2025-07-01, lowest 1 at 2025-01-01" in output.text
    assert "up 6 times and down 0 times." in output.text
    data = output.artifacts[0].data
    assert data["chart"] == "line" and data["series"][0]["values"] == [1, 2, 3, 4, 5, 6, 7]
