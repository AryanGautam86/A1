"""Uploaded files, tested on the real database. Skipped unless A1_DB_TESTS=1."""

import hashlib
from uuid import UUID

import pytest
from test_approvals_db import pytestmark, with_world  # noqa: F401
from test_memory_db import WordVectors, call, say

from app.core.registry import load_agents, load_tool_risks
from app.files.load import FileError
from app.files.store import FileStore
from app.tools.base import Services
from app.tools.gateway import Gateway


class Vectors(WordVectors):
    async def embed_many(self, texts):
        return [await self.embed(text) for text in texts]


def make_pdf(*pages: str) -> bytes:
    """The smallest PDF that has text."""
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i, text in enumerate(pages):
        body = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET"
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] /Contents {5 + 2 * i} 0 R "
            "/Resources << /Font << /F1 3 0 R >> >> >>"
        )
        objects.append(f"<< /Length {len(body)} >>\nstream\n{body}\nendstream")
    out, offsets = "%PDF-1.4\n", []
    for i, item in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{item}\nendobj\n"
    table = "".join(f"{offset:010} 00000 n \n" for offset in offsets)
    return (
        f"{out}xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{table}"
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{len(out)}\n%%EOF"
    ).encode()


async def add(files, name, content: bytes):
    upload = files.folder / "upload.part"
    upload.write_bytes(content)
    try:
        return await files.add(upload, name, hashlib.sha256(content).hexdigest())
    finally:
        upload.unlink(missing_ok=True)


def test_add_search_reload_and_delete(tmp_path):
    async def test(world):
        files = FileStore(world.pool, world.store.user_id, Vectors(), tmp_path)
        await files.load()
        sales = await add(files, "Sales.csv", b"city,amount\nPune,10\nGoa,5\n")
        assert (await add(files, "copy.csv", b"city,amount\nPune,10\nGoa,5\n"))["id"] == sales["id"]
        second = await add(files, "sales.csv", b"city,amount\nPune,7\n")
        assert second["tables"][0]["name"] == "sales_2"
        await add(files, "Rules.pdf", make_pdf("Meeting rooms close at nine.", "Tea costs 12 rupees."))

        fresh = FileStore(world.pool, world.store.user_id, Vectors(), tmp_path)
        await fresh.load()
        assert fresh.files == files.files and len(fresh.files) == 3
        joined = "SELECT sum(a.amount + b.amount) FROM sales a JOIN sales_2 b USING (city)"
        assert (await fresh.query(joined, 5)).rows == [[17]]
        best = (await fresh.search("how much is tea", None))[0]
        assert best["page_no"] == 2 and "12 rupees" in best["content"]

        before = set(tmp_path.iterdir())
        with pytest.raises(FileError):
            await add(files, "bad.pdf", b"%PDF-nothing")
        assert set(tmp_path.iterdir()) == before
        for file in list(fresh.files):
            assert await fresh.delete(UUID(file["id"]))
        assert not await fresh.delete(UUID(sales["id"]))
        assert not list(tmp_path.iterdir())
        assert await world.pool.fetchval(
            "SELECT count(*) FROM documents WHERE user_id = $1", world.store.user_id
        ) == 0

    with_world(test)


class FakeCloud:
    """Supabase Storage, kept in a dict."""

    def __init__(self):
        self.kept: dict[str, bytes] = {}

    async def put(self, name, path):
        self.kept[name] = path.read_bytes()

    async def get(self, name, path):
        if name not in self.kept:
            return False
        path.write_bytes(self.kept[name])
        return True

    async def names(self, folder):
        return {n for n in self.kept if n.startswith(f"{folder}/")}

    async def delete(self, names):
        for name in names:
            self.kept.pop(name, None)


def test_files_survive_a_new_server_with_storage(tmp_path):
    async def test(world):
        cloud, user = FakeCloud(), world.store.user_id
        first = FileStore(world.pool, user, Vectors(), tmp_path / "first", cloud=cloud)
        await first.load()
        sales = await add(first, "Sales.csv", b"city,amount\nPune,10\nGoa,5\n")
        assert set(cloud.kept) == {f"{user}/{sales['id']}.csv", f"{user}/{sales['id']}.duckdb"}

        # A restart on Render: an empty disk. The table comes back from Storage.
        fresh = FileStore(world.pool, user, Vectors(), tmp_path / "fresh", cloud=cloud)
        await fresh.load()
        assert (await fresh.query("SELECT sum(amount) FROM sales", 5)).rows == [[15]]

        # Files from before Storage are copied there when A1 starts.
        cloud.kept.clear()
        later = FileStore(world.pool, user, Vectors(), tmp_path / "first", cloud=cloud)
        await later.load()
        await later._backfill
        assert len(cloud.kept) == 2

        assert await later.delete(UUID(sales["id"]))
        assert cloud.kept == {}

    with_world(test)


def test_question_goes_to_the_specialist_and_files_count_as_untrusted(tmp_path):
    async def test(world):
        files = FileStore(world.pool, world.store.user_id, Vectors(), tmp_path)
        await files.load()
        await add(files, "Sales.csv", b"city,amount\nPune,10\nGoa,5\n")
        services = Services(None, None, None, files)
        world.runner.gateway = Gateway(world.actions, world.store, load_tool_risks(), services)
        world.runner.agents, world.runner.files = load_agents(), files
        chat = await say(
            world, "total sales?",
            [call("delegate_to_agent", agent="data_insight", task="Total amount in Sales.csv")],
            [call("run_readonly_sql", sql="SELECT sum(amount) AS total FROM sales", title="Total")],
            ["The total is 15."], ["The total is 15."],
        )
        assert all("Sales.csv: sales (2 rows)" in system for system in world.llm.systems[-4:])
        [card] = [e["artifact"] for e in world.events if e["type"] == "artifact"]
        assert card["type"] == "table" and card["data"]["rows"] == [[15]]
        assert await world.store.get_artifacts(chat) == [card]

        # After reading a file, even a low-risk change needs approval (FRD GR-3).
        await say(world, "remember it", [call("memory_save", fact="The total is 15")],
                  conversation=chat)
        assert [c["tool"] for c in await world.actions.pending(chat)] == ["memory_save"]

    with_world(test)
