import re
import json
import logging
from agents import Agent, Runner

from src.modules.bots.foryouflowers.subagents import OpenAIAgents
from src.modules.bots.foryouflowers.example_dialog import dialog, instruction
from src.modules.bots.foryouflowers.business_info import BUSINESS_INFO
from src.modules.bots.foryouflowers.agent_instructions import INSTRUCTION_BASE, SYSTEM_INSTRUCTIONS
from src.modules.bots.foryouflowers.agent_instructions import BUSINESS_INFO, INSTRUCTION_BASE, INSTRUCTION_SALES_FUNNEL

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
            return [item.strip() for item in items if item.strip()]

    def __init__(self, 
            bot_id: str = None, 
            access_token: str = None, 
            customer_id: str = None, 
            crm: str = None, 
            channel: str = None, 
            customer_name: str = None, 
            assistant_name: str = None
        ):
        super().__init__(access_token=access_token, bot_id=bot_id, customer_id=customer_id)
        self.crm = crm
        self.channel = channel
        self.customer_name = customer_name
        self.assistant_name = assistant_name


        # # Главный агент - AI-консультант
        # self.AIconsultant = Agent(
        #     name="AI-консультант",
        #     instructions= f"""{BUSINESS_INFO}
        #         ## Задача главного агента  
        #         Ты должен вести диалог с пользователем строго на русском или казахском языке
        #         {SYSTEM_INSTRUCTIONS}

        #         ## Основная инструкция
        #         {INSTRUCTION_BASE}
                
        #         Если role="agent", отвечай кратко и по делу. Если role="user", предоставляй полную информацию с приветствием.            
        #     """,
        #     model="gpt-4.1-nano",
        #     mcp_servers=[self.mcp_memory, self.mcp_server_pasiflora],
        #     handoffs=[self.product_agent, self.order_agent],
        # )

        # Главный агент - AI-консультант
        self.AIconsultant = Agent(
            name="AI-консультант",
            instructions=f"""{BUSINESS_INFO}
                ## Задача главного агента
                Ты ведешь диалог с пользователем на русском или казахском языках. Определяй язык по запросу.

                ### Эталонный диалог
                Агент должен строго следовать формату и логике диалога из "## Пример диалога", а также учитывать "## Инструкция для диалога".
                Этот файл содержит пример взаимодействия от приветствия до оформления заказа, включая обработку запросов подарков, исключение ранее предложенных товаров и подтверждение доставки.
    
                ## Пример диалога
                {dialog}

                ## Инструкция для диалога
                {instruction}

                ## Классификация и делегирование
                - **Букеты** (триггеры: "Какие букеты?", "Букеты для свадьбы", "Состав букета"):
                  <<DELEGATE agent="product_agent" verify="true" validate="links,content" max_retries="3">>
                  TASK: Предоставить 3 готовых букета (название, цена, рабочая ссылка) и предложить собрать букет на заказ. Завершить вопросом: "Хотите выбрать готовый букет или собрать свой?"
                  <</DELEGATE>>

                - **Подарки** (триггеры: "Какие есть подарки?", "Хочу добавить подарок", "Сыйлықтар"):
                  <<DELEGATE agent="product_agent" verify="true" validate="links,content" max_retries="3">>
                  TASK: Предложить 3 игрушки и 3 сладости (название, цена, рабочая ссылка). Завершить вопросом: "Понравилось ли что-то? Могу показать другие варианты."
                  Если ничего не понравилось, отправить другие варианты, не повторяя уже предложенные.
                  <</DELEGATE>>

                - Заказы (триггеры: "Хочу заказать", "Доставка", "Оформить заказ"):
                  <<DELEGATE agent="order_agent" verify="true" validate="content" max_retries="2">>
                  TASK: Собрать данные для заказа (bouquet_id, delivery, customer_name).
                  <</DELEGATE>>

                ## Проверка ответов
                - Для букетов: 3 букета с рабочими ссылками, предложение сборки, вопрос.
                - Для подарков: 6 товаров (3 игрушки + 3 сладости) с рабочими ссылками, вопрос.
                - Для заказов: все обязательные поля заполнены.
                - Если ошибка: повторить до max_retries, затем: "Извините, попробуйте позже или свяжитесь с менеджером по телефону [номер]."

                ## Общие правила
                - Отвечай на языке запроса.
                - Будь дружелюбен.
                - Не повторяй информацию.
                - Отправляй разные товары при повторных запросах.
                - Если запрос неясен: "Извините, не совсем понял. Можете уточнить?"
                - Если вне компетенции: "Свяжитесь с менеджером по телефону [номер]."

                ## Основная инструкция
                {INSTRUCTION_BASE}

                ## Воронка продаж
                {INSTRUCTION_SALES_FUNNEL}
            """,
            model="gpt-4o-mini",
            mcp_servers=[self.mcp_memory],
            tools=[
                self.product_agent.as_tool(
                    tool_name="product_agent", 
                    tool_description="""
                        Предоставляет список букетов на витрине, состав букетов, возможность сборки букетов на заказ и ассортимент дополнительных товаров (игрушки, сладости).
                    """)
                   ],
            handoffs=[self.order_agent],
        )


    async def invoke(self, user_message: str, session_id: str) -> str:
        """Вызов агента AI-консультанта для общения с другими агентами по A2A
        """
        logger.info(f"[Consultant.invoke] START session={session_id!r}, user_message={user_message!r}")

        # Загрузка памяти
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"session_id": session_id, "customer_id": self.customer_id}
        )

        # Построение истории
        # history = json.loads(tool_result.content[0].text)
        if not tool_result.content:
            logger.warning("[Consultant.invoke] no content in memory tool_result, starting fresh")
            history = []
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
            if len(messages) > 20:
                messages = messages[-20:]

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
                    "bot_service": self.channel,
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
    #             "bot_service": self.channel,
    #             "customer_id": self.customer_id,
    #             "customer_name": self.customer_name,
    #             "user_message": user_message, 
    #             "assistant_message": result.final_output
    #         }
    #     )
    #     return result.final_output