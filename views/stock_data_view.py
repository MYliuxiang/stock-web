from concurrent.futures import as_completed
from flask import Blueprint, request, jsonify
import akshare as ak
from tools import http_client
import pandas as pd
from datetime import datetime
from dao import TradingCalendar
from tools import lx_date_tool
import concurrent.futures
from sqlalchemy import desc
from services import kpl_service

sdata = Blueprint('sdata', __name__)


@sdata.route('/daily')
def stock_data_daily():
    stock_zh_a_hist_df = ak.stock_zh_a_hist(symbol="603679", period="daily", start_date="20210101", end_date="20211231",
                                            adjust="qfq")
    return {'code': 200, 'data': stock_zh_a_hist_df.to_json(orient='values')}


@sdata.route('/istrading')
def is_trading_day():
    dateStr = datetime.now().strftime('%Y-%m-%d')
    is_trading = lx_date_tool.is_trading_day(dateStr)
    return jsonify({'code': 1, 'data': is_trading, 'message': '请求成功'})


# 获取实时股票列表行情
@sdata.route('/stockList', methods=["GET", "POST"])
def stock_data_stockList():
    try:
        code = request.form['codes']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})

    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'StockIDList': code, 'c': 'UserSelectStock',
              'a': 'RefreshStockList', 'PhoneOSNew': '2',
              'VerSion': '5.16.0.5',
              'apiv': 'w38'}
    re = http_client.post(url, data=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})

    return jsonify({'code': 0, 'message': '请求失败'})


# 获取实时股票行情
@sdata.route('/narrow', methods=["GET", "POST"])
def stock_data_narrow():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    result = kpl_service.stock_data_narrow(code)
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})

    return jsonify({'code': 0, 'message': '请求失败'})


# 获取历史日线股票行情
@sdata.route('/stockLineData', methods=["GET", "POST"])
def get_stockLineData():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    index = 0
    if request.form.get('index'):
        index = int(request.form['index'])
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'StockID': code, 'c': 'StockLineData',
              'a': 'GetKLineDay_W14', 'PhoneOSNew': '2',
              'VerSion': '5.16.0.5',
              'apiv': 'w38', 'st': 240, 'Index': index,
              'Is_FS': 1}
    re = http_client.post(url, data=params)
    result = re.json()
    data_df = pd.DataFrame(columns=['close', 'open', 'high', 'low', 'timestamp', 'turnover', 'volume'])
    if int(result.get('errcode', -1)) == 0:
        x_data = result.get('x', [])
        y_data = result.get('y', [])
        turnover_data = result.get('turnover', [0] * len(x_data))
        vol_data = result.get('vol', [0] * len(x_data))

        for index, date_str in enumerate(x_data):
            if index >= len(y_data):
                break
            day_data = list()
            day_data.extend(y_data[index])  # open, close, high, low (注意顺序，原代码是先加 y 再加 timestamp)
            try:
                dt = datetime.strptime(date_str, '%Y%m%d')
                timestamp = int(dt.timestamp() * 1000)
            except:
                timestamp = 0
            day_data.append(timestamp)
            day_data.append(turnover_data[index] if index < len(turnover_data) else 0)
            day_data.append(vol_data[index] if index < len(vol_data) else 0)
            data_df.loc[index] = day_data
        return jsonify({'code': 1, 'data': data_df.to_dict(orient='records'), 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': '请求失败'})


# 获取历史日线股票行情(kpl)
@sdata.route('/kplStockLineData', methods=["GET", "POST"])
def get_kplStockLineData():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    index = 0
    if request.form.get('index'):
        index = int(request.form['index'])
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'StockID': code, 'c': 'StockLineData',
              'a': 'GetKLineDay_W14', 'PhoneOSNew': '2',
              'VerSion': '5.16.0.5',
              'apiv': 'w38', 'st': 240, 'Index': index,
              'Is_FS': 1}
    re = http_client.post(url, data=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': '请求失败'})


# 获取历史日线股票行情(kpl)
@sdata.route('/kplStockWeekLineData', methods=["GET", "POST"])
def get_kplStockWeekLineData():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    index = 0
    if request.form.get('index'):
        index = int(request.form['index'])
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'StockID': code, 'c': 'StockLineData',
              'a': 'GetKLineDay_W14', 'PhoneOSNew': '2',
              'VerSion': '5.16.0.5',
              'apiv': 'w38', 'st': 240, 'Index': index, 'Type': 'w',
              'Is_FS': 1}
    re = http_client.post(url, data=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': '请求失败'})


# 获取股票今日日线
@sdata.route('/StockLineToday', methods=["GET", "POST"])
def stock_stockline_today():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})

    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'

    params = {'Index': 0, 'PhoneOSNew': 2,
              'StockID': code, 'Type': 'd',
              'VerSion': '5.16.0.5', 'a': 'GetKLineToday_W14',
              'apiv': 'w38', 'c': 'StockLineData', 'st': 400}
    re = http_client.post(url, data=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})

    return jsonify({'code': 0, 'message': '请求失败'})


