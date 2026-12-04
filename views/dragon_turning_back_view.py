import json
from datetime import datetime, date
from concurrent.futures import ThreadPoolExecutor, as_completed
import concurrent.futures
import matplotlib.pyplot as plt
import numpy as np
from flask import Blueprint, request, jsonify, current_app
from sqlalchemy import desc, and_
from dao import TradingCalendar, ZpFactor, LimitUpStock, MonitorBrokenBoardStock, MonitorBrokenBoardStockSchema, \
    MonitorStock
import pandas as pd
from tools import task, is_trading_day
from views import redis_tool, notice_tool
from dao import DbCacheInfo
from manger import db, create_app, redis_store
from tools import lx_date_tool, http_client
import time
from sqlalchemy import or_

MAX_WORKERS = 40
dtb = Blueprint('dtb', __name__)


@dtb.route('/HomeDingPan', methods=['GET', 'POST'])
def get_HomeDingPan_stocks():
    try:
        dateStr = request.form['date']
    except Exception as e:
        dateStr = datetime.now().strftime('%Y-%m-%d')
    limit = 5
    start = 2
    # 获取前面几天交易日
    start_date = datetime.strptime(dateStr, '%Y-%m-%d')
    pre_dates = TradingCalendar.query.filter(TradingCalendar.trade_date < start_date).order_by(
        desc(TradingCalendar.trade_date)).limit(limit).offset(start).all()
    dtb_dates = list(map(lambda dt: datetime.strftime(dt.trade_date, '%Y-%m-%d'), pre_dates))
    linking_board_stocks = _get_unique_linking_board_stocks(dtb_dates)
    stocks = sorted(linking_board_stocks, key=lambda x: x[4], reverse=True)
    return {'code': 1, 'messge': '', 'data': linking_board_stocks}


@dtb.route('/resetDB', methods=['GET', 'POST'])
def get_resetDB():
    dateStr = datetime.now().strftime('%Y-%m-%d')
    # 获取前面几天交易日
    start_date = datetime.strptime(dateStr, '%Y-%m-%d')
    pre_dates = TradingCalendar.query.filter(TradingCalendar.trade_date < start_date).order_by(
        desc(TradingCalendar.trade_date)).limit(30).offset(0).all()
    dtb_dates = list(map(lambda dt: datetime.strftime(dt.trade_date, '%Y-%m-%d'), pre_dates))
    DbCacheInfo.query.delete()
    db.session.commit()

    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(task_resetDB, date) for date in dtb_dates]
        for future in concurrent.futures.as_completed(futures):
            try:
                future.result()
            except Exception as e:
                current_app.logger.error(f"A task failed during resetDB: {e}")
                return jsonify({'code': 0, 'message': f'一个重置任务失败: {e}'})
    return {'code': 1, 'messge': '重置成功'}


@dtb.route('/ai', methods=['GET', 'POST'])
def get_ai_content():
    now = datetime.now()
    now_date = now.strftime('%Y-%m-%d')
    promot = f'''请联网搜索{now_date}前两天到现在的科技和财经领域的重要新闻，
    总结当前最受关注的几个热点领域或话题，并列出每个热点下的关键事件。
    分析这些热点可能涉及的市场板块或投资概念,
    说明这些热点事件的重要程度或影响范围'''
    pass


# 获取最近龙头
@dtb.route('/reinforcements', methods=['GET', 'POST'])
def get_reinforcements():
    try:
        dateStr = request.form['date']
        date = datetime.strptime(dateStr, '%Y-%m-%d')
        if not is_trading_day(dateStr):
            trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= date).order_by(
                desc(TradingCalendar.trade_date)).first()
            dateStr = trade.trade_date.strftime('%Y-%m-%d')
    except Exception as e:
        nowStr = datetime.now().strftime('%Y-%m-%d')
        now_date = datetime.strptime(nowStr, '%Y-%m-%d')
        trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= now_date).order_by(
            desc(TradingCalendar.trade_date)).first()
        dateStr = trade.trade_date.strftime('%Y-%m-%d')

    limit = 30
    start = 2
    # 获取前面几天交易日
    start_date = datetime.strptime(dateStr, '%Y-%m-%d')
    pre_dates = TradingCalendar.query.filter(TradingCalendar.trade_date < start_date).order_by(
        desc(TradingCalendar.trade_date)).limit(limit).offset(start).all()
    dtb_dates = list(map(lambda dt: datetime.strftime(dt.trade_date, '%Y-%m-%d'), pre_dates))
    stocks = get_reinforcements_stocks_by_date(dtb_dates)
    stocks = sorted(stocks, key=lambda x: x[4], reverse=True)

    return {'code': 1, 'messge': '', 'data': stocks}


def get_reinforcements_stocks_by_date(dates):
    linking_board_stocks_dict = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(task_reinforcements_stocks, date) for date in dates]
        for future in as_completed(futures):
            try:
                linking_board_stocks_dict.extend(future.result())

            except Exception as e:
                # In a real application, you'd use a logger.
                print(f"Error processing future in task_reinforcements_stocks: {e}")

    return deduplicate_json_array(linking_board_stocks_dict, key_index=0, timestamp_index=4)


