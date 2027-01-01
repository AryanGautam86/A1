"""The only file that calls a language model.

Messages use one neutral format, the same one saved in the database:
  {"role": "user" | "assistant", "content": [block, ...]}
  block: {"type": "text", "text"}
         {"type": "tool_use", "id", "name", "input"}
         {"type": "tool_result", "tool_use_id", "content", "is_error"}

Groq is used for now. To add another provider, write a class with the same
`stream` method and return it from `create_llm`.
"""

import asyncio
import json
import logging
import re
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Protocol

import httpx

from app.config import Settings

log = logging.getLogger("uvicorn.error")
GROQ_URL = "https://api.groq.com/openai/v1"
MAX_WAIT = 25  # seconds to wait for a limit to end
MAX_ROUNDS = 3
FAILED_PAUSE = 10  # seconds a model that returned an error is not asked


@dataclass
class Usage:
    model: str
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    calls: int = 1


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict


@dataclass
class Source:
    number: int  # matches [1], [2] ... in the text
    title: str
    url: str


class LLMError(Exception):
    """The message is safe to show to the user."""


class InvalidToolCall(LLMError):
    """The model wrote an action that cannot be read."""


class LLM(Protocol):
    def stream(
        self,
        system: str,
        messages: list[dict],
        tools: list[dict],
        effort: str,
        web_search: bool = False,
        background: bool = False,
        fast: bool = False,
        max_tokens: int = 1500,
    ) -> AsyncIterator[str | ToolCall | Source | Usage]:
        """Yields pieces of text, then any tool calls or sources, then one Usage.

        Each tool is {"name", "description", "input_schema"}. With `web_search`, the
        provider searches the web itself and the text cites its sources as [1], [2].
        `background` work uses the smaller models first, to leave the best for the user.
        `fast`: someone is waiting to hear the answer, so the quickest model goes first.
        `max_tokens`: the longest answer, thinking included.
        """


def to_openai(messages: list[dict]) -> list[dict]:
    """Converts the neutral format to the one Groq expects."""
    result = []
    for message in messages:
        blocks = message["content"]
        for block in blocks:
            if block["type"] == "tool_result":
                result.append(
                    {
                        "role": "tool",
                        "tool_call_id": block["tool_use_id"],
                        "content": block["content"],
                    }
                )
        text = "".join(b["text"] for b in blocks if b["type"] == "text")
        calls = [
            {
                "id": b["id"],
                "type": "function",
                "function": {"name": b["name"], "arguments": json.dumps(b["input"])},
            }
            for b in blocks
            if b["type"] == "tool_use"
        ]
        if calls:
            result.append({"role": message["role"], "content": text or None, "tool_calls": calls})
        elif text:
            result.append({"role": message["role"], "content": text})
    return result


FASTEST = "openai/gpt-oss-20b"  # about twice as fast as the bigger models on Groq