@sdata.route('/stockwlinetoday', methods=["GET", "POST"])
def stock_stockweekline_today():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})

    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'

    params = {'Index': 0, 'PhoneOSNew': 2,
              'StockID': code, 'Type': 'w',
              'VerSion': '5.16.0.5', 'a': 'GetKLineToday_W14',
              'apiv': 'w38', 'c': 'StockLineData', 'st': 400}
    re = http_client.post(url, data=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})

    return jsonify({'code': 0, 'message': '请求失败'})


# 获取股票今日主买卖
@sdata.route('/StockLineToday', methods=["GET", "POST"])
def stock_LineToday():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})

    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'PhoneOSNew': 2, 'StockID': code, 'VerSion': '5.16.0.5',
              'a': 'StockDPRealData', 'apiv': 'w38', 'c': 'StockYiDongKanPan'}
    re = http_client.post(url, data=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})

    return jsonify({'code': 0, 'message': '请求失败'})


# 获取历史分时行情
@sdata.route('/kplhisMineData', methods=["GET", "POST"])
def get_kplhisMineData():
    try:
        code = request.form['code']
        date = request.form['date']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    if len(code) == 0 or len(date) == 0:
        return jsonify({'code': 1, 'data': '', 'message': '请传递正确的参数'})
    try:
        type = request.form['type']
    except Exception as e:
        type = "Trend"
    if type == "VolTur":
        istrend = False
    else:
        istrend = True

    result = kpl_service.get_kplhisMineData(code, date, isTrend=istrend)
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': '请求失败'})


# 获取今日分时线行情
@sdata.route('/kplTrendIncremental', methods=["GET", "POST"])
def get_kplTrendIncremental():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    try:
        type = request.form['type']
    except Exception as e:
        type = "Trend"
    if type == "VolTur":
        istrend = False
    else:
        istrend = True
    result = kpl_service.get_kplTrendIncremental(code, isTrend=istrend)

    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': '请求失败'})


# 获取今日分时线净量行情
@sdata.route('/getMainMonitor_Trend_w30', methods=["GET", "POST"])
def get_mainMonitor_trend_w30():
    try:
        code = request.form['code']
        money = request.form['money']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'IsBS': 0, 'Money': money,
              'PhoneOSNew': 2, 'StockID': code, 'VerSion': '5.16.0.5',
              'a': 'GetMainMonitor_Trend_w30', 'apiv': 'w38',
              'c': 'StockL2Data'}
    re = http_client.post(url, data=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': '请求失败'})


# 获取历史分时线净量行情
@sdata.route('/gethisMainMonitor_Trend_w30', methods=["GET", "POST"])
def get_hismainMonitor_trend_w30():
    try:
        code = request.form['code']
        money = request.form['money']
        date = request.form['date']

    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'Date': date, 'IsBS': 0, 'Money': money,
              'PhoneOSNew': '2', 'StockID': code, 'VerSion': '5.16.0.5',
              'a': 'GetMainMonitor_Trend_w30', 'apiv': 'w38', 'c': 'StockL2History'}
    re = http_client.post(url, data=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': '请求失败'})


# 获取前几日分时线行情
@sdata.route('/kplStockTrend5Min', methods=["GET", "POST"])
def get_stockTrend5Min():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})

    try:
        type = request.form['type']
    except Exception as e:
        type = "Trend"

    if type == "VolTur":
        istrend = False
    else:
        istrend = True
    result = kpl_service.get_stockTrend5Min(code, isTrend=istrend)

    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': '请求失败'})


