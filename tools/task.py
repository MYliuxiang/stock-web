import json
import math
from datetime import datetime
from tools import http_client
from sqlalchemy import and_
import akshare as ak

import tools
from dao import LimitUpStock, ZpFactor
from manger import db, create_app
from tools import golpe_tool, lx_date_tool
from views import kpl_tool, notice_tool, dragon_turning_back_view
import pandas as pd
from services import kpl_service
from dao import MonitorBrokenBoardStock



# 砸盘系数
def task_zpfactor(dates, index):

    date_str = dates[index].strftime('%Y-%m-%d')
    pre_date_str = dates[index + 1].strftime('%Y-%m-%d')
    pre_date = datetime.strptime(pre_date_str, '%Y-%m-%d')

    app = create_app('product')
    with app.app_context():
        zpfactor = ZpFactor.query.filter(ZpFactor.date == date_str).first()

        now = datetime.now()
        now_date = now.strftime('%Y-%m-%d')
        now_date_str = now.strftime('%Y-%m-%d')
        if date_str == now_date_str or not zpfactor:
            stocks = get_homeDingPan(date_str)
            pre_stocks = list(task_his_all_homeDingPan(pre_date).values())[0]
            item = {'date': date_str}
            result = {'date': date_str}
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
                if pre_item[f'pre_{i-1}板'] > 0 and item[f'{i}板'] > 0:
                    zpfactor_value = zpfactor_value + item[f'{i}板'] / pre_item[f'pre_{i-1}板'] * 10

            item['zpfactor'] = round(zpfactor_value / 4, 1)
            result['zpfactor'] = round(zpfactor_value / 4, 1)
            # if is_after_3_00() or not lx_date_tool.is_today(date_str):
            if zpfactor:
                zpfactor.content = json.dumps(result)
            else:
                zpfactor = ZpFactor()
                zpfactor.date = datetime.strptime(date_str, '%Y-%m-%d')
                zpfactor.content = json.dumps(result)
                db.session.add(zpfactor)
            db.session.commit()
            return result
        else:
            jsons = json.loads(zpfactor.content)
            return jsons


# 概念新高任务
def task_newHight(concept, dateStr):

    df = get_kplConceptLineData(concept[0])
    startindexs = df.index[df['time'] == dateStr.replace('-', '')]
    if startindexs.size == 0:
        if tools.is_today(dateStr) and tools.is_after_9_00():
            realInfo = get_concept_data_real(concept[0])
            if realInfo is None:
                return None
            df.loc[len(df)] = [realInfo['x'][0], realInfo['y'][0][0],
                               realInfo['y'][0][1], realInfo['y'][0][2],realInfo['y'][0][3],
                               realInfo['vol'][0]]
            startindex = len(df) - 1
        else:
            return None
    else:
        startindex = startindexs[0]

    before_start_index = startindex - 60 if startindex - 60 > 0 else 0
    before_df = df.loc[before_start_index:startindex - 1]
    max_close = before_df['close'].max()

    # 判断当前收盘价是否大于过去60天的最大收盘价
    if df['close'][startindex] < max_close:
        return None
    # 获取前一天的突破标志（如果不是第一天，否则为0）
    if startindex > 0:
        prev_index = startindex - 1
        prev_before_start_index = prev_index - 60 if prev_index - 60 > 0 else 0
        prev_before_df = df.loc[prev_before_start_index:prev_index - 1]
        prev_max_close = prev_before_df['close'].max()
        prev_close = df['close'][prev_index]
        if prev_close < prev_max_close:
            return concept

    return None

# 获取涨停股票
def get_homeDingPan(date_str):
    if lx_date_tool.is_today(date_str) and lx_date_tool.is_trading_day(date_str):
        all_stocks = []
        for i in range(1, 6):
            sub_stocks = get_now_HomeDingPan(i)
            if len(sub_stocks) > 0:
                all_stocks.extend(sub_stocks)
        return all_stocks
    else:
        date = datetime.strptime(date_str, '%Y-%m-%d')
        all_stocks = list(task_his_all_homeDingPan(date).values())[0]
        return all_stocks


# 获取历史所有涨停股票
def task_his_all_homeDingPan(date):
    datestr = date.strftime('%Y-%m-%d')
    date_stocks = []
    for pidtype in range(1, 6):
        stocks = get_his_homeDingPan(datestr, pidtype)
        if len(stocks) > 0:
            date_stocks.extend(stocks)
    return {datestr: date_stocks}


