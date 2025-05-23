import re
import io
import logging
import asyncio
import pandas as pd
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Form, File, Request, UploadFile

from src.database.db_connection import db_conn
from src.modules.auth.whatsapp.waba_send_message import send_whatsapp_message
from src.modules.auth.whatsapp.waba_message_templates import create_message_templates, get_message_templates

def waba_mailing(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/waba/mailing", response_class=HTMLResponse)
    async def get_waba_mailing(request: Request, waba_id: int | None = Cookie(default=None)):
        get_templates = await get_message_templates(str(waba_id))
        
        data = get_templates.get("data", [])
        name_templates = [tpl.get("name") for tpl in data]

        return templates.TemplateResponse("waba-mailing.html", {"request": request, "name_templates": name_templates})
    
    @business_router.get("/waba/templates", response_class=HTMLResponse)
    async def get_waba_mailing(request: Request):
        return templates.TemplateResponse("waba-templates.html", {"request": request})

    @business_router.post("/send_bulk_message", response_class=HTMLResponse)
    async def send_bulk_message(
        recipients: str = Form(None),
        file: UploadFile = File(None),
        template_name: str = Form(None),
        waba_id: int | None = Cookie(default=None)
    ):
        # Получаем phone_number_id и access_token из БД
        query = """
            SELECT waba_phone_number_id, waba_access_token
            FROM services.whatsapp_business
            WHERE waba_id = $1
        """
        rows = await db_conn.execute_query(query, (waba_id,))
        if not rows:
            return HTMLResponse(content="WABA не найден", status_code=404)
        phone_number_id = rows[0]["waba_phone_number_id"]

        # Обработка получателей
        if file:
            try:
                file_content = await file.read()
                if not file_content:
                    return HTMLResponse(content="Загруженный файл пуст", status_code=400)
                file_stream = io.BytesIO(file_content)
                file_extension = file.filename.split('.')[-1].lower()
                if file_extension == 'xlsx':
                    engine = 'openpyxl'
                elif file_extension == 'xls':
                    engine = 'xlrd'
                else:
                    return HTMLResponse(content="Неподдерживаемый формат файла. Поддерживаются только .xlsx и .xls", status_code=400)
                df = pd.read_excel(file_stream, engine=engine)
                if 'phone' not in df.columns:
                    return HTMLResponse(content="В файле отсутствует колонка 'phone'", status_code=400)
                recipients_list = df['phone'].astype(str).tolist()
            except Exception as e:
                return HTMLResponse(content=f"Ошибка при чтении файла: {e}", status_code=400)
        elif recipients:
            recipients_list = [r.strip() for r in re.split(r'[,\s]+', recipients) if r.strip()]
        else:
            return HTMLResponse(content="Не указаны получатели", status_code=400)

        # Проверяем, что указан шаблон сообщения
        if not template_name:
            return HTMLResponse(content="Не указан тип сообщения", status_code=400)

        # Валидация и нормализация номеров
        valid_recipients = []
        for recipient in recipients_list:
            cleaned = recipient.strip()
            if cleaned.startswith('+'):
                digits = ''.join(filter(str.isdigit, cleaned[1:]))
                cleaned = '+' + digits
            else:
                digits = ''.join(filter(str.isdigit, cleaned))
                cleaned = '+' + digits
            if digits:
                valid_recipients.append(cleaned)
            else:
                logging.warning(f"Некорректный номер: {recipient}")

        # Удаляем дубликаты
        valid_recipients = list(set(valid_recipients))

        # Если нет валидных номеров, возвращаем ошибку
        if not valid_recipients:
            return HTMLResponse(content="Нет валидных номеров для отправки", status_code=400)

        # Подготовка компонентов шаблона
        template_components = []

        # Отправляем сообщения пакетами
        batch_size = 10
        for i in range(0, len(valid_recipients), batch_size):
            batch = valid_recipients[i:i + batch_size]
            tasks = [
                send_whatsapp_message(
                    phone_number_id=str(phone_number_id),
                    recipient=recipient,
                    template_name=template_name,
                    template_components=template_components
                ) for recipient in batch
            ]
            await asyncio.gather(*tasks)
            await asyncio.sleep(1)

        return RedirectResponse("/business/whatsapp", status_code=303)









# import io
# import logging
# import asyncio
# import pandas as pd
# from fastapi.templating import Jinja2Templates
# from fastapi.responses import HTMLResponse, RedirectResponse
# from fastapi import APIRouter, Cookie, Form, File, Request, UploadFile

# from src.database.db_connection import db_conn
# from src.modules.auth.whatsapp.waba_send_message import send_whatsapp_message
# from src.modules.auth.whatsapp.waba_message_templates import create_message_templates

# def waba_mailing(business_router: APIRouter, templates: Jinja2Templates):
#     @business_router.post("/send_bulk_message", response_class=HTMLResponse)
#     async def send_bulk_message(
#         recipients: str = Form(None),
#         file: UploadFile = File(None),
#         template_name: str = Form(None),
#         waba_id: int | None = Cookie(default=None)
#     ):
#         # Получаем phone_number_id и access_token из БД
#         query = """
#             SELECT waba_phone_number_id, waba_access_token
#             FROM services.whatsapp_business
#             WHERE waba_id = $1
#         """
#         rows = await db_conn.execute_query(query, (waba_id,))
#         if not rows:
#             return HTMLResponse(content="WABA не найден", status_code=404)
#         phone_number_id = rows[0]["waba_phone_number_id"]

#         # Обработка получателей
#         if file:
#             try:
#                 # Читаем содержимое файла в байты
#                 file_content = await file.read()

#                 # Создаем байтовый поток
#                 file_stream = io.BytesIO(file_content)

#                 # Определяем расширение файла
#                 file_extension = file.filename.split('.')[-1].lower()
#                 if file_extension == 'xlsx':
#                     engine = 'openpyxl'
#                 elif file_extension == 'xls':
#                     engine = 'xlrd'
#                 else:
#                     return HTMLResponse(content="Неподдерживаемый формат файла. Поддерживаются только .xlsx и .xls", status_code=400)
                
#                 # Читаем файл с указанным движком
#                 df = pd.read_excel(file_stream, engine=engine)
#                 recipients_list = df['phone'].astype(str).tolist()
#             except Exception as e:
#                 return HTMLResponse(content=f"Ошибка при чтении файла: {e}", status_code=400)
#         elif recipients:
#             recipients_list = [r.strip() for r in recipients.split(",")]
#         else:
#             return HTMLResponse(content="Не указаны получатели", status_code=400)

#         # Проверяем, что указан шаблон сообщения
#         if not template_name:
#             return HTMLResponse(content="Не указан тип сообщения", status_code=400)

#         # Валидация и нормализация номеров
#         valid_recipients = []
#         for recipient in recipients_list:
#             cleaned = recipient.strip().replace(" ", "")
#             if cleaned.isdigit():
#                 if not cleaned.startswith('+'):
#                     cleaned = '+' + cleaned
#                 valid_recipients.append(cleaned)
#             else:
#                 logging.warning(f"Некорректный номер: {recipient}")

#         # Если нет валидных номеров, возвращаем ошибку
#         if not valid_recipients:
#             return HTMLResponse(content="Нет валидных номеров для отправки", status_code=400)

#         # Подготовка компонентов шаблона
#         template_components = []

#         # Отправляем сообщения пакетами
#         batch_size = 10
#         for i in range(0, len(valid_recipients), batch_size):
#             batch = valid_recipients[i:i + batch_size]
#             tasks = [
#                 send_whatsapp_message(
#                     phone_number_id=str(phone_number_id),
#                     recipient=recipient,
#                     template_name=template_name,
#                     template_components=template_components
#                 ) for recipient in batch
#             ]
#             await asyncio.gather(*tasks)
#             await asyncio.sleep(1)

#         return RedirectResponse("/business/whatsapp", status_code=303)


    # @business_router.post("/create_template", response_class=HTMLResponse)
    # async def create_template(
    #     request: Request,
    #     name: str = Form(...),
    #     language: str = Form(...),
    #     category: str = Form(...),
    #     header_text: str | None = Form(default=None),
    #     body_text: str = Form(),
    #     footer_text: str | None = Form(default=None),
    #     waba_id: int = Cookie()
    # ):
    #     # Получаем waba_business_id и access_token из БД
    #     query = """
    #         SELECT waba_business_id, waba_access_token
    #         FROM services.whatsapp_business
    #         WHERE waba_id = $1
    #     """
    #     rows = await db_conn.execute_query(query, (waba_id,))
    #     if not rows:
    #         return HTMLResponse(content="WABA не найден", status_code=404)
    #     waba_business_id = rows[0]["waba_business_id"]
    #     access_token = rows[0]["waba_access_token"]

    #     header_format = "TEXT"

    #     result = await create_message_templates(
    #         waba_business_id=waba_id,
    #         access_token=access_token,
    #         name_templates=name,
    #         language_templates=language,
    #         category=category,
    #         header_format=header_format,
    #         header_text=header_text,
    #         body_text=body_text,
    #         footer_text=footer_text)
    #     if "error" in result:
    #         return HTMLResponse(content=f"Ошибка при создании шаблона: {result['error']}", status_code=400)
        
    #     return RedirectResponse("/business/whatsapp", status_code=303)


    @business_router.post("/create_template", response_class=HTMLResponse)
    async def create_template(
        request: Request,
        name: str = Form(...),
        language: str = Form(...),
        category: str = Form(...),
        header_format: str = Form("NONE"),
        header_text: str | None = Form(default=None),
        body_text: str = Form(...),
        footer_text: str | None = Form(default=None),
        button1_text: str | None = Form(default=None),
        button2_text: str | None = Form(default=None),
        button3_text: str | None = Form(default=None),
        waba_id: int = Cookie()
    ):
        # Получаем waba_business_id и access_token из БД
        query = """
            SELECT waba_business_id, waba_access_token
            FROM services.whatsapp_business
            WHERE waba_id = $1
        """
        rows = await db_conn.execute_query(query, (waba_id,))
        if not rows:
            return HTMLResponse(content="WABA не найден", status_code=404)
        waba_business_id = rows[0]["waba_business_id"]
        access_token = rows[0]["waba_access_token"]

        result = await create_message_templates(
            waba_business_id=waba_id,
            access_token=access_token,
            name_templates=name,
            language_templates=language,
            category=category,
            header_format=header_format,
            header_text=header_text,
            body_text=body_text,
            footer_text=footer_text,
            button1_text=button1_text,
            button2_text=button2_text,
            button3_text=button3_text
        )
        if "error" in result:
            return HTMLResponse(content=f"Ошибка при создании шаблона: {result['error']}", status_code=400)
        
        return RedirectResponse("/business/whatsapp", status_code=303)



