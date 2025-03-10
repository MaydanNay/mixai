import logging
import time
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
from services.UserMessageHandler import user_message_handler

# Настройка логирования: подробные временные метки, уровень INFO
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)

def simulate_user(user_id, base_delays, messages):
    """
    Эмуляция отправки сообщений от одного пользователя.
    base_delays – базовые задержки (в секундах) для отправки сообщений;
    messages – список сообщений.
    Случайное отклонение до ±0.5 сек добавлено для имитации реальных условий.
    Логируется нумерация отправленных сообщений.
    """
    start_time = time.time()
    message_count = 0
    total_messages = len(messages)
    for base_delay, message in zip(base_delays, messages):
        # Добавляем случайное отклонение
        delay = base_delay + random.uniform(-0.5, 0.5)
        sleep_time = delay - (time.time() - start_time)
        if sleep_time > 0:
            time.sleep(sleep_time)
        message_count += 1
        user_message_handler.add_message(user_id, user_message=message)
        logging.info(f"[{user_id}] Сообщение {message_count}/{total_messages} отправлено: '{message}' (через {delay:.2f} сек)")
    logging.info(f"[{user_id}] Все {total_messages} сообщений отправлены.")

def run_test():
    num_users = 1000
    futures = []
    
    # Пул для эмуляции одновременной отправки сообщений от 1000 пользователей
    with ThreadPoolExecutor(max_workers=1000) as executor:
        for i in range(1, num_users + 1):
            user_id = f"user_{i}"
            # Случайно выбираем количество сообщений: 2 или 3
            if random.choice([True, False]):
                base_delays = [3, 7]  # примерно через 3 и 7 секунд
                messages = [
                    f"Привет от {user_id} (сообщение 1)",
                    f"Как дела, бро? {user_id} (сообщение 2)"
                ]
            else:
                base_delays = [3, 9, 11]  # примерно через 3, 9 и 11 секунд
                messages = [
                    f"Привет от {user_id} (сообщение 1)",
                    f"Как дела, бро? {user_id} (сообщение 2)",
                    f"Что делаешь? {user_id} (сообщение 3)"
                ]
            futures.append(executor.submit(simulate_user, user_id, base_delays, messages))
    
        # Ожидаем завершения всех эмуляций отправки сообщений
        for future in as_completed(futures):
            try:
                future.result()
            except Exception as exc:
                logging.error(f"Ошибка в потоке: {exc}")
    
    logging.info("Все пользовательские сообщения отправлены.")
    
    # Принудительно завершаем все активные пакеты (если batch_timeout ещё не наступил)
    if hasattr(user_message_handler, 'flush_all'):
        user_message_handler.flush_all()
        logging.info("Активные пакеты завершены вызовом flush_all().")
    
    # Ждем, пока все пакеты будут обработаны (с максимальным таймаутом 60 секунд)
    user_message_handler.wait_for_all_batches(timeout=60)
    logging.info("Все пакеты обработаны. Дополнительное ожидание для завершения обработки...")
    
    # Дополнительное время для обработки (можно увеличить, если требуется)
    time.sleep(60)
    logging.info("Тест завершен.")
