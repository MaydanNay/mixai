import json
import asyncio 
import logging

from src.bot.AI_CRM_Specialist.crm.pasiflora.utils.parse_date import parse_iso_date
from src.bot.AI_CRM_Specialist.crm.pasiflora.db.db import bouquets_recipes_update_db
from src.bot.AI_CRM_Specialist.crm.pasiflora.utils.process_image import process_images
from src.bot.AI_CRM_Specialist.crm.pasiflora.api.pasiflora_connection import pasiflora_connection
from src.bot.AI_CRM_Specialist.crm.pasiflora.api.pasiflora_synchronizer import PasifloraSynchronizer

class BouquetsSpecifications(PasifloraSynchronizer):
    def __init__(self, pool, interval, base_url, headers):
        super().__init__(pool, interval, base_url, headers)
        self.remote_ids = []

    async def fetch_data(self):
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
        catalog_items = data.get("data", [])
        included_images = data.get("included", [])

        # Формируем словарь для сопоставления изображений
        image_files: dict = {}
        
        # Обрабатываем изображения из "included"
        for item in included_images:
            if item.get("type") == "images":
                file_url = item.get("attributes", {}).get("file")
                if file_url:
                    image_files[item.get("id")] = file_url

        filtered_specs = [
            spec for spec in catalog_items
            if isinstance(spec, dict) and spec.get("attributes", {}).get("status") == "on"
        ]

        tasks = [self.process_single_spec(spec, image_files) for spec in filtered_specs]
        results = await asyncio.gather(*tasks, return_exceptions=False)
        
        # Расплющиваем список списков в один плоский список записей
        flat_records = [record for sublist in results for record in sublist]

        # Обновляем список идентификаторов для удаления
        self.remote_ids = [record[1] for record in flat_records]
        return flat_records

    async def process_single_spec(self, spec, image_files):
        spec_id = spec.get("id")
        attributes = spec.get("attributes", {})
        spec_type = spec.get("type")
        title_val = attributes.get("title")
        description = attributes.get("description")
        status = attributes.get("status")
        
        # Парсинг дата и время создания
        created_at_str = attributes.get("createdAt")
        created_at_dt = parse_iso_date(created_at_str, "created_at_str", "bouquets_recipes")
        
        # Парсинг дата и время обновления
        updated_at_str = attributes.get("updatedAt")
        updated_at_dt = parse_iso_date(updated_at_str, "updated_at_str", "bouquets_recipes")

        public_val = attributes.get("public")
        max_price = attributes.get("maxPrice")
        min_price = attributes.get("minPrice")
        have_invalid_variant_price = attributes.get("haveInvalidVariantPrice")
        video_url = attributes.get("videoUrl")
        revision = attributes.get("revision")

        category_obj = spec.get("relationships", {}).get("category", {}).get("data")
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
        
        records = []
        if spec_variants:
            # Для каждого варианта создаём отдельную запись
            for variant in spec_variants:
                specvariants_id = variant.get("id")
                specvariants_type = variant.get("type")

                # Формируем составной ключ: bouquet id + variant id
                composite_id = f"{spec_id}_{specvariants_id}"
                record = (
                    composite_id,               # 0 key (составной ключ)
                    spec_id,                    # 1 id
                    spec_type,                  # 2 тип ресурса
                    title_val,                  # 3 название
                    description,                # 4 описание
                    status,                     # 5 статус
                    created_at_dt,              # 6 дата создания
                    updated_at_dt,              # 7 дата обновления
                    public_val,                 # 8 public
                    max_price,                  # 9 максимальная цена
                    min_price,                  # 10 минимальная цена
                    have_invalid_variant_price, # 11 наличие невалидной цены
                    video_url,                  # 12 видео
                    revision,                   # 13 ревизия
                    category_id,                # 14 категория
                    ", ".join(images_ids) if images_ids else "",  # 15 список id изображений
                    ", ".join(images_url_list) if images_url_list else "",  # 16 список URL изображений
                    json.dumps(created_by),     # 17 данные создателя
                    json.dumps(tags),           # 18 теги
                    specvariants_id,            # 20 id конкретного варианта
                    specvariants_type          # 21 тип конкретного варианта
                )
                records.append(record)
        else:
            # Если вариантов нет, сохраняем запись с исходным spec_id
            record = (
                spec_id,                   # 0 id букета
                spec_id,                   # 1 id букета
                spec_type,             # 2 тип ресурса
                title_val,                 # 3 название
                description,               # 4 описание
                status,                    # 5 статус
                created_at_dt,             # 6 дата создания
                updated_at_dt,             # 7 дата обновления
                public_val,                # 8 public
                max_price,                 # 9 максимальная цена
                min_price,                 # 10 минимальная цена
                have_invalid_variant_price,  # 11 наличие невалидной цены
                video_url,                 # 12 видео
                revision,                  # 13 ревизия
                category_id,               # 14 категория
                ", ".join(images_ids) if images_ids else "",       # 15 список id изображений
                ", ".join(images_url_list) if images_url_list else "",  # 16 список URL изображений
                json.dumps(created_by),    # 17 данные создателя
                json.dumps(tags),          # 18 теги
                json.dumps([]),            # 19 specvariants_data – пустой JSON
                None,                      # 20 specvariants_id
                None                       # 21 specvariants_type
                
            )
            records.append(record)
        return records

    async def update_db(self, records):
        await bouquets_recipes_update_db(self.pool, records, self.remote_ids)

    @classmethod
    async def start_sync(cls, pool, bot_id) -> "BouquetsSpecifications":
        auth_data = await pasiflora_connection(bot_id)
        BASE_URL = auth_data[2]
        headers = auth_data[3]

        # Интервал синхронизации
        interval = 1 * 60

        instance = cls(pool, interval, BASE_URL, headers)
        asyncio.create_task(PasifloraSynchronizer.start_synchronizer(instance))
        return instance

# Инициализация синхронизации
bouquets_specifications: BouquetsSpecifications | None = None
async def init_bouquets_specifications(pool, bot_id) -> dict:
    global bouquets_specifications
    await asyncio.sleep(10)
    bouquets_specifications = await BouquetsSpecifications.start_sync(pool, bot_id)
    return logging.info(f"bouquets_recipes_instance подключен")