def task_callAuction_monintor_stock(stock):
    app = create_app('product')
    with app.app_context():
        # Get latest data
        data = kpl_tool.get_kpl_real_data(stock[0])
        if not data or 'real' not in data:
            return None

        price_change_rate = float(data['real']['px_change_rate'])
        start_rate, end_rate = 9, 9.9
        if stock[0].startswith("3"):
            start_rate, end_rate = 19, 19.9
        if price_change_rate >= end_rate:
            if stock[17] == 0:  # Only send notification if not already sent
                content = f'概念{stock[11]}股票{stock[1]}{stock[0]}涨超{price_change_rate:.2f}个点'
                notice_tool.send_push_copy_message(content, title='打板')
                golpe_tool.update_callAuction_stock_notice(stock[0])
        return stock

def handle_up_callAuction_line(stock):
    app = create_app('product')
    with app.app_context():
        # Get latest data
        data = kpl_tool.get_kpl_real_data(stock[0])
        if not data or 'real' not in data:
            return None
        price_change_rate = float(data['real']['px_change_rate'])
        circulation_value = float(data['real']['circulation_value'])

        start_rate, end_rate = 9, 9.9
        if stock[0].startswith("300"):
            start_rate, end_rate = 19, 19.9
        if price_change_rate >= end_rate:
            bids = get_bids(stock[0])
            if stock[18] == 0:
                if bids > circulation_value / 100 * 5:
                    content = f'概念{stock[11]} 股票{stock[1]} {stock[0]} 封单超过10%可以买入了'
                    notice_tool.send_push_copy_message(content, title='买入', sound='chime')
                    golpe_tool.update_callAuction_stock_buy(stock[0], -1, 1)

            if stock[18] == 1:
                if bids < circulation_value / 100 * 5:
                    content = f'概念{stock[11]} 股票{stock[1]} {stock[0]} 需要撤单了'
                    notice_tool.send_push_copy_message(content, title='撤单')
                    golpe_tool.update_callAuction_stock_buy(stock[0], -1, 0)

        return stock

def handle_gap_stock_monitor_line(stock):
        # Get latest data
        up_price = stock[21]
        yes_open = stock[22]
        yes_high = stock[23]
        yes_low = stock[24]
        yes_close = stock[25]
        mark = stock[26]
        data = kpl_tool.get_kpl_real_data(stock[0])

        low_px = round(data['real']['low_px'],2)
        last_px = round(data['real']['last_px'], 2)
        avg_px = round(data['real']['avg_px'], 2)

        center_px = (yes_high + yes_low) / 2
        # if low_px < up_price * 0.99:
        #     dragon_turning_back_view.update_gap_stock_buy(stock[0], -1, -1)
        #     return
        if low_px <= 0 or last_px <= 0 or avg_px <= 0:
            return

        if low_px > center_px:
            return

        if mark == 0:
            if last_px > low_px * 1.01:
                content = f'概念{stock[5]} 股票{stock[1]} {stock[0]} 可以进场了'
                notice_tool.send_push_copy_message(content, title='跳空', sound='chime')
                dragon_turning_back_view.update_gap_stock_buy(stock[0], -1, int(datetime.now().timestamp()))


def handle_callAuction_line(stock):
    if 'ST' in stock[1]:
        return None
    datestr = datetime.now().strftime('%Y%m%d')
    # 获取股票日线行情
    st = 100
    df = get_kplStockLineData(stock[0], st=st)

    if df['time'][st-1] == datestr:
        index = st - 2
    else:
        index = st -1

    if df['stateZT'][index] == 1:
        return None
    return stock


