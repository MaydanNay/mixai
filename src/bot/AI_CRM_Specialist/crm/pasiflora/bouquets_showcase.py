import json
import asyncio
import asyncpg
import logging
from zoneinfo import ZoneInfo
from datetime import datetime, timedelta

from src.bot.AI_CRM_Specialist.crm.pasiflora.utils.parse_date import parse_iso_date
from src.bot.AI_CRM_Specialist.crm.pasiflora.db.db import bouquets_showcase_update_db
from src.bot.AI_CRM_Specialist.crm.pasiflora.utils.process_image import process_images
from src.bot.AI_CRM_Specialist.crm.pasiflora.api.pasiflora_connection import pasiflora_connection
from src.bot.AI_CRM_Specialist.crm.pasiflora.api.pasiflora_synchronizer import PasifloraSynchronizer

class BouquetsShowcase(PasifloraSynchronizer):
    def __init__(self, pool: asyncpg.Pool, interval: int, base_url: str, headers: dict) -> None:
        super().__init__(pool, interval, base_url, headers)
        self.remote_ids: list[str] = []
    
    async def fetch_data(self) -> dict | None:
        filter_params = "filter[statuses]=demonstrated&include=images&page[size]=100"
        url = f"{self.base_url}/bouquets?{filter_params}"
        try:
            async with self.session.get(url, headers=self.headers) as response:
                if response.status != 200:
                    text = await response.text()
                    logging.error(f'Ошибка {response.status}: {text}')
                    return None
                return await response.json()
        except Exception as e:
            logging.error(f'Ошибка при выполнении запроса: {e}')
            return None

    async def process_data(self, data: dict) -> list:
        bouquets = data.get("data", [])
        included_images = data.get("included", [])
        
        # Формируем словарь для сопоставления изображений
        image_files: dict = {}
        for item in included_images:
            if item.get("type") == "images":
                file_url = item.get("attributes", {}).get("file")
                if file_url:
                    image_files[item.get("id")] = file_url

        # Фильтрация букетов по дате onWindowAt (от now - 20 дней до now)
        filtered_bouquets = []
        now = datetime.now(ZoneInfo("Asia/Almaty"))
        lower_bound = now - timedelta(days=20)
        for bouquet in bouquets:
            attributes = bouquet.get("attributes", {})
            on_window_at_str = attributes.get("onWindowAt")
            if not on_window_at_str:
                continue
            on_window_at_dt = parse_iso_date(on_window_at_str, "on_window_at_dt", "bouquets_showcase")
            if on_window_at_dt:
                on_window_at_dt = on_window_at_dt.astimezone(ZoneInfo("Asia/Almaty"))
                if lower_bound <= on_window_at_dt <= now:
                    # Сохраняем обработанную дату в атрибутах
                    attributes["onWindowAt_dt"] = on_window_at_dt
                    filtered_bouquets.append(bouquet)

        # Сохраняем идентификаторы для избежания дублирования
        self.remote_ids = [bouquet.get("id") for bouquet in filtered_bouquets if bouquet.get("id")]
        records = []

        # Обрабатываем каждый отфильтрованный букет и формируем кортеж с данными
        for bouquet in filtered_bouquets:
            attributes = bouquet.get("attributes", {})
            bouquet_id      = bouquet.get("id")
            bouquet_type    = bouquet.get("type")
            title_val       = attributes.get("title")
            description     = attributes.get("description")
            qty             = attributes.get("qty")
            height          = attributes.get("height")
            width           = attributes.get("width")
            amount          = attributes.get("amount")
            sale_amount     = attributes.get("saleAmount")
            true_sale_amount= attributes.get("trueSaleAmount")
            status          = attributes.get("status")
            doc_no          = attributes.get("docNo")
            
            # Парсинг дат
            created_at_str  = attributes.get("createdAt")
            created_at_dt   = parse_iso_date(created_at_str, "created_at_str", "bouquets_showcase")
            updated_at_str  = attributes.get("updatedAt")
            updated_at_dt   = parse_iso_date(updated_at_str, "updated_at_str", "bouquets_showcase")
            on_window_at_dt = attributes.get("onWindowAt_dt")
            completed_at_str= attributes.get("completedAt")
            completed_at_dt = parse_iso_date(completed_at_str, "completed_at_str", "bouquets_showcase")

            public_val      = attributes.get("public")
            discount        = attributes.get("discount")
            discount_type   = attributes.get("discountType")
            markup          = attributes.get("markup")
            markup_type     = attributes.get("markupType")
            revision        = attributes.get("revision")
            barcode         = attributes.get("barcode")
            
            store_obj       = bouquet.get("relationships", {}).get("store", {}).get("data")
            store_id        = store_obj.get("id") if store_obj else None
            created_by      = bouquet.get("relationships", {}).get("createdBy", {}).get("data")
            updated_by      = bouquet.get("relationships", {}).get("updatedBy", {}).get("data")
            spec_with_var   = bouquet.get("relationships", {}).get("specWithVar", {}).get("data")
            
            images_data     = bouquet.get("relationships", {}).get("images", {}).get("data", [])
            if isinstance(images_data, dict):
                images_data = [images_data]
            images_ids      = [img.get("id") for img in images_data]
            
            # Обработка изображений (функция process_images должна быть определена)
            images_url_list = await process_images(
                bouquet_id, title_val, bouquet_type, images_ids,
                image_files, "bouquets_showcase_images", self.headers
            )
            
            record = (
                bouquet_id, title_val, description, qty, height,
                width, amount, sale_amount, true_sale_amount, status,
                doc_no, created_at_dt, updated_at_dt, on_window_at_dt, completed_at_dt,
                public_val, discount, discount_type, markup, markup_type,
                revision, barcode, bouquet_type, store_id,
                json.dumps(created_by),
                json.dumps(updated_by),
                json.dumps(spec_with_var),
                ", ".join(images_ids) if images_ids else "",
                ", ".join(images_url_list) if images_url_list else ""
            )
            records.append(record)
        return records

    async def update_db(self, records: list[tuple]) -> None:
        await bouquets_showcase_update_db(self.pool, records, self.remote_ids)

    @classmethod
    async def start_sync(cls, pool, bot_id) -> "BouquetsShowcase":
        auth_data = await pasiflora_connection(bot_id)
        BASE_URL = auth_data[2]
        headers = auth_data[3]

        # Интервал синхронизации
        interval = 1 * 60

        instance = cls(pool, interval, BASE_URL, headers)
        asyncio.create_task(PasifloraSynchronizer.start_synchronizer(instance))
        return instance

# Инициализация синхронизации
bouquets_showcase: BouquetsShowcase | None = None
async def init_bouquets_showcase(pool, bot_id) -> dict:
    global bouquets_showcase
    await asyncio.sleep(10)
    bouquets_showcase = await BouquetsShowcase.start_sync(pool, bot_id)
    logging.info(f"bouquets_showcase подключен")