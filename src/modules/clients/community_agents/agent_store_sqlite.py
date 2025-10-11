# src/modules/clients/community_agents/agent_store_sqlite.py

import os
import json
import sqlite3
import threading
from typing import List, Optional, Dict, Any

DB_PATH = os.getenv("AGENT_CONFIGS_SQLITE", "/data/agent_configs.sqlite")
_LOCK = threading.Lock()

def _conn():
    folder = os.path.dirname(DB_PATH)
    if folder and not os.path.exists(folder):
        os.makedirs(folder, exist_ok=True)
    return sqlite3.connect(DB_PATH, check_same_thread=False, isolation_level=None)

def ensure_schema():
    with _LOCK:
        conn = _conn()
        try:
            cur = conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute("""
                CREATE TABLE IF NOT EXISTS agent_configs (
                    agent_id TEXT NOT NULL,
                    business_id TEXT,
                    agent_name TEXT,
                    agent_role TEXT,
                    agent_tools TEXT,
                    is_access_get_shop INTEGER DEFAULT 0,
                    config JSON,
                    PRIMARY KEY(agent_id)
                );
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_agent_business 
                    ON agent_configs(business_id);
            """)
            conn.commit()
        finally:
            conn.close()


def get_agent_config_sync(agent_id: str, business_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    ensure_schema()
    with _LOCK:
        conn = _conn()
        try:
            cur = conn.cursor()
            if business_id:
                cur.execute("""
                    SELECT config 
                    FROM agent_configs 
                    WHERE agent_id = ? AND business_id = ? 
                    LIMIT 1
                """, (str(agent_id), str(business_id)))
            else:
                cur.execute("""
                    SELECT config 
                    FROM agent_configs 
                    WHERE agent_id = ? 
                    LIMIT 1
                """, (str(agent_id),))
            row = cur.fetchone()
            if not row:
                return None
            cfg = row[0]
            if isinstance(cfg, (bytes, bytearray)):
                cfg = cfg.decode("utf-8")
            try:
                return json.loads(cfg)
            except Exception:
                return cfg if isinstance(cfg, dict) else None
        finally:
            conn.close()


def upsert_agent_config_sync(agent_id: str, config: Dict[str, Any]) -> None:
    ensure_schema()
    agent_id_str = str(agent_id)
    config = dict(config)
    config["agent_id"] = agent_id_str
    if "business_id" in config:
        config["business_id"] = str(config.get("business_id"))

    cfg_json = json.dumps(config, ensure_ascii=False)
    business_id = config.get("business_id")
    agent_name = config.get("agent_name")
    agent_role = config.get("agent_role")
    agent_tools = config.get("agent_tools")
    with _LOCK:
        conn = _conn()
        try:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO agent_configs (
                    agent_id, business_id, agent_name, agent_role, agent_tools, config
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (agent_id) 
                DO UPDATE 
                    SET business_id = excluded.business_id,
                        agent_name = excluded.agent_name,
                        agent_role = excluded.agent_role,
                        agent_tools = excluded.agent_tools,
                        config = excluded.config
            """, (str(agent_id), business_id, agent_name, agent_role, 
                json.dumps(agent_tools) if agent_tools is not None else None, cfg_json))
            conn.commit()
        finally:
            conn.close()


def list_agent_configs_sync(business_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """Возвращает список parsed config dict для всех агентов или для конкретного business_id.
    """
    ensure_schema()
    with _LOCK:
        conn = _conn()
        try:
            cur = conn.cursor()
            if business_id:
                cur.execute("""
                    SELECT config 
                    FROM agent_configs
                    WHERE business_id = ?
                    ORDER BY 
                        agent_id
                """, (str(business_id),))
            else:
                cur.execute("""
                    SELECT config 
                    FROM agent_configs
                    ORDER BY 
                        agent_id
                """)
            rows = cur.fetchall()
            out = []
            for row in rows:
                cfg = row[0]
                if isinstance(cfg, (bytes, bytearray)):
                    cfg = cfg.decode("utf-8")
                try:
                    parsed = json.loads(cfg)
                except Exception:
                    parsed = cfg if isinstance(cfg, dict) else None
                if parsed:
                    out.append(parsed)
            return out
        finally:
            conn.close()
