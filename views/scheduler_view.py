from datetime import datetime, date

from sqlalchemy import desc

from dao import TradingCalendar
from manger import scheduler, redis_store
from flask import Blueprint, current_app
from concurrent.futures import ThreadPoolExecutor, as_completed
import concurrent.futures

from views import kpl_view, dragon_turning_back_view, monitor_view, notice_tool, \
    kpl_tool
from tools import http_client
from tools import task,lx_date_tool

import time
import json
from views import redis_tool

my_scheduler = Blueprint('scheduler', __name__)


# 定时任务开启
@my_scheduler.route('/start')
def start():
    if not scheduler.running:
        scheduler.start()
        return {'code': 0, 'messge': 'ok'}

    else:
        return {'code': 1, 'messge': '已经在运行了'}


# 定时任务关闭
@my_scheduler.route('/stop')
def stop():
    if scheduler.running:
        scheduler.shutdown()
        return {'code': 0, 'messge': 'ok'}
    else:
        return {'code': 1, 'messge': '已经在停止了'}

@my_scheduler.route('/ping')
def ping():
    get_broken_today_monitior_stocks()
    return {'code': 1, 'messge': '成功'}


@scheduler.task('cron', id='task1', day_of_week='mon-fri', hour='9-11', second='*/15')
def morningTask():
    loadZhibo()
    loadZhibo1()


@scheduler.task('cron', id='task2', day_of_week='mon-fri', hour='13-14', second='*/15')
def afternoonTask():
    loadZhibo()
    loadZhibo1()


# 更新当天的交易日期跟前五天的热点概念
@scheduler.task('cron', id='task4', day_of_week='mon-fri', hour=0, minute=19)
def scheduler_update_monitor_stock():
    with scheduler.app.app_context():
        now = datetime.now()
        dateStr = now.strftime('%Y-%m-%d')
        if not lx_date_tool.is_trading_day(dateStr):
            return
        current_app.logger.info('更新今日断板监控股票')
        get_broken_today_monitior_stocks()


# 定时任务关闭
@my_scheduler.route('/updatebro')
def updatebro():
    stocks = get_broken_today_monitior_stocks()
    print('stocks', len(stocks))
    return {'code': 1, 'messge': '已经在停止了','data':stocks}

def get_broken_today_monitior_stocks():
    today_date = date.today()
    # 更新监控股票
    limit = 10
    start_date = 2
    # 获取前面几天交易日
    pre_dates = TradingCalendar.query.filter(TradingCalendar.trade_date <= today_date).order_by(
        desc(TradingCalendar.trade_date)).limit(limit).offset(start_date).all()
    dtb_dates = list(map(lambda dt: datetime.strftime(dt.trade_date, '%Y-%m-%d'), pre_dates))

    pdate = TradingCalendar.query.filter(TradingCalendar.trade_date < today_date).order_by(
        desc(TradingCalendar.trade_date)).limit(1).first()

    linking_board_stocks = dragon_turning_back_view._get_unique_linking_board_stocks(dtb_dates, [1, 2])
    stocks = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=40) as executor:
        futures = [executor.submit(task.handle_broken_today_monitior_stocks_line, link_stock, pdate.trade_date) for link_stock
                   in
                   linking_board_stocks]
        for future in as_completed(futures):
            try:
                if future.result() is not None:
                    stocks.append(future.result())
            except Exception as e:
                pass
    return stocks


@scheduler.task('cron', id='task9', month=1, day=1, hour=0, minute=0)
def scheduler_update_trading_calendar():
    with scheduler.app.app_context():
        kpl_view.updatetradingcalendar()


@scheduler.task('cron', id='task11', day_of_week='mon-fri', hour='9-14', second='*/30')
def scheduler_monitor_db_stock():
    with scheduler.app.app_context():
        # current_app.logger.info("检查股票预警")
        now = datetime.now()
        dateStr = now.strftime('%Y-%m-%d')
        if not lx_date_tool.is_trading_day(dateStr):
            return

        current_time = now.strftime("%H:%M")
        if not (("09:30" <= current_time <= "12:30") or ("13:00" <= current_time <= "15:00")):
            return

        #1. 更新最新热点（前5名）
        update_real_hots()
        #2. 监控数据库中的短板反包股票
        monitor_view.check_db_brokenboard_monitors()


def update_real_hots():
    """更新最新热点，将前5名热点名称及子热点存储到Redis"""
    try:
        result = kpl_tool.get_real_hots()
        if result.get('errcode') == '0' and result.get('list'):
            hot_names = []
            # 构建 list_soninfo 的映射，key 为父热点 code
            son_map = {}
            list_son = result.get('list_son', [])
            list_soninfo = result.get('list_soninfo', [])
            for i, son_code in enumerate(list_son):
                if i < len(list_soninfo):
                    son_map[son_code] = list_soninfo[i][1]  # 子热点名称

            # 取前5名热点名称，并在对应位置插入子热点
            for item in result['list'][:5]:
                hot_names.append(item[1])  # item[1] 是热点名称
                # 如果该热点有子热点，插入到后面
                if item[0] in son_map:
                    hot_names.append(son_map[item[0]])

            redis_store.set('RealHots', json.dumps(hot_names, ensure_ascii=False))
    except Exception as e:
        current_app.logger.error(f"更新热点失败: {e}")


