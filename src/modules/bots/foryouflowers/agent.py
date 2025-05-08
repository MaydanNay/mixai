        # # Главный агент - AI-консультант
        # self.AIconsultant = Agent(
        #     name=f"AI-консультант {agent_name}",
        #     instructions=INSTRUCTION,
        #     model="gpt-4o-mini",
        #     mcp_servers=[self.mcp_memory],
        #     tools=[
        #         self.product_agent.as_tool(
        #             tool_name="product_agent", 
        #             tool_description="""
        #                 Предоставляет список букетов на витрине, состав букетов, возможность сборки букетов на заказ и ассортимент дополнительных товаров (игрушки, сладости).
        #             """)
        #            ],
        #     handoffs=[self.order_agent],
        # )


import re
import json
import logging
from agents import Agent, Runner

from src.database.db_connection import db_conn
from src.modules.bots.foryouflowers.subagents import OpenAIAgents

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AI_consultant(OpenAIAgents):
    SUPPORTED_CONTENT_TYPES = ["text", "text/plain"]

    def _extract_item_ids(self, message, item_type: str) -> list:
            """Извлекает идентификаторы или названия товаров из ответа агента.
            """
            if isinstance(message, dict) and "content" in message:
                text = message["content"]
            else:
                text = str(message)
            
            if item_type == "bouquets":
                pattern = r"Букет (.+?) - \d+ ₸"
            elif item_type == "toys":
                pattern = r"Игрушк[аи]: (.+?) - \d+ ₸"
            elif item_type == "sweets":
                pattern = r"Сладост[ьи]: (.+?) - \d+ ₸"
            else:
                return []
            
            items = re.findall(pattern, text, re.DOTALL)
            if not items:
                logger.debug(f"Не удалось извлечь {item_type} из сообщения: {text}")
            return [item.strip() for item in items if item.strip()]

    async def initialize(self):
        # Извлекаем данные агента из БД
        config = await db_conn.execute_query("""
            SELECT * FROM bots.agent_configs WHERE agent_id = $1
        """, params=(self.agent_id,),
        )
        if not config:
            raise ValueError(f"Агент с ID {self.agent_id} не найден")
        self.cfg = config[0]

        # Загружаем субагентов
        self.subagents = []
        subagents_list = self.cfg.get("agent_subagents") or []
        for sub in subagents_list:
            sub_cfg = await db_conn.execute_query("""
                SELECT * FROM bots.subagent_configs WHERE subagent_id = $1
            """, params=(sub["subagent_id"],), fetch=True)

            if sub_cfg:
                self.subagents.append(
                    Agent(
                        name=sub_cfg[0]["subagent_name"],
                        instructions=sub_cfg[0]["subagent_instructions"],
                        model="gpt-4o-mini",
                        tools=sub_cfg[0]["subagent_tools"],
                        mcp_servers=[]
                    )
                )
            else:
                logger.warning(f"Субагент с ID {sub['subagent_id']} не найден")
        return self.cfg, self.subagents
    
    def __init__(self, 
            agent_id: str = None, 
            access_token: str = None, 
            customer_id: str = None, 
            crm: str = None, 
            channel: str = None, 
            customer_name: str = None, 
        ):
        super().__init__(access_token=access_token, agent_id=agent_id, customer_id=customer_id)
        self.crm = crm
        self.channel = channel
        self.customer_name = customer_name
    
    async def setup(self):
        cfg, subagents = await self.initialize()

        # Главный агент - AI-консультант
        self.AIconsultant = Agent(
            name=f"AI-консультант {cfg['agent_name']}",
            instructions=cfg['agent_instructions'] or [],
            model="gpt-4o-mini",
            mcp_servers=[self.mcp_memory],
            tools=[t for t in cfg['agent_tools']] or [],
            handoffs=subagents,
        )
        logger.info(f"AIconsultant: {json.dumps(self.AIconsultant, indent=4, ensure_ascii=False)}")
        return self.AIconsultant

    async def invoke(self, user_message: str, session_id: str) -> str:
        """Вызов агента AI-консультанта для общения с другими агентами по A2A
        """
        logger.info(f"[Consultant.invoke] START session={session_id!r}, user_message={user_message!r}")
        if not hasattr(self, 'AIconsultant'):
            raise RuntimeError("Агент не инициализирован. Вызовите await setup().")

        # Загрузка памяти
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
        )

        # Построение истории
        if not tool_result.content:
            history = []
            logger.warning("[Consultant.invoke] no content in memory tool_result, starting fresh")
        else:
            raw = tool_result.content[0].text or ""
            if not raw.strip():
                history = []
                logger.info("[Consultant.invoke] memory empty, starting fresh")
            else:
                try:
                    history = json.loads(raw)
                except json.JSONDecodeError:
                    logger.warning(f"[Consultant.invoke] failed to parse memory JSON: {raw!r}, resetting history")
                    history = []

        messages = []
        for record in history:
            customer_msg = json.loads(record.get("customer_message")) if isinstance(record.get("customer_message"), str) else record.get("customer_message")
            assistant_msg = json.loads(record.get("assistant_response")) if isinstance(record.get("assistant_response"), str) else record.get("assistant_response")
            messages.extend([customer_msg, assistant_msg])

        # Собираем входящие сообщения
        input_messages = messages + [{"role": "user", "content": user_message}]
        if len(input_messages) > 30:
            input_messages = input_messages[-30:]

        # Запускаем Runner
        try:
            result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)
        except Exception as e:
            logger.exception(f"[Consultant.invoke] Runner.run failed")
            raise

        # Сохранение истории
        await self.mcp_memory.call_tool(
            "save_memory", {
                "session_id": session_id,
                "customer_id": self.customer_id,
                "user_message": user_message,
                "assistant_message": result.final_output,
            }
        )
        logger.info(f"[Consultant.invoke] memory saved")

        return result.final_output
    

    async def invoke_for_user(self, user_message: str, session_id: str) -> str:
            """Вызов агента AI-консультанта для общения с пользователем 
            с учетом истории предложенных товаров.
            """
            if not hasattr(self, 'AIconsultant'):
                raise RuntimeError("Агент не инициализирован. Вызовите await setup().")
            
            tool_result = await self.mcp_memory.call_tool(
                "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
            )
            if not tool_result.content:
                history = []
                proposed_items = {"bouquets": [], "toys": [], "sweets": []}
            else:
                raw = tool_result.content[0].text or ""
                if not raw.strip():
                    history = []
                    proposed_items = {"bouquets": [], "toys": [], "sweets": []}
                else:
                    try:
                        memory_data = json.loads(raw)
                        history = []
                        proposed_items = {"bouquets": [], "toys": [], "sweets": []}
                        for record in memory_data:
                            customer_msg = json.loads(record.get("customer_message")) if isinstance(record.get("customer_message"), str) else record.get("customer_message")
                            assistant_msg = json.loads(record.get("assistant_response")) if isinstance(record.get("assistant_response"), str) else record.get("assistant_response")
                            history.extend([customer_msg, assistant_msg])
                            if "букет" in str(assistant_msg).lower():
                                proposed_items["bouquets"].extend(self._extract_item_ids(assistant_msg, "bouquets"))
                            if "игруш" in str(assistant_msg).lower():
                                proposed_items["toys"].extend(self._extract_item_ids(assistant_msg, "toys"))
                            if "сладост" in str(assistant_msg).lower():
                                proposed_items["sweets"].extend(self._extract_item_ids(assistant_msg, "sweets"))
                    except json.JSONDecodeError:
                        history = []
                        proposed_items = {"bouquets": [], "toys": [], "sweets": []}

            # Собираем входящие сообщения
            messages = history + [{"role": "user", "content": user_message}]
            if len(messages) > 100:
                messages = messages[-100:]

            # Передаем историю предложенных товаров в контекст
            context = {
                "memory": self.mcp_memory,
                "proposed_items": {
                    "bouquets": list(set(proposed_items["bouquets"])),
                    "toys": list(set(proposed_items["toys"])),
                    "sweets": list(set(proposed_items["sweets"]))
                }
            }

            # Запускаем Runner
            try:
                result = await Runner.run(self.AIconsultant, input=messages, context=context)
            except Exception as e:
                logger.exception(f"[Consultant.invoke] Runner.run failed")
                raise

            # Сохраняем историю диалога
            await self.mcp_memory.call_tool(
                "save_memory", {
                    "session_id": session_id,
                    "agent_service": self.channel,
                    "customer_id": self.customer_id,
                    "customer_name": self.customer_name,
                    "user_message": user_message,
                    "assistant_message": result.final_output
                }
            )
            return result.final_output
    




    # async def invoke_for_user(self, user_message: str, session_id: str) -> str:
    #     """Вызов агента AI-консультанта для общения с пользователем.
    #     """
    #     # Загружаем историю диалога из MCP-памяти
    #     tool_result = await self.mcp_memory.call_tool(
    #         "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
    #     )
    #     logger.info(tool_result)
    #     # Преобразуем в список
    #     history = json.loads(tool_result.content[0].text)
    #     messages = []
    #     for record in history:
    #         customer_msg = json.loads(record.get("customer_message")) if isinstance(record.get("customer_message"), str) else record.get("customer_message")
    #         assistant_msg = json.loads(record.get("assistant_response")) if isinstance(record.get("assistant_response"), str) else record.get("assistant_response")
    #         messages.extend([customer_msg, assistant_msg])

    #     logging.info(messages)

    #     # Добавляем историю диалога и новое сообщение пользователя
    #     input_messages = messages + [{"role": "user", "content": user_message}]
    #     if len(input_messages) > 30:
    #         input_messages = input_messages[-30:]

    #     # Запускаем агента с заданными входными данными
    #     result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)

    #     # Сохраняем историю диалога
    #     await self.mcp_memory.call_tool(
    #         "save_memory", {
    #             "session_id": session_id,
    #             "agent_service": self.channel,
    #             "customer_id": self.customer_id,
    #             "customer_name": self.customer_name,
    #             "user_message": user_message, 
    #             "assistant_message": result.final_output
    #         }
    #     )
    #     return result.final_output