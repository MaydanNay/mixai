import json
import logging
from agents import Agent, Runner

from src.modules.connections.pasiflora.cache.db_cache import join_images
from src.database.db_connection import db_conn
from src.modules.bots.foryouflowers.subagents import OpenAIAgents

class AI_consultant(OpenAIAgents):
    SUPPORTED_CONTENT_TYPES = ["text", "text/plain"]

    async def initialize(self):
        # Извлекаем данные агента из БД
        config = await db_conn.execute_query("""
            SELECT * FROM bots.agent_configs WHERE agent_id = $1
        """, params=(self.agent_id,),)
        if not config:
            logging.error(f"Агент с ID {self.agent_id} не найден в bots.agent_configs")
            raise ValueError(f"Агент с ID {self.agent_id} не найден")
        self.cfg = config[0]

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
        self.agent_id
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

        # logging.info(f"[products_list] {products_list}")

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
        
            **Твоя задача:**
            - Анализировать запросы клиентов, определять язык (русский/казахский) и тему (продукция, заказ, общие вопросы).
            - Следить за контекстом беседы, избегая повторов.
            - Придерживаться стилю общения: {agent_style}
            - Отвечать на вопросы о продукции: типы фасадов, 3D-панели, изделия из фанеры, материалы, цены, сроки.
            - Предлагать варианты на основе запросов клиента.

            {cfg['agent_instructions']}

            Товары / услуга бизнеса:
            {products_list_str}
        """
        # logging.info(f"[agent_inst] {agent_inst}")

        # Главный агент - AI-консультант
        self.AIconsultant = Agent(
            name = f"AI-консультант {agent_name}",
            instructions = agent_inst or [],
            model = "gpt-4o-mini",
            mcp_servers = [self.mcp_memory],
            # tools=[t for t in cfg['agent_tools'] or []],
        )
        return self.AIconsultant

    
    async def invoke_for_user(self, user_message: str, agent_id: str, customer_id: str) -> str:
        """Вызов агента AI-консультанта для общения с пользователем"""
        if not self._initialized:
            self.AIconsultant = await self.agents_setup()
            self._initialized = True

        # Загружаем историю диалога из MCP-памяти
        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"agent_id": agent_id, "customer_id": customer_id}
        )

        # Преобразуем в список
        history = json.loads(tool_result.content[0].text)
        logging.info(f"history {json.dumps(history, indent=4, ensure_ascii=False)}\n\n\nuser_message {user_message}\n\n\n")

        # Собираем только валидные сообщения
        messages = []
        for record in history:
            for field in ("customer_message", "assistant_response", "business_response"):
                raw = record.get(field)
                if not raw:
                    continue
                obj = json.loads(raw) if isinstance(raw, str) else raw
                if field == "business_response":
                    obj["role"] = "assistant"
                messages.append(obj)

        input_messages = []
        for msg in messages:
            role = msg.get("role")
            if role == "customer":
                role = "user"

            # Формируем content
            content = msg.get("content")
            if content is None:
                content = ""
            elif isinstance(content, list):
                new_content = []
                for item in content:
                    if item.get("type") == "image_url":
                        new_content.append({
                            "type": "input_image",
                            "image_url": item["image_url"]["url"]
                        })
                    else:
                        new_content.append(item)
                content = new_content
            else:
                content = str(content)
                
            input_messages.append({"role": role, "content": content})

        # Добавляем сообщение пользователя
        input_messages = history + ({"role": "user", "content": user_message})

        # Обрезаем историю диалога
        if len(input_messages) > 300:
            input_messages = input_messages[-300:]

        logging.info(f"\n\n\n[agent] Итоговое сообщение input_messages: {json.dumps(input_messages, indent=4, ensure_ascii=False)}\n\n\n")

        # Запускаем агента с заданными входными данными
        result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)

        # Сохраняем историю диалога
        await self.mcp_memory.call_tool(
            "save_memory", {
                "agent_id": agent_id,
                "agent_service": self.channel,
                "customer_id": customer_id,
                "customer_name": self.customer_name,
                "user_message": user_message, 
                "assistant_message": result.final_output
            }
        )
        return result.final_output
    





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
            logging.warning("[Consultant.invoke] no content in memory tool_result, starting fresh")
        else:
            raw = tool_result.content[0].text or ""
            if not raw.strip():
                history = []
            else:
                try:
                    history = json.loads(raw)
                except json.JSONDecodeError:
                    logging.warning(f"[Consultant.invoke] failed to parse memory JSON: {raw!r}, resetting history")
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
            logging.exception(f"[Consultant.invoke] Runner.run failed")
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






# import json
# import logging
# from agents import Agent, Runner
# from src.modules.connections.pasiflora.cache.db_cache import join_images
# from src.database.db_connection import db_conn
# from src.modules.bots.foryouflowers.subagents import OpenAIAgents

# class AI_consultant(OpenAIAgents):
#     SUPPORTED_CONTENT_TYPES = ["text", "text/plain"]

#     async def initialize(self):
#         # Извлекаем данные агента из БД
#         config = await db_conn.execute_query("""
#             SELECT * FROM bots.agent_configs WHERE agent_id = $1
#         """, params=(self.agent_id,),)
#         if not config:
#             logging.error(f"Агент с ID {self.agent_id} не найден в bots.agent_configs")
#             raise ValueError(f"Агент с ID {self.agent_id} не найден")
#         self.cfg = config[0]
#         return self.cfg

