import json
import threading
from views import redis_tool

semaphore = threading.Semaphore(1)
def get_stocks():
    # with semaphore:
        golpe_stocks = redis_tool.get_redis_golpe_stocks()
        return json.loads(golpe_stocks)

def set_stocks(stocks):
    # with semaphore:
        golpe_stocks_str = json.dumps(stocks)
        redis_tool.set_redis_golpe_stocks(golpe_stocks_str)

def deleted_stock(code):
    # with semaphore:
        golpe_stocks = get_stocks()
        golpe_stocks = list(filter(lambda stock: stock[0] != code,golpe_stocks))
        set_stocks(golpe_stocks)

def update_stock_notice(code):

    # with semaphore:
        golpe_stocks = get_stocks()
        def map_func(stock):
            if stock[0] == code:
                modified = stock.copy()  # 避免修改原列表
                modified[-1] = 1
                return modified
            else:
                return stock
        set_stocks(list(map(map_func, golpe_stocks)))


def get_callAuction_stocks():
    # with semaphore:
    callAuction_stocks = redis_tool.get_redis_callAuction_stocks()
    return json.loads(callAuction_stocks)

def set_callAuction_stocks(stocks):
    # with semaphore:
    callAuction_stocks_str = json.dumps(stocks)
    redis_tool.set_redis_callAuction_stocks(callAuction_stocks_str)

def update_callAuction_stock_notice(code):

    # with semaphore:
    callAuction_stocks = get_callAuction_stocks()
    def map_func(stock):
        if stock[0] == code:
            modified = stock.copy()  # 避免修改原列表
            modified[-2] = 1
            return modified
        else:
            return stock
    set_callAuction_stocks(list(map(map_func, callAuction_stocks)))

def update_callAuction_stock_buy(code, index,value):

    # with semaphore:
    callAuction_stocks = get_callAuction_stocks()
    def map_func(stock):
        if stock[0] == code:
            modified = stock.copy()  # 避免修改原列表
            modified[index] = value
            return modified
        else:
            return stock
    set_callAuction_stocks(list(map(map_func, callAuction_stocks)))