@sdata.route('/conceptWeather', methods=["GET", "POST"])
def concept_weather():
    try:
        dateStr = request.form['date']
    except:
        dateStr = datetime.now().strftime('%Y-%m-%d')

    if tld_tool.is_trading(dateStr) and lx_date_tool.is_today(dateStr):

        url = 'https://apphis.longhuvip.com/w1/api/index.php'
        params = {'Day': dateStr, 'PhoneOSNew': 2, 'VerSion': '5.16.0.5', 'a': 'DiskReview', 'apiv': 'w38',
                  'c': 'HisHomeDingPan'}
        re = http_client.post(url, data=params)
        result = re.json()
        if int(result['errcode']) == 0:
            return jsonify({'code': 1, 'data': result['info'], 'message': '请求成功'})
        return jsonify({'code': 0, 'data': result['info'], 'message': '请求失败'})
    else:
        url = 'https://apphis.longhuvip.com/w1/api/index.php'
        params = {'Index': '0', 'PhoneOSNew': '2', 'VerSion': '5.16.0.5', 'a': 'ChangeStatistics', 'apiv': 'w38',
                  'c': 'HisHomeDingPan', 'st': '1'}
        re = http_client.post(url, data=params)
        result = re.json()
        if int(result['errcode']) == 0:
            return jsonify({'code': 1, 'data': result['info'][0], 'message': '请求成功'})
        return jsonify({'code': 0, 'data': {}, 'message': '请求失败'})


