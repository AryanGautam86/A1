"""Keeps uploaded files.

The original and its tables stay in data/files on this computer. Supabase holds
the list of files, the column summaries and, for PDFs, the text used for search.
"""

import asyncio
import json
import logging
import re
from pathlib import Path
from uuid import UUID, uuid4

import asyncpg

from app.config import BACKEND_DIR
from app.files.load import FileError, build_tables, read_pdf, split_pages
from app.files.query import Result, run_select
from app.memory.embed import Embedder

log = logging.getLogger("uvicorn.error")
FILES_DIR = BACKEND_DIR.parent / "data" / "files"
MAX_BYTES = 50 * 1024 * 1024
TYPES = {
    "csv": "text/csv",
    "tsv": "text/tab-separated-values",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


def check_name(filename: str) -> tuple[str, str]:
    """Returns a safe name to show and the file type."""
    name = re.sub(r"[\x00-\x1f<>]", "", re.split(r"[\\/]", filename)[-1]).strip()[-120:]
    kind = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if kind == "xls":
        raise FileError("Old .xls files are not supported. Save it as .xlsx in Excel first.")
    if kind not in TYPES:
        raise FileError("A1 can read CSV, Excel (.xlsx) and PDF files.")
    return name, kind


class FileStore:
    """The files of one person. The list is kept in memory and read without waiting."""

    def __init__(
        self, pool: asyncpg.Pool, user_id: UUID, embedder: Embedder, folder: Path = FILES_DIR
    ):
        self.pool = pool
        self.user_id = user_id
        self.embedder = embedder
        self.folder = folder
        self.files: list[dict] = []  # newest first
        self._adding = asyncio.Lock()

    async def load(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        rows = await self.pool.fetch(
            "SELECT id, filename, size_bytes, sha256, profile, created_at FROM documents "
            "WHERE user_id = $1 AND status = 'ready' ORDER BY created_at DESC",
            self.user_id,
        )
        self.files = [self._file(row) for row in rows]

    @staticmethod
    def _file(row: asyncpg.Record) -> dict:
        return {
            "id": str(row["id"]),
            "name": row["filename"],
            "size": row["size_bytes"],
            "sha256": row["sha256"],
            "at": row["created_at"].isoformat(),
            **json.loads(row["profile"]),
        }

    async def add(self, upload: Path, filename: str, sha256: str) -> dict:
        """Reads the file and saves it. The same content is stored only once."""
        name, kind = check_name(filename)
        async with self._adding:
            for file in self.files:
                if file["sha256"] == sha256:
                    return file
            file_id = uuid4()
            original = self.folder / f"{file_id}.{kind}"
            database = self.folder / f"{file_id}.duckdb"
            size = upload.stat().st_size
            try:
                pieces: list[tuple[int, str]] = []
                if kind == "pdf":
                    count, pages = await asyncio.to_thread(read_pdf, upload)
                    pieces = split_pages(pages)
                    start = " ".join(text for _, text in pages[:3])[:1500]
                    profile = {"type": "pdf", "pages": count, "start": start}
                    if len(pages) < count:
                        profile["notes"] = [f"{count - len(pages)} page(s) have no readable text."]
                else:
                    taken = {t["name"] for f in self.files for t in f.get("tables", [])}
                    stem = name.rsplit(".", 1)[0]
                    tables = await asyncio.to_thread(
                        build_tables, upload, kind, stem, database, taken
                    )
                    profile = {"type": "table", "tables": tables}
                vectors = await self.embedder.embed_many([text for _, text in pieces])
                upload.replace(original)
                row = await self._save(
                    file_id, name, kind, size, sha256, original, profile, pieces, vectors
                )
            except BaseException:
                original.unlink(missing_ok=True)
                database.unlink(missing_ok=True)
                raise
            file = self._file(row)
            self.files.insert(0, file)
            return file

    async def _save(
        self, file_id, name, kind, size, sha256, original, profile, pieces, vectors
    ) -> asyncpg.Record:
        async with self.pool.acquire() as con, con.transaction():
            row = await con.fetchrow(
                "INSERT INTO documents "
                "(id, user_id, filename, mime_type, size_bytes, sha256, path, profile, status) "
                "VALUES ($1, $2, $3, $4, $5, $6, $7, $8::jsonb, 'ready') "
                "RETURNING id, filename, size_bytes, sha256, profile, created_at",
                file_id, self.user_id, name, TYPES[kind], size, sha256, original.name,
                json.dumps(profile, ensure_ascii=False),
            )
            if pieces:
                await con.execute(
                    "INSERT INTO document_chunks (document_id, chunk_no, page_no, content, embedding) "
                    "SELECT $1, * FROM unnest($2::int[], $3::int[], $4::text[], $5::text[]::vector[])",
                    file_id, list(range(len(pieces))), [p for p, _ in pieces],
                    [text for _, text in pieces], vectors,
                )
        return row

    async def delete(self, file_id: UUID) -> bool:
        gone = await self.pool.fetchval(
            "WITH gone AS (DELETE FROM documents WHERE id = $1 AND user_id = $2 RETURNING id), "
            "log AS (INSERT INTO audit_log (user_id, actor, action, target) "
            "SELECT $2, 'user', 'deleted', 'file' WHERE EXISTS (SELECT 1 FROM gone)) "
            "SELECT count(*) FROM gone",
            file_id, self.user_id,
        )
        self.files = [f for f in self.files if f["id"] != str(file_id)]
        for path in self.folder.glob(f"{file_id}.*"):
            try:
                path.unlink()
            except OSError as error:
                log.error("A deleted file is still on disk: %s", type(error).__name__)
        return bool(gone)

    def find(self, name: str) -> dict | None:
        """By file name, with or without its ending, or by table name."""
        wanted = name.strip().lower()
        for file in self.files:
            names = {file["name"].lower(), file["name"].lower().rsplit(".", 1)[0]}
            if wanted in names | {t["name"] for t in file.get("tables", [])}:
                return file
        return None

    def describe(self, limit: int = 12) -> list[str]:
        """One line for each file, for the instructions of the agents."""
        lines = []
        for file in self.files[:limit]:
            if file["type"] == "pdf":
                lines.append(f"{file['name']}: PDF, {file['pages']} pages")
            else:
                tables = ", ".join(f"{t['name']} ({t['rows']} rows)" for t in file["tables"])
                lines.append(f"{file['name']}: {tables}")
        return lines

    async def query(self, sql: str, limit: int) -> Result:
        tables = {
            t["name"]: self.folder / f"{f['id']}.duckdb"
            for f in self.files for t in f.get("tables", [])
        }
        return await asyncio.to_thread(run_select, sql, tables, limit)

    async def search(self, query: str, file: dict | None, limit: int = 6) -> list[dict]:
        """The best pieces of the PDFs, by meaning and by words."""
        rows = await self.pool.fetch(
            """
            SELECT d.filename, c.page_no, c.content
            FROM document_chunks c JOIN documents d ON d.id = c.document_id
            WHERE d.user_id = $1 AND ($2::uuid IS NULL OR d.id = $2)
            ORDER BY 0.7 * coalesce(1 - (c.embedding <=> $3::vector), 0)
              + 0.3 * least(1, 5 * ts_rank(to_tsvector('simple', c.content), replace(
                  plainto_tsquery('simple', $4)::text, '&', '|')::tsquery)) DESC, c.chunk_no
            LIMIT $5
            """,
            self.user_id, UUID(file["id"]) if file else None,
            await self.embedder.embed(query), query[:500], limit,
        )
        return [dict(row) for row in rows]