def handle_broken_today_monitior_stocks_line(stock, pdate):
    date = datetime.fromtimestamp(stock[4])
    datestr = date.strftime('%Y%m%d')
    stock.append(pdate.strftime('%Y%m%d'))

    st = 100
    # 获取股票日线行情
    df = get_kplStockLineData(stock[0], st=st)
    startindexs = df.index[df['time'] == datestr]
    endindexs = df.index[df['time'] == pdate.strftime('%Y%m%d')]

    if startindexs.size == 0:
        return None
    else:
        startindex = startindexs[0]
    if endindexs.size == 0:
        now = datetime.now()
        now_date = now.strftime('%Y-%m-%d')
        now_date_str = now.strftime('%Y%m%d')
        if pdate.strftime('%Y-%m-%d') == now_date:
            realInfo = get_stock_data_real(stock[0])
            if realInfo is None:
                return None
            df.loc[len(df)] = [now_date_str, realInfo['real']['open_px'], realInfo['real']['last_px'],
                               realInfo['real']['high_px'], realInfo['real']['low_px'],
                               realInfo['real']['total_turnover'], realInfo['real']['total_amount'], 0]
            endindex = st

    else:
        endindex = endindexs[0]

    after_df = df.loc[startindex + 1:endindex]
    if (after_df['stateZT'] == 1).any():
        return None
    after_df_min = after_df['low'].min()

    df['ma5'] = df['close'].rolling(window=5).mean().fillna(0)
    df['ma10'] = df['close'].rolling(window=10).mean().fillna(0)
    df['ma20'] = df['close'].rolling(window=20).mean().fillna(0)

    # 计算长上影
    pt_max = max(df['close'][endindex], df['open'][endindex])
    pt_up = round((df['high'][endindex] - pt_max) / pt_max * 100, 2)

    start_up_index = startindex
    while start_up_index > 0 and df['close'][start_up_index - 1] > df['open'][start_up_index - 1]:
        start_up_index -= 1

    if df['close'][endindex] > df['low'][start_up_index] and df['ma20'][endindex] > df['ma20'][endindex - 1]:
        if pt_up > 2 and df['volume'][endindex] > df['volume'][endindex - 1]:
            app = create_app('product')
            with app.app_context():
                # 检查是否已存在相同 code 和 date 的记录
                existing = MonitorBrokenBoardStock.query.filter_by(
                    code=stock[0],
                    date=pdate.strftime('%Y-%m-%d')
                ).first()
                if existing:
                    return stock  # 已存在，不重复添加

                new_monitor = MonitorBrokenBoardStock(
                    code=stock[0],
                    name=stock[1],
                    date=pdate.strftime('%Y-%m-%d'),
                    stock_info=json.dumps(stock, ensure_ascii=False),
                )
                db.session.add(new_monitor)
                db.session.commit()
            return stock
    return None

def handle_Singleyang_line(stock, pdate):
    date = datetime.fromtimestamp(stock[4])
    datestr = date.strftime('%Y%m%d')
    stock.append(pdate.strftime('%Y%m%d'))

    st = 100
    # 获取股票日线行情
    df = get_kplStockLineData(stock[0], st=st)
    startindexs = df.index[df['time'] == datestr]
    endindexs = df.index[df['time'] == pdate.strftime('%Y%m%d')]

    if startindexs.size == 0:
        return None
    else:
        startindex = startindexs[0]
    if endindexs.size == 0:
        if is_after(hour=10):
            now = datetime.now()
            now_date = now.strftime('%Y-%m-%d')
            now_date_str = now.strftime('%Y%m%d')
            if pdate.strftime('%Y-%m-%d') == now_date:
                realInfo = get_stock_data_real(stock[0])
                if realInfo is None:
                    return None
                df.loc[len(df)] = [now_date_str, realInfo['real']['open_px'], realInfo['real']['last_px'],
                                   realInfo['real']['high_px'], realInfo['real']['low_px'],
                                   realInfo['real']['total_turnover'], realInfo['real']['total_amount'], 0]
                endindex = st
        else:
            return None
    else:
        endindex = endindexs[0]


    after_df = df.loc[startindex + 1:endindex]
    after_df_min = after_df['low'].min()
    pt = round((df['close'][endindex] - df['low'][endindex]) / df['close'][endindex] * 100, 2)

    #收盘价在涨停的上面
    if df['close'][endindex] > df['close'][startindex] or df['close'][endindex] > 40:
        return None

    if df['volume'][endindex] < df['volume'][endindex - 1]:
        return None

    if pt > 2 or df['low'][endindex] > after_df_min:
        return stock

    return None


