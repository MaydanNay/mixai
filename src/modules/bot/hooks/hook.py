import json
import logging
from typing import Any
from agents import Agent, Tool
from agents import RunContextWrapper
from agents.lifecycle import AgentHooks

from src.modules.bot.AI_Consultant.memory_context import MemoryContext

class MyLifecycleHook(AgentHooks[MemoryContext]):
    async def on_start(
        self,
        context: RunContextWrapper[MemoryContext],
        agent: Agent[MemoryContext],
    ) -> None:
        logging.debug(f"Agent {agent.name} starting with context {context.context}")

    async def on_end(
        self,
        context: RunContextWrapper[MemoryContext],
        agent: Agent[MemoryContext],
        output: Any,
    ) -> None:
        logging.debug(f"Agent {agent.name} finished with output: {output}")

    async def on_handoff(
        self,
        context: RunContextWrapper[MemoryContext],
        agent: Agent[MemoryContext],
        source: Agent[MemoryContext],
    ) -> None:
        logging.debug(f"Handoff to {agent.name} from {source.name}")

    async def on_tool_start(
        self,
        context: RunContextWrapper[MemoryContext],
        agent: Agent[MemoryContext],
        tool: Tool,
    ) -> None:
        logging.info(f"Tool {tool.name} is about to run")

    async def on_tool_end(
        self,
        context: RunContextWrapper[MemoryContext],
        agent: Agent[MemoryContext],
        tool: Tool,
        result: str,
    ) -> None:
        logging.info(f"Tool {tool.name} finished with result: {json.dumps(result, indent=4, ensure_ascii=False, default=str)}")