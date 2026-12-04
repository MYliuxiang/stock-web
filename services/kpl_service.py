from tools import http_client

# 获取实时股票行情
def stock_data_narrow(code):

    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    params = {'StockID': code, 'c': 'StockL2Data',
              'a': 'GetStockPanKou_Narrow', 'PhoneOSNew': '2',
              'VerSion': '5.16.0.5',
              'apiv': 'w38', 'State': 2}
    re = http_client.post(url, data=params)
    result = re.json()
    return result


#获取历史分时行情(成交量)
#isTrend = true 返回成交量 或者成交额
def get_kplhisMineData(code, date, isTrend=True):

    url = 'https://apphis.longhuvip.com/w1/api/index.php'
    if isTrend:
        a = 'GetStockTrend'
    else:
        a = 'GetStockVolTur'
    params = {'Day': date,
              'PhoneOSNew': '2', 'StockID': code,
              'VerSion': '5.16.0.5', 'a': a,
              'apiv': 'w38', 'c': 'StockL2History'}
    re = http_client.post(url, data=params)
    result = re.json()

    return result

# 获取今日分时线行情(成交量)
def get_kplTrendIncremental(code, isTrend=True):
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    if isTrend:
        a = 'GetStockTrendIncremental'
    else:
        a = 'GetStockVolTurIncremental'
    params = {'StockID': code, 'c': 'StockL2Data',
              'a': a, 'PhoneOSNew': '2',
              'VerSion': '5.16.0.5', 'apiv': 'w38'}
    re = http_client.post(url, data=params)
    result = re.json()
    return result

#获取五日分时线行情(成交量)
def get_stockTrend5Min(code, isTrend=True):
    url = 'https://apphwhq.longhuvip.com/w1/api/index.php'
    if isTrend:
        a = 'GetStockTrend5Min'
    else:
        a = 'GetStockVolTur5Min'
    params = {'StockID': code, 'c': 'StockL2Data',
              'a': a, 'PhoneOSNew': '2',
              'VerSion': '5.16.0.5', 'apiv': 'w38'}
    re = http_client.post(url, data=params)
    result = re.json()
    return result

#获取股票概念

def getstockconcepts(code):

    url = 'https://apphwhq.longhuvip.com/w1/api/index.php?'
    params = {'StockID': code, 'c': 'StockL2Data', 'a': 'GetFeaturedSection',
              'PhoneOSNew': '2',
              'VerSion': '5.16.0.5', 'apiv': 'w38'}
    re = http_client.post(url, data=params)
    result = re.json()
    return result