# 断板反包
def handle_brokenboard_line(stock, pdate, isToday= False):
    date = datetime.fromtimestamp(stock[4])
    datestr = date.strftime('%Y%m%d')
    # 获取股票实时行情
    realInfo = get_stock_data_real(stock[0])
    if realInfo is None:
        return None
    total_turnover = realInfo['real']['circulation_value']
    if total_turnover > 20000000000:
        return None

    if isToday:
        result = kpl_service.get_kplTrendIncremental(stock[0], isTrend=False)
    else:
        result = kpl_service.get_kplhisMineData(stock[0], pdate.strftime('%Y%m%d'), isTrend=False)

    volumeturnover = result['volumeturnover'][:-1]
    volumeturnoverDf = pd.DataFrame(volumeturnover, columns=['time', 'vol', 'amount', 'isUp'])

    up_volume_df = volumeturnoverDf[volumeturnoverDf['isUp'] == 1]

    if up_volume_df.size == 0:
        return None

    # 判定是否存在连续 3 个位置满足：是上涨且成交额大于阈值
    threshold = total_turnover * 0.002
    mask = (volumeturnoverDf['isUp'] == 1) & (volumeturnoverDf['amount'] > threshold)
    if not (mask.rolling(window=3).sum().max() >= 3):
        print('没有达到连续放量条件')
        return None

    st = 100
    # 获取股票日线行情
    df = get_kplStockLineData(stock[0], st=st)
    startindexs = df.index[df['time'] == datestr]
    endindexs = df.index[df['time'] == pdate.strftime('%Y%m%d')]
    if startindexs.size == 0:
        return None
    else:
        startindex = startindexs[0]
    if endindexs.size == 0:
        if isToday:
            now = datetime.now()
            now_date = now.strftime('%Y-%m-%d')
            now_date_str = now.strftime('%Y%m%d')
            if pdate.strftime('%Y-%m-%d') == now_date:
                if realInfo is None:
                    return None
                df.loc[len(df)] = [now_date_str, realInfo['real']['open_px'], realInfo['real']['last_px'],
                                   realInfo['real']['high_px'], realInfo['real']['low_px'],
                                   realInfo['real']['total_turnover'], realInfo['real']['total_amount'], 0]
                endindex = st
        else:
            return None
    else:
        endindex = endindexs[0]

    up = round((df['close'][endindex] - df['open'][endindex]) / df['close'][endindex] * 100, 2)
    if up > 5:
        return None

    last_price = df['close'][endindex]
    low_price = df['low'][endindex]
    # 计算均线
    df['ma5'] = df['close'].rolling(window=5).mean().fillna(0)
    df['ma10'] = df['close'].rolling(window=10).mean().fillna(0)
    df['ma20'] = df['close'].rolling(window=20).mean().fillna(0)

    # 计算长上影
    pt_max = max(df['close'][endindex], df['open'][endindex])
    pt_up = round((df['high'][endindex] - pt_max) / pt_max * 100, 2)
    pre_low = df['low'][endindex - 1]

    start_up_index = startindex
    while start_up_index > 0 and df['close'][start_up_index - 1] > df['open'][start_up_index - 1]:
        start_up_index -= 1

    if df['close'][endindex] > df['low'][start_up_index] and df['ma20'][endindex] > df['ma20'][endindex - 1]:
        if pt_up > 2:
            ma5 = df['ma5'][endindex]
            ma10 = df['ma10'][endindex]
            ma20 = df['ma20'][endindex]
            stock.append(pre_low)
            stock.append(ma5)
            stock.append(ma10)
            stock.append(ma20)
            stock.append('-1')
            return stock
    return None

def handle_doubleline_line(stock, pdate, isToday= False):
    date = datetime.fromtimestamp(stock[4])
    datestr = date.strftime('%Y%m%d')
    # 获取股票实时行情
    realInfo = get_stock_data_real(stock[0])
    if realInfo is None:
        return None
    total_turnover = realInfo['real']['circulation_value']
    if total_turnover > 20000000000:
        return None

    if isToday:
        result = kpl_service.get_kplTrendIncremental(stock[0], isTrend=False)
    else:
        result = kpl_service.get_kplhisMineData(stock[0], pdate.strftime('%Y%m%d'), isTrend=False)
    st = 150
    # 获取股票日线行情
    df = get_kplStockLineData(stock[0], st=st)
    startindexs = df.index[df['time'] == datestr]
    endindexs = df.index[df['time'] == pdate.strftime('%Y%m%d')]
    if startindexs.size == 0:
        return None
    else:
        startindex = startindexs[0]
    if endindexs.size == 0:
        if isToday:
            now = datetime.now()
            now_date = now.strftime('%Y-%m-%d')
            now_date_str = now.strftime('%Y%m%d')
            if pdate.strftime('%Y-%m-%d') == now_date:
                if realInfo is None:
                    return None
                df.loc[len(df)] = [now_date_str, realInfo['real']['open_px'], realInfo['real']['last_px'],
                                   realInfo['real']['high_px'], realInfo['real']['low_px'],
                                   realInfo['real']['total_turnover'], realInfo['real']['total_amount'], 0]
                endindex = st
        else:
            return None
    else:
        endindex = endindexs[0]

    max = df['close'][startindex:endindex].max()

    pre_max= df['close'][startindex - 120:startindex].max()


    # 计算EXPMA13和EXPMA23，筛选收盘价靠近均线的股票
    # EXPMA = close * 2/(N+1) + prev_EXPMA * (N-1)/(N+1)，使用pandas ewm计算
    df['expma13'] = df['close'].ewm(span=13, adjust=False).mean()
    df['expma23'] = df['close'].ewm(span=23, adjust=False).mean()

    close_price = df['close'][endindex]
    expma13_val = df['expma13'][endindex]
    expma23_val = df['expma23'][endindex]

    # 收盘价与EXPMA的距离百分比阈值，距离在2%以内视为"很近"
    distance_threshold = 0.02
    close_to_expma13 = abs(close_price - expma13_val) / close_price <= distance_threshold
    close_to_expma23 = abs(close_price - expma23_val) / close_price <= distance_threshold

    # 收盘价靠近EXPMA13或EXPMA23才返回
    if close_to_expma13 or close_to_expma23:
        if max > pre_max:
            return stock
    return None