def task_reinforcements_stocks(date):
    app = create_app('product')
    with app.app_context():
        zpfactor = ZpFactor.query.filter(ZpFactor.date == date).first()
        pre_date = TradingCalendar.query.filter(
            TradingCalendar.trade_date < datetime.strptime(date, '%Y-%m-%d')).order_by(
            desc(TradingCalendar.trade_date)).first().trade_date.strftime('%Y-%m-%d')

        now = datetime.now()
        now_date = now.strftime('%Y-%m-%d')
        now_date_str = now.strftime('%Y-%m-%d')
        if date == now_date_str or not zpfactor:
            stocks = task.get_homeDingPan(date)
            pre_stocks = list(task.task_his_all_homeDingPan(pre_date).values())[0]
            item = {'date': date}
            result = {'date': date}
            for j in range(1, 17):
                item[f'{j}板'] = 0
            max_board = 0
            for stock in stocks:
                board = stock[15]
                if 1 <= board <= 16:
                    item[f'{board}板'] += 1
                max_board = max(max_board, board)

            item['earningEffect'] = max_board
            earning_effect_stocks = list(filter(lambda stock: stock[15] == max_board, stocks))
            item['zglbStock'] = json.dumps(earning_effect_stocks,
                                           ensure_ascii=False) if earning_effect_stocks else ''
            result['zglbStock'] = item['zglbStock']
            result['earningEffect'] = max_board
            result['data'] = stock
            pre_item = {}
            for j in range(1, 17):
                pre_item[f'pre_{j}板'] = 0
            for pre_stock in pre_stocks:
                board = pre_stock[15]
                if 1 <= board <= 16:
                    pre_item[f'pre_{board}板'] += 1

            zpfactor_value = 0
            for i in range(3, 17):
                if pre_item[f'pre_{i - 1}板'] > 0 and item[f'{i}板'] > 0:
                    zpfactor_value = zpfactor_value + item[f'{i}板'] / pre_item[f'pre_{i - 1}板'] * 10

            item['zpfactor'] = round(zpfactor_value / 4, 1)
            result['zpfactor'] = round(zpfactor_value / 4, 1)
            zpfactor = ZpFactor()
            zpfactor.date = datetime.strptime(date, '%Y-%m-%d')
            zpfactor.content = json.dumps(result)
            db.session.add(zpfactor)
            db.session.commit()
            return json.loads(result['zglbStock'])
        else:
            jsons = json.loads(zpfactor.content)
            return json.loads(jsons['zglbStock'])


# 风向标
@dtb.route('/windvane', methods=['GET', 'POST'])
def get_windvane():
    try:
        dateStr = request.form['date']
        date = datetime.strptime(dateStr, '%Y-%m-%d')
        if not is_trading_day(dateStr):
            trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= date).order_by(
                desc(TradingCalendar.trade_date)).first()
            dateStr = trade.trade_date.strftime('%Y-%m-%d')
    except Exception as e:
        nowStr = datetime.now().strftime('%Y-%m-%d')
        now_date = datetime.strptime(nowStr, '%Y-%m-%d')
        trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= now_date).order_by(
            desc(TradingCalendar.trade_date)).first()
        dateStr = trade.trade_date.strftime('%Y-%m-%d')

    stocks = local_get_windvane_stock(dateStr)
    stocks = sorted(stocks, key=lambda x: (x[33], x[4]), reverse=True)
    return {'code': 1, 'messge': '', 'data': stocks}


def local_get_windvane_stock(date):
    limit = 30
    start = 2
    # 获取前面几天交易日
    start_date = datetime.strptime(date, '%Y-%m-%d')
    pre_dates = TradingCalendar.query.filter(TradingCalendar.trade_date < start_date).order_by(
        desc(TradingCalendar.trade_date)).limit(limit).offset(start).all()
    dtb_dates = list(map(lambda dt: datetime.strftime(dt.trade_date, '%Y-%m-%d'), pre_dates))
    stocks = get_windvane_stocks_by_date(dtb_dates)
    hanlde_stocks = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(task.handle_windvane_stock, stock, date) for stock in stocks]
        for future in as_completed(futures):
            try:
                if future.result() is not None:
                    stock = future.result()
                    hanlde_stocks.append(future.result())
            except Exception as e:
                # In a real application, you'd use a logger.
                print(f"Error processing future in handle_windvane_stock: {e}")
    return hanlde_stocks


def get_windvane_stocks_by_date(dates):
    linking_board_stocks_dict = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(get_windvane_stocks, date) for date in dates]
        for future in as_completed(futures):
            try:
                linking_board_stocks_dict.extend(future.result())
            except Exception as e:
                # In a real application, you'd use a logger.
                print(f"Error processing future in get_windvane_stocks: {e}")

    return deduplicate_json_array(linking_board_stocks_dict, key_index=0, timestamp_index=4)


# 龙回头
@dtb.route('/dragon_turning_back', methods=['GET', 'POST'])
def get_dragon_turning_back_stocks():
    try:
        dateStr = request.form['date']
    except Exception as e:
        dateStr = datetime.now().strftime('%Y-%m-%d')

    date = datetime.strptime(dateStr, '%Y-%m-%d')
    stocks = get_dragon_turning_back_stocks_by_date(date)
    stocks = sorted(stocks, key=lambda x: x[4], reverse=True)
    return {'code': 1, 'messge': '', 'data': stocks}





# 热点股票
@dtb.route('/hotstock', methods=['GET', 'POST'])
def get_hotstock_stocks():
    try:
        dateStr = request.form['date']
        date = datetime.strptime(dateStr, '%Y-%m-%d')
        if not is_trading_day(dateStr):
            trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= date).order_by(
                desc(TradingCalendar.trade_date)).first()
            dateStr = trade.trade_date.strftime('%Y-%m-%d')
    except Exception as e:
        nowStr = datetime.now().strftime('%Y-%m-%d')
        now_date = datetime.strptime(nowStr, '%Y-%m-%d')
        trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= now_date).order_by(
            desc(TradingCalendar.trade_date)).first()
        dateStr = trade.trade_date.strftime('%Y-%m-%d')
    try:
        hot = request.form['hot']
    except Exception as e:
        hot = None

    return local_get_hotstock_stocks(dateStr, hot)

def local_get_hotstock_stocks(dateStr, hot=None):
    date = datetime.strptime(dateStr, '%Y-%m-%d')

    stocks = get_local_hotstock_stocks_by_date(date)
    if hot is not None:
        def keep_row(row, hot):
            return row[5] == hot or (isinstance(row[12], str) and hot in row[12])
        stocks = [row for row in stocks if keep_row(row, hot)]

    stocks = sorted(stocks, key=lambda x: x[4], reverse=True)
    return {'code': 1, 'messge': '', 'data': stocks}


def get_local_hotstock_stocks_by_date(date):

    stocks = get_hotstock_stocks_by_date(date)
    return stocks