class GroqLLM:
    def __init__(self, client: httpx.AsyncClient, models: list[str]):
        self.client = client
        self.models = models
        self._ready_at: dict[str, float] = {}

    async def stream(
        self,
        system: str,
        messages: list[dict],
        tools: list[dict],
        effort: str,
        web_search: bool = False,
        background: bool = False,
        fast: bool = False,
        max_tokens: int = 1500,
    ) -> AsyncIterator[str | ToolCall | Source | Usage]:
        # Only some models can search the web.
        models = [m for m in self.models if not web_search or m.startswith("openai/gpt-oss")]
        if background:
            models.reverse()
        elif fast:
            models.sort(key=lambda model: model != FASTEST)
        failed = False  # a model answered with an error, not with a limit
        for round_number in range(MAX_ROUNDS):
            queue = list(models)
            while queue:
                model = queue.pop(0)
                if self._ready_at.get(model, 0) > time.monotonic():
                    continue
                body = {
                    "model": model,
                    "messages": [{"role": "system", "content": system}, *to_openai(messages)],
                    "stream": True,
                    "max_completion_tokens": max_tokens,
                    "reasoning_effort": effort if effort in ("low", "medium") else "high",
                }
                if tools:
                    body["tools"] = [
                        {
                            "type": "function",
                            "function": {
                                "name": t["name"],
                                "description": t["description"],
                                "parameters": compact(t["input_schema"]),
                            },
                        }
                        for t in tools
                    ]
                if web_search:
                    body["tools"] = [*body.get("tools", []), {"type": "browser_search"}]
                    # The list of pages read arrives only with a complete answer.
                    body["stream"] = False
                    # Without this, the model may answer from memory.
                    body["tool_choice"] = "required"
                started = False
                try:
                    async with self.client.stream(
                        "POST", "/chat/completions", json=body
                    ) as response:
                        if response.status_code == 429:
                            wait = _seconds(response.headers.get("retry-after"))
                            self._ready_at[model] = time.monotonic() + wait
                            log.warning("Groq limit reached for %s, %.0f seconds", model, wait)
                            continue
                        if response.status_code == 413:
                            # Too big for the free limit: older turns are left out, and the same
                            # model is asked again. The newest turn always stays.
                            await response.aread()
                            smaller = shorter(messages, response.text)
                            log.warning("Request too large for %s; shorter: %s", model, smaller is not None)
                            if smaller is not None:
                                messages = smaller
                                queue.insert(0, model)
                            else:
                                failed = True
                            continue
                        if response.status_code != 200:
                            await response.aread()
                            if "tool_use_failed" in response.text:
                                log.warning("%s wrote an invalid tool call", model)
                                continue
                            log.error("Groq returned %s: %s", response.status_code, response.text[:300])
                            if response.status_code == 401:
                                raise LLMError(
                                    "Groq did not accept the API key. Check GROQ_API_KEY in backend/.env."
                                )
                            # This model failed, for example busy or the request too big for it:
                            # the next model may work, and this one is left alone for a while.
                            failed = True
                            self._ready_at[model] = time.monotonic() + FAILED_PAUSE
                            continue
                        if web_search:
                            await response.aread()
                            for item in read_search_answer(response.json(), model):
                                yield item
                            return
                        async for item in read_stream(response.aiter_lines(), model):
                            started = True
                            yield item
                        return
                except InvalidToolCall:
                    log.warning("%s wrote an invalid tool call", model)
                    if started:
                        raise
                except httpx.HTTPError as error:
                    log.error("Groq request failed: %s", type(error).__name__)
                    raise LLMError("Could not reach the AI service. Check your internet.") from error
            # Every model is at a limit. Limits per minute end soon, so wait for those.
            now = time.monotonic()
            wait = min((self._ready_at.get(m, now) - now for m in models), default=0)
            if failed or wait > MAX_WAIT or round_number == MAX_ROUNDS - 1:
                break
            await asyncio.sleep(max(wait, 0) + 0.5)
        if failed:
            raise LLMError("The AI service returned an error. Please try again.")
        raise LLMError("The free AI models are busy or at their limit. Try again in a few minutes.")


def compact(schema, properties: bool = False):
    """The tool's schema without what pydantic adds that the model does not need: a "title" on
    every field, and "additionalProperties": false. The free models allow few words per minute.
    The tool's input is checked against the full schema when it runs."""
    if isinstance(schema, dict):
        return {
            key: compact(value, key == "properties") for key, value in schema.items()
            if properties or not (
                (key == "title" and isinstance(value, str)) or (key == "additionalProperties" and value is False)
            )
        }
    if isinstance(schema, list):
        return [compact(value) for value in schema]
    return schema


def shorter(messages: list[dict], error: str) -> list[dict] | None:
    """Leaves out enough old turns for a request that was this much too large, or None."""
    from app.core.context import trim_history

    found = re.search(r"Limit (\d+), Requested (\d+)", error)
    over = int(found[2]) - int(found[1]) if found else 500
    size = sum(len(json.dumps(m["content"], ensure_ascii=False)) for m in messages)
    # About 3.5 characters make one token. A little more is cut, so that one try is enough.
    kept = trim_history(messages, max(0, size - over * 4 - 400))
    return kept if len(kept) < len(messages) else None


def _seconds(value: str | None) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 5.0


@dataclass
class _PartialCall:
    id: str = ""
    name: str = ""
    arguments: list[str] = field(default_factory=list)


