import json
import asyncio
import asyncpg
import logging

from src.modules.bot.AI_CRM_Specialist.crm.pasiflora.utils.parse_date import parse_iso_date
from src.modules.bot.AI_CRM_Specialist.crm.pasiflora.utils.process_image import process_images
from src.modules.bot.AI_CRM_Specialist.crm.pasiflora.database.db import bouquets_recipes_update_db
from src.modules.bot.AI_CRM_Specialist.crm.pasiflora.APIs.pasiflora_synchronizer import PasifloraSynchronizer

class BouquetsSpecifications(PasifloraSynchronizer):
    def __init__(self, pool: asyncpg.Pool, bot_id: str, interval: int) -> None:
        super().__init__(pool, bot_id, interval)
        self.remote_ids: list[str] = []

    async def fetch_data(self) -> dict | None:
        filter_params = 'include=images,specVariants,specVariants.specVariantPrices&filter[status]=on&filter[specVariants][status]=on&page[size]=300'
        url = f"{self.base_url}/specifications?{filter_params}"
        try:
            async with self.session.get(url, headers=self.headers) as response:
                if response.status != 200:
                    text = await response.text()
                    logging.error(f"Ошибка {response.status}: {text}")
                    return None
                return await response.json()
        except Exception as e:
            logging.exception(f"Ошибка при выполнении запроса к {url}: {e}")
            return None

    async def process_data(self, data):
        specifications = data.get("data", [])
        included_images = data.get("included", [])

        # Формируем словарь для сопоставления изображений
        image_files: dict = {}
        for item in included_images:
            if item.get("type") == "images":
                file_url = item.get("attributes", {}).get("file")
                if file_url:
                    image_files[item.get("id")] = file_url

        # Фильтруем спецификации по статусу "on"
        filtered_specifications = [
            spec for spec in specifications
            if isinstance(spec, dict) and spec.get("attributes", {}).get("status") == "on"
        ]

        records = []
        # Обрабатываем каждую спецификацию
        for spec in filtered_specifications:
            attributes = spec.get("attributes", {})
            category_obj = spec.get("relationships", {}).get("category", {}).get("data")
            
            spec_id = spec.get("id")
            spec_type = spec.get("type")
            title_val = attributes.get("title")
            description = attributes.get("description")
            status = attributes.get("status")
            
            # Парсинг дат
            created_at_str = attributes.get("createdAt")
            created_at_dt = parse_iso_date(created_at_str, "created_at_str", "bouquets_recipes")
            updated_at_str = attributes.get("updatedAt")
            updated_at_dt = parse_iso_date(updated_at_str, "updated_at_str", "bouquets_recipes")
            
            public_val = attributes.get("public")
            max_price = attributes.get("maxPrice")
            min_price = attributes.get("minPrice")
            have_invalid_variant_price = attributes.get("haveInvalidVariantPrice")
            video_url = attributes.get("videoUrl")
            revision = attributes.get("revision")
            category_id = category_obj.get("id") if category_obj else None

            images_data = spec.get("relationships", {}).get("images", {}).get("data", [])
            if isinstance(images_data, dict):
                images_data = [images_data]
            images_ids = [img.get("id") for img in images_data]
            images_url_list = await process_images(spec_id, title_val, spec_type, images_ids, image_files, "bouquets_recipes_images", self.headers)

            created_by = spec.get("relationships", {}).get("createdBy", {}).get("data")
            tags = spec.get("relationships", {}).get("tags", {}).get("data", [])

            spec_variants = spec.get("relationships", {}).get("specVariants", {}).get("data", [])
            if not isinstance(spec_variants, list):
                spec_variants = [spec_variants] if spec_variants else []

            if spec_variants:
                # Создаём отдельную запись для каждого варианта
                for variant in spec_variants:
                    specvariants_id = variant.get("id")
                    specvariants_type = variant.get("type")
                    composite_id = f"{spec_id}_{specvariants_id}"
                    record = (
                        self.bot_id,                               # 0 bot_id
                        composite_id,                              # 1 составной ключ
                        spec_id,                                   # 2 исходный id
                        spec_type,                                 # 3 тип ресурса
                        title_val,                                 # 4 название
                        description,                               # 5 описание
                        status,                                    # 6 статус
                        created_at_dt,                             # 7 дата создания
                        updated_at_dt,                             # 8 дата обновления
                        public_val,                                # 9 public
                        max_price,                                 # 10 макс. цена
                        min_price,                                 # 11 мин. цена
                        have_invalid_variant_price,                # 12 наличие невалидной цены
                        video_url,                                 # 13 видео
                        revision,                                  # 14 ревизия
                        category_id,                               # 15 категория
                        ", ".join(images_ids) if images_ids else "",# 16 список id изображений
                        ", ".join(images_url_list) if images_url_list else "",  # 17 список URL изображений
                        json.dumps(created_by),                    # 18 данные создателя
                        json.dumps(tags),                          # 19 теги
                        specvariants_id,                           # 20 id варианта
                        specvariants_type                          # 21 тип варианта
                    )
                    records.append(record)
            else:
                # Если вариантов нет, записываем данные с полями для варианта как None
                record = (
                    self.bot_id,                                # 0 bot_id
                    spec_id,                                    # 1 используем spec_id в качестве составного ключа
                    spec_id,                                    # 2 id букета
                    spec_type,                                  # 3 тип ресурса
                    title_val,                                  # 4 название
                    description,                                # 5 описание
                    status,                                     # 6 статус
                    created_at_dt,                              # 7 дата создания
                    updated_at_dt,                              # 8 дата обновления
                    public_val,                                 # 9 public
                    max_price,                                  # 10 макс. цена
                    min_price,                                  # 11 мин. цена
                    have_invalid_variant_price,                 # 12 наличие невалидной цены
                    video_url,                                  # 13 видео
                    revision,                                   # 14 ревизия
                    category_id,                                # 15 категория
                    ", ".join(images_ids) if images_ids else "", # 16 список id изображений
                    ", ".join(images_url_list) if images_url_list else "",  # 17 список URL изображений
                    json.dumps(created_by),                     # 18 данные создателя
                    json.dumps(tags),                           # 19 теги
                    None,                                       # 20 id варианта отсутствует
                    None                                        # 21 тип варианта отсутствует
                )
                records.append(record)
        
        # Обновляем список remote_ids по исходным спецификациям
        self.remote_ids = [spec.get("id") for spec in filtered_specifications if spec.get("id")]
        return records

    async def update_db(self, records) -> None:
        await bouquets_recipes_update_db(self.pool, records, self.remote_ids)

    @classmethod
    async def start_sync(cls, pool, bot_id) -> "BouquetsSpecifications":
        # Интервал синхронизации
        interval = 1 * 60 * 60
        instance = cls(pool, bot_id, interval)
        asyncio.create_task(PasifloraSynchronizer.start_synchronizer(instance))
        return instance

# Инициализация синхронизации
bouquets_specifications: BouquetsSpecifications | None = None
async def init_bouquets_specifications(pool, bot_id) -> None:
    global bouquets_specifications
    await asyncio.sleep(10)
    bouquets_specifications = await BouquetsSpecifications.start_sync(pool, bot_id)
    logging.info("bouquets_recipes_instance подключен")