#多次试盘
def handle_multipletest_line(stock, pdate):
    date = datetime.fromtimestamp(stock[4])
    datestr = date.strftime('%Y%m%d')
    stock.append(pdate.strftime('%Y%m%d'))

    st = 100
    # 获取股票日线行情
    df = get_kplStockLineData(stock[0], st=st)
    startindexs = df.index[df['time'] == datestr]
    endindexs = df.index[df['time'] == pdate.strftime('%Y%m%d')]

    if startindexs.size == 0:
        return None
    else:
        startindex = startindexs[0]
    if endindexs.size == 0:
        if is_after(hour=10):
            now = datetime.now()
            now_date = now.strftime('%Y-%m-%d')
            now_date_str = now.strftime('%Y%m%d')
            if pdate.strftime('%Y-%m-%d') == now_date:
                realInfo = get_stock_data_real(stock[0])
                if realInfo is None:
                    return None
                df.loc[len(df)] = [now_date_str, realInfo['real']['open_px'], realInfo['real']['last_px'],
                                   realInfo['real']['high_px'], realInfo['real']['low_px'],
                                   realInfo['real']['total_turnover'], realInfo['real']['total_amount'], 0]
                endindex = st
        else:
            return None
    else:
        endindex = endindexs[0]

    after_df = df.loc[startindex + 1:endindex]
    if (after_df['stateZT'] == 1).any():
        return None
    after_df_min = after_df['low'].min()

    df['ma5'] = df['close'].rolling(window=5).mean().fillna(0)
    df['ma10'] = df['close'].rolling(window=10).mean().fillna(0)
    df['ma20'] = df['close'].rolling(window=20).mean().fillna(0)

    # 计算长上影
    pt_max = max(df['close'][endindex], df['open'][endindex])
    pt_up = round((df['high'][endindex] - pt_max) / pt_max * 100, 2)

    start_up_index = startindex
    while start_up_index > 0 and df['close'][start_up_index - 1] > df['open'][start_up_index - 1]:
        start_up_index -= 1

    if df['close'][endindex] > df['low'][start_up_index] and df['ma20'][endindex] > df['ma20'][endindex -1]:
        if pt_up > 2 and df['volume'][endindex] > df['volume'][endindex -1] and  df['close'][endindex] >  df['open'][endindex]:
            return stock
    return None


# 再次涨停
def handle_againlimitup_line(stock, pdate):
    date = datetime.fromtimestamp(stock[4])
    datestr = date.strftime('%Y%m%d')
    stock.append(pdate.strftime('%Y%m%d'))

    st = 100
    # 获取股票日线行情
    df = get_kplStockLineData(stock[0], st=st)
    startindexs = df.index[df['time'] == datestr]
    endindexs = df.index[df['time'] == pdate.strftime('%Y%m%d')]

    if startindexs.size == 0:
        return None
    else:
        startindex = startindexs[0]
    if endindexs.size == 0:
        if is_after(hour=10):
            now = datetime.now()
            now_date = now.strftime('%Y-%m-%d')
            now_date_str = now.strftime('%Y%m%d')
            if pdate.strftime('%Y-%m-%d') == now_date:
                realInfo = get_stock_data_real(stock[0])
                if realInfo is None:
                    return None
                df.loc[len(df)] = [now_date_str, realInfo['real']['open_px'], realInfo['real']['last_px'],
                                   realInfo['real']['high_px'], realInfo['real']['low_px'],
                                   realInfo['real']['total_turnover'], realInfo['real']['total_amount'], 0]
                endindex = st
        else:
            return None
    else:
        endindex = endindexs[0]

    if df['stateZT'][endindex] == 1 and df['stateZT'][endindex - 1] != 1:
        return stock


