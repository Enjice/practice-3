import asyncio
from unittest.mock import patch

import httpx
import pytest
from main import app, warehouse


@pytest.mark.parametrize('status,available,expected',
                         [(200, True, 200), (200, False, 200), (400, None, 400), (404, None, 404), (503, None, 503)])
def test_availability(status, available, expected):
    async def run():
        async def request(sku, quantity):
            return httpx.Response(status, json={'available': available})

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            with patch.object(warehouse, 'request', request):
                response = await client.get('/parts/P-42/availability?quantity=3')
                assert response.status_code == expected
                assert response.json()['available'] is available

    asyncio.run(run())


def test_slow_warehouse():
    async def run():
        started = asyncio.Event()
        count = 0

        async def request(sku, quantity):
            nonlocal count
            count += 1
            if count == 3:
                started.set()
            await asyncio.sleep(10)

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            with patch.object(warehouse, 'request', request):
                tasks = [asyncio.create_task(client.get('/parts/P-42/availability?quantity=3')) for _ in range(3)]
                await asyncio.wait_for(started.wait(), 1)
                order = await asyncio.wait_for(client.get('/orders/1'), 0.5)
                assert order.status_code == 200
                assert order.json()['number'] == 1
                assert all(not task.done() for task in tasks)
                extra = await client.get('/parts/P-42/availability?quantity=3')
                assert extra.status_code == 503
                for response in await asyncio.gather(*tasks):
                    assert response.status_code == 504
                    assert response.json()['available'] is None
                assert warehouse.active == 0

    asyncio.run(run())


def test_connection_error():
    async def run():
        async def request(sku, quantity):
            raise httpx.ConnectError('offline')

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            with patch.object(warehouse, 'request', request):
                response = await client.get('/parts/P-42/availability?quantity=3')
                assert response.status_code == 503
                assert response.json()['available'] is None
            assert (await client.get('/orders/99')).status_code == 404
            assert (await client.get('/parts/P-42/availability?quantity=0')).status_code == 422

    asyncio.run(run())
