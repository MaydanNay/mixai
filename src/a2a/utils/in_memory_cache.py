import time
import threading
from typing import Any, Dict, Optional

class InMemoryCache:
    """Потокобезопасный класс Singleton для управления данными кэша
    Обеспечивает существование только одного экземпляра кэша во всем приложении
    """
    _instance: Optional["InMemoryCache"] = None
    _lock: threading.Lock = threading.Lock()
    _initialized: bool = False

    def __new__(cls):
        """Переопределите __new__, чтобы контролировать создание экземпляра (паттерн Singleton).
        Использует блокировку для обеспечения безопасности потоков во время первого инстанса.

        Returns:
            Синглтон экземпляра InMemoryCache.
        """
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """Инициализация кэш-хранилища.

        Использует флаг (_initialized), чтобы эта логика выполнялась только при первом
        создании экземпляра синглтона.
        """
        if not self._initialized:
            with self._lock:
                if not self._initialized:
                    self._cache_data: Dict[str, Dict[str, Any]] = {}
                    self._ttl: Dict[str, float] = {}
                    self._data_lock: threading.Lock = threading.Lock()
                    self._initialized = True

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Устанавливает пару ключ-значение.

        Args:
            key: Ключ для данных.
            value: Данные для хранения.
            ttl: Время жизни в секундах. Если нет, срок действия данных не истекает.
        """
        with self._data_lock:
            self._cache_data[key] = value

            if ttl is not None:
                self._ttl[key] = time.time() + ttl
            else:
                if key in self._ttl:
                    del self._ttl[key]

    def get(self, key: str, default: Any = None) -> Any:
        """Получение значения, связанного с ключом.

        Args:
            key: Ключ для данных внутри сессии.
            default: Значение, которое возвращается, если сессия или ключ не найдены.

        Returns:
            Кэшированное значение или значение по умолчанию, если оно не найдено.
        """
        with self._data_lock:
            if key in self._ttl and time.time() > self._ttl[key]:
                del self._cache_data[key]
                del self._ttl[key]
                return default
            return self._cache_data.get(key, default)

    def delete(self, key: str) -> None:
        """Удаление определенной пары ключ-значение из кэша.

        Args:
            key: Ключ для удаления.

        Returns:
            True, если ключ был найден и удален, False в противном случае.
        """

        with self._data_lock:
            if key in self._cache_data:
                del self._cache_data[key]
                if key in self._ttl:
                    del self._ttl[key]
                return True
            return False

    def clear(self) -> bool:
        """Удалите все данные.

        Returns:
            True, если данные были очищены, False в противном случае.
        """
        with self._data_lock:
            self._cache_data.clear()
            self._ttl.clear()
            return True
        return False
