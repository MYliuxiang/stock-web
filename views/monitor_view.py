from urllib.parse import quote

import pandas as pd
from flask import Blueprint, request, jsonify, current_app
from sqlalchemy import desc

from manger import db, scheduler, redis_store
from dao.monitor_stock import MonitorStock, MonitorStockSchema
from dao.monitor_brokenboard_stock import MonitorBrokenBoardStock
from tools import http_client, get_stock_data_real, get_kplStockLineData, is_within_price_distance, lx_date_tool
from views import kpl_tool, notice_tool, dragon_turning_back_view
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
import concurrent.futures
import time
import json
import random
from services import kpl_service

monitor_bp = Blueprint('monitor', __name__)


@monitor_bp.route('/add', methods=['POST'])
def add_monitor():
    data = request.json if request.is_json else request.form
    code = data.get('code')
    name = data.get('name')
    price = data.get('price')
    filter_date = data.get('filter_date')
    mark_concepts = data.get('mark_concepts')

    if not code or not price or not filter_date:
        return jsonify({'code': 400, 'message': 'Missing code or price'}), 400

    # 检查今天是否已存在该股票的监控记录
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    existing_monitor = MonitorStock.query.filter(
        MonitorStock.code == code,
    ).first()

    if existing_monitor:
        # 如果存在，覆盖更新
        existing_monitor.name = name
        existing_monitor.price = float(price)
        existing_monitor.mark_concepts = mark_concepts
        existing_monitor.create_time = datetime.now()  # 更新为最新时间
        existing_monitor.status = 0  # 重置状态为监控中
        existing_monitor.message = None  # 清空触发消息
        existing_monitor.trigger_time = None  # 重置触发时间
        existing_monitor.filter_date = datetime.strptime(filter_date, "%Y%m%d").date()
        db.session.commit()
        return jsonify({'code': 1, 'message': 'Updated successfully'})
    else:
        # 如果不存在，创建新记录
        new_monitor = MonitorStock(
            code=code,
            name=name,
            price=float(price),
            mark_concepts=mark_concepts,
            create_time=datetime.now(),
            filter_date=datetime.strptime(filter_date, "%Y%m%d").date(),
            status=0
        )
        db.session.add(new_monitor)
        db.session.commit()
        return jsonify({'code': 1, 'message': 'Added successfully'})


@monitor_bp.route('/list', methods=['GET'])
def list_monitors():
    monitors = MonitorStock.query.order_by(MonitorStock.create_time.desc()).all()
    schema = MonitorStockSchema(many=True)
    result = schema.dump(monitors)
    return jsonify({'code': 1, 'data': result})


@monitor_bp.route('/delete', methods=['POST'])
def delete_monitor():
    data = request.json if request.is_json else request.form
    monitor_id = data.get('id')

    monitor = MonitorStock.query.get(monitor_id)
    if monitor:
        db.session.delete(monitor)
        db.session.commit()
        return jsonify({'code': 1, 'message': 'Deleted successfully'})
    return jsonify({'code': 404, 'message': 'Monitor not found'}), 404


@monitor_bp.route('/test_ws', methods=['GET'])
def test_ws():
    from manger import socketio
    current_app.logger.info(f"准备发送 socket 消息:")

    # 直接在当前线程发送，使用 with_app_context 确保有 app 上下文
    def send_message():
        with scheduler.app.app_context():
            try:
                current_app.logger.info(f"开始发送 socket 消息")
                socketio.emit('new_brokenboard_stock', {
                    "code": '333'
                })
                current_app.logger.info(f"Socket 消息已发送")
            except Exception as e:
                current_app.logger.error(f"发送 socket 消息失败")

    import threading
    thread = threading.Thread(target=send_message)
    thread.start()
    thread.join(timeout=10)  # 等待线程完成，最多5秒
    return jsonify({'code': 200, 'data': 'cheng'})


