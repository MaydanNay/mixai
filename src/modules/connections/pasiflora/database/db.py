import logging

async def bouquets_showcase_update_db(pool, records: list[tuple], remote_ids) -> None:
    if not records:
        logging.info("Нет данных для обновления БД pasiflora.bouquets_showcase.")
        return
    try:
        async with pool.acquire() as connection:
            async with connection.transaction():
                update_query = """
                    INSERT INTO pasiflora.bouquets_showcase (agent_id,
                        bouquet_id, bouquet_type, bouquet_title, bouquet_description, bouquet_qty, bouquet_height, bouquet_width, 
                        bouquet_amount, bouquet_sale_amount, bouquet_true_sale_amount, bouquet_status, bouquet_doc_no, bouquet_created_at, 
                        bouquet_updated_at, bouquet_on_window_at, bouquet_completed_at, bouquet_public, bouquet_discount, bouquet_discount_type, 
                        bouquet_markup, bouquet_markup_type, bouquet_revision, bouquet_barcode,

                        store_id, created_by, updated_by, images_ids, images_urls
                    )
                    VALUES (
                        $1, $2, $3, $4, $5, $6, $7, $8, $9,
                        $10, $11, $12, $13, $14, $15,
                        $16, $17, $18, $19, $20, $21, $22,
                        $23, $24, $25, $26, $27, $28, $29
                    )
                    ON CONFLICT (bouquet_id) DO UPDATE
                    SET agent_id = EXCLUDED.agent_id,
                        bouquet_type = EXCLUDED.bouquet_type,
                        bouquet_title = EXCLUDED.bouquet_title,
                        bouquet_description = EXCLUDED.bouquet_description,
                        bouquet_qty = EXCLUDED.bouquet_qty,
                        bouquet_height = EXCLUDED.bouquet_height,
                        bouquet_width = EXCLUDED.bouquet_width,
                        bouquet_amount = EXCLUDED.bouquet_amount,
                        bouquet_sale_amount = EXCLUDED.bouquet_sale_amount,
                        bouquet_true_sale_amount = EXCLUDED.bouquet_true_sale_amount,
                        bouquet_status = EXCLUDED.bouquet_status,
                        bouquet_doc_no = EXCLUDED.bouquet_doc_no,
                        bouquet_created_at = EXCLUDED.bouquet_created_at,
                        bouquet_updated_at = EXCLUDED.bouquet_updated_at,
                        bouquet_on_window_at = EXCLUDED.bouquet_on_window_at,
                        bouquet_completed_at = EXCLUDED.bouquet_completed_at,
                        bouquet_public = EXCLUDED.bouquet_public,
                        bouquet_discount = EXCLUDED.bouquet_discount,
                        bouquet_discount_type = EXCLUDED.bouquet_discount_type,
                        bouquet_markup = EXCLUDED.bouquet_markup,
                        bouquet_markup_type = EXCLUDED.bouquet_markup_type,
                        bouquet_revision = EXCLUDED.bouquet_revision,
                        bouquet_barcode = EXCLUDED.bouquet_barcode,

                        store_id = EXCLUDED.store_id,
                        created_by = EXCLUDED.created_by,
                        updated_by = EXCLUDED.updated_by,
                        images_ids = EXCLUDED.images_ids,
                        images_urls = EXCLUDED.images_urls;

                """
                await connection.executemany(update_query, records)
                if remote_ids:
                    delete_query = """
                        DELETE FROM pasiflora.bouquets_showcase WHERE NOT (bouquet_id = ANY($1))
                    """
                    await connection.execute(delete_query, remote_ids)
                else:
                    logging.warning("Список идентификаторов букетов из витрины пуст, удаление записей пропущено.")
    except Exception as e:
        logging.exception(f"Ошибка при обновлении БД pasiflora.bouquets_showcase: {e}")