# 获取概念日线行情
@sdata.route('/conceptDay', methods=["GET", "POST"])
def get_conceptDay():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    index = 0
    if request.form.get('index'):
        index = int(request.form['index'])
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'StockID': code, 'c': 'ZhiShuKLine',
              'a': 'GetPlateKLineDay', 'PhoneOSNew': '2',
              'VerSion': '5.16.0.5',
              'apiv': 'w38', 'st': 240, 'Index': index}
    re = http_client.post(url, data=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': '请求失败'})


# 获取概念今日分时线行情
@sdata.route('/conceptMin', methods=["GET", "POST"])
def get_conceptMin():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php?'
    params = {'PhoneOSNew': 2, 'StockID': code,
              'VerSion': '5.16.0.5', 'a': 'GetTrendIncremental',
              'apiv': 'w38', 'c': 'ZhiShuL2Data'}
    re = http_client.get(url, params=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': '请求失败'})


# 获取概念历史分时行情
@sdata.route('/concepthisMine', methods=["GET", "POST"])
def get_concepthisMine():
    try:
        code = request.form['code']
        date = request.form['date']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    if len(code) == 0 or len(date) == 0:
        return jsonify({'code': 1, 'data': '', 'message': '请传递正确的参数'})
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'Day': date, 'StockID': code, 'VerSion': '5.16.0.5',
              'a': 'GetTrendIncremental', 'apiv': 'w38', 'c': 'ZhiShuL2Data'}
    re = http_client.post(url, data=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': result['errmsg']})


# 获取概念今日分时线成交量
@sdata.route('/conceptMinvol', methods=["GET", "POST"])
def get_conceptMinvol():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php?'
    params = {'PhoneOSNew': 2, 'StockID': code,
              'VerSion': '5.16.0.5', 'a': 'GetVolTurIncremental',
              'apiv': 'w38', 'c': 'ZhiShuL2Data'}
    re = http_client.get(url, params=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': '请求失败'})


# 获取概念历史分时成交量
@sdata.route('/concepthisMinevol', methods=["GET", "POST"])
def get_concepthisMinevol():
    try:
        code = request.form['code']
        date = request.form['date']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    if len(code) == 0 or len(date) == 0:
        return jsonify({'code': 1, 'data': '', 'message': '请传递正确的参数'})
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'Day': date, 'StockID': code, 'VerSion': '5.16.0.5',
              'a': 'GetVolTurIncremental', 'apiv': 'w38', 'c': 'ZhiShuL2Data'}
    re = http_client.post(url, data=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': result['errmsg']})


# 获取概念头部信息
@sdata.route('/conceptheader', methods=["POST"])
def get_conceptheader():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'PlateID': code, 'VerSion': '5.18.0.5',
              'a': 'GetPlate_Info_QJ', 'apiv': 'w39',
              'c': 'ZhiShuRanking', 'PhoneOSNew': 2}
    re = http_client.get(url, params=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': result['errmsg']})


# 获取概念概念头部历史信息
@sdata.route('/concepthisheader', methods=["GET", "POST"])
def get_concepthisheader():
    try:
        code = request.form['code']
        date = request.form['date']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    if len(code) == 0 or len(date) == 0:
        return jsonify({'code': 1, 'data': '', 'message': '请传递正确的参数'})
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'Date': date, 'PlateID': code, 'VerSion': '5.16.0.5',
              'a': 'GetPlate_Info_QJ', 'apiv': 'w38',
              'c': 'ZhiShuRanking', 'PhoneOSNew': 2}
    re = http_client.get(url, params=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': result['errmsg']})


# 获取概念头部详细信息
@sdata.route('/conceptdetailheader', methods=["GET", "POST"])
def get_conceptdetailheader():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'StockID': code, 'VerSion': '5.18.0.5',
              'a': 'GetPanKou', 'apiv': 'w39',
              'c': 'ZhiShuL2Data', 'PhoneOSNew': 2}
    re = http_client.get(url, params=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': result['errmsg']})


# #获取概念概念头部历史详细信息
@sdata.route('/concepthisdetailheader', methods=["GET", "POST"])
def get_concepthisdetailheader():
    try:
        code = request.form['code']
        date = request.form['date']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    if len(code) == 0 or len(date) == 0:
        return jsonify({'code': 1, 'data': '', 'message': '请传递正确的参数'})
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'Day': date, 'StockID': code, 'VerSion': '5.16.0.5',
              'a': 'GetPanKou', 'apiv': 'w38', 'c': 'ZhiShuL2Data', 'PhoneOSNew': 2}
    re = http_client.post(url, data=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': result['errmsg']})


# 获取概念今日异动
@sdata.route('/ConceptionPoint', methods=["GET", "POST"])
def get_ConceptionPoint():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php?'
    params = {'PhoneOSNew': 2, 'PlateID': code,
              'VerSion': '5.16.0.5', 'a': 'BKFenShiZhiBo',
              'apiv': 'w38', 'c': 'ConceptionPoint'}
    re = http_client.get(url, params=params)
    result = re.json()
    print(result)

    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': '请求失败'})


# 获取概念历史异动
@sdata.route('/HisConceptionPoint', methods=["GET", "POST"])
def get_HisConceptionPoint():
    try:
        code = request.form['code']
        date = request.form['date']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})

    if len(code) == 0 or len(date) == 0:
        return jsonify({'code': 1, 'data': '', 'message': '请传递正确的参数'})
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'Date': date, 'PlateID': code, 'VerSion': '5.16.0.5',
              'a': 'HisConceptionPoint', 'apiv': 'w38', 'c': 'BKFenShiZhiBo'}
    re = http_client.post(url, data=params)
    result = re.json()
    print(re)
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})
    return jsonify({'code': 0, 'data': {}, 'message': result['errmsg']})


# 获取概念今日日线
@sdata.route('/ConceptionLineToday', methods=["GET", "POST"])
def stock_conception_linetoday():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})

    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'StockID': code, 'c': 'ZhiShuKLine',
              'a': 'GetKLineToday', 'PhoneOSNew': '2',
              'VerSion': '5.16.0.5',
              'apiv': 'w38', 'State': 2}
    re = http_client.post(url, data=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})

    return jsonify({'code': 0, 'message': '请求失败'})


