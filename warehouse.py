import asyncio
from urllib.parse import quote

import httpx
from config import WAREHOUSE_URL, WAREHOUSE_TIMEOUT, WAREHOUSE_LIMIT


class WarehouseClient:
    def __init__(self):
        self.active = 0

    async def check(self, sku, quantity):
        if self.active >= WAREHOUSE_LIMIT:
            return self.result(sku, quantity, None, 'Сервис проверки перегружен'), 503
        self.active += 1
        try:
            response = await asyncio.wait_for(self.request(sku, quantity), WAREHOUSE_TIMEOUT)
            if response.status_code == 400:
                return self.result(sku, quantity, None, 'Некорректный запрос'), 400
            if response.status_code == 404:
                return self.result(sku, quantity, None, 'Неизвестный артикул'), 404
            if response.status_code != 200:
                return self.result(sku, quantity, None, 'Склад недоступен'), 503
            data = response.json()
            if not isinstance(data, dict) or type(data.get('available')) is not bool:
                return self.result(sku, quantity, None, 'Некорректный ответ склада'), 503
            available = data['available']
            message = 'Запчастей достаточно' if available else 'Запчастей недостаточно'
            return self.result(sku, quantity, available, message), 200
        except (asyncio.TimeoutError, httpx.TimeoutException):
            return self.result(sku, quantity, None, 'Склад не ответил вовремя'), 504
        except (httpx.RequestError, ValueError):
            return self.result(sku, quantity, None, 'Не удалось проверить наличие'), 503
        finally:
            self.active -= 1

    async def request(self, sku, quantity):
        url = f'{WAREHOUSE_URL.rstrip("/")}/v1/parts/{quote(sku, safe="")}/availability'
        async with httpx.AsyncClient(timeout=WAREHOUSE_TIMEOUT) as client:
            return await client.get(url, params={'quantity': quantity})

    def result(self, sku, quantity, available, message):
        return {'sku': sku, 'quantity': quantity, 'available': available, 'message': message}
