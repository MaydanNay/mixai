import asyncio 
import asyncpg
import aiohttp
import logging
import json
from datetime import datetime
from dateutil import parser
from utils.download_images_pasiflora import download_images_combined
import database.db_utils as db_utils
from AI_pasiflora_specialist.api.PasifloraToken import auth_pasiflora
from AI_pasiflora_specialist.api.PasifloraSynchronizer import PasifloraSynchronizer, start_synchronizer

# Интервал синхронизации (в секундах)
interval = 20 * 60

# DDL для таблицы specifications с отдельными столбцами для included-параметров
CREATE_SPECIFICATIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS specifications (
    key TEXT PRIMARY KEY,
    id TEXT,
    resource_type TEXT,
    title TEXT,
    description TEXT,
    status TEXT,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    public BOOLEAN,
    max_price NUMERIC,
    min_price NUMERIC,
    have_invalid_variant_price BOOLEAN,
    video_url TEXT,
    revision INTEGER,
    category_id TEXT,
    images_ids TEXT,
    images_urls TEXT,
    created_by JSONB,
    tags JSONB,
    specvariants_id TEXT,
    specvariants_type TEXT,

    included_variant_type TEXT,
    included_variant_id TEXT,
    included_variant_title TEXT,
    included_compositions JSONB,
    included_price JSONB,
    included_composition_item_type JSONB,
    included_composition_item_id JSONB
);
"""

class BouquetsSpecifications(PasifloraSynchronizer):
    
    def __init__(self, pool, interval, base_url, headers):
        access_token, refresh_token, BASE_URL, headers = auth_pasiflora.get_connection_data()
        super().__init__(pool, interval, base_url, headers)
        self.spec_cache = {}  # Локальный кэш спецификаций
        self.global_image_index = 1  # Глобальный счетчик для изображений
        self.global_index_lock = asyncio.Lock()
        self.remote_ids = []  # Идентификаторы, полученные с API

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

        # logging.info(json.dumps(catalog_items, indent=4, ensure_ascii=False))
        # logging.info(json.dumps(data, indent=4, ensure_ascii=False))

        filtered_specs = [
            spec for spec in catalog_items
            if isinstance(spec, dict) and spec.get("attributes", {}).get("status") == "on"
        ]

        included_images = data.get("included", [])
        image_files = {}
        for item in included_images:
            if item.get("type") == "images":
                file_url = item.get("attributes", {}).get("file")
                if file_url:
                    image_files[item.get("id")] = file_url

        tasks = [self.process_single_spec(spec, image_files) for spec in filtered_specs]
        results = await asyncio.gather(*tasks, return_exceptions=False)
        
        # Расплющиваем список списков в один плоский список записей
        flat_records = [record for sublist in results for record in sublist]

        # Обновляем список идентификаторов для удаления
        self.remote_ids = [record[1] for record in flat_records]
        return flat_records

    async def process_single_spec(self, spec, image_files):
        attributes = spec.get("attributes", {})
        resource_type = spec.get("type")
        spec_id = spec.get("id")
        title_val = attributes.get("title")
        description = attributes.get("description")
        status = attributes.get("status")
        
        # Парсинг дат
        created_at_str = attributes.get("createdAt")
        try:
            created_at_dt = parser.isoparse(created_at_str) if created_at_str else None
        except Exception as e:
            logging.error(f"Ошибка парсинга createdAt для spec_id {spec_id}: {created_at_str} - {e}")
            created_at_dt = None

        updated_at_str = attributes.get("updatedAt")
        try:
            updated_at_dt = parser.isoparse(updated_at_str) if updated_at_str else None
        except Exception as e:
            logging.error(f"Ошибка парсинга updatedAt для spec_id {spec_id}: {updated_at_str} - {e}")
            updated_at_dt = None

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

        images_list = [
            (img_id, spec_id, title_val, resource_type, image_files[img_id])
            for img_id in images_ids if img_id in image_files
        ]
        
        if images_list:
            async with self.global_index_lock:
                start_index = self.global_image_index
                self.global_image_index += len(images_list)
            try:
                public_urls = await asyncio.to_thread(
                    download_images_combined,
                    images_list,
                    "bouquets_recipes_images",
                    self.headers,
                    start_index
                )
            except Exception as e:
                logging.exception(f"Ошибка скачивания изображений для spec_id {spec_id}: {e}")
                public_urls = []
            public_url_mapping = {item[0]: url for item, url in zip(images_list, public_urls)}
            images_url_list = [
                public_url_mapping.get(img_id) for img_id in images_ids if public_url_mapping.get(img_id)
            ]
        else:
            images_url_list = []

        created_by = spec.get("relationships", {}).get("createdBy", {}).get("data")
        tags = spec.get("relationships", {}).get("tags", {}).get("data", [])

        spec_variants = spec.get("relationships", {}).get("specVariants", {}).get("data", [])
        if not isinstance(spec_variants, list):
            spec_variants = [spec_variants] if spec_variants else []
        
        # Преобразуем specVariants в JSON-строку для сохранения полного набора вариантов
        specvariants_data = json.dumps(spec_variants)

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
                    resource_type,              # 2 тип ресурса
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
                resource_type,             # 2 тип ресурса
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
        try:
            async with self.pool.acquire() as connection:
                async with connection.transaction():
                    update_query = """
                    INSERT INTO specifications (
                        key, id, resource_type, title, description, status, created_at, updated_at, public,
                        max_price, min_price, have_invalid_variant_price, video_url, revision, category_id,
                        images_ids, images_urls, created_by, tags, specvariants_id, specvariants_type
                    )
                    VALUES (
                        $1, $2, $3, $4, $5, $6, $7, $8,
                        $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21
                    )
                    ON CONFLICT (key) DO UPDATE
                    SET id = EXCLUDED.id,
                        resource_type = EXCLUDED.resource_type,
                        title = EXCLUDED.title,
                        description = EXCLUDED.description,
                        status = EXCLUDED.status,
                        created_at = EXCLUDED.created_at,
                        updated_at = EXCLUDED.updated_at,
                        public = EXCLUDED.public,
                        max_price = EXCLUDED.max_price,
                        min_price = EXCLUDED.min_price,
                        have_invalid_variant_price = EXCLUDED.have_invalid_variant_price,
                        video_url = EXCLUDED.video_url,
                        revision = EXCLUDED.revision,
                        category_id = EXCLUDED.category_id,
                        images_ids = EXCLUDED.images_ids,
                        images_urls = EXCLUDED.images_urls,
                        created_by = EXCLUDED.created_by,
                        tags = EXCLUDED.tags,
                        specvariants_id = EXCLUDED.specvariants_id,
                        specvariants_type = EXCLUDED.specvariants_type
                    """
                    await connection.executemany(update_query, records)

                    if self.remote_ids:
                        delete_query = "DELETE FROM specifications WHERE NOT (id = ANY($1))"
                        await connection.execute(delete_query, self.remote_ids)
                    else:
                        logging.warning("Список идентификаторов пуст, удаление записей пропущено.")
        except Exception as e:
            logging.exception(f"Ошибка при обновлении БД: {e}")

    @classmethod
    async def start_sync(cls):
        # load_dotenv('.env', override=True)
        access_token, refresh_token, BASE_URL, headers = auth_pasiflora.get_connection_data()

        pool = await db_utils.init_db_pool()
        async with pool.acquire() as connection:
            await connection.execute(CREATE_SPECIFICATIONS_TABLE_SQL)
        instance = cls(pool, interval, BASE_URL, headers)
        asyncio.create_task(start_synchronizer(instance))
        return instance

bouquets_recipes_instance = None

async def init_bouquets_recipes():
    global bouquets_recipes_instance
    await asyncio.sleep(10)
    bouquets_recipes_instance = await BouquetsSpecifications.start_sync()
    return logging.info(f"bouquets_recipes_instance подключен")