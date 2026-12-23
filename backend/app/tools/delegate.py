"""Lets the Orchestrator give work to a specialist. The runner does the work."""

from pydantic import BaseModel, ConfigDict, Field

from app.tools.base import Tool, ToolContext

DELEGATE = "delegate_to_agent"


class Delegation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent: str = Field(title="Agent", description="The specialist's name.")
    task: str = Field(
        title="Task",
        min_length=1,
        max_length=2000,
        description="A complete task. The specialist cannot see the conversation.",
    )
    photo_of: str = Field(
        default="",
        title="Photo of",
        max_length=120,
        description=(
            "For research about a well-known place, person, animal or thing: its English name, "
            "such as Taj Mahal. A1 then shows its photo. Otherwise leave it empty."
        ),
    )
    nothing_else: bool = Field(
        default=False,
        title="Nothing else to do",
        description=(
            "Voice mode: true if this one answer is all that the user asked for. A1 then says it "
            "at once. False if you must do or add something afterwards."
        ),
    )


async def _handled_by_the_runner(value: BaseModel, context: ToolContext) -> str:
    raise NotImplementedError


DELEGATE_TOOL = Tool(
    name=DELEGATE,
    title="Ask a specialist",
    description="Gives a task to a specialist agent and returns its answer.",
    input_model=Delegation,
    run=_handled_by_the_runner,
)