def handle_windvane_stock(stock, pdate):

    date = datetime.strptime(stock[33], '%Y-%m-%d')
    datestr = date.strftime('%Y%m%d')
    stock.append(pdate.strftime('%Y%m%d'))

    st = 100
    # 获取股票日线行情
    df = get_kplStockLineData(stock[0], st=st)
    startindexs = df.index[df['time'] == datestr]
    endDate = date.strptime(pdate, '%Y-%m-%d')
    endindexs = df.index[df['time'] == endDate.strftime('%Y%m%d')]

    if startindexs.size == 0:
        return None
    else:
        startindex = startindexs[0]
    if endindexs.size == 0:
        now = datetime.now()
        now_date = now.strftime('%Y-%m-%d')
        now_date_str = now.strftime('%Y%m%d')
        if pdate.strftime('%Y-%m-%d') == now_date:
            realInfo = get_stock_data_real(stock[0])
            if realInfo is None:
                return None
            df.loc[len(df)] = [now_date_str, realInfo['real']['open_px'], realInfo['real']['last_px'],
                               realInfo['real']['high_px'], realInfo['real']['low_px'],
                               realInfo['real']['total_turnover'], realInfo['real']['total_amount'], 0]
            endindex = st
        else:
            return None
    else:
        endindex = endindexs[0]


    after_df = df.loc[startindex + 1:endindex]
    after_df_min = after_df['low'].min()
    after_df_max = after_df['high'].max()
    pt = round((after_df_max - df['close'][endindex]) / after_df_max * 100, 2)

    if pt > 20 and df['close'][endindex] < 50:
        print('=====', pt, stock[1]),
        return stock
    print('=====222', pt, stock[1]),
    return None

def task_dragon_turning_back_stock(stock,pdate):
    date = datetime.fromtimestamp(stock[4])
    datestr = date.strftime('%Y%m%d')
    # 获取股票日线行情
    df = get_kplStockLineData(stock[0])
    startindexs = df.index[df['time'] == datestr]
    if startindexs.size == 0:
        return None
    startindex = startindexs[0]

    max_index = df['high'].iloc[startindex:].idxmax()
    # max_index = df['high'].idxmax()

    max_row = df.loc[max_index]
    max_time = max_row['time']
    max_high = max_row['high']
    # 最高价到今天的区间的最低价
    min_low = df["low"].iloc[max_index:].min()
    min_index = df["low"].iloc[max_index:].idxmin()

    today_close = df.iloc[-1]['close']
    today_high = df.iloc[-1]['high']

    # 最后一条k线到最高点的距离
    today_high_rate = (today_high - max_high) / max_high * 100

    today_rate = (df.iloc[-1]['close'] - df.iloc[-2]['close']) / df.iloc[-2]['close'] * 100
    callback = math.fabs((min_low - max_high) / max_high * 100)

    if callback > 20 and min_index < df.shape[0] - 1 and today_high_rate < -20:
        stock.append(min_low)
        return stock
    return None

def task_handle_hot_stock(stock, hot):
    result = kpl_service.getstockconcepts(stock[0])
    if result['errcode'] == '0':
        hots_info = result['info']
        hots = list(map(lambda hot: hot[1], hots_info))
        if hot in hots:
            return stock
        else:
            return None
    else:
        return None

def is_after_10():
    now = datetime.now()
    if now.hour >= 10:
        return True

    #     return True
    return False

def is_after(hour, minute=0):
    now = datetime.now()
    now_date = now.strftime('%Y-%m-%d')
    if now.hour > hour:
        return True

    if now.hour == hour and now.minute > minute:
        return True
    return False

def is_after_3_00():
    now = datetime.now()
    now_date = now.strftime('%Y-%m-%d')
    if now.hour >= 15:
        return True
    return False

def is_after_9_00():
    now = datetime.now()
    now_date = now.strftime('%Y-%m-%d')
    if now.hour >= 9:
        return True
    return False


#获取概念日线行情
def get_kplConceptLineData(code, index = 0, st=240):
    try:

        url = 'https://apphis.longhuvip.com/w1/api/index.php'
        params = {'StockID': code, 'c': 'ZhiShuKLine',
                  'a': 'GetPlateKLineDay', 'PhoneOSNew': '2',
                  'VerSion': '5.16.0.5',
                  'apiv': 'w38', 'st': 240, 'Index': index}
        re = http_client.post(url, data=params)
        result = re.json()
        data_df = pd.DataFrame(columns=['time', 'open', 'close', 'high', 'low', 'volume'])
        if int(result['errcode']) == 0:
            for index, data in enumerate(result['x']):
                date_str = result['x'][index]
                day_data = list()
                day_data.append(date_str)
                day_data.extend(result['y'][index])
                day_data.append(result['vol'][index])
                data_df.loc[index] = day_data
        return data_df
    except Exception as e:
        return None

