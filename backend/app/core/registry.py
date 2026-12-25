"""Finds agents by folder and refuses to load any that are misconfigured."""

from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.tools.base import Tool

# Tools that the AI provider runs itself. They must be read-only (risk 0).
PROVIDER_TOOLS = {"web_search"}

APP_DIR = Path(__file__).resolve().parent.parent
AGENTS_DIR = APP_DIR / "agents"
POLICY_FILE = APP_DIR / "guardrails" / "policy.yaml"


class AgentConfigError(ValueError):
    pass


class AgentConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    version: int = Field(ge=1)
    description: str
    when_to_use: str
    model: str
    effort: Literal["low", "medium", "high", "xhigh", "max"] = "low"
    tools: list[str]
    connections: list[str] = []  # the agent is ready when one of these is connected
    cards: list[str] = []
    max_tool_calls: int = Field(default=12, ge=1)
    enabled: bool = False

    def is_connected(self, connected: set[str]) -> bool:
        return not self.connections or bool(connected.intersection(self.connections))


class Agent(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    config: AgentConfig
    prompt: str
    # Tools that are listed in agent.yaml and already built.
    tools: dict[str, Tool] = {}
    built: bool = True  # False while agent.yaml says enabled: false

    @property
    def web_search(self) -> bool:
        return "web_search" in self.config.tools


def load_agent_tools(name: str, allowed: list[str]) -> dict[str, Tool]:
    """Reads TOOLS from the agent's tools.py, if it has one."""
    module_name = f"app.agents.{name}.tools"
    if find_spec(f"app.agents.{name}") is None or find_spec(module_name) is None:
        return {}
    tools = {tool.name: tool for tool in import_module(module_name).TOOLS}
    extra = sorted(set(tools) - set(allowed))
    if extra:
        raise AgentConfigError(f"{name}: tools.py has tools not listed in agent.yaml: {extra}")
    return tools


def load_tool_risks(policy_file: Path = POLICY_FILE) -> dict[str, int]:
    risks = yaml.safe_load(policy_file.read_text(encoding="utf-8"))["tools"]
    for tool, level in risks.items():
        if type(level) is not int or not 0 <= level <= 4:
            raise AgentConfigError(f"{tool}: risk level must be 0 to 4, got {level!r}")
    return risks


def load_session_tools(policy_file: Path = POLICY_FILE) -> frozenset[str]:
    """Tools that do not wait after reading outside text: inside a control session, and music."""
    policy = yaml.safe_load(policy_file.read_text(encoding="utf-8"))
    return frozenset(policy["session_tools"]) | frozenset(policy.get("music_tools", []))


def load_agents(
    agents_dir: Path = AGENTS_DIR, risks: dict[str, int] | None = None
) -> dict[str, Agent]:
    risks = load_tool_risks() if risks is None else risks
    agents: dict[str, Agent] = {}
    for config_file in sorted(agents_dir.glob("*/agent.yaml")):
        folder = config_file.parent
        config = AgentConfig.model_validate(
            yaml.safe_load(config_file.read_text(encoding="utf-8"))
        )
        if config.name != folder.name:
            raise AgentConfigError(f"{folder.name}: name in agent.yaml is {config.name!r}")
        missing = [tool for tool in config.tools if tool not in risks]
        if missing:
            raise AgentConfigError(f"{config.name}: no risk level in policy.yaml for {missing}")
        for tool in PROVIDER_TOOLS.intersection(config.tools):
            if risks[tool] != 0:
                raise AgentConfigError(f"{config.name}: {tool} must have risk level 0")
        prompt = (folder / "prompt.md").read_text(encoding="utf-8").strip()
        if not prompt:
            raise AgentConfigError(f"{config.name}: prompt.md is empty")
        agents[config.name] = Agent(
            config=config, prompt=prompt, tools=load_agent_tools(config.name, config.tools),
            built=config.enabled,
        )
    return agents