async def read_stream(
    lines: AsyncIterator[str], model: str
) -> AsyncIterator[str | ToolCall | Usage]:
    usage = Usage(model)
    partial: dict[int, _PartialCall] = {}
    finish = None
    async for line in lines:
        if not line.startswith("data: ") or line == "data: [DONE]":
            continue
        chunk = json.loads(line[6:])
        if "error" in chunk:
            log.error("Groq stream error: %s", str(chunk["error"])[:300])
            if "tool_use_failed" in str(chunk["error"]):
                raise InvalidToolCall(
                    "The AI service sent an action A1 could not read. Please try again."
                )
            raise LLMError("The AI service stopped part-way. Please try again.")
        for choice in chunk.get("choices", []):
            finish = choice.get("finish_reason") or finish
            delta = choice.get("delta", {})
            if text := delta.get("content"):
                yield text
            for piece in delta.get("tool_calls") or []:
                call = partial.setdefault(piece.get("index", 0), _PartialCall())
                function = piece.get("function") or {}
                call.id = piece.get("id") or call.id
                call.name = function.get("name") or call.name
                call.arguments.append(function.get("arguments") or "")
        if counts := chunk.get("usage"):
            details = counts.get("prompt_tokens_details") or {}
            usage.cached_tokens = details.get("cached_tokens", 0)
            usage.input_tokens = counts["prompt_tokens"] - usage.cached_tokens
            usage.output_tokens = counts["completion_tokens"]
    if finish is None:
        raise LLMError("The AI service stopped part-way. Please try again.")
    if partial and finish == "length":
        # A cut-off tool call could be missing part of its content. Never run it.
        raise LLMError("The AI service stopped part-way. Please try again.")
    for _, call in sorted(partial.items()):
        try:
            arguments = json.loads("".join(call.arguments) or "{}")
        except ValueError:
            arguments = None
        if not isinstance(arguments, dict) or not call.id or not call.name:
            raise InvalidToolCall(
                "The AI service sent an action A1 could not read. Please try again."
            )
        yield ToolCall(call.id, call.name, arguments)
    if finish == "length":
        yield " … (The answer was cut off because it was too long.)"
    yield usage


_CITATION = re.compile(r"\s*【(\d+)†[^】]*】")
_PAGE = re.compile(r"URL: (https?://\S+)\s*\nL\d+: ([^\n]+)")


def read_search_answer(data: dict, model: str) -> list[str | Source | Usage]:
    """Reads an answer made with Groq's web search.

    Groq marks citations as 【2†L4-L7】, where 2 is the position in `executed_tools`.
    Only pages that were really opened become sources. Other markers are removed.
    """
    message = data["choices"][0]["message"]
    pages = {}
    for step in message.get("executed_tools") or []:
        if step.get("name") == "browser.search":
            continue
        if found := _PAGE.search(step.get("output") or ""):
            title = found[2].replace("\\|", "|").strip()
            pages[step.get("index")] = (title[:150], found[1])

    sources: dict[str, Source] = {}

    def number(match: re.Match) -> str:
        page = pages.get(int(match[1]))
        if page is None:
            return ""
        title, url = page
        source = sources.setdefault(url, Source(len(sources) + 1, title, url))
        return f" [{source.number}]"

    text = _CITATION.sub(number, message.get("content") or "").strip()
    text = re.sub(r"( \[\d+\])\1+", r"\1", text)
    if not sources:
        # The model sometimes forgets to cite. List the pages it really opened.
        for title, url in pages.values():
            sources.setdefault(url, Source(len(sources) + 1, title, url))
    counts = data.get("usage") or {}
    cached = (counts.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
    usage = Usage(
        model,
        counts.get("prompt_tokens", 0) - cached,
        cached,
        counts.get("completion_tokens", 0),
    )
    return [*([text] if text else []), *sources.values(), usage]


def create_groq_client(settings: Settings) -> httpx.AsyncClient | None:
    if settings.groq_api_key is None:
        return None
    return httpx.AsyncClient(
        base_url=GROQ_URL,
        headers={"Authorization": f"Bearer {settings.groq_api_key.get_secret_value()}"},
        timeout=httpx.Timeout(60, connect=10),
    )


def create_llm(settings: Settings, client: httpx.AsyncClient | None) -> LLM | None:
    return GroqLLM(client, settings.groq_models) if client else None