#获取股票日线行情
def get_kplStockLineData(code, index=0, st=100):
    try:
        url = 'https://apphis.longhuvip.com/w1/api/index.php'
        params = {'StockID': code, 'c': 'StockLineData',
                  'a': 'GetKLineDay_W14', 'PhoneOSNew': '2',
                  'VerSion': '5.16.0.5',
                  'apiv': 'w38', 'st': st, 'Index': index,
                  'Is_FS': 1}
        re = http_client.post(url, data=params)
        result = re.json()
        data_df = pd.DataFrame(columns=['time', 'open', 'close', 'high', 'low', 'turnover', 'volume',  'stateZT'])
        if int(result.get('errcode', -1)) == 0:
            x_data = result.get('x', [])
            y_data = result.get('y', [])
            turnover_data = result.get('turnover', [0] * len(x_data))
            vol_data = result.get('vol', [0] * len(x_data))
            state_zt_data = result.get('stateZT', [0] * len(x_data))

            for index, date_str in enumerate(x_data):
                if index >= len(y_data):
                    break
                day_data = list()
                day_data.append(date_str)
                day_data.extend(y_data[index]) # open, close, high, low
                day_data.append(turnover_data[index] if index < len(turnover_data) else 0)
                day_data.append(vol_data[index] if index < len(vol_data) else 0)
                day_data.append(state_zt_data[index] if index < len(state_zt_data) else 0)
                data_df.loc[index] = day_data
        return data_df

    except Exception as e:
        return None

# 获取概念实时信息
def get_concept_data_real(code):

    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'StockID': code, 'c': 'ZhiShuKLine',
              'a': 'GetKLineToday', 'PhoneOSNew': '2',
              'VerSion': '5.16.0.5',
              'apiv': 'w38', 'State': 2}
    re = http_client.post(url, data=params)
    result = re.json()
    return result

# 获取股票实时信息
def get_stock_data_real(code):

    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'StockID': code, 'c': 'StockL2Data',
              'a': 'GetStockPanKou_Narrow', 'PhoneOSNew': '2',
              'VerSion': '5.16.0.5',
              'apiv': 'w38', 'State': 2}
    re = http_client.post(url, data=params)
    result = re.json()
    return result

# 获取当前涨停股票
def get_now_HomeDingPan(pidType=3):
    try:
        url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
        params = {'Index': '0', 'Order': 1,
                  'PhoneOSNew': 2, 'PidType': pidType, 'Type': '4',
                  'VerSion': '5.16.0.5', 'a': 'DailyLimitPerformance',
                  'apiv': 'w38', 'c': 'HomeDingPan', 'st': 150}
        re = http_client.get(url, params=params)
        result = re.json()
        if int(result['errcode']) == 0:
            stocks = result['info'][0]
            return stocks
    except Exception as e:
        return []

# 获取历史涨停股票
def get_his_homeDingPan(datestr, PidType, format= '%Y-%m-%d'):
    from views import redis_tool
    app = create_app('product')
    with app.app_context():
        limitStock = LimitUpStock.query.filter(and_(LimitUpStock.date == datestr, LimitUpStock.pidType == PidType)).first()
        if not limitStock:

            url = 'https://apphis.longhuvip.com/w1/api/index.php'
            params = {'Day': datestr, 'Index': '0', 'Order': 0,
                      'PhoneOSNew': '2', 'PidType': PidType, 'Type': '4',
                      'VerSion': '5.16.0.5', 'a': 'DailyLimitPerformance',
                      'apiv': 'w38', 'c': 'HisHomeDingPan', 'st': 1000}
            re = http_client.post(url, data=params)
            result = re.json()

            if int(result['errcode']) == 0:
                stocks = result['info'][0]
                limitUpStock = LimitUpStock()
                limitUpStock.date = datetime.strptime(datestr, format)
                limitUpStock.pidType = PidType
                limitUpStock.content = json.dumps(stocks)
                db.session.add(limitUpStock)
                db.session.commit()
                return stocks
            return []
        else:
            stocks = json.loads(limitStock.content)
            return stocks

def get_bids(code):
    try:
        df = ak.stock_bid_ask_em(code)
        buy1_amount = df['value'][10] * df['value'][11]
        return buy1_amount

    except Exception as e:
        return

