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


@pytest.mark.parametrize("status", [413, 500, 503])
def test_an_error_from_one_model_moves_to_the_next_model(status):
    good = json.dumps(piece({"content": "ok"}, "stop"))

    def handler(request):
        if b'"first"' in request.content:
            return httpx.Response(status, text='{"error": {"message": "x"}}')
        return httpx.Response(200, text=f"data: {good}\n\ndata: [DONE]\n\n")

    async def go(models):
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport, base_url="http://x") as http:
            return [i async for i in GroqLLM(http, models).stream("s", [], [], "low")]

    assert asyncio.run(go(["first", "second"])) == ["ok", Usage("second")]
    with pytest.raises(LLMError, match="returned an error"):
        asyncio.run(go(["first"]))


def test_a_wrong_key_is_said_at_once():
    def handler(request):
        return httpx.Response(401, text="no")

    async def go():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport, base_url="http://x") as http:
            return [i async for i in GroqLLM(http, ["first", "second"]).stream("s", [], [], "low")]

    with pytest.raises(LLMError, match="GROQ_API_KEY"):
        asyncio.run(go())


def test_a_request_too_large_leaves_out_old_turns_and_asks_again():
    good = json.dumps(piece({"content": "ok"}, "stop"))
    sent = []
    old = [
        {"role": "user", "content": [{"type": "text", "text": "old question " + "x" * 3000}]},
        {"role": "assistant", "content": [{"type": "text", "text": "old answer " + "y" * 3000}]},
    ]
    new = [{"role": "user", "content": [{"type": "text", "text": "pause the song"}]}]

    def handler(request):
        body = request.content.decode()
        sent.append((json.loads(body)["model"], "old question" in body))
        if "old question" in body:
            return httpx.Response(413, text='{"error": {"message": "Request too large: Limit 7000, Requested 7327"}}')
        return httpx.Response(200, text=f"data: {good}\n\ndata: [DONE]\n\n")

    async def go():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport, base_url="http://x") as http:
            return [i async for i in GroqLLM(http, ["first", "second"]).stream("s", old + new, [], "low")]

    assert asyncio.run(go()) == ["ok", Usage("first")]
    assert sent == [("first", True), ("first", False)]  # the same model, without the old turn


def test_tool_schemas_are_sent_without_titles():
    from app.core.llm import compact

    schema = {"title": "Play", "type": "object", "properties": {
        "title": {"title": "Title", "type": "string"}, "what": {"title": "What", "type": "string"}}}
    assert compact(schema) == {"type": "object", "properties": {"title": {"type": "string"}, "what": {"type": "string"}}}