def get_hotstock_stocks_by_date(pdate):
    limit = 10
    start_date = 1
    # 获取前面几天交易日
    pre_dates = TradingCalendar.query.filter(TradingCalendar.trade_date <= pdate).order_by(
        desc(TradingCalendar.trade_date)).limit(limit).offset(start_date).all()
    dtb_dates = list(map(lambda dt: datetime.strftime(dt.trade_date, '%Y-%m-%d'), pre_dates))
    linking_board_stocks = _get_unique_linking_board_stocks(dtb_dates, [1, 2, 3, 4, 5])
    return linking_board_stocks





# brokenboard断板反包
@dtb.route('/montiorbrokenboard', methods=['GET', 'POST'])
def get_montiorbrokenboard_stocks():
    try:
        dateStr = request.form['date']
        target_date = datetime.strptime(dateStr, '%Y-%m-%d').date()
    except Exception as e:
        target_date = datetime.now().date()

    monitors = MonitorBrokenBoardStock.query.filter(
        MonitorBrokenBoardStock.date == target_date,
        MonitorBrokenBoardStock.trigger_time != None
    ).order_by(
        MonitorBrokenBoardStock.notice_time.desc(),
        MonitorBrokenBoardStock.trigger_time.desc()
    ).all()
    schema = MonitorBrokenBoardStockSchema(many=True)
    stocks = schema.dump(monitors)
    return {'code': 1, 'messge': '', 'data': stocks}

# 单阳不破
@dtb.route('/singleyang', methods=['GET', 'POST'])
def get_singleyang_stocks():
    try:
        dateStr = request.form['date']
        date = datetime.strptime(dateStr, '%Y-%m-%d')
        if not is_trading_day(dateStr):
            trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= date).order_by(
                desc(TradingCalendar.trade_date)).first()
            dateStr = trade.trade_date.strftime('%Y-%m-%d')
    except Exception as e:
        nowStr = datetime.now().strftime('%Y-%m-%d')
        now_date = datetime.strptime(nowStr, '%Y-%m-%d')
        trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= now_date).order_by(
            desc(TradingCalendar.trade_date)).first()
        dateStr = trade.trade_date.strftime('%Y-%m-%d')

    try:
        hot = request.form['hot']
    except Exception as e:
        hot = None

    return local_get_singleyang_stocks(dateStr, hot)


def local_get_singleyang_stocks(dateStr, hot=None):
    date = datetime.strptime(dateStr, '%Y-%m-%d')
    if not task.is_after_10() and dateStr == datetime.now().strftime('%Y-%m-%d'):
        nowStr = datetime.now().strftime('%Y-%m-%d')
        now_date = datetime.strptime(nowStr, '%Y-%m-%d')
        trade = TradingCalendar.query.filter(TradingCalendar.trade_date < now_date).order_by(
            desc(TradingCalendar.trade_date)).first()
        stocks = get_local_singleyang_stocks_by_date(trade.trade_date)
        if hot is not None:
            stocks = handle_hot(stocks, hot)
        stocks = sorted(stocks, key=lambda x: x[4], reverse=True)
        return {'code': 1, 'messge': '', 'data': stocks}
    stocks = get_local_singleyang_stocks_by_date(date)
    if hot is not None:
        stocks = handle_hot(stocks, hot)
    stocks = sorted(stocks, key=lambda x: x[4], reverse=True)

    return {'code': 1, 'messge': '', 'data': stocks}


def get_local_singleyang_stocks_by_date(date):
    cacheInfo = DbCacheInfo.query.filter(and_(DbCacheInfo.date == date, DbCacheInfo.type == 'singleyang')).first()
    now = datetime.now()
    if not cacheInfo:
        stocks = get_singleyang_stocks_by_date(date)
        if lx_date_tool.is_today(date.strftime('%Y-%m-%d')) and not now.hour >= 16:
            return stocks
        else:
            cacheInfo = DbCacheInfo()
            cacheInfo.date = date
            cacheInfo.content = json.dumps(stocks)
            cacheInfo.type = 'singleyang'
            db.session.add(cacheInfo)
            db.session.commit()
        return stocks
    else:
        stocks = json.loads(cacheInfo.content)
        return stocks


def get_singleyang_stocks_by_date(pdate):
    limit = 8
    start_date = 2
    # 获取前面几天交易日
    pre_dates = TradingCalendar.query.filter(TradingCalendar.trade_date <= pdate).order_by(
        desc(TradingCalendar.trade_date)).limit(limit).offset(start_date).all()
    dtb_dates = list(map(lambda dt: datetime.strftime(dt.trade_date, '%Y-%m-%d'), pre_dates))
    linking_board_stocks = _get_unique_linking_board_stocks(dtb_dates)
    stocks = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=40) as executor:
        futures = [executor.submit(task.handle_Singleyang_line, link_stock, pdate) for link_stock in
                   linking_board_stocks]
        for future in as_completed(futures):
            try:
                if future.result() is not None:
                    stocks.append(future.result())
            except Exception as e:
                pass
    return stocks


#多次试盘
@dtb.route('/multipletest', methods=['GET', 'POST'])
def get_multipletest_stocks():
    try:
        dateStr = request.form['date']
        date = datetime.strptime(dateStr, '%Y-%m-%d')
        if not is_trading_day(dateStr):
            trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= date).order_by(
                desc(TradingCalendar.trade_date)).first()
            dateStr = trade.trade_date.strftime('%Y-%m-%d')
    except Exception as e:
        nowStr = datetime.now().strftime('%Y-%m-%d')
        now_date = datetime.strptime(nowStr, '%Y-%m-%d')
        trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= now_date).order_by(
            desc(TradingCalendar.trade_date)).first()
        dateStr = trade.trade_date.strftime('%Y-%m-%d')

    try:
        hot = request.form['hot']
    except Exception as e:
        hot = None

    return local_get_multipletest_stocks(dateStr, hot)


