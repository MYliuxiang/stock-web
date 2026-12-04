import json
from datetime import datetime
import akshare as ak
from flask import Blueprint, request, jsonify

from tools import lx_date_tool
from views import kpl_tool
from manger import db
from concurrent.futures import ThreadPoolExecutor, as_completed
import concurrent.futures
from views import redis_tool
from sqlalchemy import and_, desc
from dao.trading_calendar import TradingCalendar, TradingCalendarSchema
from dao import DbCacheInfo



kpl = Blueprint('kpl', __name__)






@kpl.route('/gettop5_concept')
def get_top5_concept():
    last_dates = redis_tool.get_top5_concept()
    if len(last_dates) > 0:
        return {'code': 1, 'messge': '获取top5_concept成功',
                'data': last_dates}
    else:
        return {'code': 0, 'messge': '获取top5_concept失败'}

@kpl.route('/last')
def get_last():
    nowStr = datetime.now().strftime('%Y-%m-%d')
    now_date = datetime.strptime(nowStr, '%Y-%m-%d')
    trades = TradingCalendar.query.filter(TradingCalendar.trade_date <= now_date).order_by(
        desc(TradingCalendar.trade_date)).limit(240).all()
    last_dates = list(map(lambda x:x.trade_date.strftime('%Y-%m-%d'), trades))
    return {'code': 1, 'messge': '获取成功','data': {'last_dates':last_dates}}

# 获取开盘啦热点概率排行
@kpl.route('/getHots', methods=['POST'])
def get_hots():
    res = kpl_tool.get_real_hots()
    if res['errcode'] == '0':
        return {'code': 1, 'messge': '获取top5_concept成功',
                'data': res}
    else:
        return {'code': 0, 'messge': '获取热点概念失败'}


# 获取概念股票
@kpl.route('/conceptstocks', methods=["GET", "POST"])
def get_concept_stocks():
    try:
        code = request.form['code']
    except Exception as e:
        return {'code': 0, 'messge': '参数错误'}

    try:
        dateStr = request.form['date']
    except Exception as e:

        trading_date = TradingCalendar.query.filter(TradingCalendar.trade_date <= datetime.now()).order_by(
            desc(TradingCalendar.trade_date)).first()
        dateStr = datetime.strftime(trading_date.trade_date, '%Y-%m-%d')

    if dateStr is None or dateStr == '' or len(dateStr) == 0:
        return {'code': 0, 'messge': '日期错误'}
    # 判断日期是否是今天
    if lx_date_tool.is_today(dateStr) and lx_date_tool.is_trading_day(dateStr) and lx_date_tool.is_trading_time():
        res = kpl_tool.get_concept_stocks(code)
    else:
        res = kpl_tool.get_his_concept_stocks(code,dateStr)

    if res['errcode'] == '0':
        return {'code': 1, 'messge': '获取历史热点成功',
                'data': res}
    else:
        return {'code': 0, 'messge': '获取历史热点失败'}

# 获取打板相关PidType=8&Type=18 竞价
# PidType=0&Type=4 即将涨停
# PidType=1&Type=6 涨停
@kpl.route('/daban', methods=["GET", "POST"])
def get_daban_stocks(pidType, type):
    try:
        pidType = request.form['pidType']
        type = request.form['type']

    except Exception as e:
        return {'code': 0, 'messge': '参数错误'}

    try:
        dateStr = request.form['date']
    except Exception as e:

        trading_date = TradingCalendar.query.filter(TradingCalendar.trade_date <= datetime.now()).order_by(
            desc(TradingCalendar.trade_date)).first()
        dateStr = datetime.strftime(trading_date.trade_date, '%Y-%m-%d')

    if dateStr is None or dateStr == '' or len(dateStr) == 0:
        return {'code': 0, 'messge': '日期错误'}
    # 判断日期是否是今天
    if lx_date_tool.is_today(dateStr) and lx_date_tool.is_trading_day(dateStr) and lx_date_tool.is_trading_time():
        res = kpl_tool.get_daban_stocks(pidType, type)
    else:
        res = kpl_tool.get_his_daban_stocks(pidType, type, dateStr)

    if res['errcode'] == '0':
        return {'code': 1, 'messge': '获取历史热点成功',
                'data': res}
    else:
        return {'code': 0, 'messge': '获取历史热点失败'}

@kpl.route('/getHisHots', methods=["GET", "POST"])
def get_his_hots():
    try:
        dateStr = request.form['date']
    except Exception as e:

        trading_date = TradingCalendar.query.filter(TradingCalendar.trade_date <= datetime.now()).order_by(
            desc(TradingCalendar.trade_date)).first()
        dateStr = datetime.strftime(trading_date.trade_date, '%Y-%m-%d')

    if dateStr is None or dateStr == '' or len(dateStr) == 0:
        return {'code': 0, 'messge': '日期错误'}
    # 判断日期是否是今天
    if lx_date_tool.is_today(dateStr) and lx_date_tool.is_trading_day(dateStr):
        res = kpl_tool.get_real_hots()
    else:
        res = kpl_tool.get_his_hots(dateStr)

    if res['errcode'] == '0':
        return {'code': 1, 'messge': '获取历史热点成功',
                'data': res}
    else:
        return {'code': 0, 'messge': '获取历史热点失败'}

