import asyncio
import logging

from src.bot.AI_CRM_Specialist.crm.pasiflora.utils.download_images_pasiflora import download_images_combined

# Счетчик для изображений
IMAGE_COUNTERS = {}
IMAGE_COUNTER_LOCKS = {}

async def process_images(id, title_val, type, images_ids, image_files, directory, headers):
    global IMAGE_COUNTERS, IMAGE_COUNTER_LOCKS
    if directory not in IMAGE_COUNTERS:
        IMAGE_COUNTERS[directory] = 1
        IMAGE_COUNTER_LOCKS[directory] = asyncio.Lock()

    images_list = [
        (img_id, id, title_val, type, image_files[img_id])
        for img_id in images_ids if img_id in image_files
    ]

    if images_list:
        async with IMAGE_COUNTER_LOCKS[directory]:
            start_index = IMAGE_COUNTERS[directory]
            IMAGE_COUNTERS[directory] += len(images_list)
        try:
            public_urls = await asyncio.to_thread(
                download_images_combined,
                images_list,
                directory,
                headers,
                start_index
            )
        except Exception as e:
            logging.exception(f"Ошибка скачивания изображений для spec_id {id}: {e}")
            public_urls = []
        public_url_mapping = {item[0]: url for item, url in zip(images_list, public_urls)}
        images_url_list = [
            public_url_mapping.get(img_id) for img_id in images_ids if public_url_mapping.get(img_id)
        ]
    else:
        images_url_list = []
    return images_url_list