import json
import asyncio
import asyncpg
import logging
from zoneinfo import ZoneInfo
from datetime import datetime, timedelta

from src.modules.connections.crm.pasiflora.utils.parse_date import parse_iso_date
from src.modules.connections.crm.pasiflora.utils.process_image import process_images
from src.modules.connections.crm.pasiflora.database.db import bouquets_showcase_update_db
from src.modules.connections.crm.pasiflora.APIs.pasiflora_synchronizer import PasifloraSynchronizer

class BouquetsShowcase(PasifloraSynchronizer):
    def __init__(self, pool: asyncpg.Pool, bot_id: str, interval: int) -> None:
        super().__init__(pool, bot_id, interval)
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

        records = []
        # Обрабатываем каждый отфильтрованный букет
        for bouquet in filtered_bouquets:
            attributes = bouquet.get("attributes", {})

            bouquet_id = bouquet.get("id")
            bouquet_type = bouquet.get("type")
            bouquet_title = attributes.get("title")
            bouquet_description = attributes.get("description")
            bouquet_qty = attributes.get("qty")
            bouquet_height = attributes.get("height")
            bouquet_width = attributes.get("width")
            bouquet_amount = attributes.get("amount")
            bouquet_sale_amount = attributes.get("saleAmount")
            bouquet_true_sale_amount = attributes.get("trueSaleAmount")
            bouquet_status = attributes.get("status")
            bouquet_doc_no = attributes.get("docNo")
            
            # Парсинг дат
            created_at_str = attributes.get("createdAt")
            bouquet_created_at_dt = parse_iso_date(created_at_str, "created_at_str", "bouquets_showcase")
            updated_at_str = attributes.get("updatedAt")
            bouquet_updated_at_dt = parse_iso_date(updated_at_str, "updated_at_str", "bouquets_showcase")
            bouquet_on_window_at_dt = attributes.get("onWindowAt_dt")
            completed_at_str = attributes.get("completedAt")
            bouquet_completed_at_dt = parse_iso_date(completed_at_str, "completed_at_str", "bouquets_showcase")

            bouquet_public = attributes.get("public")
            bouquet_discount = attributes.get("discount")
            bouquet_discount_type = attributes.get("discountType")
            bouquet_markup = attributes.get("markup")
            bouquet_markup_type = attributes.get("markupType")
            bouquet_revision = attributes.get("revision")
            bouquet_barcode = attributes.get("barcode")
            
            store_obj = bouquet.get("relationships", {}).get("store", {}).get("data")
            store_id = store_obj.get("id") if store_obj else None
            created_by = bouquet.get("relationships", {}).get("createdBy", {}).get("data")
            updated_by = bouquet.get("relationships", {}).get("updatedBy", {}).get("data")
            
            images_data = bouquet.get("relationships", {}).get("images", {}).get("data", [])
            if isinstance(images_data, dict):
                images_data = [images_data]
            images_ids = [img.get("id") for img in images_data]
            
            # Обработка изображений
            images_url_list = await process_images(
                bouquet_id, bouquet_type, bouquet_title, images_ids,
                image_files, "bouquets_showcase_images", self.headers
            )
            
            record = (self.bot_id,
                bouquet_id, bouquet_type, bouquet_title, bouquet_description, bouquet_qty, bouquet_height,
                bouquet_width, bouquet_amount, bouquet_sale_amount, bouquet_true_sale_amount, bouquet_status,
                bouquet_doc_no, bouquet_created_at_dt, bouquet_updated_at_dt, bouquet_on_window_at_dt, bouquet_completed_at_dt,
                bouquet_public, bouquet_discount, bouquet_discount_type, bouquet_markup, bouquet_markup_type,
                bouquet_revision, bouquet_barcode, store_id,
                json.dumps(created_by) if created_by is not None else None,
                json.dumps(updated_by) if updated_by is not None else None,
                ", ".join(images_ids) if images_ids else "",
                ", ".join(images_url_list) if images_url_list else ""
            )
            records.append(record)

        # Сохраняем идентификаторы для избежания дублирования
        self.remote_ids = [bouquet.get("id") for bouquet in filtered_bouquets if bouquet.get("id")]
        return records

    async def update_db(self, records: list[tuple]) -> None:
        await bouquets_showcase_update_db(self.pool, records, self.remote_ids)

    @classmethod
    async def start_sync(cls, pool, bot_id) -> "BouquetsShowcase":
        # Интервал синхронизации
        interval = 20 * 60

        instance = cls(pool, bot_id, interval)
        asyncio.create_task(PasifloraSynchronizer.start_synchronizer(instance))
        return instance

# Инициализация синхронизации
bouquets_showcase: BouquetsShowcase | None = None
async def init_bouquets_showcase(pool, bot_id) -> dict:
    global bouquets_showcase
    await asyncio.sleep(10)
    bouquets_showcase = await BouquetsShowcase.start_sync(pool, bot_id)
    logging.info(f"bouquets_showcase подключен")