def local_get_multipletest_stocks(dateStr, hot=None):
    date = datetime.strptime(dateStr, '%Y-%m-%d')
    if not task.is_after(13) and dateStr == datetime.now().strftime('%Y-%m-%d'):
        nowStr = datetime.now().strftime('%Y-%m-%d')
        now_date = datetime.strptime(nowStr, '%Y-%m-%d')
        trade = TradingCalendar.query.filter(TradingCalendar.trade_date < now_date).order_by(
            desc(TradingCalendar.trade_date)).first()
        stocks = get_local_multipletest_stocks_by_date(trade.trade_date)
        if hot is not None:
            stocks = handle_hot(stocks, hot)
        stocks = sorted(stocks, key=lambda x: x[4], reverse=True)
        return {'code': 1, 'messge': '', 'data': stocks}
    stocks = get_local_multipletest_stocks_by_date(date)
    if hot is not None:
        stocks = handle_hot(stocks, hot)
    stocks = sorted(stocks, key=lambda x: x[4], reverse=True)

    return {'code': 1, 'messge': '', 'data': stocks}


def get_local_multipletest_stocks_by_date(date):
    cacheInfo = DbCacheInfo.query.filter(and_(DbCacheInfo.date == date, DbCacheInfo.type == 'multipletest')).first()
    now = datetime.now()
    if not cacheInfo:
        stocks = get_multipletest_stocks_by_date(date)
        if lx_date_tool.is_today(date.strftime('%Y-%m-%d')) and not now.hour >= 16:
            return stocks
        else:
            cacheInfo = DbCacheInfo()
            cacheInfo.date = date
            cacheInfo.content = json.dumps(stocks)
            cacheInfo.type = 'multipletest'
            db.session.add(cacheInfo)
            db.session.commit()
        return stocks
    else:
        stocks = json.loads(cacheInfo.content)
        return stocks


def get_multipletest_stocks_by_date(pdate):
    limit = 10
    start_date = 2
    # 获取前面几天交易日
    pre_dates = TradingCalendar.query.filter(TradingCalendar.trade_date <= pdate).order_by(
        desc(TradingCalendar.trade_date)).limit(limit).offset(start_date).all()
    dtb_dates = list(map(lambda dt: datetime.strftime(dt.trade_date, '%Y-%m-%d'), pre_dates))
    linking_board_stocks = _get_unique_linking_board_stocks(dtb_dates,pidTypes=[1,2])
    stocks = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=40) as executor:
        futures = [executor.submit(task.handle_multipletest_line, link_stock, pdate) for link_stock in
                   linking_board_stocks]
        for future in as_completed(futures):
            try:
                if future.result() is not None:
                    stocks.append(future.result())
            except Exception as e:
                pass
    return stocks


#多次试盘
@dtb.route('/againlimitup', methods=['GET', 'POST'])
def get_againlimitup_stocks():
    try:
        dateStr = request.form['date']
        date = datetime.strptime(dateStr, '%Y-%m-%d')
        if not is_trading_day(dateStr):
            trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= date).order_by(
                desc(TradingCalendar.trade_date)).first()
            dateStr = trade.trade_date.strftime('%Y-%m-%d')
    except Exception as e:
        nowStr = datetime.now().strftime('%Y-%m-%d')
        now_date = datetime.strptime(nowStr, '%Y-%m-%d')
        trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= now_date).order_by(
            desc(TradingCalendar.trade_date)).first()
        dateStr = trade.trade_date.strftime('%Y-%m-%d')

    try:
        hot = request.form['hot']
    except Exception as e:
        hot = None

    return local_get_againlimitup_stocks(dateStr, hot)


def local_get_againlimitup_stocks(dateStr, hot=None):
    date = datetime.strptime(dateStr, '%Y-%m-%d')
    if not task.is_after(13) and dateStr == datetime.now().strftime('%Y-%m-%d'):
        nowStr = datetime.now().strftime('%Y-%m-%d')
        now_date = datetime.strptime(nowStr, '%Y-%m-%d')
        trade = TradingCalendar.query.filter(TradingCalendar.trade_date < now_date).order_by(
            desc(TradingCalendar.trade_date)).first()
        stocks = get_local_againlimitup_stocks_by_date(trade.trade_date)
        if hot is not None:
            stocks = handle_hot(stocks, hot)
        stocks = sorted(stocks, key=lambda x: x[4], reverse=True)
        return {'code': 1, 'messge': '', 'data': stocks}
    stocks = get_local_againlimitup_stocks_by_date(date)
    if hot is not None:
        stocks = handle_hot(stocks, hot)
    stocks = sorted(stocks, key=lambda x: x[4], reverse=True)

    return {'code': 1, 'messge': '', 'data': stocks}


def get_local_againlimitup_stocks_by_date(date):
    cacheInfo = DbCacheInfo.query.filter(and_(DbCacheInfo.date == date, DbCacheInfo.type == 'againlimitup')).first()
    now = datetime.now()
    if not cacheInfo:
        stocks = get_againlimitup_stocks_by_date(date)
        if lx_date_tool.is_today(date.strftime('%Y-%m-%d')) and not now.hour >= 16:
            return stocks
        else:
            cacheInfo = DbCacheInfo()
            cacheInfo.date = date
            cacheInfo.content = json.dumps(stocks)
            cacheInfo.type = 'againlimitup'
            db.session.add(cacheInfo)
            db.session.commit()
        return stocks
    else:
        stocks = json.loads(cacheInfo.content)
        return stocks


def get_againlimitup_stocks_by_date(pdate):
    limit = 3
    start_date = 2
    # 获取前面几天交易日
    pre_dates = TradingCalendar.query.filter(TradingCalendar.trade_date <= pdate).order_by(
        desc(TradingCalendar.trade_date)).limit(limit).offset(start_date).all()
    dtb_dates = list(map(lambda dt: datetime.strftime(dt.trade_date, '%Y-%m-%d'), pre_dates))

    print(dtb_dates)
    linking_board_stocks = _get_unique_linking_board_stocks(dtb_dates, pidTypes=[2])
    stocks = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=40) as executor:
        futures = [executor.submit(task.handle_againlimitup_line, link_stock, pdate) for link_stock in
                   linking_board_stocks]
        for future in as_completed(futures):
            try:
                if future.result() is not None:
                    stocks.append(future.result())
            except Exception as e:
                pass
    return stocks