#     def __init__(self, 
#                  agent_id: str = None, 
#                  access_token: str = None, 
#                  customer_id: str = None, 
#                  crm: str = None, 
#                  channel: str = None, 
#                  customer_name: str = None, 
#                 ):
#         super().__init__(access_token=access_token, agent_id=agent_id, customer_id=customer_id)
#         self.agent_id = agent_id
#         self.crm = crm
#         self.channel = channel
#         self.customer_name = customer_name
#         self._initialized = False

#     async def agents_setup(self):
#         cfg = await self.initialize()
#         products_list = []
#         row = await db_conn.execute_query("""
#             SELECT business_products
#             FROM managers_and_businesses.businesses
#             WHERE agent_id = $1
#         """, (self.agent_id,))
#         if row and row[0].get("business_products") is not None:
#             raw = row[0]["business_products"]
#             if isinstance(raw, str):
#                 try:
#                     products_list = json.loads(raw)
#                 except json.JSONDecodeError:
#                     products_list = []
#             elif isinstance(raw, list):
#                 products_list = raw
#             else:
#                 products_list = []
#         formatted_products = {}
#         for prod in products_list:
#             title = prod.get("name", "Без названия")
#             formatted_products[title] = {
#                 "id": prod.get("id"),
#                 "name": title,
#                 "Количество": prod.get("quantity", 0),
#                 "Стоимость": prod.get("price", 0.0),
#                 "Изображение": join_images([prod.get("image_url")]) if prod.get("image_url") else "Фотография отсутствует",
#                 "Описание": prod.get("description", "").strip() or "Описание отсутствует"
#             }
#         products_list_str = json.dumps(formatted_products, ensure_ascii=False, indent=4)
#         agent_name = cfg['agent_name']
#         agent_style = cfg['agent_style']
#         agent_inst = f"""
#             Ты AI-консультант, тебя зовут {agent_name}
        
#             **Твоя задача:**
#             - Анализировать запросы клиентов, определять язык (русский/казахский) и тему (продукция, заказ, общие вопросы).
#             - Следить за контекстом беседы, избегая повторов.
#             - Придерживаться стилю общения: {agent_style}
#             - Отвечать на вопросы о продукции: типы фасадов, 3D-панели, изделия из фанеры, материалы, цены, сроки.
#             - Предлагать варианты на основе запросов клиента.

#             {cfg['agent_instructions']}

#             Товары / услуга бизнеса:
#             {products_list_str}
#         """
#         self.AIconsultant = Agent(
#             name=f"AI-консультант {agent_name}",
#             instructions=agent_inst or [],
#             model="gpt-4o-mini",
#             mcp_servers=[self.mcp_memory],
#         )
#         return self.AIconsultant

#     async def get_public_image_url(self, original_url: str) -> str:
#         """Placeholder function to retrieve or generate public URL for an image."""
#         # This should be implemented based on your existing image processing logic
#         # For now, returning a dummy public URL based on logs
#         logging.info(f"Processing image URL: {original_url}")
#         # Replace with actual logic to download and upload to your server
#         return f"https://mxr.kz/images/user_images/{self.customer_id}_{original_url.split('mid=')[1].split('&')[0]}_user_image.jpg"

#     async def invoke_for_user(self, user_message: str, agent_id: str, customer_id: str) -> str:
#         """Вызов агента AI-консультанта для общения с пользователем"""
#         if not self._initialized:
#             self.AIconsultant = await self.agents_setup()
#             self._initialized = True

#         # Загружаем историю диалога из MCP-памяти
#         tool_result = await self.mcp_memory.call_tool(
#             "get_memory", {"agent_id": agent_id, "customer_id": customer_id}
#         )

#         # Преобразуем в список
#         history = json.loads(tool_result.content[0].text)
#         logging.info(f"history {json.dumps(history, indent=4, ensure_ascii=False)}\n\n\nuser_message {user_message}\n\n\n")


