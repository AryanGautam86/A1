"""Lets the user see, correct and delete what A1 remembers."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from app.api.security import require_allowed_origin
from app.guardrails.redact import HIDDEN, redact
from app.memory.store import MemoryStore

router = APIRouter(prefix="/memories", dependencies=[Depends(require_allowed_origin)])


class Correction(BaseModel):
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


def get_memories(request: Request) -> MemoryStore:
    if request.state.home.runner is None:
        raise HTTPException(503, "A1 is not ready. Check backend/.env.")
    return request.state.home.runner.memories


Memories = Annotated[MemoryStore, Depends(get_memories)]


@router.get("")
async def list_memories(memories: Memories) -> list[dict]:
    return await memories.all()


@router.get("/count")
async def count_memories(memories: Memories) -> dict:
    """How full the memory is, for the Memory page."""
    from app.memory.store import ROOM

    return {"count": await memories.count(), "room": ROOM}


@router.put("/{memory_id}", status_code=204)
async def edit_memory(memory_id: UUID, change: Correction, memories: Memories) -> None:
    if HIDDEN in redact(change.content):
        raise HTTPException(400, "Passwords, codes and card numbers cannot be saved.")
    if not await memories.edit(memory_id, change.content):
        raise HTTPException(404, "This memory no longer exists.")


@router.delete("/{memory_id}", status_code=204)
async def delete_memory(memory_id: UUID, memories: Memories) -> None:
    if not await memories.delete(memory_id):
        raise HTTPException(404, "This memory no longer exists.")