# brokenboard断板反包
@dtb.route('/brokenboard', methods=['GET', 'POST'])
def get_brokenboard_stocks():
    try:
        dateStr = request.form['date']
        date = datetime.strptime(dateStr, '%Y-%m-%d')
        if not is_trading_day(dateStr):
            trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= date).order_by(
                desc(TradingCalendar.trade_date)).first()
            dateStr = trade.trade_date.strftime('%Y-%m-%d')
    except Exception as e:
        nowStr = datetime.now().strftime('%Y-%m-%d')
        now_date = datetime.strptime(nowStr, '%Y-%m-%d')
        trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= now_date).order_by(
            desc(TradingCalendar.trade_date)).first()
        dateStr = trade.trade_date.strftime('%Y-%m-%d')
    try:
        hot = request.form['hot']
    except Exception as e:
        hot = None

    return local_get_brokenboard_stocks(dateStr, hot)


def local_get_brokenboard_stocks(dateStr, hot=None):
    date = datetime.strptime(dateStr, '%Y-%m-%d')
    if not task.is_after(hour=9, minute=30) and dateStr == datetime.now().strftime('%Y-%m-%d'):
        nowStr = datetime.now().strftime('%Y-%m-%d')
        now_date = datetime.strptime(nowStr, '%Y-%m-%d')
        trade = TradingCalendar.query.filter(TradingCalendar.trade_date < now_date).order_by(
            desc(TradingCalendar.trade_date)).first()
        stocks = get_local_brokenboard_stocks_by_date(trade.trade_date)
        if hot is not None:
            stocks = handle_hot(stocks, hot)
        stocks = sorted(stocks, key=lambda x: x[4], reverse=True)
        return {'code': 1, 'messge': '', 'data': stocks}
    stocks = get_local_brokenboard_stocks_by_date(date)
    if hot is not None:
        stocks = handle_hot(stocks, hot)
    stocks = sorted(stocks, key=lambda x: x[4], reverse=True)
    return {'code': 1, 'messge': '', 'data': stocks}


def get_local_brokenboard_stocks_by_date(date):
    cacheInfo = DbCacheInfo.query.filter(and_(DbCacheInfo.date == date, DbCacheInfo.type == 'brokenboard')).first()
    now = datetime.now()

    if not cacheInfo:
        stocks = get_brokenboard_stocks_by_date(date)
        if lx_date_tool.is_today(date.strftime('%Y-%m-%d')) and not now.hour >= 16:
            return stocks
        else:
            cacheInfo = DbCacheInfo()
            cacheInfo.date = date
            cacheInfo.content = json.dumps(stocks)
            cacheInfo.type = 'brokenboard'
            db.session.add(cacheInfo)
            db.session.commit()
        return stocks
    else:
        stocks = json.loads(cacheInfo.content)
        return stocks


def get_brokenboard_stocks_by_date(pdate):
    limit = 10
    start_date = 2
    # 获取前面几天交易日
    pre_dates = TradingCalendar.query.filter(TradingCalendar.trade_date <= pdate).order_by(
        desc(TradingCalendar.trade_date)).limit(limit).offset(start_date).all()
    dtb_dates = list(map(lambda dt: datetime.strftime(dt.trade_date, '%Y-%m-%d'), pre_dates))
    linking_board_stocks = _get_unique_linking_board_stocks(dtb_dates, [1, 2])
    stocks = []
    isToday = lx_date_tool.is_today(pdate.strftime('%Y-%m-%d'))
    with concurrent.futures.ThreadPoolExecutor(max_workers=40) as executor:
        futures = [executor.submit(task.handle_brokenboard_line, link_stock, pdate, isToday) for link_stock in
                   linking_board_stocks]
        for future in as_completed(futures):
            try:
                if future.result() is not None:
                    stocks.append(future.result())
            except Exception as e:
                pass
    return stocks


# 双线流
@dtb.route('/doubleline', methods=['GET', 'POST'])
def get_doubleline_stocks():
    try:
        dateStr = request.form['date']
        date = datetime.strptime(dateStr, '%Y-%m-%d')
        if not is_trading_day(dateStr):
            trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= date).order_by(
                desc(TradingCalendar.trade_date)).first()
            dateStr = trade.trade_date.strftime('%Y-%m-%d')
    except Exception as e:
        nowStr = datetime.now().strftime('%Y-%m-%d')
        now_date = datetime.strptime(nowStr, '%Y-%m-%d')
        trade = TradingCalendar.query.filter(TradingCalendar.trade_date <= now_date).order_by(
            desc(TradingCalendar.trade_date)).first()
        dateStr = trade.trade_date.strftime('%Y-%m-%d')
    try:
        hot = request.form['hot']
    except Exception as e:
        hot = None

    return local_get_doubleline_stocks(dateStr, hot)


def local_get_doubleline_stocks(dateStr, hot=None):
    date = datetime.strptime(dateStr, '%Y-%m-%d')
    if not task.is_after(hour=9, minute=30) and dateStr == datetime.now().strftime('%Y-%m-%d'):
        nowStr = datetime.now().strftime('%Y-%m-%d')
        now_date = datetime.strptime(nowStr, '%Y-%m-%d')
        trade = TradingCalendar.query.filter(TradingCalendar.trade_date < now_date).order_by(
            desc(TradingCalendar.trade_date)).first()
        stocks = get_local_doubleline_stocks_by_date(trade.trade_date)
        if hot is not None:
            stocks = handle_hot(stocks, hot)
        stocks = sorted(stocks, key=lambda x: x[4], reverse=True)
        return {'code': 1, 'messge': '', 'data': stocks}
    stocks = get_local_doubleline_stocks_by_date(date)
    if hot is not None:
        stocks = handle_hot(stocks, hot)
    stocks = sorted(stocks, key=lambda x: x[4], reverse=True)
    return {'code': 1, 'messge': '', 'data': stocks}