# 监控任务
def task_handle_monitor_stock(monitor):
    with scheduler.app.app_context():
        try:
            data = kpl_tool.get_kpl_real_data(f'{monitor.code}')
            if data['errcode'] == '0':
                low_px = float(data['real']['low_px']) if data['real'].get('low_px') else 0
                last_px = float(data['real']['last_px']) if data['real'].get('last_px') else 0

                monitor_price = float(monitor.price) if monitor.price else 0
                if monitor_price * 0.99 < low_px < monitor_price * 1.01 and last_px > low_px:
                    # 重新查询以确保获取最新状态
                    m = MonitorStock.query.get(monitor.id)
                    if m and m.status == 0:
                        m.status = 1
                        m.message = f"触发预警：当前价格 {last_px} 低于预警价格 {monitor_price}"
                        m.trigger_time = datetime.now()
                        db.session.commit()
                        content = f"【{m.name}】【{m.code}】当前价格: {last_px} 低于报警值: {monitor_price}"
                        url = f'http://106.55.226.103/codeview/{m.code}'
                        # 使用项目常用的通知工具
                        notice_tool.send_push_copy_message(content, title=m.name, sound='minuet', url=url)
        except Exception as e:
            import traceback
            current_app.logger.error(f"处理股票监控失败 {monitor.code}: {e}")


# 检查自定义监控的股票
def check_monitor_stocks():
    current_app.logger.info(f"检查自定义监控的股票")
    start_time = time.time()

    with current_app.app_context():
        monitors = MonitorStock.query.filter_by(status=0).all()
        if not monitors:
            return
        with ThreadPoolExecutor(max_workers=40) as executor:
            future_to_thread = [executor.submit(task_handle_monitor_stock, monitor) for monitor in monitors]
            concurrent.futures.wait(future_to_thread)
            end_time = time.time()
            duration = end_time - start_time
            current_app.logger.info(f"check_monitor_stocks {len(monitors)} 执行耗时: {duration:.2f} 秒")


# 缓存历史 K 线数据，避免重复抓取
# 结构: {code: {'date': '2024-04-22', 'df': dataframe}}
_HISTORICAL_KLINE_CACHE = {}


def get_cached_historical_kline(code):
    today = datetime.now().strftime('%Y-%m-%d')
    cache_entry = _HISTORICAL_KLINE_CACHE.get(code)
    if cache_entry and cache_entry['date'] == today:
        return cache_entry['df']

    # 缓存未命中或已过期，抓取新数据
    # 注意：这里只抓取到昨天的历史数据即可，但为了方便计算均线，我们抓取 st=100
    df = get_kplStockLineData(code, st=100)
    if df is not None:
        _HISTORICAL_KLINE_CACHE[code] = {'date': today, 'df': df}
    return df


# 分时数据缓存
_MINUTE_DATA_CACHE = {}


def get_cached_minute_data(code, date_str):
    """获取分时数据缓存"""
    cache_key = f"{code}_{date_str}"
    cache_entry = _MINUTE_DATA_CACHE.get(cache_key)
    if cache_entry:
        return cache_entry

    # 缓存未命中，抓取新数据
    result = kpl_service.get_kplhisMineData(code, date_str, isTrend=False)
    if result:
        _MINUTE_DATA_CACHE[cache_key] = result
    return result