# 获取历史连板股票
# PidType连板数
@sdata.route('/HisHomeDingPan', methods=["GET", "POST"])
def stock_HisHomeDingPan():
    try:
        date = request.form['date']
        PidType = request.form['PidType']

    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})

    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'Day': date, 'Index': '0', 'Order': 0,
              'PhoneOSNew': '2', 'PidType': PidType, 'Type': '4',
              'VerSion': '5.16.0.5', 'a': 'DailyLimitPerformance',
              'apiv': 'w38', 'c': 'HisHomeDingPan', 'st': 1000}
    re = http_client.post(url, data=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})

    return jsonify({'code': 0, 'message': '请求失败'})
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})

    return jsonify({'code': 0, 'message': '请求失败'})


# 获取今日连板股票
# PidType连板数
@sdata.route('/HomeDingPan', methods=["GET", "POST"])
def stock_HomeDingPan():
    try:
        PidType = request.form['PidType']

    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})

    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'Index': '0', 'Order': 0,
              'PhoneOSNew': 2, 'PidType': PidType, 'Type': '4',
              'VerSion': '5.17.0.9', 'a': 'DailyLimitPerformance',
              'apiv': 'w38', 'c': 'HomeDingPan', 'st': 1000}
    re = http_client.get(url, params=params)
    result = re.json()
    if int(result['errcode']) == 0:
        return jsonify({'code': 1, 'data': result, 'message': '请求成功'})

    return jsonify({'code': 0, 'message': '请求失败'})


# 获取今日所有涨停股票
@sdata.route('/allHomeDingPan', methods=["GET", "POST"])
def stock_all_HomeDingPan():
    stocks = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(task_all_homeDingPan, pidtype) for pidtype in range(1, 6)]
        for future in as_completed(futures):
            try:
                if future.result() is not None:
                    stocks.extend(future.result())
            except Exception as e:
                return jsonify({'code': 0, 'message': '请求失败'})
    return jsonify({'code': 1, 'message': '成功', 'data': stocks})


def task_all_homeDingPan(PidType):
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'Index': '0', 'Order': 0,
              'PhoneOSNew': 2, 'PidType': PidType, 'Type': '4',
              'VerSion': '5.17.0.9', 'a': 'DailyLimitPerformance',
              'apiv': 'w38', 'c': 'HomeDingPan', 'st': 1000}
    re = http_client.get(url, params=params)

    result = re.json()
    if int(result['errcode']) == 0:
        stocks = result['info'][0]
        return stocks
    return []


# 获取历史涨停的股票
@sdata.route('/limitUpSotcks', methods=["GET", "POST"])
def stock_limitUpSotcks():
    try:
        dateStr = request.form['date']
        count = request.form['count']
    except Exception as e:
        dateStr = datetime.now().strftime('%Y-%m-%d')
        count = 10
    date = datetime.strptime(dateStr, '%Y-%m-%d')
    dates = TradingCalendar.query.filter(TradingCalendar.trade_date < date).order_by(
        desc(TradingCalendar.trade_date)).limit(count).all()
    stocks = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        from tools import task
        futures = [executor.submit(task.task_his_all_homeDingPan, date.trade_date) for date in dates]
        for future in as_completed(futures):
            try:
                stockInfo = future.result()
                stocks.append(stockInfo)
            except Exception as e:
                return jsonify({'code': 0, 'message': '请求失败'})
    return jsonify({'code': 1, 'message': '成功', 'data': stocks})


