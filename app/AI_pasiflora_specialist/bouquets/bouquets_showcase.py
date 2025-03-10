import asyncio
import asyncpg
import logging
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from dateutil import parser
from utils.download_images_pasiflora import download_images_combined
import database.db_utils as db_utils
from AI_pasiflora_specialist.api.PasifloraToken import auth_pasiflora
from AI_pasiflora_specialist.api.PasifloraSynchronizer import PasifloraSynchronizer, start_synchronizer

interval = 3 * 60

# SQL-запрос для создания таблицы bouquets_showcase (УДАЛИТЬ ПЕРЕД ПРОДАКШН)
CREATE_BOUQUETS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS bouquets_showcase (
    id TEXT PRIMARY KEY,
    title TEXT,
    description TEXT,
    qty INTEGER,
    height INTEGER,
    width INTEGER,
    amount NUMERIC,
    sale_amount NUMERIC,
    true_sale_amount NUMERIC,
    status TEXT,
    doc_no TEXT,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    on_window_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    public BOOLEAN,
    discount NUMERIC,
    discount_type TEXT,
    markup NUMERIC,
    markup_type TEXT,
    revision INTEGER,
    barcode TEXT,
    bouquet_type TEXT,
    store_id TEXT,
    created_by JSONB,
    updated_by JSONB,
    spec_with_var JSONB,
    images_ids TEXT,
    images_urls TEXT
);
"""

def parse_iso_date(date_str: str) -> datetime | None:
    """Утилитарная функция для парсинга ISO-формата даты с обработкой ошибок."""
    try:
        return parser.isoparse(date_str)
    except Exception as e:
        logging.error(f"Ошибка при парсинге даты '{date_str}': {e}")
        return None

class BouquetsShowcase(PasifloraSynchronizer):

    def __init__(self, pool: asyncpg.Pool, interval: int, base_url: str, headers: dict) -> None:
        super().__init__(pool, interval, base_url, headers)
        self.bouquet_cache: dict = {}
        self.global_image_index: int = 1
        self.global_index_lock = asyncio.Lock()
        self.remote_ids: list[str] = []

    async def fetch_data(self) -> dict | None:
        filter_params = "filter[statuses]=demonstrated&include=images&page[size]=100"
        url = f"{self.base_url}/bouquets?{filter_params}"
        try:
            async with self.session.get(url, headers=self.headers) as response:
                if response.status != 200:
                    text = await response.text()
                    logging.error(f"Ошибка {response.status}: {text}")
                    return None
                return await response.json()
        except Exception as e:
            logging.error(f"Ошибка при выполнении запроса: {e}")
            return None

    async def process_data(self, data: dict) -> list:
        bouquets = data.get("data", [])
        included_images = data.get("included", [])
        image_files: dict = {}

        # Обрабатываем изображения из "included"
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
            on_window_at_dt = parse_iso_date(on_window_at_str)
            if on_window_at_dt:
                on_window_at_dt = on_window_at_dt.astimezone(ZoneInfo("Asia/Almaty"))
                if lower_bound <= on_window_at_dt <= now:
                    attributes["onWindowAt_dt"] = on_window_at_dt
                    filtered_bouquets.append(bouquet)

        # Сохраняем идентификаторы для последующего удаления отсутствующих букетов
        self.remote_ids = [bouquet.get("id") for bouquet in filtered_bouquets if bouquet.get("id")]
        tasks = [self.process_single_bouquet(bouquet, image_files) for bouquet in filtered_bouquets]
        records = await asyncio.gather(*tasks)
        return records

    async def process_single_bouquet(self, bouquet: dict, image_files: dict) -> tuple:
        attributes = bouquet.get("attributes", {})
        bouquet_id = bouquet.get("id")
        title_val = attributes.get("title")
        description = attributes.get("description")
        qty = attributes.get("qty")
        height = attributes.get("height")
        width = attributes.get("width")
        amount = attributes.get("amount")
        sale_amount = attributes.get("saleAmount")
        true_sale_amount = attributes.get("trueSaleAmount")
        status = attributes.get("status")
        doc_no = attributes.get("docNo")
        created_at_dt = parse_iso_date(attributes.get("createdAt", "")) if attributes.get("createdAt") else None
        updated_at_dt = parse_iso_date(attributes.get("updatedAt", "")) if attributes.get("updatedAt") else None
        on_window_at_dt = attributes.get("onWindowAt_dt")
        completed_at_dt = parse_iso_date(attributes.get("completedAt", "")) if attributes.get("completedAt") else None
        public_val = attributes.get("public")
        discount = attributes.get("discount")
        discount_type = attributes.get("discountType")
        markup = attributes.get("markup")
        markup_type = attributes.get("markupType")
        revision = attributes.get("revision")
        barcode = attributes.get("barcode")
        bouquet_type = bouquet.get("type")
        store_obj = bouquet.get("relationships", {}).get("store", {}).get("data")
        store_id = store_obj.get("id") if store_obj else None
        created_by = bouquet.get("relationships", {}).get("createdBy", {}).get("data")
        updated_by = bouquet.get("relationships", {}).get("updatedBy", {}).get("data")
        spec_with_var = bouquet.get("relationships", {}).get("specWithVar", {}).get("data")

        images_data = bouquet.get("relationships", {}).get("images", {}).get("data", [])
        if isinstance(images_data, dict):
            images_data = [images_data]

        images_ids = [img.get("id") for img in images_data]
        images_list = [
            (img_id, bouquet_id, title_val, bouquet_type, image_files[img_id])
            for img_id in images_ids if img_id in image_files
        ]
        images_url_list = []
        if images_list:
            async with self.global_index_lock:
                start_index = self.global_image_index
                self.global_image_index += len(images_list)
            public_urls = await asyncio.to_thread(
                download_images_combined,
                images_list,
                "bouquets_showcase_images",
                self.headers,
                start_index
            )
            public_url_mapping = {item[0]: url for item, url in zip(images_list, public_urls)}
            images_url_list = [
                public_url_mapping.get(img_id) for img_id in images_ids if public_url_mapping.get(img_id)
            ]

        return (
            bouquet_id,
            title_val,
            description,
            qty,
            height,
            width,
            amount,
            sale_amount,
            true_sale_amount,
            status,
            doc_no,
            created_at_dt,
            updated_at_dt,
            on_window_at_dt,
            completed_at_dt,
            public_val,
            discount,
            discount_type,
            markup,
            markup_type,
            revision,
            barcode,
            bouquet_type,
            store_id,
            json.dumps(created_by),
            json.dumps(updated_by),
            json.dumps(spec_with_var),
            ", ".join(images_ids) if images_ids else "",
            ", ".join(images_url_list) if images_url_list else ""
        )

    async def update_db(self, records: list[tuple]) -> None:
        async with self.pool.acquire() as connection:
            async with connection.transaction():
                update_query = """
                INSERT INTO bouquets_showcase (
                    id, title, description, qty, height, width, amount, sale_amount, true_sale_amount,
                    status, doc_no, created_at, updated_at, on_window_at, completed_at,
                    public, discount, discount_type, markup, markup_type, revision, barcode,
                    bouquet_type, store_id, created_by, updated_by, spec_with_var, images_ids, images_urls
                )
                VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8, $9,
                    $10, $11, $12, $13, $14, $15,
                    $16, $17, $18, $19, $20, $21, $22,
                    $23, $24, $25, $26, $27, $28, $29
                )
                ON CONFLICT (id) DO UPDATE
                SET title = EXCLUDED.title,
                    description = EXCLUDED.description,
                    qty = EXCLUDED.qty,
                    height = EXCLUDED.height,
                    width = EXCLUDED.width,
                    amount = EXCLUDED.amount,
                    sale_amount = EXCLUDED.sale_amount,
                    true_sale_amount = EXCLUDED.true_sale_amount,
                    status = EXCLUDED.status,
                    doc_no = EXCLUDED.doc_no,
                    created_at = EXCLUDED.created_at,
                    updated_at = EXCLUDED.updated_at,
                    on_window_at = EXCLUDED.on_window_at,
                    completed_at = EXCLUDED.completed_at,
                    public = EXCLUDED.public,
                    discount = EXCLUDED.discount,
                    discount_type = EXCLUDED.discount_type,
                    markup = EXCLUDED.markup,
                    markup_type = EXCLUDED.markup_type,
                    revision = EXCLUDED.revision,
                    barcode = EXCLUDED.barcode,
                    bouquet_type = EXCLUDED.bouquet_type,
                    store_id = EXCLUDED.store_id,
                    created_by = EXCLUDED.created_by,
                    updated_by = EXCLUDED.updated_by,
                    spec_with_var = EXCLUDED.spec_with_var,
                    images_ids = EXCLUDED.images_ids,
                    images_urls = EXCLUDED.images_urls;
                """
                await connection.executemany(update_query, records)
                if self.remote_ids:
                    delete_query = "DELETE FROM bouquets_showcase WHERE NOT (id = ANY($1))"
                    await connection.execute(delete_query, self.remote_ids)
                else:
                    logging.warning("Список идентификаторов пуст, удаление записей пропущено.")

    @classmethod
    async def start_sync(cls) -> "BouquetsShowcase":
        # load_dotenv('.env', override=True)
        access_token, refresh_token, BASE_URL, headers = auth_pasiflora.get_connection_data()
        pool = await db_utils.init_db_pool()
        async with pool.acquire() as connection:
            await connection.execute(CREATE_BOUQUETS_TABLE_SQL)
        instance = cls(pool, interval, BASE_URL, headers)
        asyncio.create_task(start_synchronizer(instance))
        return instance

bouquets_showcase_instance: BouquetsShowcase | None = None

async def init_bouquets_showcase() -> dict:
    global bouquets_showcase_instance
    await asyncio.sleep(10)
    bouquets_showcase_instance = await BouquetsShowcase.start_sync()
    return logging.info(f"bouquets_showcase_instance подключен")