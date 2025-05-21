import csv
import logging
import asyncio
from io import StringIO
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Form, File, Request, UploadFile

from src.database.db_connection import db_conn
from src.modules.auth.whatsapp.waba_send_message import send_whatsapp_message
from src.modules.auth.whatsapp.waba_message_templates import create_message_templates
from src.modules.auth.whatsapp.register_whatsapp import register_whatsapp_account
from src.modules.auth.whatsapp.waba_credit_line import get_credit_line, line_of_credit


def social_media(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/social-media", response_class=HTMLResponse)
    async def get_social_media(
        request: Request,
        instagram_auth_id: str | None = Cookie(default=None),
        waba_id: int | None = Cookie(default=None),
    ):
        instagram_connected = False
        waba_connected = False
    
        # Проверяем наличие Instagram в БД
        if instagram_auth_id:
            query_inst = """
                SELECT instagram_access_token 
                FROM services.instagram_business
                WHERE auth_instagram_id = $1;
            """
            instagram_token_result = await db_conn.execute_query(query_inst, (instagram_auth_id,))
            instagram_connected = True if instagram_token_result else False

        # Проверяем наличие WABA в БД
        if waba_id:
            query_waba = """
                SELECT waba_phone_number_id 
                FROM services.whatsapp_business
                WHERE waba_id = $1
            """
            waba_token_result = await db_conn.execute_query(query_waba, (waba_id,))
            waba_connected = True if waba_token_result else False

        return templates.TemplateResponse("social-media.html", {
                "request": request, 
                "instagram_connected": instagram_connected,
                "waba_connected": waba_connected})
    
    
    @business_router.get("/business/instagram", response_class=HTMLResponse)
    async def get_instagram(request: Request, instagram_auth_id: str | None = Cookie(default=None)):
        query = """
            SELECT business_name
            FROM services.instagram_business
            WHERE auth_instagram_id = $1
        """
        rows = await db_conn.execute_query(query, (instagram_auth_id,))
        if rows:
            first = rows[0]
            business_name = first["business_name"]
        else:
            business_name = "Неизвестно"
        return templates.TemplateResponse("instagram.html", {"request": request, "business_name": business_name})

    @business_router.get("/business/instagram/logout", response_class=HTMLResponse)
    async def get_instagram(request: Request):
        template_response = templates.TemplateResponse(
            "social-media.html", {"request": request})
        template_response.delete_cookie(key="instagram_auth_id", path="/")
        return template_response
    
    
    @business_router.get("/business/whatsapp", response_class=HTMLResponse)
    async def get_whatsapp(request: Request, waba_id: str = Cookie(None)):        
        query = """
            SELECT waba_phone_number, waba_access_token
            FROM services.whatsapp_business
            WHERE waba_id = $1
        """
        rows = await db_conn.execute_query(query, (int(waba_id),))
        if rows:
            first = rows[0]
            waba_phone_number = first["waba_phone_number"]
            waba_access_token = first["waba_access_token"]
        else:
            waba_phone_number = "Неизвестно"
        return templates.TemplateResponse(
            "whatsapp.html", {"request": request, "waba_phone_number": waba_phone_number, "waba_access_token": waba_access_token})
    
    @business_router.get("/business/waba/logout", response_class=HTMLResponse)
    async def logout(request: Request):
        template_response = templates.TemplateResponse(
            "social-media.html", {"request": request})
        template_response.delete_cookie(key="waba_id", path="/")
        return template_response
    
    
    @business_router.get("/business/waba/phone/register", response_class=HTMLResponse)
    async def get_whatsapp_register(request: Request, waba_id: str = Cookie(None)):
        return templates.TemplateResponse(
            "six-digit-code.html", {"request": request, "waba_id": waba_id})
    
    @business_router.post("/business/waba/phone/register", response_class=HTMLResponse)
    async def post_whatsapp_register(waba_id: int | None = Cookie(default=None), code: int = Form(...)):
        # Проверяем наличие WABA в БД
        query_waba = """
            SELECT waba_phone_number_id 
            FROM services.whatsapp_business
            WHERE waba_id = $1
        """
        rows = await db_conn.execute_query(query_waba, (waba_id,))
        if rows:
            first = rows[0]
            waba_phone_number_id = first["waba_phone_number_id"]
        else:
            waba_phone_number_id = None

        # Регистрируем номер телефона
        result = await register_whatsapp_account(waba_phone_number_id, code)
        logging.info(f"register: {result}")

        # Если ошибка — возвращаем HTML с сообщением и 400 статусом
        if result.startswith("Ошибка"):
            content = f"""
                <html>
                <body>
                    <h1>Ошибка при регистрации номера</h1>
                    <p>{result}</p>
                </body>
                </html>
            """
            return HTMLResponse(content=content, status_code=400)
        
        extended_credit_id = get_credit_line()
        line_of_credit(waba_id, extended_credit_id)

        return RedirectResponse("/business/whatsapp", status_code=303)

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



    @business_router.post("/send_message", response_class=HTMLResponse)
    async def send_message(
        request: Request,
        recipient: str = Form(...),
        text: str = Form(None),
        image_url: str = Form(None),
        audio_url: str = Form(None),
        video_url: str = Form(None),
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
        access_token = rows[0]["waba_access_token"]

        # Подготовка компонентов шаблона (если нужно)
        template_components = []

        await send_whatsapp_message(
            access_token=str(access_token),
            phone_number_id=str(phone_number_id),
            recipient=str(recipient),
            text=text,
            image_url=image_url,
            audio_url=audio_url,
            video_url=video_url,
            template_name=str(template_name),
            template_components=template_components)

        return RedirectResponse("/business/whatsapp", status_code=303)
    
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
        access_token = rows[0]["waba_access_token"]

        # Получаем список получателей
        if file:
            content = await file.read()
            content_str = content.decode()
            reader = csv.reader(StringIO(content_str))
            recipients_list = [row[0].strip() for row in reader if row]  # Номера в первой колонке
        elif recipients:
            recipients_list = [r.strip() for r in recipients.split(",")]
        else:
            return HTMLResponse(content="Не указаны получатели", status_code=400)

        # Проверяем, что указан хотя бы один тип сообщения
        if not template_name:
            return HTMLResponse(content="Не указан тип сообщения", status_code=400)

        # Валидация номеров
        valid_recipients = []
        for recipient in recipients_list:
            if recipient.startswith('+') and recipient[1:].isdigit():
                valid_recipients.append(recipient)
            else:
                logging.warning(f"Неправильный формат номера: {recipient}")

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
                    access_token=str(access_token),
                    phone_number_id=str(phone_number_id),
                    recipient=recipient,
                    template_name=template_name,
                    template_components=template_components
                ) for recipient in batch
            ]
            await asyncio.gather(*tasks)
            await asyncio.sleep(3)  # Задержка между пакетами

        return RedirectResponse("/business/whatsapp", status_code=303)