@scheduler.task('cron', id='task_monitor_brokenboard', day_of_week='mon-fri', hour='9-14', minute='*/1', second='0')
def scheduler_monitor_brokenboard():
    with scheduler.app.app_context():
        now = datetime.now()
        dateStr = now.strftime('%Y-%m-%d')
        if not lx_date_tool.is_trading_day(dateStr):
            return

        current_time = now.strftime("%H:%M")
        # 交易时间段：9:30-11:30, 13:00-15:00
        if not (("09:30" <= current_time <= "11:30") or ("13:00" <= current_time <= "14:56")):
            return

        result = kpl_tool.get_real_hots()
        if result['errcode'] == '0':
            last_hot = redis_store.get('TopHot')
            new_hot = result['list'][0][0]
            if last_hot != new_hot:
                redis_store.set('TopHot', new_hot)
                content = f"【{result['list'][0][1]}】【{new_hot}】登顶新的榜首"
                # 使用项目常用的通知工具
                notice_tool.send_push_copy_message(content, title=result['list'][0][1])


@scheduler.task('cron', id='task12', hour=0, minute=0)
def scheduler_cleanup_monitor_stocks():
    with scheduler.app.app_context():
        current_app.logger.info("清理过期预警")
        monitor_view.cleanup_expired_monitors()


def loadZhibo():
    re = http_client.get(
        'https://apphwhq.longhuvip.com/w1/api/index.php?PhoneOSNew=2&VerSion=5.15.0.3&a=GetPoint&apiv=w37&c=ConceptionPoint')
    result = re.json()
    load_hots = result['list']

    if len(load_hots) > 0:
        hot = load_hots[-1]
        hot_id = str(hot['Time'])
        hot_time = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(hot['Time']))

        redis_hotid = redis_tool.get_zhibokey()

        if redis_hotid != hot_id:
            redis_tool.set_zhibokey(hot_id)
            title = '关键热点'
            content = hot['Plate']
            contentStr = f"{content}\n{hot_time}"
            sound = 'bell'
            color = hot['Color']
            if color == '0':
                push = http_client.get(
                    f'https://api.day.app/dRRkdzQtg23PepRjH23tkn/{title}/{contentStr}?sound={sound}')
                with scheduler.app.app_context():
                    current_app.logger.info(f"推送结果：{push.json()}")


def loadZhibo1():

    re = http_client.get(
        'https://apphwhq.longhuvip.com/w1/api/index.php?PhoneOSNew=2&VerSion=5.15.0.3&a=ZhiBoContent&apiv=w37&c=ConceptionPoint')
    result = re.json()
    load_hots = result['List']
    if len(load_hots) > 0:
        hot = load_hots[0]
        hot_id1 = str(hot['UID'])
        hot_time = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(hot['Time']))
        redis_hotid1 = redis_tool.get_zhibokey1()

        if redis_hotid1 != hot_id1:
            redis_tool.set_zhibokey1(hot_id1)
            title = '开盘了'
            content = hot['Comment']
            contentstr = f"{content}\n{hot_time}"
            sound = 'bell'
            push = http_client.get(f'https://api.day.app/dRRkdzQtg23PepRjH23tkn/{title}/{contentstr}?sound={sound}')
            with scheduler.app.app_context():
                current_app.logger.info(f"推送结果：{push.json()}")


# 每天14:30 检查新高概念并推送
@scheduler.task('cron', id='task_newHigh', day_of_week='mon-fri', hour=14, minute=30)
def scheduler_new_high_concepts():
    with scheduler.app.app_context():
        current_app.logger.info("检查新高概念")
        dateStr = datetime.now().strftime('%Y-%m-%d')
        if not lx_date_tool.is_trading_day(dateStr):
            return

        res = kpl_view.get_newHighConcepts_impl(dateStr)
        if res['code'] == 1:
            concepts = res['data']
            # concepts is a list of [code, name, change, ...]
            new_highs = []
            for c in concepts:
                concept_name = c[1]
                if concept_name not in new_highs:
                    new_highs.append(concept_name)

            if new_highs:
                content = "新增新高概念: " + ", ".join(new_highs)
                notice_tool.send_push_message(content, title="新高概念")



# 每天16:00 执行断板和单阳线任务
@scheduler.task('cron', id='task_broken_singleyang', day_of_week='mon-fri', hour=16, minute=30)
def scheduler_broken_singleyang():
    with scheduler.app.app_context():
        current_app.logger.info("执行断板和单阳线任务")
        dateStr = datetime.now().strftime('%Y-%m-%d')
        if not lx_date_tool.is_trading_day(dateStr):
            return
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        dragon_turning_back_view.get_local_brokenboard_stocks_by_date(today)
        dragon_turning_back_view.get_local_singleyang_stocks_by_date(today)
        dragon_turning_back_view.get_local_multipletest_stocks_by_date(today)

        current_app.logger.info('断板和单阳线任务执行完成')

