import asyncio
import logging
import json
import database.db_utils as db_utils
from AI_pasiflora_specialist.api.PasifloraToken import auth_pasiflora
from AI_pasiflora_specialist.api.PasifloraSynchronizer import PasifloraSynchronizer, start_synchronizer

class BouquetsComposition(PasifloraSynchronizer):

    def __init__(self, pool, interval, base_url, headers):
        super().__init__(pool, interval, base_url, headers)

    def extract_included_params(self, included):

        # 1. Собираем словарь для быстрого поиска inventory-items по id
        inventory_lookup = {
            item.get("id"): item
            for item in included
            if item.get("type") == "inventory-items"
        }
        
        # 2. Собираем данные по ценам
        price_details_by_spec_variant_item = {}
        
        # Собираем родительские данные из specification-variant-prices
        price_item_id_to_parent_data = {}
        for item in included:
            item_type = item.get("type")

            if item_type == "specification-variant-item-prices":
                spec_variant_item_id = (
                    item.get("relationships", {})
                        .get("specVariant", {})
                        .get("data", {})
                        .get("id")
                )
                price_detail = {
                    "priceValue": item.get("attributes", {}).get("priceValue"),
                    "price_item_id": item.get("id")
                }
                price_details_by_spec_variant_item.setdefault(spec_variant_item_id, []).append(price_detail)
            
            elif item_type == "specification-variant-prices":

                # Родительские данные (все поля, но нам потом нужны только priceValue и compositionPrice)
                parent_attrs = item.get("attributes", {})
                # Получаем список price-item, которым родитель принадлежит
                price_items_data = (
                    item.get("relationships", {})
                        .get("specVariantItemPrices", {})
                        .get("data", [])
                )
                for p in price_items_data:
                    pid = p.get("id")
                    price_item_id_to_parent_data[pid] = parent_attrs

        # Добавляем родительские данные к price-item, если они есть
        for spec_variant_item_id, price_list in price_details_by_spec_variant_item.items():
            for detail in price_list:
                pid = detail.get("price_item_id")
                if pid in price_item_id_to_parent_data:
                    detail["parent_price"] = price_item_id_to_parent_data[pid]
                    
        # 3. Извлекаем родительские цены отдельно и удаляем их из price details
        extracted_prices = {}
        for spec_variant_item_id, price_list in price_details_by_spec_variant_item.items():
            for detail in price_list:
                if "parent_price" in detail:
                    parent_data = detail["parent_price"]

                    # Оставляем только priceValue и compositionPrice из родительских данных
                    filtered = {
                        "priceValue": parent_data.get("priceValue"),
                        "compositionPrice": parent_data.get("compositionPrice")
                    }
                    extracted_prices.setdefault(spec_variant_item_id, []).append(filtered)
                    # Удаляем родительские данные из price detail
                    del detail["parent_price"]

        # 4. Переменные для сохранения variant и specItems (как раньше)
        included_variant_type = None
        included_variant_id = None
        included_variant_title = None

        included_compositions_item_types = []
        included_compositions_item_ids = []

        # 5. Обрабатываем составы (specification-variant-items)
        included_compositions = []

        for item in included:
            item_type = item.get("type")

            if item_type == "specification-variants" and included_variant_id is None:
                included_variant_type = item.get("type")
                included_variant_id = item.get("id")
                included_variant_title = item.get("attributes", {}).get("title")

            elif item_type == "specification-variant-items":
                qty = item.get("attributes", {}).get("qty")
                compositions = item.get("relationships", {}).get("item", {}).get("data")
                compositions_item_types = compositions.get("type") if compositions else None
                compositions_item_ids = compositions.get("id") if compositions else None

                # Если title отсутствует, пытаемся взять его из связанного inventory-item
                title = item.get("attributes", {}).get("title")
                if not title and compositions_item_types == "inventory-items" and compositions_item_ids in inventory_lookup:
                    title = inventory_lookup[compositions_item_ids].get("attributes", {}).get("title")
                
                # Получаем список цен для данного specification-variant-item по его id
                prices = price_details_by_spec_variant_item.get(item.get("id"), [])
                
                included_compositions.append({
                    "title": title,
                    "id": item.get("id"),
                    "qty": qty,
                    "prices": prices
                })

                # Сохраняем тип и id для каждого элемента состава
                included_compositions_item_types.append(compositions_item_types)
                included_compositions_item_ids.append(compositions_item_ids)
                
                    
        # 6. Формируем отдельный список для родительских цен (included_price)
        included_price = []
        for comp_id, prices_list in extracted_prices.items():
            included_price.append({
                "spec_variant_item_id": comp_id,
                "prices": prices_list
            })
        
        return (
            included_variant_type,
            included_variant_id,
            included_variant_title,
            included_compositions,
            included_price,
            included_compositions_item_types,
            included_compositions_item_ids
        )
    
    async def fetch_data(self):
        """
        Выбираем из БД записи с заполненным specvariants_id для обновления детальной информации.
        """
        try:
            async with self.pool.acquire() as connection:
                rows = await connection.fetch(
                    "SELECT key, specvariants_id FROM specifications WHERE specvariants_id IS NOT NULL;"
                )
            logging.info(f"Найдено записей для обновления: {len(rows)}")
            return rows
        except Exception as e:
            logging.exception("Ошибка при выборке данных: %s", e)
            return []

    async def process_data(self, rows):
        records = []
        for row in rows:
            record_id = row["key"]
            specvariants_id = row["specvariants_id"]
            detail_url = (
                f"{self.base_url}/specification-with-variants/{specvariants_id}"
                "?include=variant,specItems,specItems.item,specVariantPrices,specVariantPrices.specVariantItemPrices,variant.tags.type,variant.tags"
            )
            try:
                async with self.session.get(detail_url, headers=self.headers) as response:
                    if response.status == 200:
                        detail_data = await response.json()

                        # logging.info(json.dumps(detail_data, indent=4, ensure_ascii=False))
                        
                        included_details = detail_data.get("included", [])
                        (   included_variant_type,
                            included_variant_id,
                            included_variant_title,
                            included_compositions,
                            included_price,
                            included_compositions_item_types,
                            included_compositions_item_ids
                        ) = self.extract_included_params(included_details)
                        
                        record = (
                            included_variant_type,           # $1
                            included_variant_id,             # $2
                            included_variant_title,          # $3
                            json.dumps(included_compositions, ensure_ascii=False), # $4
                            json.dumps(included_price, ensure_ascii=False),  # $5
                            json.dumps(included_compositions_item_types, ensure_ascii=False),  # $6
                            json.dumps(included_compositions_item_ids, ensure_ascii=False),  # $7
                            record_id                        # $8
                        )
                        records.append(record)
                    else:
                        text = await response.text()
                        logging.error(f"Ошибка при получении данных для specvariants_id {specvariants_id}: {response.status} {text}")
            except Exception as e:
                logging.exception(f"Ошибка при обработке записи id {record_id}: {e}")
        
        return records
    
    async def update_db(self, records):
        """
        Обновляем записи в таблице specifications по сформированным данным.
        """
        if not records:
            logging.info("Нет данных для обновления БД.")
            return
        try:
            async with self.pool.acquire() as connection:
                async with connection.transaction():
                    update_query = """
                    UPDATE specifications
                    SET included_variant_type = $1,
                        included_variant_id = $2,
                        included_variant_title = $3,
                        included_compositions = $4,
                        included_price = $5,
                        included_composition_item_type = $6,
                        included_composition_item_id = $7
                    WHERE key = $8;
                    """
                    await connection.executemany(update_query, records)
                    # logging.info(f"База данных обновлена для {len(records)} записей.")
        except Exception as e:
            logging.exception("Ошибка при обновлении БД: %s", e)

    @classmethod
    async def start_sync(cls):
        pool = await db_utils.init_db_pool()
        auth_data = auth_pasiflora.get_connection_data()
        BASE_URL = auth_data[2]
        headers = auth_data[3]

        # Интервал синхронизации
        interval = 3*60

        instance = cls(pool, interval, BASE_URL, headers)
        asyncio.create_task(start_synchronizer(instance))
        return instance
    
bouquets_composition_instance = None

async def init_bouquets_composition():
    global bouquets_composition_instance
    await asyncio.sleep(10)
    bouquets_composition_instance = await BouquetsComposition.start_sync()
    return logging.info(f"bouquets_composition_instance подключен")