def get_local_doubleline_stocks_by_date(date):
    cacheInfo = DbCacheInfo.query.filter(and_(DbCacheInfo.date == date, DbCacheInfo.type == 'doubleline')).first()
    now = datetime.now()

    if not cacheInfo:
        stocks = get_doubleline_stocks_by_date(date)
        if lx_date_tool.is_today(date.strftime('%Y-%m-%d')) and not now.hour >= 16:
            return stocks
        else:
            cacheInfo = DbCacheInfo()
            cacheInfo.date = date
            cacheInfo.content = json.dumps(stocks)
            cacheInfo.type = 'doubleline'
            db.session.add(cacheInfo)
            db.session.commit()
        return stocks
    else:
        stocks = json.loads(cacheInfo.content)
        return stocks


def get_doubleline_stocks_by_date(pdate):
    limit = 10
    start_date = 2
    # 获取前面几天交易日
    pre_dates = TradingCalendar.query.filter(TradingCalendar.trade_date <= pdate).order_by(
        desc(TradingCalendar.trade_date)).limit(limit).offset(start_date).all()
    dtb_dates = list(map(lambda dt: datetime.strftime(dt.trade_date, '%Y-%m-%d'), pre_dates))
    linking_board_stocks = _get_unique_linking_board_stocks(dtb_dates, [1, 2])
    stocks = []
    isToday = lx_date_tool.is_today(pdate.strftime('%Y-%m-%d'))
    with concurrent.futures.ThreadPoolExecutor(max_workers=40) as executor:
        futures = [executor.submit(task.handle_doubleline_line, link_stock, pdate, isToday) for link_stock in
                   linking_board_stocks]
        for future in as_completed(futures):
            try:
                if future.result() is not None:
                    stocks.append(future.result())
            except Exception as e:
                pass
    return stocks



# 获取砸盘系数
@dtb.route('/zpfactor', methods=['GET', 'POST'])
def get_zpfactor_data():
    try:
        dateStr = request.form['date']
    except Exception as e:
        dateStr = datetime.now().strftime('%Y-%m-%d')
    try:
        count = request.form['count']
    except Exception as e:
        count = 50
    try:
        index = int(request.form['index'])
    except Exception as e:
        index = 0

    # 获取日期
    start_date = datetime.strptime(dateStr, '%Y-%m-%d')
    trading_dates = TradingCalendar.query.filter(TradingCalendar.trade_date <= start_date).order_by(
        desc(TradingCalendar.trade_date)).limit(count + 1).offset(index * count).all()
    dates = list(map(lambda x: x.trade_date, trading_dates))
    if len(trading_dates) == 0:
        return {'code': 0, 'messge': '获取失败', 'data': []}
    results = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        from tools import task
        futures = [executor.submit(task.task_zpfactor, dates, i) for i in range(0, len(dates) - 1)]
        for future in as_completed(futures):
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                print(e)
                return jsonify({'code': 0, 'message': '请求失败'})
    sort_results = sorted(results, key=lambda x: x['date'], reverse=True)
    return {'code': 1, 'messge': '', 'data': sort_results}


def _get_unique_linking_board_stocks(dtb_dates, pidTypes=None):
    """
    从多个交易日并发获取数据，并根据股票代码去重，保留stock[4]值最大的记录。
    """
    if pidTypes is None:
        pidTypes = [1]
    linking_board_stocks_dict = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(task_customtld_limit_stocks, date, pidTypes) for date in dtb_dates]
        for future in as_completed(futures):
            try:
                stocks_result = future.result()
                for stock in stocks_result:
                    code = stock[0]
                    if code not in linking_board_stocks_dict:
                        linking_board_stocks_dict[code] = stock
                    else:
                        # 如果已存在，比较stock[4]的值，保留最大的
                        if stock[4] > linking_board_stocks_dict[code][4]:
                            linking_board_stocks_dict[code] = stock
            except Exception as e:
                print(f"Error processing future in _get_unique_linking_board_stocks: {e}")
                pass
    return list(linking_board_stocks_dict.values())




def update_gap_stock_buy(code, index, value):
    # with semaphore:
    gop_stockstr = redis_tool.get_redis_gop_stocks()
    gop_stocks = json.loads(gop_stockstr)

    def map_func(stock):
        if stock[0] == code:
            modified = stock.copy()  # 避免修改原列表
            modified[index] = value
            return modified
        else:
            return stock

    gop_stocks = list(map(map_func, gop_stocks))
    after_gop_stocks_str = json.dumps(gop_stocks)
    redis_tool.set_redis_gop_stocks(after_gop_stocks_str)


def task_customtld_limit_stocks(date, pidTypes=None):
    if pidTypes is None:
        pidTypes = [1]
    stocks = []
    for i in pidTypes:
        result = task.get_his_homeDingPan(date, i)
        if result is not None:
            stocks.extend(result)
    return stocks

def get_dragon_turning_back_stocks_by_date(pdate):
    # 每天下午4点更新
    # 获取前面2天到10天内经历过3板或者更高的股票
    # 当天股价不在创新低
    # 最高价的那天到昨天都是连续下跌的
    # 下跌幅度超过20%
    # 将这些存入候选股票池中
    # 将今天的最低价设置称为报警提示线
    # 获取最近五天的候选股票池
    step = 15
    start_date = 3
    # 获取前面几天交易日
    pre_dates = TradingCalendar.query.filter(TradingCalendar.trade_date < pdate).order_by(
        desc(TradingCalendar.trade_date)).limit(step).offset(start_date).all()
    dtb_dates = list(map(lambda dt: datetime.strftime(dt.trade_date, '%Y-%m-%d'), pre_dates))
    start_date = datetime.now().timestamp()
    # 获取这几天的涨停三板以及以上的股票
    link_board_stocks = get_linking_board_stocks(dtb_dates)
    stocks = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(task.task_dragon_turning_back_stock, link_stock, pdate) for link_stock in
                   link_board_stocks]
        for future in as_completed(futures):
            try:
                if future.result() is not None:
                    stocks.append(future.result())
            except Exception as e:
                pass

    end_date = datetime.now().timestamp()

    return stocks


