"""Switches specialists on and off, and shows today's use of the AI service."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.api.security import require_allowed_origin
from app.core.runner import Runner

router = APIRouter(dependencies=[Depends(require_allowed_origin)])
ALWAYS_ON = ("orchestrator", "memory")


def get_runner(request: Request) -> Runner:
    if request.state.home.runner is None:
        raise HTTPException(503, "A1 is not ready. Check backend/.env.")
    return request.state.home.runner


MyRunner = Annotated[Runner, Depends(get_runner)]


class Switch(BaseModel):
    on: bool


@router.put("/agents/{name}", status_code=204)
async def switch_agent(name: str, body: Switch, runner: MyRunner) -> None:
    agent = runner.agents.get(name)
    if agent is None or not agent.built or name in ALWAYS_ON:
        raise HTTPException(400, "This agent cannot be switched.")
    await runner.usage.switch(name, body.on)
    agent.config.enabled = body.on
    if name == "device_control" and not body.on and runner.laptop:
        await runner.laptop.stop("the agent was switched off")


@router.get("/usage")
async def usage(runner: MyRunner) -> dict:
    today = await runner.usage.today()
    return {
        "calls": today.calls, "tokens": today.tokens, "usd": round(today.usd, 4),
        "max_calls": runner.usage.max_calls, "max_usd": runner.usage.max_usd,
    }
