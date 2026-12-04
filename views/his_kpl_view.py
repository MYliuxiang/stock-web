from datetime import datetime
from flask import Blueprint, request
from views import redis_tool, kpl_tool

hiskpl = Blueprint('hiskpl', __name__)

@hiskpl.route('/last')
def get_last():
    token = redis_tool.get_tld_token()
    res = tld_tool.get_last(token)
    today = datetime.today()
    today_str = today.strftime('%Y-%m-%d')

    if res['code'] == 200:
        last_dates = res['data']['last_dates']
        if (today_str not in last_dates and
                tld_tool.is_trading(today_str) and is_after_925()):
                last_dates.insert(0, today_str)
        return {'code': 1, 'messge': res['msg'],
                    'data': res['data']}
    elif res['code'] == 20001 or res['code'] == 20002:
        tld_tool.get_tld_token()
        return get_last()
    else:
        return {'code': res['code'], 'messge': res['msg']}


# 获取历史热点概念
@hiskpl.route('/hisHot', methods=['GET', 'POSt'])
def get_his_hot():
    try:
        datestr = request.form['date']
    except Exception as e:
        datestr = datetime.date.today().strftime('%Y-%m-%d')

    hots = kpl_tool.gethots(datestr)
    if len(hots) == 0:
        return {'code': 0, 'messge': '获取失败'}
    else:
        redis_tool.set_lx_kpl_hot_concepts(','.join(hots))
        return {'code': 1, 'messge': '获取成功', 'data': ','.join(hots)}

