import os
import logging
from logging.handlers import TimedRotatingFileHandler

class LoggingConfigurator:
    def __init__(self):
        self.logs_dir = os.path.join(os.getcwd(), 'logs')
        os.makedirs(self.logs_dir, exist_ok=True)
        
        self.app_log_file = os.path.join(self.logs_dir, 'startup.log')
        self.developer_log_file = os.path.join(self.logs_dir, 'developer.log')
        self.formatter = logging.Formatter('%(levelname)s - %(message)s')
        self.formatter_file = logging.Formatter('%(asctime)s - %(levelname)s - %(pathname)s - %(message)s')

    class DebugFilter(logging.Filter):
        def filter(self, record):
            """
            Фильтр, пропускающий только сообщения уровня DEBUG.
            """
            return record.levelno == logging.DEBUG

    def setup(self):
        """
        Настраивает логирование:
          - Устанавливает глобальный уровень логирования DEBUG.
          - Удаляет все ранее добавленные обработчики.
          - Добавляет консольный обработчик (INFO и выше).
          - Добавляет файловые обработчики с ротацией:
              * startup.log: INFO и выше, ротация ежедневно, хранение 7 файлов.
              * developer.log: только DEBUG, ротация ежедневно, хранение 7 файлов.
        """
        logger = logging.getLogger()
        logger.setLevel(logging.DEBUG)

        # Удаляем все ранее добавленные обработчики
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)

        # Обработчик для консоли: INFO и выше (DEBUG не показывается)
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(self.formatter)
        logger.addHandler(console_handler)

        # Обработчик для логов приложения: INFO и выше (startup.log)
        file_handler = TimedRotatingFileHandler(
            self.app_log_file,
            when='D',
            interval=1,
            backupCount=7,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(self.formatter_file)
        logger.addHandler(file_handler)

        # Обработчик для логов DEBUG: только DEBUG (developer.log)
        dev_handler = TimedRotatingFileHandler(
            self.developer_log_file,
            when='D',
            interval=1,
            backupCount=7,
            encoding='utf-8'
        )
        dev_handler.setLevel(logging.DEBUG)
        dev_handler.setFormatter(self.formatter_file)
        dev_handler.addFilter(self.DebugFilter())
        logger.addHandler(dev_handler)

log = LoggingConfigurator()