# 获取连板股票
def get_linking_board_stocks(dates):
    linking_board_stocks = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(task_linking_board_stocks, date, 5) for date in dates]
        for future in as_completed(futures):
            try:
                stocks = future.result()
                for stock in stocks:
                    indices = [index for index, value in enumerate(linking_board_stocks) if value[0] == stock[0]]
                    if len(indices) > 0:
                        if stock[4] > linking_board_stocks[indices[0]][4]:
                            linking_board_stocks[indices[0]] = stock
                    else:
                        linking_board_stocks.append(stock)

            except Exception as e:
                pass
    return linking_board_stocks


def task_linking_board_stocks(date, pidType):
    stocks = []
    for i in range(4, 6):
        result = task.get_his_homeDingPan(date, i)
        if result is not None:
            stocks.extend(result)
    return stocks


# 获取股票日线行情
def get_kplStockLineData(code, index=0, st=60):
    try:
        url = 'https://apphis.longhuvip.com/w1/api/index.php'
        params = {'StockID': code, 'c': 'StockLineData',
                  'a': 'GetKLineDay_W14', 'PhoneOSNew': '2',
                  'VerSion': '5.16.0.5',
                  'apiv': 'w38', 'st': st, 'Index': index,
                  'Is_FS': 1}
        re = http_client.post(url, data=params)
        result = re.json()
        data_df = pd.DataFrame(columns=['time', 'open', 'close', 'high', 'low', 'turnover', 'volume', 'stateZT'])
        if int(result['errcode']) == 0:
            for index, data in enumerate(result['turnover']):
                date_str = result['x'][index]
                day_data = list()
                day_data.append(date_str)
                day_data.extend(result['y'][index])
                day_data.append(result['turnover'][index])
                day_data.append(result['vol'][index])
                day_data.append(result['stateZT'][index])

                data_df.loc[index] = day_data
        return data_df

    except Exception as e:
        return None


# 获取连板股票
def get_back_testing_linking_board_stocks(date, pidType):
    stocks = task.get_his_homeDingPan(date, pidType)
    return stocks


# 回测
@dtb.route('/golpe', methods=['GET', 'POST'])
def get_golpe():
    try:
        dateStr = request.form['date']
    except Exception as e:
        dateStr = datetime.now().strftime('%Y-%m-%d')

    date = datetime.strptime(dateStr, '%Y-%m-%d')
    today = datetime.today()

    df = pd.DataFrame(columns=['时间', '金额', '股票代码', '股票名称', '盈亏', '买入价格', '卖出价格', '前一天涨停时间',
                               '买入当天涨停时间'])

    # 获取日期数组
    dates = TradingCalendar.query.filter(
        and_(TradingCalendar.trade_date < today, TradingCalendar.trade_date > date)).all()
    date_strs = list(map(lambda x: x.trade_date.strftime('%Y-%m-%d'), dates))
    for s_date_str in date_strs[:-2]:
        s_date = datetime.strptime(s_date_str, '%Y-%m-%d')
        pre_date = TradingCalendar.query.filter(TradingCalendar.trade_date < s_date).order_by(
            desc(TradingCalendar.trade_date)).first()
        df = run_back_test(s_date_str, pre_date.trade_date.strftime('%Y-%m-%d'), df)

    fileName = dateStr + ".xlsx"
    pngName = dateStr + ".png"

    df.to_excel(fileName, index=False)
    plot(df, pngName)
    return {'code': 1, 'message': '成功'}


def get_time_mint_second(timestamp, use_utc=True):
    dt = datetime.fromtimestamp(timestamp)
    return dt.strftime('%Y-%m-%d %H:%M:%S')


def compare_time(timestamp1, timestamp2, use_utc=True):
    """
        比较两个时间戳的时分秒部分（忽略日期）
        :param timestamp1: 时间戳1（秒级或毫秒级）
        :param timestamp2: 时间戳2（秒级或毫秒级）
        :param use_utc: 是否使用UTC时间（默认True）
        :return: -1（时间1 < 时间2）、0（相等）、1（时间1 > 时间2）
        """

    # 判断时间戳单位（秒或毫秒）
    def get_time(timestamp):
        dt = datetime.fromtimestamp(timestamp)
        return dt.hour, dt.minute, dt.second

    h1, m1, s1 = get_time(timestamp1)
    h2, m2, s2 = get_time(timestamp2)

    # 构造时间元组进行比较
    time1 = (h1, m1, s1)
    time2 = (h2, m2, s2)
    if h1 == 9 and m1 < 30:
        return -1

    if time1 > time2:
        return -1
    else:
        return 1


def run_back_test(date, pre_date, df: pd.DataFrame):
    # 获取当日2连板股票
    now_stocks = task.get_his_homeDingPan(date, pidType=2)
    # 获取昨天1连板股票
    pre_stocks = task.get_his_homeDingPan(pre_date, pidType=1)

    for stock in now_stocks:
        condition_pre_stocks = list(filter(lambda x: x[0] == stock[0], pre_stocks))
        if condition_pre_stocks:
            pre_stock = condition_pre_stocks[0]
            if compare_time(stock[4], pre_stock[4]) == 1:
                # 符合条件买入
                day_line_df = get_kplStockLineData(stock[0], index=0, st=240)
                math_date = date.replace('-', '')
                indices = day_line_df.query(f"time == '{math_date}'").index.to_list()
                if len(indices) > 0:
                    index = indices[0]
                    row_count = df.shape[0]
                    if row_count == 0:
                        amount = 20000
                    else:
                        amount = df.iloc[-1]['金额']
                    buy_price = day_line_df['close'][index]
                    sell_price = day_line_df['open'][index + 1]
                    buy_count = int(20000 / int(buy_price * 100))
                    buy_amount = int(buy_count * buy_price * 100)
                    sell_amount = sell_price * buy_count * 100 - 5
                    balance = amount - buy_amount + sell_amount
                    new_row = pd.DataFrame({'时间': [date], '金额': [balance],
                                            '股票代码': [stock[0]], '股票名称': [stock[1]],
                                            '盈亏': [balance - 20000],
                                            '买入价格': [buy_price],
                                            '卖出价格': [sell_price],
                                            '前一天涨停时间': [get_time_mint_second(pre_stock[4])],
                                            '买入当天涨停时间': [get_time_mint_second(stock[4])]})
                    df = pd.concat([df, new_row], ignore_index=True)
                    break

    return df


