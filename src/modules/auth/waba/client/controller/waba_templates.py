import os
from cryptography.fernet import Fernet
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Form, File, Request, UploadFile

from src.database.db_connection import db_conn
from src.modules.auth.waba.waba_message_templates import create_message_templates

# Настройка шифрования
key = os.getenv("ENCRYPTION_KEY")
if not key:
    raise ValueError("ENCRYPTION_KEY не задан")
cipher = Fernet(key)

def waba_templates(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/waba/templates", response_class=HTMLResponse)
    async def get_waba_templates(request: Request):
        return templates.TemplateResponse("waba-templates.html", {"request": request})
    
    @business_router.post("/create_template", response_class=HTMLResponse)
    async def create_template(
        waba_id: int = Cookie(),
        name: str = Form(...),
        language: str = Form(...),
        body_text: str = Form(...),
        header_format: str = Form("NONE"),
        header_text: str | None = Form(default=None),
        header_media: UploadFile | None = Form(default=None),
        footer_text: str | None = Form(default=None),
        request: Request = None
    ):
        # Получаем данные из БД
        query = """
            SELECT waba_access_token
            FROM services.whatsapp_business
            WHERE waba_id = $1
        """
        rows = await db_conn.execute_query(query, (waba_id,))
        if not rows:
            return HTMLResponse(content="WABA не найден", status_code=404)
        enc_token = rows[0]["waba_access_token"]
        access_token = cipher.decrypt(enc_token.encode()).decode()

        # Собираем данные о кнопках
        form_data = await request.form()
        button_data = []
        for i in range(3):
            btn_type = form_data.get(f"button_type_{i}")
            btn_text = form_data.get(f"button_text_{i}")
            btn_extra = form_data.get(f"button_extra_{i}")
            if btn_type and btn_text:
                button_data.append({"type": btn_type, "text": btn_text, "extra": btn_extra})

        # Читаем медиа-файл, если он есть
        header_media_bytes = await header_media.read() if header_media else None

        result = await create_message_templates(
            waba_id=str(waba_id),
            waba_token=access_token,
            name_templates=name,
            language_templates=language,
            body_text=body_text,
            header_format=header_format,
            header_text=header_text,
            header_media=header_media_bytes,
            footer_text=footer_text,
            button_data=button_data,
        )
        if "error" in result:
            return HTMLResponse(content=f"Ошибка при создании шаблона: {result['error']}", status_code=400)
        
        return RedirectResponse("/business/waba", status_code=303)