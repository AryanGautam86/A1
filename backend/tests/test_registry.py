import pytest
from pydantic import ValidationError

from app.core.registry import AgentConfigError, load_agents, load_tool_risks

EXPECTED = {
    "orchestrator", "maps", "research", "data_insight",
    "productivity", "app_connector", "device_control", "memory",
}


def make_agent(root, folder="demo", name="demo", tools="[demo_tool]", extra=""):
    path = root / folder
    path.mkdir()
    (path / "agent.yaml").write_text(
        f"name: {name}\nversion: 1\ndescription: d\nwhen_to_use: w\n"
        f"model: m\ntools: {tools}\n{extra}"
    )
    (path / "prompt.md").write_text("Prompt")


def test_all_agents_load():
    assert set(load_agents()) == EXPECTED


def test_new_agent_needs_only_a_folder(tmp_path):
    make_agent(tmp_path)
    assert set(load_agents(tmp_path, {"demo_tool": 0})) == {"demo"}


def test_tool_without_risk_level_is_refused(tmp_path):
    make_agent(tmp_path)
    with pytest.raises(AgentConfigError, match="demo_tool"):
        load_agents(tmp_path, {})


def test_wrong_folder_name_is_refused(tmp_path):
    make_agent(tmp_path, name="other")
    with pytest.raises(AgentConfigError):
        load_agents(tmp_path, {"demo_tool": 0})


def test_unknown_setting_is_refused(tmp_path):
    make_agent(tmp_path, extra="enabeld: true\n")
    with pytest.raises(ValidationError):
        load_agents(tmp_path, {"demo_tool": 0})


def test_sensitive_tools_need_screen_approval():
    risks = load_tool_risks()
    for tool in ("gmail_send", "calendar_delete", "start_control_session", "screen_commit_action"):
        assert risks[tool] == 3
