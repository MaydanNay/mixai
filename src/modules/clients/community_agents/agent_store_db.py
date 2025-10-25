# src/modules/clients/community_agents/agent_store_db.py

import json
import logging
from typing import Any, Dict, List, Optional

from src.database.db_connection import db_conn


async def upsert_agent_config(agent_id: str, config: Dict[str, Any]) -> None:
    """Вставляет или обновляет запись. config — произвольная dict (будет сохранена в JSONB).
    Ожидает что config уже содержит agent_id (если нет, присвоит).
    """
    agent_id_str = str(agent_id)
    cfg = dict(config)
    cfg["agent_id"] = agent_id_str
    business_id = cfg.get("business_id")
    agent_name = cfg.get("agent_name")
    agent_role = cfg.get("agent_role")
    agent_tools = cfg.get("agent_tools")
    cfg_json = json.dumps(cfg, ensure_ascii=False)

    await db_conn.execute_query("""
        INSERT INTO agents.community_agents (
            agent_id, business_id, agent_name, agent_role, agent_tools, config
        ) VALUES ($1, $2, $3, $4, $5::jsonb, $6::jsonb)
        ON CONFLICT (agent_id) 
        DO UPDATE 
            SET business_id = excluded.business_id,
                agent_name = excluded.agent_name,
                agent_role = excluded.agent_role,
                agent_tools = excluded.agent_tools,
                config = excluded.config,
                updated_at = now();
    """, params = (agent_id_str, business_id, agent_name, agent_role,
        json.dumps(agent_tools, ensure_ascii=False) if agent_tools is not None else None, cfg_json
    ), fetch=False)


async def get_agent_config(agent_id: str) -> Optional[Dict[str, Any]]:
    """Возвращает parsed config (dict) или None."""
    try:
        rows = await db_conn.execute_query("""
            SELECT config 
            FROM agents.community_agents 
            WHERE agent_id = $1 
            LIMIT 1;
        """, params=(str(agent_id),), fetch=True)
        if not rows:
            return None
        
        rec = rows[0]
        cfg = rec.get("config") if hasattr(rec, "get") else rec["config"]
        if isinstance(cfg, (dict, list)):
            return cfg
        # logging.info(f"[get_agent_config] agent_id={agent_id}: {cfg}")
        
        try:
            return json.loads(cfg)
        except Exception:
            return None
    except Exception as e:
        logging.exception("get_agent_config failed: %s", e)
        raise


async def list_agent_configs() -> List[Dict[str, Any]]:
    """Возвращает список parsed config dict для всех агентов."""
    try:
        rows = await db_conn.execute_query("""
            SELECT config
            FROM agents.community_agents 
            ORDER BY created_at DESC;
        """, params=None, fetch=True)
        out = []
        for rec in rows:
            cfg = rec.get("config") if hasattr(rec, "get") else rec["config"]
            if isinstance(cfg, (dict, list)):
                out.append(cfg)
            else:
                try:
                    parsed = json.loads(cfg)
                    if parsed:
                        out.append(parsed)
                except Exception:
                    continue
        return out
    except Exception as e:
        logging.exception("list_agent_configs failed: %s", e)
        raise


async def delete_agent_config(agent_id: str) -> None:
    """Физически удалить запись агента из таблицы agents.community_agents."""
    try:
        await db_conn.execute_query("""
            DELETE FROM agents.community_agents
            WHERE agent_id = $1;
        """, params=(str(agent_id),), fetch=False)
    except Exception as e:
        logging.exception("delete_agent_config failed: %s", e)
        raise