def task_db_brokenboard_monitor(monitorID):
    """
    处理单个断板监控任务
    返回状态: already_triggered/api_fail/big_cap/kline_fail/no_volume/not_hot/triggered_phase1/triggered_phase2/not_met/error
    """
    with scheduler.app.app_context():
        try:
            # 1. 获取监控对象
            monitorStock = db.session.get(MonitorBrokenBoardStock, monitorID)
            if not monitorStock or monitorStock.notice_time is not None:
                return 'already_triggered'

            stock_info_list = json.loads(monitorStock.stock_info)

            # 2. 获取股票实时行情
            realInfo = get_stock_data_real(monitorStock.code)
            if not realInfo or int(realInfo.get('errcode', -1)) != 0:
                current_app.logger.warning(f"断板监控:{monitorStock.code} 获取实时行情失败")
                return 'api_fail'

            real_data = realInfo['real']
            circulation_value = real_data.get('circulation_value', 0)
            low_px = float(real_data.get('low_px', 0))
            last_px = float(real_data.get('last_px', 0))
            # 获取分时平均线
            avg_px = float(real_data.get('avg_px', 0))
            now_date_str = datetime.now().strftime('%Y%m%d')

            if last_px > avg_px:
                is_fallback = False
                trigger_label = ""
                if is_within_price_distance(last_px, low_px):
                    is_fallback = True
                    trigger_label = "今日最低"
                elif is_within_price_distance(last_px, monitorStock.pre_low):
                    is_fallback = True
                    trigger_label = "前期低位"

                if is_fallback:
                    stock_info_list = json.loads(monitorStock.stock_info)
                    content = f"【{monitorStock.name}】【{monitorStock.code}】【{stock_info_list[12] if len(stock_info_list) > 12 else ''}】回落{trigger_label}企稳: {last_px}"
                    url = f'http://106.55.226.103/montiorbrokenboard?mark_day={now_date_str}&title={quote("断板监控")}'

                    # 发送最终通知
                    notice_tool.send_push_copy_message(content, title=monitorStock.name, sound='minuet', url=url)

                    monitorStock.notice_time = datetime.now()
                    db.session.commit()
                    current_app.logger.info(f"断板监控阶段二触发通知: {monitorStock.name}({monitorStock.code}) 触发位置:{trigger_label} 当前价:{last_px}")
                    return 'triggered_phase2'
                else:
                    return 'not_met'
            else:
                return 'not_hot'


        except Exception as e:
            current_app.logger.error(f"处理DB断板监控异常 {monitorID}: {e}", exc_info=True)
            return 'error'


# 检查定时任务中断板的股票
def check_db_brokenboard_monitors():
    start_time = time.time()

    with current_app.app_context():
        today = datetime.now().date()
        monitors = MonitorBrokenBoardStock.query.filter(
            MonitorBrokenBoardStock.date == today,
            MonitorBrokenBoardStock.notice_time == None
        ).all()

        if not monitors:
            current_app.logger.info(f"断板监控: 今日无待处理记录")
            return

        monitor_ids = [m.id for m in monitors]
        # 统计结果
        results = {
            'already_triggered': 0,
            'api_fail': 0,
            'big_cap': 0,
            'kline_fail': 0,
            'no_volume': 0,
            'date_not_found': 0,
            'not_hot': 0,
            'triggered_phase1': 0,
            'triggered_phase2': 0,
            'not_met': 0,
            'error': 0
        }
        failed_details = []  # 记录失败详情

        # 使用 submit 收集结果
        with ThreadPoolExecutor(max_workers=20) as executor:
            future_to_id = {executor.submit(task_db_brokenboard_monitor, mid): mid for mid in monitor_ids}
            for future in concurrent.futures.as_completed(future_to_id):
                monitor_id = future_to_id[future]
                try:
                    status = future.result()
                    if status:
                        results[status] = results.get(status, 0) + 1
                except Exception as e:
                    results['error'] += 1
                    failed_details.append(f"ID:{monitor_id} 异常: {e}")

        duration = time.time() - start_time
        current_app.logger.info(
            f"断板监控执行完成 - 总数:{len(monitors)} "
            f"初次触发:{results['triggered_phase1']} "
            f"回落通知:{results['triggered_phase2']} "
            f"API失败:{results['api_fail']} "
            f"K线失败:{results['kline_fail']} "
            f"无放量:{results['no_volume']} "
            f"非热点:{results['not_hot']} "
            f"条件不满足:{results['not_met']} "
            f"大盘股:{results['big_cap']} "
            f"日期未找到:{results['date_not_found']} "
            f"已触发:{results['already_triggered']} "
            f"异常:{results['error']} "
            f"耗时:{duration:.2f}秒"
        )
        if failed_details:
            current_app.logger.warning(f"断板监控失败详情: {failed_details}")


def cleanup_expired_monitors():
    expiration_date = datetime.now() - timedelta(days=30)
    deleted_count = MonitorStock.query.filter(MonitorStock.create_time < expiration_date).delete()
    db.session.commit()
    current_app.logger.info(f"已清理 {deleted_count} 条过期监控记录")