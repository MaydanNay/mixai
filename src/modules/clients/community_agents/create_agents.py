# src/modules/clients/community_agents/create_agents.py

import json
import logging
from agents import function_tool
from src.modules.clients.community_agents.agent_store_sqlite import (
    upsert_agent_config_sync,
    get_agent_config_sync,
)

@function_tool(name_override="create_agent", description_override="Create or update an agent config")
def create_agent(
    agent_id: str,
    business_id: str,
    agent_name: str,
    agent_role: str
) -> str:
    try:
        if not (agent_id and business_id and agent_name and agent_role):
            raise ValueError("agent_id, business_id, agent_name and agent_role are required")
        cfg = {
            "agent_id": str(agent_id),
            "business_id": str(business_id),
            "agent_name": str(agent_name),
            "agent_role": str(agent_role),
        }
        upsert_agent_config_sync(cfg["agent_id"], cfg)
        saved = get_agent_config_sync(cfg["agent_id"], cfg["business_id"]) or {}
        return json.dumps({"ok": True, "agent": saved})
    except Exception as e:
        logging.exception("create_agent failed")
        return json.dumps({"ok": False, "error": str(e)})
