import logging
import os
import io
import time
import uuid

from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import NoSuchElementException
from PIL import Image
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service as ChromeService

# Папка для хранения сессии Chrome (user-data)
SESSION_DIR = os.path.abspath("wa_session")
os.makedirs(SESSION_DIR, exist_ok=True)

qr_image = None
driver = None

def init_whatsapp():
    global qr_image, driver

    # создаём уникальную папку для профиля
    session_subdir = os.path.join(SESSION_DIR, str(uuid.uuid4()))
    os.makedirs(session_subdir, exist_ok=True)
    
    chrome_opts = Options()
    chrome_opts.binary_location = "/usr/bin/chromium"

    # Используем минимум опций для headless в Docker
    chrome_opts.add_argument(f"--user-data-dir={session_subdir}")
    chrome_opts.add_argument("--headless")
    chrome_opts.add_argument("--disable-gpu")
    chrome_opts.add_argument("--no-sandbox")
    chrome_opts.add_argument("--disable-dev-shm-usage")
    chrome_opts.add_argument("--remote-debugging-port=9222")
    chrome_opts.add_argument("--window-size=1200,800")

    service = ChromeService("/usr/bin/chromedriver")
    try:
        driver = webdriver.Chrome(service=service, options=chrome_opts)
        logging.info(f"✅ ChromeDriver запущен, профиль в {session_subdir}")
    except Exception as e:
        logging.error(f"❌ ChromeDriver init failed: {e}")
        return

    driver.get("https://web.whatsapp.com/")

    # Ждём загрузки: либо чаты, либо QR‑код
    for i in range(60):
        time.sleep(1)
        logging.debug(f"[init_whatsapp] ожидание {i+1}/120")

        # если чат-панель есть — сессия уже валидна
        try:
            driver.find_element("id", "pane-side")
            print("✅ WhatsApp Web готово, QR не нужен.")
            return
        except NoSuchElementException:
            pass

        # иначе пробуем снять QR‑canvas
        try:
            canvas = driver.find_element(
                "css selector",
                "canvas[aria-label='Scan me!'], canvas[aria-label='Scan QR code']"
            )
            logging.info("🔄 canvas с QR найден — снимаем изображение.")
            png = canvas.screenshot_as_png
            qr_image = Image.open(io.BytesIO(png))
            print("🔄 QR обновлён — готов к сканированию.")
            return
        except NoSuchElementException:
            pass

    print("❌ Не удалось найти ни панель чатов, ни QR‑canvas за 120 секунд.")

def whatsapp_listener():
    global driver

    # Ждём, пока init_whatsapp не заведёт driver
    while driver is None:
        time.sleep(1)

    # запустить слушание входящих сообщений
    while True:
        time.sleep(5)
        try:
            # ищем непрочитанные
            # dots = driver.find_elements("css selector", "span[aria-label*=' new message']")
            dots = driver.find_elements("css selector", "span[data-icon='unread-count']")

            for dot in dots:
                chat = dot.find_element("xpath", "../../..")
                chat.click()
                msgs = driver.find_elements("css selector", "div.message-in .copyable-text")
                if msgs:
                    last = msgs[-1].text
                    sender = driver.find_element("css selector", "header span[title]").get_attribute("title")
                    print(f"{sender}: {last}")
                    # здесь можно пересылать в БД или отвечать
        except Exception as e:
            print("Listener error:", e)

def whatsapp_init(auth_router: APIRouter, templates):
    @auth_router.get("/qr")
    def get_qr():
        """Возвращает текущий QR‑код в PNG."""
        global qr_image
        if qr_image is None:
            raise HTTPException(status_code=404, detail="QR-код ещё генерируется, попробуйте через несколько секунд")

        buf = io.BytesIO()
        qr_image.save(buf, format="PNG")
        buf.seek(0)
        return StreamingResponse(buf, media_type="image/png")

    @auth_router.get("/send/")
    def send_message(to: str, text: str):
        """
        Отправить сообщение.
        to: номер вида '71234567890@c.us'
        text: текст сообщения
        """
        global driver
        if driver is None:
            raise HTTPException(status_code=503, detail="WhatsApp ещё не готов")
        try:
            driver.get(f"https://web.whatsapp.com/send?phone={to}")
            time.sleep(5)  # ждём загрузки чата
            inp = driver.find_element("css selector", "div[contenteditable='true'][data-tab='10']")
            inp.click()
            inp.send_keys(text, "\n")
            return {"status": "sent"}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))