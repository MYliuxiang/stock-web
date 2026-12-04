from datetime import datetime, time, timedelta

from sqlalchemy import desc

from dao import TradingCalendar


def is_today(date_string, date_format="%Y-%m-%d"):
    """
    判断给定的日期字符串是否是今天的日期。

    :param date_string: 日期字符串，例如 "2023-11-01"
    :param date_format: 日期字符串的格式，默认为 "%Y-%m-%d"
    :return: 如果日期是今天，返回 True；否则返回 False
    """
    try:
        # 将日期字符串解析为日期对象
        date_object = datetime.strptime(date_string, date_format).date()
        # 获取今天的日期
        today = datetime.today().date()
        # 比较日期对象和今天的日期
        return date_object == today
    except ValueError:
        # 如果日期字符串格式不正确，抛出异常
        return False

def is_within_last_five_days(date_string, date_format="%Y-%m-%d"):
    """
    判断给定的日期字符串是否是今天的日期。

    :param date_string: 日期字符串，例如 "2023-11-01"
    :param date_format: 日期字符串的格式，默认为 "%Y-%m-%d"
    :return: 如果日期是今天，返回 True；否则返回 False
    """
    try:
        # 将日期字符串解析为日期对象
        date_object = datetime.strptime(date_string, date_format).date()
        # 获取今天的日期
        today = datetime.today().date()
        five_days_ago = today - timedelta(days=5)
        # 比较日期对象和今天的日期
        return date_object >= five_days_ago
    except ValueError:
        # 如果日期字符串格式不正确，抛出异常
        return False


def is_after_4pm():
    # 获取当前时间
    now = datetime.now().time()
    # 定义4点的时间
    four_pm = time(16, 0, 0)
    # 判断当前时间是否在4点之后
    return now > four_pm

def is_trading_time():
    now = datetime.now().time()
    start = time(9, 25, 0)
    end = time(15, 0, 0)
    return start <= now <= end

def get_last_trading_day(datestr):
    date = datetime.strptime(datestr, '%Y-%m-%d')
    pre_date = TradingCalendar.query.filter(TradingCalendar.trade_date <= date).order_by(
        desc(TradingCalendar.trade_date)).limit(1).first()
    return pre_date.trade_date

def is_trading_day(datestr):
    date = datetime.strptime(datestr, '%Y-%m-%d')
    pre_date = TradingCalendar.query.filter(TradingCalendar.trade_date == date).order_by(
        desc(TradingCalendar.trade_date)).limit(1).first()
    if pre_date is None:
        return False
    else:
        return True

def is_after(times):
    now = datetime.now().time()
    time_array = times.split(':')
    if len(time_array) == 2:
        times_count = int(time_array[0]) * 60 + int(time_array[1])
        if times_count > now.hour * 60 + now.minute:
            return False
        else:
            return True
    else:
        print('时间格式错误')
        return False
