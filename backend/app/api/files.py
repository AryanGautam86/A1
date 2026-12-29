"""Upload, list and delete files."""

import asyncio
import hashlib
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.security import require_allowed_origin
from app.files.load import FileError
from app.files.store import MAX_BYTES, FileStore, check_name

router = APIRouter(prefix="/files", dependencies=[Depends(require_allowed_origin)])


def get_files(request: Request) -> FileStore:
    if request.state.home.runner is None:
        raise HTTPException(503, "A1 is not ready. Check backend/.env.")
    return request.state.home.runner.files


Files = Annotated[FileStore, Depends(get_files)]


def public(file: dict) -> dict:
    return {k: v for k, v in file.items() if k not in ("sha256", "start")}


@router.get("")
async def list_files(files: Files) -> list[dict]:
    return [public(file) for file in files.files]


@router.post("", status_code=201)
async def upload(name: str, request: Request, files: Files) -> dict:
    """The body is the file itself."""
    if files.receiving.locked():
        raise HTTPException(429, "Two files are already uploading. Wait for them to finish.")
    async with files.receiving:
        return await _receive(name, request, files)


async def _receive(name: str, request: Request, files: FileStore) -> dict:
    temporary = files.folder / f"{uuid4()}.part"
    digest, size = hashlib.sha256(), 0
    try:
        check_name(name)
        with temporary.open("wb") as out:
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_BYTES:
                    raise HTTPException(413, "The file is larger than 50 MB.")
                digest.update(chunk)
                await asyncio.to_thread(out.write, chunk)
        if not size:
            raise FileError("The file is empty.")
        return public(await files.add(temporary, name, digest.hexdigest()))
    except FileError as error:
        raise HTTPException(400, str(error)) from error
    finally:
        temporary.unlink(missing_ok=True)


@router.delete("/{file_id}", status_code=204)
async def delete_file(file_id: UUID, files: Files) -> None:
    if not await files.delete(file_id):
        raise HTTPException(404, "This file no longer exists.")
