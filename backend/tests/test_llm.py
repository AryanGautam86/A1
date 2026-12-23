import asyncio
import json

import httpx
import pytest

from app.core.llm import GroqLLM, LLMError, ToolCall, Usage, read_stream, to_openai


def collect(chunks):
    async def lines():
        for chunk in chunks:
            yield "data: " + json.dumps(chunk)

    async def go():
        return [item async for item in read_stream(lines(), "m")]

    return asyncio.run(go())


def piece(delta, finish=None):
    return {"choices": [{"delta": delta, "finish_reason": finish}]}


def call_piece(arguments, **extra):
    return piece({"tool_calls": [{"index": 0, "function": {"arguments": arguments}, **extra}]})


def test_joins_the_pieces_of_a_tool_call():
    first = piece(
        {"tool_calls": [{"index": 0, "id": "c1", "function": {"name": "t", "arguments": '{"a"'}}]}
    )
    items = collect([first, call_piece(": 1}"), piece({}, "tool_calls")])
    assert items == [ToolCall("c1", "t", {"a": 1}), Usage("m")]


@pytest.mark.parametrize(("arguments", "finish"), [('{"a": 1}', "length"), ('{"a"', "tool_calls")])
def test_a_cut_off_tool_call_never_runs(arguments, finish):
    first = piece(
        {"tool_calls": [{"index": 0, "id": "c", "function": {"name": "t", "arguments": arguments}}]}
    )
    with pytest.raises(LLMError):
        collect([first, piece({}, finish)])


def test_a_cut_connection_is_an_error():
    with pytest.raises(LLMError):
        collect([piece({"content": "half"})])


def test_converts_tool_messages():
    messages = [
        {
            "role": "assistant",
            "content": [{"type": "tool_use", "id": "c1", "name": "t", "input": {"a": 1}}],
        },
        {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": "c1", "content": "ok", "is_error": False}
            ],
        },
    ]
    converted = to_openai(messages)
    assert converted[0]["tool_calls"][0]["function"] == {"name": "t", "arguments": '{"a": 1}'}
    assert converted[1] == {"role": "tool", "tool_call_id": "c1", "content": "ok"}


def test_moves_to_next_model_at_the_limit():
    good = (
        'data: {"choices":[{"delta":{"content":"ok"},"finish_reason":"stop"}]}\n\n'
        'data: {"choices":[],"usage":{"prompt_tokens":5,"completion_tokens":2}}\n\n'
        "data: [DONE]\n\n"
    )

    def handler(request):
        limited = b'"first"' in request.content
        if limited:
            return httpx.Response(429, headers={"retry-after": "900"})
        return httpx.Response(200, text=good)

    async def go(models):
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport, base_url="http://x") as http:
            return [i async for i in GroqLLM(http, models).stream("s", [], [], "low")]

    assert asyncio.run(go(["first", "second"])) == ["ok", Usage("second", 5, 0, 2)]
    with pytest.raises(LLMError, match="limit"):
        asyncio.run(go(["first"]))


def test_waits_for_a_short_limit_and_does_not_ask_a_limited_model_again():
    asked = []

    def handler(request):
        model = json.loads(request.content)["model"]
        asked.append(model)
        if model == "daily":
            return httpx.Response(429, headers={"retry-after": "900"})
        if asked.count("minute") == 1:
            return httpx.Response(429, headers={"retry-after": "0.1"})
        chunk = json.dumps(piece({"content": "ok"}, "stop"))
        return httpx.Response(200, text=f"data: {chunk}\n\ndata: [DONE]\n\n")

    async def go():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport, base_url="http://x") as http:
            llm = GroqLLM(http, ["daily", "minute"])
            return [i async for i in llm.stream("s", [], [], "low")]

    assert asyncio.run(go())[0] == "ok"
    assert asked == ["daily", "minute", "minute"]


def test_an_invalid_tool_call_moves_to_the_next_model():
    bad = json.dumps({"error": {"code": "tool_use_failed", "message": "x"}})
    good = json.dumps(piece({"content": "ok"}, "stop"))

    def handler(request):
        chunk = bad if b'"first"' in request.content else good
        return httpx.Response(200, text=f"data: {chunk}\n\ndata: [DONE]\n\n")

    async def go():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport, base_url="http://x") as http:
            return [i async for i in GroqLLM(http, ["first", "second"]).stream("s", [], [], "low")]

    assert asyncio.run(go()) == ["ok", Usage("second")]
