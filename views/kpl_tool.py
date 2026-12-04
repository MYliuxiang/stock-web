from sqlalchemy import desc
from datetime import datetime
from dao import HisHot, TradingCalendar
from manger import db
from views import notice_tool
from collections import Counter
from tools import http_client

# 获取开盘了股票概念信息
def get_kpl_hots(code):
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php?'
    params = {'StockID': code, 'c': 'StockL2Data', 'a': 'GetFeaturedSection',
              'PhoneOSNew': '2',
              'VerSion': '5.16.0.5', 'apiv': 'w38' }
    re = http_client.post(url, data=params)
    result = re.json()
    if result['errcode'] == '0':
        return result['info']
    else:
        notice_tool.send_push_message('获取开盘了股票概念信息失败')
        return list()

# 获取历史数据
def get_kpl_his_data(code):
    # open   close  hight  low
    # [21.3, 20.77, 21.71, 20.65]
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'StockID': code, 'c': 'StockLineData', 'a': 'GetKLineDay_W14',
              'PhoneOSNew': '2',
              'VerSion': '5.16.0.5', 'apiv': 'w38', 'st': '6', 'Index': '0', 'Type': 'd'}
    re = http_client.post(url, data=params)
    result = re.json()
    return result


def get_kpl_real_data(code):
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'StockID': code, 'c': 'StockL2Data', 'a': 'GetStockPanKou_Narrow',
              'PhoneOSNew': '2',
              'VerSion': '5.16.0.5', 'apiv': 'w38', 'State': '1'}
    re = http_client.post(url, data=params)
    result = re.json()
    return result


def get_low_data(code):
    low = 10000
    last_px = 0
    his_data = get_kpl_his_data(code)
    if his_data['errcode'] != '0':
        return low, last_px
    else:
        dates = his_data['x']
        last_px = his_data['y'][len(dates) - 1][1]
        for i in reversed(range(len(dates))):
            if i == 0:
                break
            pre_close = his_data['y'][i - 1][1]
            rate = (his_data['y'][i][1] - pre_close) / pre_close * 100
            if rate > 9.5:
                if low > his_data['y'][i][1]:
                    low = his_data['y'][i][1]
                break
            if low > his_data['y'][i][3]:
                low = his_data['y'][i][3]
        return low, last_px


def get_defensive_data(code):
    defensive = 0
    last_px = 0
    his_data = get_kpl_his_data(code)
    if his_data['errcode'] != '0':
        return defensive, last_px
    else:
        dates = his_data['x']
        last_px = his_data['y'][len(dates) - 1][1]
        for i in reversed(range(len(dates))):
            if i == 0:
                break
            pre_close = his_data['y'][i - 1][1]
            rate = (his_data['y'][i][1] - pre_close) / pre_close * 100
            if rate > 9.5:
                defensive = his_data['y'][i][3]
                break
        return defensive, last_px


# 获取热点
def gethots(datestr):
    hot = HisHot.query.filter(HisHot.date == datestr).first()
    if hot is None:
        print('网络')
        origin_date = datetime.strptime(datestr, '%Y-%m-%d')
        datas = TradingCalendar.query.filter(TradingCalendar.trade_date < origin_date).order_by(
            desc(TradingCalendar.trade_date)).limit(5).all()
        dates = ','.join(list(map(lambda x: x.trade_date.strftime('%Y-%m-%d'), datas)))
        res = get_hots(dates)
        his_hot = HisHot()
        his_hot.date = origin_date
        his_hot.hots = ','.join(res)
        db.session.add(his_hot)
        db.session.commit()
        return his_hot.hots
    else:
        return hot.hots

# 获取最近股票概念排行榜
def get_hots(dates):
    date_array = dates.split(',')
    hots = []
    for date in date_array:
        url = 'https://apphis.longhuvip.com/w1/api/index.php'
        params = {'Date': date, 'Index': '0', 'Order': '1',
                  'PhoneOSNew': '2', 'Type': '1',
                  'VerSion': '5.16.0.5', 'ZSType': '7', 'a': 'RealRankingInfo',
                  'apiv': 'w38', 'c': 'ZhiShuRanking', 'st': 5}
        re = http_client.post(url, data=params)
        result = re.json()
        if result['errcode'] == '0':
            subHots = list(map(lambda x: x[1], result['list']))
            hots.extend(subHots)
        else:
            return []
    counter = Counter(hots)
    sorted_counts = counter.most_common()
    res = [item for item, count in sorted_counts]
    return res


# 获取概念排行
def get_real_hots():

    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'Index': 0, 'Order': 1, 'Type': 1, 'c': 'ZhiShuRanking', 'a': 'RealRankingInfo',
              'PhoneOSNew': '2',
              'VerSion': '5.16.0.5', 'ZSType': 7, 'apiv': 'w38', 'st': '30'}
    re = http_client.post(url, data=params)
    result = re.json()
    return result
# 获取概念股票
def get_concept_stocks(code):
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'Index': 0, 'IsKZZType': 0,
              'IsZZ': '0', 'Order': '1', 'PhoneOSNew': '2',
              'PlateID': code, 'Type': 6, 'VerSion': '5.16.0.5',
              'a': 'ZhiShuStockList_W8', 'apiv': 'w38', 'c': 'ZhiShuRanking',
              'filterType': 0, 'old': 1, 'st': 40}
    re = http_client.post(url, data=params)
    result = re.json()
    return result

#  获取历史概念股票
def get_his_concept_stocks(code, dateStr):
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'Date': dateStr, 'Index': 0, 'IsKZZType': 0,
              'IsZZ': '0', 'Order': '1', 'PhoneOSNew': '2',
              'PlateID': code, 'Type': 6, 'VerSion': '5.16.0.5',
              'a': 'ZhiShuStockList_W8', 'apiv': 'w38', 'c': 'ZhiShuRanking',
              'filterType': 0, 'old': 1, 'st': 40}
    re = http_client.post(url, data=params)
    result = re.json()
    return result

# 获取打板相关
def get_daban_stocks(pidType, type):
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'Filter': 0, 'FilterGem': 0,
              'FilterMotherboard': 0, 'FilterTIB': '0', 'Index': 0,
              'Is_st': 1, 'Order': 1, 'PhoneOSNew': '2',
              'Type': type, 'PidType': pidType, 'VerSion': '5.16.0.5',
              'a': 'DaBanList', 'apiv': 'w38', 'c': 'HomeDingPan',
              'st': 40}
    re = http_client.post(url, data=params)
    result = re.json()
    return result

#  获取历史打板相关股票
def get_his_daban_stocks(pidType, type, dateStr):
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'Day': dateStr, 'Filter': 0, 'FilterGem': 0,
              'FilterMotherboard': 0, 'FilterTIB': '0', 'Index': 0,
              'Is_st': 1, 'Order': 1, 'PhoneOSNew': '2',
              'Type': type, 'PidType': pidType, 'VerSion': '5.16.0.5',
              'a': 'HisDaBanList', 'apiv': 'w38', 'c': 'HisHomeDingPan',
              'st': 40}
    re = http_client.post(url, data=params)
    result = re.json()
    return result


# 获取历史股票概念排行榜
def get_his_hots(date):
    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    params = {'Date': date, 'Index': '0', 'Order': '1',
              'PhoneOSNew': '2', 'Type': '1',
              'VerSion': '5.16.0.5', 'ZSType': '7', 'a': 'RealRankingInfo',
              'apiv': 'w38', 'c': 'ZhiShuRanking', 'st': 30}
    re = http_client.post(url, data=params)
    result = re.json()
    return result