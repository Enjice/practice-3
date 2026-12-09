from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from warehouse import WarehouseClient

app = FastAPI(title='Сервис заявок')
warehouse = WarehouseClient()
orders = {1: {'number': 1, 'sku': 'P-42', 'quantity': 3, 'status': 'Создана'}}


@app.get('/parts/{sku}/availability')
async def availability(sku: str, quantity: int = Query(..., gt=0)):
    result, status = await warehouse.check(sku, quantity)
    return JSONResponse(result, status_code=status)


@app.get('/orders/{number}')
async def get_order(number: int):
    if number not in orders:
        return JSONResponse({'message': 'Заявка не найдена'}, status_code=404)
    return orders[number]
