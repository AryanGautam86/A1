"""Memory tools, shared by the Orchestrator and the Memory agent."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.guardrails.redact import HIDDEN, redact
from app.memory.store import Kind
from app.tools.base import Tool, ToolContext, ToolError

FACT_HELP = "One short fact in English about the user, such as 'The user likes quiet cafes'."


class Empty(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Save(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact: str = Field(title="Remember", min_length=3, max_length=300, description=FACT_HELP)
    kind: Kind = Field(default="fact", title="Type")
    expires_on: date | None = Field(
        default=None,
        title="Until",
        description="Only for something that stops being true, such as a trip: the last day.",
    )


class Replace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    old_fact: str = Field(
        title="Old", min_length=3, max_length=300, description="The exact text of the old memory."
    )
    new_fact: str = Field(title="New", min_length=3, max_length=300, description=FACT_HELP)


class Forget(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact: str = Field(
        title="Forget", min_length=3, max_length=300, description="The exact text of the memory."
    )


def _check(text: str) -> str:
    text = " ".join(text.split()).rstrip(".! ")
    if HIDDEN in redact(text):
        raise ToolError("Passwords, codes and card numbers are never remembered.")
    return text


async def _not_private(context: ToolContext) -> None:
    if await context.services.memories.is_private(context.conversation_id):
        raise ToolError("This is a private chat, so nothing is remembered.")


async def save(value: Save, context: ToolContext) -> str:
    fact = _check(value.fact)
    await _not_private(context)
    new = await context.services.memories.save(
        fact,
        value.kind,
        expires_on=value.expires_on.isoformat() if value.expires_on else None,
        conversation_id=context.conversation_id,
    )
    return f"Remembered: {fact}" if new else "This was already remembered."


async def replace(value: Replace, context: ToolContext) -> str:
    fact = _check(value.new_fact)
    await _not_private(context)
    if not await context.services.memories.replace(value.old_fact, fact):
        raise ToolError("The old memory was not found. Use its exact text, or save a new one.")
    return f"Updated to: {fact}"


async def forget(value: Forget, context: ToolContext) -> str:
    if not await context.services.memories.forget(value.fact):
        raise ToolError("That memory was not found. Use list_memories and copy its exact text.")
    return "Forgotten."


async def list_memories(value: Empty, context: ToolContext) -> str:
    memories = await context.services.memories.all()
    return "\n".join(f"- {m['content']}" for m in memories[:60]) or "Nothing is remembered yet."


SAVE = Tool(
    name="memory_save",
    title="Remember something",
    description="Remembers a lasting fact or preference that the user stated about themselves.",
    input_model=Save,
    run=save,
)
REPLACE = Tool(
    name="memory_replace",
    title="Update a memory",
    description="Replaces a remembered fact that is no longer true.",
    input_model=Replace,
    run=replace,
)
FORGET = Tool(
    name="memory_forget",
    title="Forget something",
    description="Deletes one memory for good. Use it only when the user asks to forget it.",
    input_model=Forget,
    run=forget,
)
LIST = Tool(
    name="list_memories",
    title="Show memories",
    description="Lists everything remembered about the user.",
    input_model=Empty,
    run=list_memories,
)