@kpl.route('/newHighConcepts', methods=["GET", "POST"])
def get_newHighConcepts():
    try:
        dateStr = request.form['date']
    except Exception as e:
        nowDate = datetime.today()
        trading_date = TradingCalendar.query.filter(TradingCalendar.trade_date <= nowDate).order_by(
            desc(TradingCalendar.trade_date)).first()
        dateStr = datetime.strftime(trading_date.trade_date, '%Y-%m-%d')
    
    res = get_newHighConcepts_impl(dateStr)
    return jsonify(res)

def get_newHighConcepts_impl(dateStr):
    date = datetime.strptime(dateStr, '%Y-%m-%d')
    db_data = DbCacheInfo.query.filter(and_(DbCacheInfo.date == date, DbCacheInfo.type == 'newHigh')).first()
    if not db_data:
        # 判断日期是否是今天
        if lx_date_tool.is_today(dateStr) and lx_date_tool.is_trading_day(dateStr):
            res = kpl_tool.get_real_hots()
        else:
            res = kpl_tool.get_his_hots(dateStr)
        results = []
        if res['errcode'] == '0':
            list = res['list']
            with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
                from tools import task
                futures = [executor.submit(task.task_newHight, stock, dateStr) for stock in list]
                for future in as_completed(futures):
                    try:
                        if future.result() != None:
                            result = future.result()
                            results.append(result)
                    except Exception as e:
                        return {'code': 0, 'messge': '请求失败'}
            results = sorted(results, key=lambda x: x[2], reverse=True)
            if lx_date_tool.is_today(dateStr) and task.is_after_3_00() and lx_date_tool.is_trading_day(dateStr):

                cacheInfo = DbCacheInfo()
                cacheInfo.date = date
                cacheInfo.content = json.dumps(results)
                # cacheInfo.type = 'newHigh'
                # db.session.add(cacheInfo)
                # db.session.commit()
                return {'code': 1, 'messge': '获取新高热点成功',
                        'data': results}
            else:
                return {'code': 1, 'messge': '获取新高热点成功',
                        'data': results}
        else:
            return {'code': 0, 'messge': '获取新高热点失败'}
    else:
        print('新高数据库')
        stocks = json.loads(db_data.content)
        return {'code': 1, 'messge': '获取新高热点成功',
                'data': stocks}


@kpl.route('/updatetradingcalendar')
def updatetradingcalendar():
    res = ak.tool_trade_date_hist_sina()
    json = res.to_json(orient='records')
    TradingCalendar.query.delete()
    trade_dates = []
    for index, row in res.iterrows():
        trade_date = TradingCalendar()
        trade_date.id = index
        trade_date.trade_date = row['trade_date']
        trade_dates.append(trade_date)
    db.session.bulk_save_objects(trade_dates)
    db.session.commit()
    return {'code': 1, 'messge': '更新成功', 'data': json}


@kpl.route('/gettradingcalendar')
def gettradingcalendar():
    date = TradingCalendar.query.filter(TradingCalendar.trade_date < datetime.now()).order_by(
        desc(TradingCalendar.trade_date)).limit(5).all()
    ts = TradingCalendarSchema(many=True)
    data = ts.dump(date)
    dates = ','.join(list(map(lambda x: x['trade_date'], data)))
    redis_tool.set_lx_last_trade_date(dates)
    return {'code': 1, 'messge': '获取成功', 'data': dates}


@kpl.route('/updateHots')
def update_hots():
    dates = redis_tool.get_lx_last_trade_date()
    hots = kpl_tool.gethots(dates)
    if len(hots) == 0:
        return {'code': 0, 'messge': '获取失败'}
    else:
        redis_tool.set_lx_kpl_hot_concepts(','.join(hots))
        return {'code': 1, 'messge': '获取成功', 'data': ','.join(hots)}



@kpl.route('/getBids', methods=['GET', 'POST'])
def get_net_bids():
    try:
        code = request.form['code']
    except Exception as e:
        return {'code': 0, 'messge': '获取失败'}
    return get_bids(code)


def get_bids(code):
    try:
        df = ak.stock_bid_ask_em(code)
        buy1_amount = df['value'][10] * df['value'][11]
        return {'code': 1, 'messge': '成功', 'data': buy1_amount}

    except Exception as e:
        return {'code': 0, 'messge': '获取失败'}

@kpl.route('/getstockconcepts/<code>', methods=['GET', 'POST'])
def getstockconcepts(code):

    if len(code) == 0:
        return {'code': 0, 'messge': f'请输入股票代码',
                'data': {}}
    kpl_hots = kpl_tool.get_kpl_hots(code)
    kpl_hots_str = ','.join(list(map(lambda x: x[1], kpl_hots)))
    kpl_hots_code_str = ','.join(list(map(lambda x: x[0], kpl_hots)))

    if len(kpl_hots) == 0:
        return {'code': 0, 'messge': f'获取股票概念失败',
                'data': {}}

    return {'code': 1, 'messge': f'获取股票概念成功',
            'data': {
                'kpl_concept': kpl_hots_str,
                'kpl_concept_code': kpl_hots_code_str
            }}