async def showcase_compositions_update_db(pool, records: list[tuple]):
    if not records:
        logging.info("Нет данных о составе букетов для обновления БД pasiflora.bouquets_showcase.")
        return
    try:
        async with pool.acquire() as connection:
            async with connection.transaction():
                update_query = """
                    UPDATE pasiflora.bouquets_showcase
                    SET included_compositions = $1,
                        included_composition_item_type = $2,
                        included_composition_item_id = $3
                    WHERE bouquet_id = $4;
                """
                if records:
                    await connection.executemany(update_query, records)
                else:
                    logging.warning("Список идентификаторов составов букета из bouquets_showcase пуст, удаление записей пропущено.")
    except Exception as e:
        logging.exception(f"Ошибка при обновлении данных о составе букетов БД pasiflora.bouquets_showcase: {e}")

async def bouquets_recipes_update_db(pool, records: list[tuple], remote_ids):
    if not records:
        logging.info("Нет данных для обновления БД pasiflora.specifications.")
        return
    try:
        async with pool.acquire() as connection:
            async with connection.transaction():
                update_query = """
                    INSERT INTO pasiflora.specifications (agent_id,
                        key, id, resource_type, title, description, status, created_at, updated_at, public,
                        max_price, min_price, have_invalid_variant_price, video_url, revision, category_id,
                        images_ids, images_urls, created_by, tags, specvariants_id, specvariants_type
                    )
                    VALUES (
                        $1, $2, $3, $4, $5, $6, $7, $8,
                        $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22
                    )
                    ON CONFLICT (key) DO UPDATE
                    SET agent_id = EXCLUDED.agent_id,
                        id = EXCLUDED.id,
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
                if records:
                    await connection.executemany(update_query, records)
                if remote_ids:
                    delete_query = "DELETE FROM pasiflora.specifications WHERE NOT (id = ANY($1))"
                    await connection.execute(delete_query, remote_ids)
                else:
                    logging.warning("Список идентификаторов букетов из specifications пуст, удаление записей пропущено.")
    except Exception as e:
        logging.exception(f"Ошибка при обновлении БД pasiflora.specifications: {e}")

async def specifications_compositions_update_db(pool, records: list[tuple]):
    if not records:
        logging.info("Нет данных о составе букетов для обновления БД pasiflora.specifications.")
        return
    try:
        async with pool.acquire() as connection:
            async with connection.transaction():
                update_query = """
                UPDATE pasiflora.specifications
                SET included_variant_type = $1,
                    included_variant_id = $2,
                    included_variant_title = $3,
                    included_compositions = $4,
                    included_price = $5,
                    included_composition_item_type = $6,
                    included_composition_item_id = $7
                WHERE key = $8;
                """
                if records:
                    await connection.executemany(update_query, records)
                else:
                    logging.warning("Список идентификаторов составов букета из specifications пуст, удаление записей пропущено.")
    except Exception as e:
        logging.exception(f"Ошибка при обновлении данных о составе букетов БД pasiflora.specifications: {e}")

async def categories_update_db(pool, records: list[tuple], remote_ids):
    if not records:
        logging.info("Нет данных для обновления БД pasiflora.categories.")
        return
    try:
        async with pool.acquire() as connection:
            async with connection.transaction():
                update_query = """
                INSERT INTO pasiflora.categories (agent_id,
                    id, type, title, status, path, path_ids, color,
                    count_public_items, deleted, revision, parent,
                    group_info, links
                )
                VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14
                )
                ON CONFLICT (id) DO UPDATE
                SET agent_id = EXCLUDED.agent_id,
                    type = EXCLUDED.type,
                    title = EXCLUDED.title,
                    status = EXCLUDED.status,
                    path = EXCLUDED.path,
                    path_ids = EXCLUDED.path_ids,
                    color = EXCLUDED.color,
                    count_public_items = EXCLUDED.count_public_items,
                    deleted = EXCLUDED.deleted,
                    revision = EXCLUDED.revision,
                    parent = EXCLUDED.parent,
                    group_info = EXCLUDED.group_info,
                    links = EXCLUDED.links;
                """
                await connection.executemany(update_query, records)
                if remote_ids:
                    delete_query = "DELETE FROM pasiflora.categories WHERE NOT (id = ANY($1))"
                    await connection.execute(delete_query, remote_ids)
                else:
                    logging.warning("Список идентификаторов категорий пуст, удаление записей пропущено.")
    except Exception as e:
        logging.exception(f"Ошибка при обновлении БД pasiflora.categories: {e}")

async def items_catalog_update_db(pool, records: list[tuple], remote_ids):
    if not records:
        logging.info("Нет данных для обновления БД pasiflora.items_catalog.")
        return
    try:
        async with pool.acquire() as connection:
            async with connection.transaction():
                update_query = """
                INSERT INTO pasiflora.items_catalog (agent_id,
                    id, type, item_id, item_type, title, active_points, min_price, max_price,
                    updated_at, public, fractional, revision, deleted, category_id, category_title, images_ids, images_urls
                )
                VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18
                )
                ON CONFLICT (id) DO UPDATE 
                SET agent_id = EXCLUDED.agent_id,
                    type = EXCLUDED.type,
                    item_id = EXCLUDED.item_id,
                    item_type = EXCLUDED.item_type,
                    title = EXCLUDED.title,
                    active_points = EXCLUDED.active_points,
                    min_price = EXCLUDED.min_price,
                    max_price = EXCLUDED.max_price,
                    updated_at = EXCLUDED.updated_at,
                    public = EXCLUDED.public,
                    fractional = EXCLUDED.fractional,
                    revision = EXCLUDED.revision,
                    deleted = EXCLUDED.deleted,
                    category_id = EXCLUDED.category_id,
                    category_title = EXCLUDED.category_title,
                    images_ids = EXCLUDED.images_ids,
                    images_urls = EXCLUDED.images_urls;
                """
                await connection.executemany(update_query, records)
                if remote_ids:
                    delete_query = "DELETE FROM pasiflora.items_catalog WHERE NOT (id = ANY($1))"
                    await connection.execute(delete_query, remote_ids)
                else:
                    logging.warning("Список идентификаторов товаров пуст, удаление записей пропущено.")
    except Exception as e:
        logging.exception(f"Ошибка при обновлении БД pasiflora.items_catalog: {e}")

async def order_update_db(pool, records: list[tuple], remote_ids):
    if not records:
        logging.info("Нет данных для обновления БД pasiflora.orders.")
        return
    try:
        async with pool.acquire() as connection:
            async with connection.transaction():
                update_query = """
                INSERT INTO pasiflora.orders (agent_id,
                    id, order_type, status, order_date, doc_no, description, budget, due_time,
                    delivery, delivery_comments, delivery_city, delivery_street, delivery_house,
                    delivery_apartment, delivery_building, delivery_time_from, delivery_time_to,
                    delivery_contact, delivery_phone_number, created_at, updated_at, updated_status_at,
                    modified_at, fiscal, fiscalized, by_bonuses, posted, posted_at, cancel_comment,
                    total_amount, payments_amount, is_external, external_id, delivery_status,
                    fiscalized_at, revision, amo_lead_id, delivery_phone_code, source_id, store_id,
                    customer_id, posted_by_id, created_by_id, locked_by_id, pending_payments, self_link
                )
                VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8,
                    $9, $10, $11, $12, $13,
                    $14, $15, $16, $17,
                    $18, $19, $20, $21, $22,
                    $23, $24, $25, $26, $27, $28,
                    $29, $30, $31, $32, $33,
                    $34, $35, $36, $37, $38, $39,
                    $40, $41, $42, $43, $44, $45, $46, $47
                )
                ON CONFLICT (id) DO UPDATE
                SET agent_id = EXCLUDED.agent_id,
                    order_type = EXCLUDED.order_type,
                    status = EXCLUDED.status,
                    order_date = EXCLUDED.order_date,
                    doc_no = EXCLUDED.doc_no,
                    description = EXCLUDED.description,
                    budget = EXCLUDED.budget,
                    due_time = EXCLUDED.due_time,
                    delivery = EXCLUDED.delivery,
                    delivery_comments = EXCLUDED.delivery_comments,
                    delivery_city = EXCLUDED.delivery_city,
                    delivery_street = EXCLUDED.delivery_street,
                    delivery_house = EXCLUDED.delivery_house,
                    delivery_apartment = EXCLUDED.delivery_apartment,
                    delivery_building = EXCLUDED.delivery_building,
                    delivery_time_from = EXCLUDED.delivery_time_from,
                    delivery_time_to = EXCLUDED.delivery_time_to,
                    delivery_contact = EXCLUDED.delivery_contact,
                    delivery_phone_number = EXCLUDED.delivery_phone_number,
                    created_at = EXCLUDED.created_at,
                    updated_at = EXCLUDED.updated_at,
                    updated_status_at = EXCLUDED.updated_status_at,
                    modified_at = EXCLUDED.modified_at,
                    fiscal = EXCLUDED.fiscal,
                    fiscalized = EXCLUDED.fiscalized,
                    by_bonuses = EXCLUDED.by_bonuses,
                    posted = EXCLUDED.posted,
                    posted_at = EXCLUDED.posted_at,
                    cancel_comment = EXCLUDED.cancel_comment,
                    total_amount = EXCLUDED.total_amount,
                    payments_amount = EXCLUDED.payments_amount,
                    is_external = EXCLUDED.is_external,
                    external_id = EXCLUDED.external_id,
                    delivery_status = EXCLUDED.delivery_status,
                    fiscalized_at = EXCLUDED.fiscalized_at,
                    revision = EXCLUDED.revision,
                    amo_lead_id = EXCLUDED.amo_lead_id,
                    delivery_phone_code = EXCLUDED.delivery_phone_code,
                    source_id = EXCLUDED.source_id,
                    store_id = EXCLUDED.store_id,
                    customer_id = EXCLUDED.customer_id,
                    posted_by_id = EXCLUDED.posted_by_id,
                    created_by_id = EXCLUDED.created_by_id,
                    locked_by_id = EXCLUDED.locked_by_id,
                    pending_payments = EXCLUDED.pending_payments,
                    self_link = EXCLUDED.self_link;
                """
                await connection.executemany(update_query, records)

                if remote_ids:
                    delete_query = "DELETE FROM pasiflora.orders WHERE NOT (id = ANY($1))"
                    await connection.execute(delete_query, remote_ids)
                else:
                    logging.warning("Список идентификаторов заказов пуст, удаление записей пропущено.")
    except Exception as e:
        logging.exception(f"Ошибка при обновлении БД pasiflora.orders: {e}")

async def customets_update_db(pool, records: list[tuple], remote_ids):
    if not records:
        logging.info("Нет данных для обновления БД pasiflora.customers.")
        return
    try:
        async with pool.acquire() as connection:
            async with connection.transaction():
                query = """
                INSERT INTO pasiflora.customers (agent_id,
                    id, title, birthday, email, instagram, status, is_person, bonus_card, notes,
                    average_check, orders_amount, orders_qty, created_at, updated_at, spent_points,
                    current_points, gender, phone, revision, country_code, bonus_group_id
                )
                VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8, $9,
                    $10, $11, $12, $13, $14, $15,
                    $16, $17, $18, $19, $20, $21, $22
                )
                ON CONFLICT (id) DO UPDATE SET
                    agent_id = EXCLUDED.agent_id,
                    title = EXCLUDED.title,
                    birthday = EXCLUDED.birthday,
                    email = EXCLUDED.email,
                    instagram = EXCLUDED.instagram,
                    status = EXCLUDED.status,
                    is_person = EXCLUDED.is_person,
                    bonus_card = EXCLUDED.bonus_card,
                    notes = EXCLUDED.notes,
                    average_check = EXCLUDED.average_check,
                    orders_amount = EXCLUDED.orders_amount,
                    orders_qty = EXCLUDED.orders_qty,
                    created_at = EXCLUDED.created_at,
                    updated_at = EXCLUDED.updated_at,
                    spent_points = EXCLUDED.spent_points,
                    current_points = EXCLUDED.current_points,
                    gender = EXCLUDED.gender,
                    phone = EXCLUDED.phone,
                    revision = EXCLUDED.revision,
                    country_code = EXCLUDED.country_code,
                    bonus_group_id = EXCLUDED.bonus_group_id;
                """
                if records:
                    await connection.executemany(query, records)
                if remote_ids:
                    delete_query = "DELETE FROM pasiflora.customers WHERE NOT (id = ANY($1))"
                    await connection.execute(delete_query, remote_ids)
                else:
                    logging.warning("Список идентификаторов клиентов пуст, удаление записей пропущено.")
    except Exception as e:
        logging.exception(f"Ошибка при обновлении БД pasiflora.customers: {e}")