def plot(df: pd.DataFrame, savePath: str):
    df.set_index('时间', inplace=True)
    # 绘制累计收益趋势图
    plt.figure(figsize=(12, 6))
    df[['盈亏', '金额']].plot(kind='line', title='盈亏')
    plt.title('backTest')
    plt.xlabel('time', fontsize=8)
    plt.ylabel('amount', fontsize=16)
    plt.xticks(ticks=np.arange(0, df.shape[0], 15))  # 每10个点显示一个标签

    plt.legend(["profit and loss", "amount"], fontsize=8)  # 图例字体大小
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(savePath)  # 保存图表
    plt.show()


def get_golpe_stocks():
    today = date.today()
    tradingCalendar = TradingCalendar.query.filter(TradingCalendar.trade_date < today).order_by(
        desc(TradingCalendar.trade_date)).first()
    date_str = tradingCalendar.trade_date.strftime('%Y-%m-%d')
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'Day': date_str, 'Index': '0', 'Order': 0,
              'PhoneOSNew': '2', 'PidType': 1, 'Type': '4',
              'VerSion': '5.16.0.5', 'a': 'DailyLimitPerformance',
              'apiv': 'w38', 'c': 'HisHomeDingPan', 'st': 1000}
    re = http_client.post(url, data=params)
    result = re.json()
    print(result)
    if int(result['errcode']) == 0:
        stocks = result['info'][0]
        return stocks
    return []


def get_stock_data_real(code):
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'StockID': code, 'c': 'StockL2Data',
              'a': 'GetStockPanKou_Narrow', 'PhoneOSNew': '2',
              'VerSion': '5.16.0.5',
              'apiv': 'w38', 'State': 2}
    re = http_client.post(url, data=params)
    result = re.json()
    return result


def deduplicate_json_array(json_array, key_index=0, timestamp_index=3):
    """
    通用去重函数

    Args:
        json_array: 要处理的 JSON 数组
        key_index: 去重键的索引位置（默认第0位）
        timestamp_index: 时间戳的索引位置（默认第3位）
    """
    result_map = {}

    for item in json_array:
        if len(item) <= max(key_index, timestamp_index):
            continue

        key = item[key_index]
        timestamp = item[timestamp_index]

        if key not in result_map or timestamp > result_map[key][timestamp_index]:
            result_map[key] = item

    return list(result_map.values())


# 获取风向标股票
def get_windvane_stocks(date):
    app = create_app('product')
    with ((app.app_context())):
        limitStock = LimitUpStock.query.filter(
            and_(LimitUpStock.date == date, LimitUpStock.pidType == 6)).first()
        if not limitStock:
            url = 'https://apphis.longhuvip.com/w1/api/index.php'
            params = {'Day': date, 'Filter': 0, 'FilterGem': 0, 'FilterMotherboard': 0, 'FilterTIB': 0,
                      'Index': 0, 'Is_st': 1, 'Order': 1, 'PhoneOSNew': 2, 'PidType': 6, 'Type': 4,
                      'VerSion': '5.16.0.5', 'a': 'HisDaBanList', 'apiv': 'w38',
                      'c': 'HisHomeDingPan', 'st': 3}
            re = http_client.post(url, data=params)
            result = re.json()
            if int(result['errcode']) == 0:
                stocks = result['list']
                for stock in stocks:
                    stock.append(date)
                limitUpStock = LimitUpStock()
                limitUpStock.date = datetime.strptime(date, '%Y-%m-%d')
                limitUpStock.pidType = 6
                limitUpStock.content = json.dumps(stocks)
                db.session.add(limitUpStock)
                db.session.commit()
                return stocks
            return []
        else:
            stocks = json.loads(limitStock.content)
            return stocks


def handle_hot(stocks, hot):
    def keep_row(row, hot):
        return row[5] == hot or (isinstance(row[12], str) and hot in row[12])

    stocks = [row for row in stocks if keep_row(row, hot)]
    return stocks

    result = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(task.task_handle_hot_stock, stock, hot) for stock in stocks]
        for future in as_completed(futures):
            try:
                stocks_result = future.result()
                if stocks_result:
                    result.append(stocks_result)
            except Exception as e:
                print(f"Error processing handle_hot: {e}")
                pass
    return result


def get_origin_brokenboard_stocks_by_date(date):
    cacheInfo = DbCacheInfo.query.filter(
        and_(DbCacheInfo.date == date, DbCacheInfo.type == 'originbrokenboard')).first()
    now = datetime.now()
    if not cacheInfo:
        stocks = get_brokenboard_stocks_by_date(date)

        cacheInfo = DbCacheInfo()
        cacheInfo.date = date
        cacheInfo.content = json.dumps(stocks)
        cacheInfo.type = 'originbrokenboard'
        db.session.add(cacheInfo)
        db.session.commit()
        return stocks
    else:
        stocks = json.loads(cacheInfo.content)
        return stocks


def get_brokenboard_stocks_by_date(pdate):
    limit = 5
    start_date = 2
    # 获取前面几天交易日
    pre_dates = TradingCalendar.query.filter(TradingCalendar.trade_date <= pdate).order_by(
        desc(TradingCalendar.trade_date)).limit(limit).offset(start_date).all()
    dtb_dates = list(map(lambda dt: datetime.strftime(dt.trade_date, '%Y-%m-%d'), pre_dates))
    linking_board_stocks = _get_unique_linking_board_stocks(dtb_dates, [1, 2])
    stocks = []
    isToday = lx_date_tool.is_today(pdate.strftime('%Y-%m-%d'))
    with concurrent.futures.ThreadPoolExecutor(max_workers=40) as executor:
        futures = [executor.submit(task.handle_brokenboard_line, link_stock, pdate, isToday) for link_stock in
                   linking_board_stocks]
        for future in as_completed(futures):
            try:
                if future.result() is not None:
                    stocks.append(future.result())
            except Exception as e:
                pass
    return stocks