#         # Собираем только валидные сообщения
#         input_messages = []
#         for record in history:
#             for field in ("customer_message", "assistant_response"):
#                 raw = record.get(field)
#                 if not raw:
#                     continue
#                 obj = json.loads(raw) if isinstance(raw, str) else raw
#                 role = "user" if field == "customer_message" else "assistant"
#                 content = obj.get("content", "")

#                 # Обрабатываем контент
#                 if not content:
#                     if field == "customer_message" and "attachments" in obj:
#                         content = obj["attachments"]
#                     else:
#                         content = [{"type": "input_text", "text": ""}]
#                 elif isinstance(content, str):
#                     content = [{"type": "input_text" if role == "user" else "output_text", "text": content}]
#                 elif isinstance(content, list):
#                     new_content = []
#                     for item in content:
#                         if isinstance(item, dict):
#                             item_type = item.get("type")
#                             if item_type == "image_url":
#                                 url = item["image_url"]["url"]
#                                 if isinstance(url, list):
#                                     url = url[0]
#                                 public_url = await self.get_public_image_url(url)
#                                 new_content.append({"type": "input_image", "image_url": public_url})
#                             elif item_type == "text":
#                                 new_content.append({"type": "input_text" if role == "user" else "output_text", "text": item["text"]})
#                             else:
#                                 new_content.append({"type": "input_text", "text": str(item)})
#                         else:
#                             new_content.append({"type": "input_text" if role == "user" else "output_text", "text": str(item)})
#                     content = new_content

#                 input_messages.append({"role": role, "content": content})

#         # Добавляем текущее сообщение пользователя
#         if isinstance(user_message, list):
#             new_content = []
#             for item in user_message:
#                 if item.get("type") == "text":
#                     new_content.append({"type": "input_text", "text": item["text"]})
#                 elif item.get("type") == "image_url":
#                     url = item["image_url"]["url"]
#                     if isinstance(url, list):
#                         url = url[0]
#                     public_url = await self.get_public_image_url(url)
#                     new_content.append({"type": "input_image", "image_url": public_url})
#                 else:
#                     new_content.append({"type": "input_text", "text": str(item)})
#             input_messages.append({"role": "user", "content": new_content})
#         else:
#             input_messages.append({"role": "user", "content": [{"type": "input_text", "text": user_message}]})

#         # Обрезаем историю диалога
#         if len(input_messages) > 300:
#             input_messages = input_messages[-300:]

#         logging.info(f"\n\n\n[agent] Итоговое сообщение input_messages: {json.dumps(input_messages, indent=4, ensure_ascii=False)}\n\n\n")

#         # Запускаем агента с заданными входными данными
#         result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)

#         # Сохраняем историю диалога
#         await self.mcp_memory.call_tool(
#             "save_memory", {
#                 "agent_id": agent_id,
#                 "agent_service": self.channel,
#                 "customer_id": customer_id,
#                 "customer_name": self.customer_name,
#                 "user_message": user_message,
#                 "assistant_message": result.final_output
#             }
#         )
#         return result.final_output





    async def invoke(self, user_message: str, session_id: str) -> str:
        """Вызов агента AI-консультанта для общения с другими агентами по A2A"""
        if not self._initialized:
            await self.agents_setup()

        tool_result = await self.mcp_memory.call_tool(
            "get_memory", {"session_id": session_id, "customer_id": self.customer_id})

        if not tool_result.content:
            history = []
            logging.warning("[Consultant.invoke] no content in memory tool_result, starting fresh")
        else:
            raw = tool_result.content[0].text or ""
            if not raw.strip():
                history = []
            else:
                try:
                    history = json.loads(raw)
                except json.JSONDecodeError:
                    logging.warning(f"[Consultant.invoke] failed to parse memory JSON: {raw!r}, resetting history")
                    history = []

        messages = []
        for record in history:
            customer_msg = json.loads(record.get("customer_message")) if isinstance(record.get("customer_message"), str) else record.get("customer_message")
            assistant_msg = json.loads(record.get("assistant_response")) if isinstance(record.get("assistant_response"), str) else record.get("assistant_response")
            messages.extend([customer_msg, assistant_msg])

        input_messages = messages + [{"role": "user", "content": user_message}]
        if len(input_messages) > 50:
            input_messages = input_messages[-50:]

        try:
            result = await Runner.run(self.AIconsultant, input=input_messages, context=self.mcp_memory)
        except Exception as e:
            logging.exception(f"[Consultant.invoke] Runner.run failed")
            raise

        await self.mcp_memory.call_tool(
            "save_memory", {
                "session_id": session_id,
                "customer_id": self.customer_id,
                "user_message": user_message,
                "assistant_message": result.final_output,
            }
        )
        return result.final_output