# 获取原始断板反包的数据，经过处理过的 最低价 前一天的分时 。。。。时间23 流通值24
def handle_origin_brokenboard_line(stock, pdate, isToday= False):
    date = datetime.fromtimestamp(stock[4])
    datestr = date.strftime('%Y%m%d')
    # 时间
    stock.append(pdate.strftime('%Y%m%d'))
    # 获取股票实时行情
    realInfo = get_stock_data_real(stock[0])
    if realInfo is None:
        return None
    total_turnover = realInfo['real']['circulation_value']
    stock.append(f'{total_turnover}')
    if total_turnover > 20000000000:
        return None
    if isToday:
        result = kpl_service.get_kplTrendIncremental(stock[0], isTrend=False)
    else:
        result = kpl_service.get_kplhisMineData(stock[0], pdate.strftime('%Y%m%d'), isTrend=False)

    volumeturnover = result['volumeturnover'][:-1]
    volumeturnoverDf = pd.DataFrame(volumeturnover, columns=['time', 'vol', 'amount', 'isUp'])
    volumeturnoverDf['amount'] = pd.to_numeric(volumeturnoverDf['amount'])

    # 找到全天最大的成交额及其在 volumeturnoverDf 中的位置
    max_amount_index = volumeturnoverDf['amount'].idxmax()
    max_amount = volumeturnoverDf.at[max_amount_index, 'amount']
    # 加入最大成交量25
    stock.append(f'{max_amount}')
    # 加入最大成交量位置26
    stock.append(f'{max_amount_index}')

    st = 100
    # 获取股票日线行情
    df = get_kplStockLineData(stock[0], st=st)
    startindexs = df.index[df['time'] == datestr]
    endindexs = df.index[df['time'] == pdate.strftime('%Y%m%d')]
    if startindexs.size == 0:
        return None
    else:
        startindex = startindexs[0]
    if endindexs.size == 0:
        if isToday:
            now = datetime.now()
            now_date = now.strftime('%Y-%m-%d')
            now_date_str = now.strftime('%Y%m%d')
            if pdate.strftime('%Y-%m-%d') == now_date:
                if realInfo is None:
                    return None
                df.loc[len(df)] = [now_date_str, realInfo['real']['open_px'], realInfo['real']['last_px'],
                                   realInfo['real']['high_px'], realInfo['real']['low_px'],
                                   realInfo['real']['total_turnover'], realInfo['real']['total_amount'], 0]
                endindex = st
        else:
            return None
    else:
        endindex = endindexs[0]

    up = round((df['close'][endindex] - df['open'][endindex]) / df['close'][endindex] * 100, 2)
    if up > 5:
        return None
    low_df = df[startindex: endindex]
    low_min = low_df['low'].min()
    # 加入最低价格27
    stock.append(f'{low_min}')


    up_df = df[endindex - 10: endindex]
    up_min = df['close'].min()
    up_max = df['close'].max()
    max_pt = round((up_max - up_min) / up_min * 100, 2)
    if max_pt > 50:
        return None

    # 涨停后放量
    if df['volume'][startindex] > df['volume'][startindex + 1]:
        return None

    if endindex == startindex + 1:
        if df['close'][endindex] < df['close'][endindex-1] / 100 * 96:
            return stock
        else:
            return None




    min_df = df[startindex + 1: endindex]
    min_price = min_df['low'].min()
    if startindex + 1 < endindex -1:
        up_df = df[startindex + 1: endindex -1]
        if (up_df['stateZT'] == 1).any():
            return None
    max_df = df[startindex: endindex-1]
    max_price = max_df['high'].max()
    # 最后收盘价不能大于最高价
    if df['close'][endindex] > max_price:
        return None
    if max_amount < total_turnover * 0.004:
        return None

    # 最后收盘价不能小于最小价格
    if df['close'][endindex] > min_price - df['close'][endindex] * 0.01:
        # 把前一天的成交额加入进来28
        time = df['time'][endindex - 1]
        his_trend = kpl_service.get_kplhisMineData(stock[0], time, isTrend=False)
        if int(result['errcode']) != 0:
            return None
        prev_volumeturnover = his_trend['volumeturnover'][:-1]
        today_turnover = volumeturnoverDf['amount'].iloc[:max_amount_index].sum()
        # prev_turnover 是昨日开始到 max_amount_index 的总成交额
        prev_turnover = sum([float(item[2]) for item in prev_volumeturnover[:max_amount_index]])
        ratio = round(today_turnover / prev_turnover, 2)
        # 28
        stock.append(prev_volumeturnover)
        # 29
        stock.append(ratio)
        return stock
    # 最后收盘价收阳
    if df['close'][endindex] > df['open'][endindex]:
        # 把前一天的成交额加入进来28
        time = df['time'][endindex - 1]
        his_trend = kpl_service.get_kplhisMineData(stock[0], time, isTrend=False)
        if int(result['errcode']) != 0:
            return None
        prev_volumeturnover = his_trend['volumeturnover'][:-1]
        today_turnover = volumeturnoverDf['amount'].iloc[:max_amount_index].sum()
        # prev_turnover 是昨日开始到 max_amount_index 的总成交额
        prev_turnover = sum([float(item[2]) for item in prev_volumeturnover[:max_amount_index]])
        ratio = round(today_turnover / prev_turnover, 2)
        # 28
        stock.append(prev_volumeturnover)
        # 29
        stock.append(ratio)
        return stock
    # if max_amount < total_turnover * 0.003:
    #     return None
    # if max_amount > total_turnover * 0.005:
    #     return stock

    return None