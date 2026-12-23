"""Adds the tools of outside MCP servers to the App Connector agent.

MCP is a standard way to offer tools to an AI. Only servers and tools listed in
servers.yaml can be used, each with a risk level set by us, not by the server.
Their calls go through the same gateway and approvals as every other tool.
"""

import asyncio
import json
import logging
from pathlib import Path
from typing import Any
from uuid import UUID

import asyncpg
import jsonschema
import yaml
from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from app.config import BACKEND_DIR
from app.core.registry import Agent
from app.tools.base import ConnectError, Tool, ToolContext, ToolError, UnclearResult

log = logging.getLogger("uvicorn.error")
SERVERS_FILE = Path(__file__).with_name("servers.yaml")
TIMEOUT = 25
RETRY_SECONDS = 120


class Server(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    about: str  # shown to the user and to the model
    url: HttpUrl
    token_env: str | None = None  # the name of the line in backend/.env that holds its key
    tools: dict[str, int] = Field(min_length=1)  # tool name and risk level


class ServerProblem(Exception):
    pass


def load_servers(path: Path = SERVERS_FILE) -> dict[str, Server]:
    listed = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    servers = {name: Server.model_validate(entry) for name, entry in listed.items()}
    for name, server in servers.items():
        local = server.url.host in ("localhost", "127.0.0.1")
        if server.url.scheme != "https" and not local:
            raise ValueError(f"{name}: the address must start with https")
        if any(type(risk) is not int or not 0 <= risk <= 3 for risk in server.tools.values()):
            raise ValueError(f"{name}: risk levels must be 0 to 3")
    return servers


class Session:
    """One short connection to a server. Replaced by a stand-in in the tests."""

    def __init__(self, server: Server):
        self.server = server

    async def _use(self, work):
        import httpx2
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client

        headers = {}
        if self.server.token_env:
            key = dotenv_values(BACKEND_DIR / ".env").get(self.server.token_env)
            if not key:
                raise ConnectError(f"Add {self.server.token_env} to backend/.env first.")
            headers["Authorization"] = f"Bearer {key}"
        async with (
            httpx2.AsyncClient(headers=headers, timeout=TIMEOUT) as http,
            streamable_http_client(str(self.server.url), http_client=http) as streams,
            ClientSession(*streams[:2]) as session,
        ):
            await session.initialize()
            return await work(session)

    async def list_tools(self) -> list[dict]:
        async def work(session):
            found = (await session.list_tools()).tools
            return [
                {"name": t.name, "description": t.description or "", "schema": t.input_schema}
                for t in found
            ]

        return await asyncio.wait_for(self._use(work), TIMEOUT)

    async def call(self, name: str, arguments: dict) -> tuple[str, bool]:
        """Returns the text of the result, and whether the server reported a problem."""

        async def work(session):
            result = await session.call_tool(name, arguments)
            texts = [block.text for block in result.content if block.type == "text"]
            return "\n".join(texts), bool(result.is_error)

        return await asyncio.wait_for(self._use(work), TIMEOUT)


def _input_model(schema: dict) -> type[BaseModel]:
    """A model that checks the input against the schema sent by the server."""
    jsonschema.validators.validator_for(schema).check_schema(schema)
    kinds = {name: part.get("type") for name, part in schema.get("properties", {}).items()}

    class McpInput(BaseModel):
        model_config = ConfigDict(extra="allow")

        @model_validator(mode="before")
        @classmethod
        def check(cls, data: Any) -> Any:
            if not isinstance(data, dict):
                raise ValueError("the input must have named fields")
            data = dict(data)
            for key, value in data.items():
                # Text from the Edit form, where a number or a list is typed as text.
                if isinstance(value, str) and kinds.get(key) not in ("string", None):
                    try:
                        data[key] = json.loads(value)
                    except ValueError:
                        pass
            try:
                jsonschema.validate(data, schema)
            except jsonschema.ValidationError as error:
                raise ValueError(error.message[:200]) from error
            return data

        @classmethod
        def model_json_schema(cls, *args, **kwargs) -> dict:
            return {k: v for k, v in schema.items() if k != "$schema"}

    return McpInput


def _tool(server_name: str, server: Server, found: dict, risk: int) -> Tool:
    async def run(value: BaseModel, context: ToolContext) -> str:
        try:
            text, failed = await Session(server).call(found["name"], value.model_dump())
        except ConnectError as error:
            raise ToolError(str(error)) from error
        except Exception as error:
            if risk >= 1:
                raise UnclearResult from error
            raise ToolError(f"{server.title} did not answer. Try again later.") from error
        if failed:
            raise ToolError(f"{server.title} reported a problem: {text[:300]}")
        return text[:4500] or "Done, with no text in the answer."

    return Tool(
        name=f"{server_name}__{found['name']}".replace("-", "_")[:64],
        title=f"{server.title}: {found['name'].replace('_', ' ').replace('-', ' ')}",
        # Long descriptions would use up the small free allowance.
        description=f"[{server.title}] {' '.join(found['description'].split())[:300]}",
        input_model=_input_model(found["schema"]),
        run=run,
        untrusted_output=True,
    )


class McpHub:
    def __init__(
        self, pool: asyncpg.Pool, user_id: UUID, agent: Agent, risks: dict[str, int],
        servers: dict[str, Server],
    ):
        self.pool = pool
        self.user_id = user_id
        self.agent = agent
        self.risks = risks
        self.servers = servers
        self.on: set[str] = set()
        self.tools: dict[str, list[str]] = {}  # names of the loaded tools of each server

    @property
    def connected(self) -> bool:
        return bool(self.tools)

    def titles(self) -> list[str]:
        return [f"{self.servers[n].title} ({self.servers[n].about})" for n in sorted(self.tools)]

    def describe(self) -> list[dict]:
        return [
            {
                "id": name, "title": server.title, "about": server.about,
                "host": server.url.host, "on": name in self.on, "ready": name in self.tools,
            }
            for name, server in self.servers.items()
        ]

    async def run_forever(self) -> None:
        """Loads the servers that are on, and tries again if one does not answer."""
        rows = await self.pool.fetch(
            "SELECT provider FROM connections WHERE user_id = $1 AND provider LIKE 'mcp:%'",
            self.user_id,
        )
        self.on |= {row["provider"][4:] for row in rows} & set(self.servers)
        while True:
            for name in sorted(self.on - set(self.tools)):
                try:
                    await self._load(name)
                except ConnectError as error:
                    log.warning("%s: %s", name, error)
            await asyncio.sleep(RETRY_SECONDS)

    async def _load(self, name: str) -> None:
        server = self.servers[name]
        try:
            found = {t["name"]: t for t in await Session(server).list_tools()}
            tools = [
                _tool(name, server, found[tool], risk)
                for tool, risk in server.tools.items() if tool in found
            ]
        except ConnectError:
            raise
        except Exception as error:
            raise ConnectError(f"{server.title} did not answer. Try again later.") from error
        if not tools:
            raise ConnectError(f"{server.title} no longer offers the tools that A1 knows.")
        if name not in self.on:
            return  # switched off while loading
        for tool, risk in zip(tools, (server.tools[t] for t in server.tools if t in found), strict=True):
            self.agent.tools[tool.name] = tool
            self.risks[tool.name] = risk
        self.tools[name] = [tool.name for tool in tools]

    async def switch(self, name: str, on: bool) -> None:
        server = self.servers.get(name)
        if server is None:
            raise ConnectError("This app is not in the list.")
        if on:
            self.on.add(name)
            try:
                await self._load(name)
            except ConnectError:
                self.on.discard(name)
                raise
            await self.pool.execute(
                "INSERT INTO connections (user_id, provider, account_label) VALUES ($1, $2, $3) "
                "ON CONFLICT DO NOTHING", self.user_id, f"mcp:{name}", server.title,
            )
        else:
            self.on.discard(name)
            for tool in self.tools.pop(name, []):
                self.agent.tools.pop(tool, None)
                self.risks.pop(tool, None)
            await self.pool.execute(
                "DELETE FROM connections WHERE user_id = $1 AND provider = $2",
                self.user_id, f"mcp:{name}",
            )
        await self.pool.execute(
            "INSERT INTO audit_log (user_id, actor, action, target) VALUES ($1, 'user', $2, $3)",
            self.user_id, "connected" if on else "disconnected", name,
        )
