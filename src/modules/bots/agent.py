import json
import logging
from agents import Agent, Runner

from src.modules.connections.pasiflora.cache.db_cache import join_images
from src.database.db_connection import db_conn
from src.modules.bots.foryouflowers.subagents import OpenAIAgents

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AI_consultant(OpenAIAgents):
    SUPPORTED_CONTENT_TYPES = ["text", "text/plain"]

    async def initialize(self):
        logger.info(f"Попытка найти agent_id={self.agent_id} в bots.agent_configs")

        # Извлекаем данные агента из БД
        config = await db_conn.execute_query("""
            SELECT * FROM bots.agent_configs WHERE agent_id = $1
        """, params=(self.agent_id,),)
        if not config:
            logger.error(f"Агент с ID {self.agent_id} не найден в bots.agent_configs")
            raise ValueError(f"Агент с ID {self.agent_id} не найден")
        self.cfg = config[0]

        # # Загружаем субагентов
        # self.subagents = []
        # subagents_list = self.cfg.get("agent_subagents") or []
        # for sub in subagents_list:
        #     sub_cfg = await db_conn.execute_query("""
        #         SELECT * FROM bots.subagent_configs WHERE subagent_id = $1
        #     """, params=(sub["subagent_id"],), fetch=True)
        #     if sub_cfg:
        #         self.subagents.append(
        #             Agent(
        #                 name=sub_cfg[0]["subagent_name"],
        #                 instructions=sub_cfg[0]["subagent_instructions"],
        #                 model="gpt-4o-mini",
        #                 tools=sub_cfg[0]["subagent_tools"],
        #                 mcp_servers=[]
        #             )
        #         )
        #     else:
        #         logger.warning(f"Субагент с ID {sub['subagent_id']} не найден")
        # return self.cfg, self.subagents

        return self.cfg
    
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
        self._initialized = False
        
    async def agents_setup(self):
        cfg = await self.initialize()

        products_list = []
        row = await db_conn.execute_query("""
            SELECT business_products
            FROM managers_and_businesses.businesses
            WHERE agent_id = $1
        """, (self.agent_id,))
        if row and row[0].get("business_products") is not None:
            raw = row[0]["business_products"]
            if isinstance(raw, str):
                try:
                    products_list = json.loads(raw)
                except json.JSONDecodeError:
                    products_list = []
            elif isinstance(raw, list):
                products_list = raw
            else:
                products_list = []

        logging.info(f"[products_list] {products_list}")

        # Форматируем для передачи в промт
        formatted_products = {}
        for prod in products_list:
            title = prod.get("name", "Без названия")
            formatted_products[title] = {
                "id": prod.get("id"),
                "name": title,
                "Количество": prod.get("quantity", 0),
                "Стоимость": prod.get("price", 0.0),
                "Изображение": join_images([prod.get("image_url")]) if prod.get("image_url") else "Фотография отсутствует",
                "Описание": prod.get("description", "").strip() or "Описание отсутствует"
            }

        # Превращаем в строку JSON (чтобы всё корректно вложилось в f-строку и сохранились кириллица и отступы)
        products_list_str = json.dumps(formatted_products, ensure_ascii=False, indent=4)

        agent_name = cfg['agent_name']
        agent_style = cfg['agent_style']
        agent_inst = f"""
            Ты AI-консультант, тебя зовут {agent_name}
            Ты должен придерживаться стилю общения: {agent_style} 
            {cfg['agent_instructions']}

            Товары / услуга бизнеса:
                {products_list_str}
        """

        # Главный агент - AI-консультант
        self.AIconsultant = Agent(
            name = f"AI-консультант {agent_name}",
            instructions = agent_inst or [],
            model = "gpt-4o-mini",
            mcp_servers = [self.mcp_memory],
            # tools=[t for t in cfg['agent_tools'] or []],
        )
        return self.AIconsultant

    async def invoke(self, user_message: str, session_id: str) -> str:
        """Вызов агента AI-консультанта для общения с другими агентами по A2A
        """
        if not self._initialized:
            await self.agents_setup()

        # Загрузка памяти
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"session_id": session_id, "customer_id": self.customer_id})

        # Построение истории
        if not tool_result.content:
            history = []
            logger.warning("[Consultant.invoke] no content in memory tool_result, starting fresh")
        else:
            raw = tool_result.content[0].text or ""
            if not raw.strip():
                history = []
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
        if len(input_messages) > 50:
            input_messages = input_messages[-50:]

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
        return result.final_output
    
    async def invoke_for_user(self, user_message: str, session_id: str) -> str:
        """Вызов агента AI-консультанта для общения с пользователем.
        """
        if not self._initialized:
            self.AIconsultant = await self.agents_setup()
            self._initialized = True

        # Загружаем историю диалога из MCP-памяти
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
        )
        
        # Преобразуем в список
        history = json.loads(tool_result.content[0].text)
        messages = []
        for record in history:
            customer_msg = json.loads(record.get("customer_message")) if isinstance(record.get("customer_message"), str) else record.get("customer_message")
            assistant_msg = json.loads(record.get("assistant_response")) if isinstance(record.get("assistant_response"), str) else record.get("assistant_response")
            messages.extend([customer_msg, assistant_msg])

        # Добавляем историю диалога и новое сообщение пользователя
        input_messages = messages + [{"role": "user", "content": user_message}]
        if len(input_messages) > 200:
            input_messages = input_messages[-200:]

        # Запускаем агента с заданными входными данными
        result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)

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