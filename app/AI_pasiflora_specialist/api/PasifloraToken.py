import asyncio
import aiohttp
import logging
import os
from datetime import datetime, timezone, timedelta
from dotenv import set_key

class PasifloraToken():
    def __init__(self):
        self.env_file = ".env"
        self.logger = logging.getLogger(__name__)
        
        # Данные для авторизации Pasiflora
        self.username = os.getenv('username')
        self.password = os.getenv('password')
        
        # Токены и их сроки действия
        self.access_token = os.getenv('accessToken')
        self.refresh_token = os.getenv('refreshToken')
        self.access_expire_at = None
        self.refresh_expire_at = None
        
        self.BASE_URL = "https://foryouflowersuralsk.posiflora.com/api/v1"
        self.session_url = f"{self.BASE_URL}/sessions"
        self.default_headers = {"Content-Type": "application/vnd.api+json"}
        
        # Клиентская сессия будет создана лениво
        self.session = None
        self.logger.info("Инициализация PasifloraAuth завершена")
    
    async def get_session(self):
        """
        Создаёт и возвращает сессию, если ее еще нету.
        """
        if self.session is None:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        """
        Закрывает сессию, если она создана.
        """
        if self.session:
            await self.session.close()
    
    async def login(self):
        """
        Авторизация пользователя для получения новых токенов.
        """
        self.logger.info("Попытка авторизации...")
        session = await self.get_session()
        login_data = {
            "data": {
                "type": "sessions",
                "attributes": {
                    "username": self.username,
                    "password": self.password
                }
            }
        }
        try:
            async with session.post(self.session_url, json=login_data, headers=self.default_headers) as response:
                if response.status == 200:
                    tokens = await response.json()
                    attrs = tokens['data']['attributes']
                    self.access_token = attrs.get('accessToken')
                    self.refresh_token = attrs.get('refreshToken')
                    expire_at_str = attrs.get('expireAt')
                    refresh_expire_at_str = attrs.get('refreshExpireAt')
                    
                    if expire_at_str:
                        self.access_expire_at = datetime.fromisoformat(expire_at_str)
                    if refresh_expire_at_str:
                        self.refresh_expire_at = datetime.fromisoformat(refresh_expire_at_str)
                    
                    # Сохраняем токены и сроки в .env
                    set_key(self.env_file, 'accessToken', self.access_token, quote_mode='never')
                    set_key(self.env_file, 'refreshToken', self.refresh_token, quote_mode='never')
                    os.environ['accessToken'] = self.access_token
                    os.environ['refreshToken'] = self.refresh_token
                    
                    self.logger.info("✅ Авторизация прошла успешна")
                    return True
                else:
                    text = await response.text()
                    self.logger.error(f"❌ Ошибка авторизации: {response.status}, {text}")
                    return False
        except aiohttp.ClientError as e:
            self.logger.error(f"⚠ Ошибка подключения: {e}")
            return False
    
    async def refresh_tokens(self):
        """
        Обновление токенов с использованием refreshToken.
        """
        self.logger.info("Попытка обновления токенов...")
        session = await self.get_session()
        refresh_data = {
            "data": {
                "type": "sessions",
                "attributes": {
                    "refreshToken": self.refresh_token
                }
            }
        }
        try:
            async with session.patch(self.session_url, json=refresh_data, headers=self.default_headers) as response:
                if response.status == 200:
                    tokens = await response.json()
                    attrs = tokens['data']['attributes']
                    self.access_token = attrs.get('accessToken')
                    self.refresh_token = attrs.get('refreshToken')
                    expire_at_str = attrs.get('expireAt')
                    refresh_expire_at_str = attrs.get('refreshExpireAt')
                    
                    if not self.access_token or not self.refresh_token:
                        self.logger.error("Получены пустые токены после обновления.")
                        return False
                    
                    if expire_at_str:
                        self.access_expire_at = datetime.fromisoformat(expire_at_str)
                    if refresh_expire_at_str:
                        self.refresh_expire_at = datetime.fromisoformat(refresh_expire_at_str)
                    
                    set_key(self.env_file, 'accessToken', self.access_token, quote_mode='never')
                    set_key(self.env_file, 'refreshToken', self.refresh_token, quote_mode='never')
                    os.environ['accessToken'] = self.access_token
                    os.environ['refreshToken'] = self.refresh_token
                    
                    self.logger.info("✅ Токены успешно обновлены")
                    return True
                else:
                    text = await response.text()
                    self.logger.error(f"❌ Ошибка обновления токенов: {response.status}, {text}")
                    return False
        except aiohttp.ClientError as e:
            self.logger.error(f"⚠ Ошибка подключения при обновлении токенов: {e}")
            return False
    
    def is_access_token_expired(self):
        """
        Проверка, истёк ли access token с учётом поля expireAt.
        Если expireAt не задан, токен считается просроченным.
        """
        if self.access_expire_at is None:
            self.logger.warning("⚠ access_expire_at не задан, токен считается просроченным.")
            return True
        if datetime.now(timezone.utc) >= self.access_expire_at - timedelta(minutes=5):
            self.logger.info("accessToken скоро истечёт или уже истёк.")
            return True
        self.logger.info("✅ accessToken действителен")
        return False
    
    def is_refresh_token_expired(self):
        """
        Проверка, истёк ли refresh token с учётом поля refreshExpireAt.
        Если refreshExpireAt не задан, токен считается действительным.
        """
        if self.refresh_expire_at is None:
            self.logger.warning("⚠ refresh_expire_at не задан, предполагается, что refreshToken действителен.")
            return False
        if datetime.now(timezone.utc) >= self.refresh_expire_at - timedelta(minutes=5):
            self.logger.info("⚠ refreshToken скоро истечёт или уже истёк.")
            return True
        return False
    
    async def run_auth_loop(self):
        """
        Цикл авторизации, который периодически проверяет и обновляет токены.
        """
        while True:
            try:
                if not self.refresh_token or self.is_refresh_token_expired():
                    self.logger.warning("refreshToken отсутствует или просрочен. Выполняется полная авторизация...")
                    await self.login()
                    continue
                
                if not self.access_token or self.is_access_token_expired():
                    self.logger.info("accessToken отсутствует или истёк. Попытка обновления...")
                    success = await self.refresh_tokens()
                    if not success:
                        self.logger.info("Обновление токенов не удалось, выполняется полная авторизация.")
                        await self.login()
            except Exception as e:
                self.logger.error(f"Необработанная ошибка в цикле авторизации: {e}")
            
            self.logger.info("Итерация завершена, ожидаем 30 секунд перед следующей проверкой")
            await asyncio.sleep(30)
    
    @classmethod
    def get_connection_data(cls):
        """
        Возвращает данные для подключения к API Pasiflora.
        """
        access_token = os.getenv('accessToken')
        refresh_token = os.getenv('refreshToken')
        BASE_URL = "https://foryouflowersuralsk.posiflora.com/api/v1"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/vnd.api+json"
        }
        return access_token, refresh_token, BASE_URL, headers

# Создаем экземпляр класса
auth_pasiflora = PasifloraToken()
