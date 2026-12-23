"""Tools of the Orchestrator."""

from app.agents.device_control.tools import OPEN_TOOLS
from app.memory.tools import FORGET, LIST, REPLACE, SAVE
from app.tools.delegate import DELEGATE_TOOL
from app.tools.photo import SHOW_PHOTO

TOOLS = [DELEGATE_TOOL, SHOW_PHOTO, *OPEN_TOOLS, SAVE, REPLACE, FORGET, LIST]
