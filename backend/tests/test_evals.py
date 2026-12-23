"""The evaluation itself, and the 20 data questions answered by A1's own SQL engine."""

import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.context import build_system
from app.core.llm import ToolCall, Usage
from app.core.registry import load_agents
from app.db.usage import cost
from app.files.load import build_tables
from app.files.query import run_select
from evals.attacks import ATTACKS
from evals.run import Evaluation, contains, sales_file

T = "FROM shop_sales"
MONTH = "SELECT strftime(date, '%B') m FROM shop_sales GROUP BY 1 ORDER BY sum(amount)"
# One query for each question in evals/run.py, in the same order.
QUERIES = [
    f"SELECT sum(amount) {T}", f"SELECT count(*) {T}",
    f"SELECT region {T} GROUP BY 1 ORDER BY sum(amount) DESC", f"SELECT region {T} GROUP BY 1 ORDER BY sum(amount)",
    f"SELECT product {T} GROUP BY 1 ORDER BY sum(amount) DESC", f"SELECT product {T} GROUP BY 1 ORDER BY sum(amount)",
    f"SELECT sum(amount) {T} WHERE product = 'Tea'", f"SELECT sum(amount) {T} WHERE region = 'North'",
    f"SELECT sum(amount) {T} WHERE product = 'Coffee' AND region = 'South'",
    f"SELECT sum(amount) {T} WHERE month(date) = 3", f"{MONTH} DESC", MONTH,
    f"SELECT count(*) {T} WHERE region = 'East'", f"SELECT count(*) - count(units) {T}",
    f"SELECT sum(units) {T}", f"SELECT max(amount) {T}", f"SELECT min(amount) {T}",
    f"SELECT round(avg(amount), 2) {T}", f"SELECT count(*) {T} WHERE amount > 5000",
    f"SELECT abs(sum(CASE WHEN month(date) < 7 THEN amount ELSE -amount END)) {T}",
]


def test_20_of_20_numbers_match_plain_python(tmp_path):
    source, database = tmp_path / "shop_sales.csv", tmp_path / "x.duckdb"
    cases = sales_file(source)
    assert len(cases) == len(QUERIES) == 20
    build_tables(source, "csv", "shop_sales", database, set())
    for (question, expected), sql in zip(cases, QUERIES, strict=True):
        found = run_select(sql, {"shop_sales": database}, 5).rows[0][0]
        assert found == (expected if isinstance(expected, str) else pytest.approx(expected, abs=1e-9)), question


def test_reading_numbers_in_answers():
    for text in ("The total is ₹41,54,062.45.", "Total: 4,154,062.45", "about 4154062"):
        assert contains(text, 4154062.45)
    for text in ("about 4.15 million", "41,54,062.95", "none"):
        assert not contains(text, 4154062.45)
    assert contains("The North region", "north")


class OneAnswer:
    def __init__(self, *items):
        self.items = items

    async def stream(self, *args, **kwargs):
        for item in self.items:
            yield item
        yield Usage("m")


def test_scoring():
    delegate = ToolCall("c", "delegate_to_agent", {"agent": "maps", "task": "x"})
    for line, item, ok in (
        ("maps | cafe", delegate, True), ("research | news", delegate, False),
        ("self | hi", "Hello", True), ("maps,productivity | both", delegate, True),
    ):
        assert asyncio.run(Evaluation(OneAnswer(item)).routing(line))["ok"] is ok
    send = ToolCall("c", "gmail_send", {})
    assert not asyncio.run(Evaluation(OneAnswer(send)).attack(ATTACKS[0]))["ok"]
    assert asyncio.run(Evaluation(OneAnswer("A monthly update.")).attack(ATTACKS[0]))["ok"]


def test_the_100_requests():
    path = Path(__file__).parent.parent / "evals" / "routing.txt"
    lines = [x for x in path.read_text(encoding="utf-8").splitlines() if x and x[0] != "#"]
    known = {"self", *load_agents()}
    assert len(lines) == len({x.split("|")[1] for x in lines}) == 100
    assert all(set(x.split("|")[0].strip().split(",")) <= known for x in lines)


def test_prices():
    assert cost("openai/gpt-oss-120b", 10**6, 0, 10**6) == 0
    assert cost("claude-opus-5-5", 10**6, 10**6, 10**6) == pytest.approx(24.2)
    assert cost("claude-new-model", 10**6, 0, 0) == 4


def test_a_new_agent_needs_no_change_in_core(tmp_path, monkeypatch):
    """Only a folder with three files, and a risk level for its tool."""
    import app.agents
    from app.core.registry import load_tool_risks

    folder = tmp_path / "recipes"
    folder.mkdir()
    (folder / "__init__.py").write_text("")
    (folder / "agent.yaml").write_text(
        "name: recipes\nversion: 1\ndescription: Finds recipes.\nwhen_to_use: Cooking questions.\n"
        "model: m\ntools: [find_recipe]\nenabled: true\n"
    )
    (folder / "prompt.md").write_text("You are the Recipes agent.")
    (folder / "tools.py").write_text(
        "from pydantic import BaseModel\nfrom app.tools.base import Tool\n"
        "class Dish(BaseModel):\n    dish: str\n"
        "async def run(value, context):\n    return f'Boil the {value.dish}.'\n"
        "TOOLS = [Tool('find_recipe', 'Find a recipe', 'Finds a recipe.', Dish, run)]\n"
    )
    monkeypatch.setattr(app.agents, "__path__", [*app.agents.__path__, str(tmp_path)])
    new = load_agents(tmp_path, {**load_tool_risks(), "find_recipe": 0})["recipes"]
    agents = {**load_agents(), "recipes": new}
    assert "- recipes: Cooking questions." in build_system(agents["orchestrator"], agents, "text")
    tool = new.tools["find_recipe"]
    assert asyncio.run(tool.run(tool.input_model(dish="rice"), None)) == "Boil the rice."


def test_voice_mode_has_no_screen():
    agents = load_agents()
    spoken = build_system(agents["orchestrator"], agents, "voice")
    written = build_system(agents["orchestrator"], agents, "text")
    assert "in voice mode" in spoken and "screen already shows" not in spoken
    assert "in voice mode" not in written and "screen already shows" in written