# 导出2024-2025年首板涨停数据到CSV
@sdata.route('/export_first_limit_up')
def export_first_limit_up():
    # 使用 .date() 确保与数据库中的 Date 类型匹配
    start_date = datetime(2024, 1, 1).date()
    end_date = datetime(2025, 12, 31).date()
    
    # 获取所有交易日，用于计算索引偏移
    all_trades = TradingCalendar.query.order_by(TradingCalendar.trade_date).all()
    if not all_trades:
        return jsonify({'code': 0, 'message': '未找到交易日数据'})
    
    # 建立日期到索引的映射
    all_dates = [t.trade_date for t in all_trades]
    date_to_index = {d: i for i, d in enumerate(all_dates)}
    
    # 筛选目标时段内的交易日
    target_trades = [t for t in all_trades if start_date <= t.trade_date <= end_date]
    
    if not target_trades:
        return jsonify({'code': 0, 'message': '目标时段内无交易日'})

    from tools import task
    all_results = []
    
    def fetch_day_data(trade_date):
        date_str = trade_date.strftime('%Y-%m-%d')
        current_idx = date_to_index.get(trade_date)
        
        # 计算前180个交易日和后10个交易日
        pre_180_date = ""
        after_10_date = ""
        
        if current_idx is not None:
            if current_idx >= 180:
                pre_180_date = all_dates[current_idx - 180].strftime('%Y-%m-%d')
            if current_idx + 10 < len(all_dates):
                after_10_date = all_dates[current_idx + 10].strftime('%Y-%m-%d')
        
        # PidType=1 表示首板
        stocks = task.get_his_homeDingPan(date_str, 1)
        day_data = []
        for stock in stocks:
            day_data.append({
                'date': date_str, 
                'code': stock[0],
                'pre_180_date': pre_180_date,
                'after_10_date': after_10_date
            })
        return day_data

    with concurrent.futures.ThreadPoolExecutor(max_workers=15) as executor:
        futures = {executor.submit(fetch_day_data, trade.trade_date): trade.trade_date for trade in target_trades}
        for future in concurrent.futures.as_completed(futures):
            try:
                all_results.extend(future.result())
            except Exception as e:
                print(f"Error fetching data: {e}")
                
    if not all_results:
        return jsonify({'code': 0, 'message': '未获取到涨停数据'})
        
    df = pd.DataFrame(all_results)
    df = df.sort_values(by=['date', 'code'])
    csv_filename = 'first_limit_up_2024_2025_with_dates.csv'
    df.to_csv(csv_filename, index=False, encoding='utf-8-sig')
    
    return jsonify({
        'code': 1, 
        'message': f'导出完成，共{len(all_results)}条数据', 
        'data': {'file': csv_filename, 'count': len(all_results)}
    })


# 获取当日竞价成交比例
@sdata.route('/callauctionrate', methods=["GET", "POST"])
def get_callauctionrate():
    try:
        code = request.form['code']
    except Exception as e:
        return jsonify({'code': 0, 'message': '参数错误'})
    if len(code) == 0:
        return jsonify({'code': 1, 'data': '', 'message': '请传递正确的参数'})

    volInfo = get_GetStockVolTurIncremental(code)
    if int(volInfo['errcode']) != 0:
        return jsonify({'code': 0, 'data': {}, 'message': '请求出现问题'})

    realInfo = get_stock_data_real(code)
    if int(realInfo['errcode']) != 0:
        return jsonify({'code': 0, 'data': {}, 'message': '请求出现问题'})

    market_value = realInfo['real']['market_value']
    vol = volInfo['volumeturnover']
    if len(vol) == 0:
        return jsonify({'code': 0, 'data': {}, 'message': '请求出现问题'})
    info = vol[0]
    rate = f"{((info[2] / market_value) * 100) :.2f}"
    return jsonify({'code': 1, 'data': {'market_value': market_value,
                                        'vol': info[1], 'rate': rate, 'trade_amount': info[2], 'code': code},
                    'message': '请求成功'})


def get_GetStockVolTurIncremental(code):
    code = request.form['code']
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'StockID': code, 'c': 'StockL2Data',
              'a': 'GetStockVolTurIncremental', 'PhoneOSNew': '2',
              'VerSion': '5.16.0.5', 'apiv': 'w38'}
    re = http_client.post(url, data=params)
    result = re.json()
    return result


# 获取最新数据
def get_stock_data_real(code):
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'StockID': code, 'c': 'StockL2Data',
              'a': 'GetStockPanKou_Narrow', 'PhoneOSNew': '2',
              'VerSion': '5.16.0.5',
              'apiv': 'w38', 'State': 2}
    re = http_client.post(url, data=params)
    result = re.json()
    return result




