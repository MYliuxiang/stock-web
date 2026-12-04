from datetime import datetime
from flask import Blueprint, request, current_app
from manger import db
from dao import MarkStock, MarkStockSchema
from dao import MyPositionStock,MyPositionSchema
from sqlalchemy import and_
from tools import lx_date_tool

mark = Blueprint('mark', __name__)

@mark.route('/add', methods=['POST'])
def add_mark_stocks():
    try:
        datestr = request.form['date']
        code = request.form['code']
        line15 = request.form['line15']
        line30 = request.form['line30']

    except Exception as e:
        return {'code': 0, 'message': '参数错误'}

    date = lx_date_tool.get_last_trading_day(datestr)
    mark_stock = MarkStock.query.filter(and_(MarkStock.date == date, MarkStock.code == code)).first()
    if mark_stock is not None:
        return {'code': 1, 'message': '添加成功', 'data': {}}
    else:
        mark_stock = MarkStock()
        mark_stock.date = date
        mark_stock.code = code
        mark_stock.line15 = line15
        mark_stock.line30 = line30
        try:
            db.session.add(mark_stock)
            db.session.commit()
            return {'code': 1, 'message': '添加成功', 'data': {}}
        except Exception as e:
            return {'code': 0, 'message': '添加数据库失败'}

@mark.route('/find', methods=['POST'])
def find_mark_stocks():
    try:
        date = request.form['date']
    except Exception as e:
        date = None
    if date is None:
        mark_stocks = MarkStock.query.all()
    else:
        mark_stocks = MarkStock.query.filter(MarkStock.date == date).all()
    schenma = MarkStockSchema()
    stock_dic = schenma.dump(mark_stocks, many=True)
    return {'code': 1, 'messge': '成功', 'data':stock_dic}

@mark.route('/deleted', methods=['POST'])
def deleted_mark_stocks():
    try:
        datestr = request.form['date']
        code = request.form['code']
    except Exception as e:
        return {'code': 0, 'message': '参数错误'}
    date = datetime.strptime(datestr, '%Y-%m-%d')
    mark_stock = MarkStock.query.filter(and_(MarkStock.date == date, MarkStock.code == code)).first()
    if mark_stock is None:
        return {'code': 0, 'message': '未找到此股票', 'data': {}}
    else:
        try:
            db.session.delete(mark_stock)
            db.session.commit()
            return {'code': 1, 'message': '删除成功', 'data': {}}
        except Exception as e:
            return {'code': 0, 'message': '删除数据库失败'}

@mark.route('/addposition', methods=['POST'])
def add_position_stocks():
    try:
        datestr = request.form['date']
        code = request.form['code']
        line15 = request.form['line15']
        line30 = request.form['line30']
    except Exception as e:
        return {'code': 0, 'message': '参数错误'}
    date = lx_date_tool.get_last_trading_day(datestr)
    postition_stock = MyPositionStock.query.filter(and_(MyPositionStock.date == date, MyPositionStock.code == code)).first()

    if postition_stock is not None:
        return {'code': 1, 'message': '添加成功', 'data': {}}
    else:
        postition_stock = MyPositionStock()
        postition_stock.date = date
        postition_stock.code = code
        postition_stock.line15 = line15
        postition_stock.line30 = line30

        try:
            db.session.add(postition_stock)
            db.session.commit()
            return {'code': 1, 'message': '添加成功','data':{}}

        except Exception as e:
            print(e)
            return {'code': 0, 'message': '添加数据库失败'}


@mark.route('/findposition', methods=['GET','POST'])
def find_position_stocks():
    try:
        date = request.form['date']
    except Exception as e:
        date = None
    print(date)
    if date is None:
        position_stocks = MyPositionStock.query.order_by(MyPositionStock.date.desc()).all()
    else:
        position_stocks = MyPositionStock.query.filter(MyPositionStock.date == date).all()
    schenma = MyPositionSchema()
    stock_dic = schenma.dump(position_stocks, many=True)
    return {'code': 1, 'messge': '成功', 'data': stock_dic}

@mark.route('/deletedposition', methods=['POST'])
def deleted_position_stocks():
    try:
        datestr = request.form['date']
        code = request.form['code']
    except Exception as e:
        return {'code': 0, 'message': '参数错误'}
    date = datetime.strptime(datestr, '%Y-%m-%d')
    mark_stock = MyPositionStock.query.filter(and_(MyPositionStock.date == date, MyPositionStock.code == code)).first()
    if mark_stock is None:
        return {'code': 0, 'message': '未找到此股票', 'data': {}}
    else:
        try:
            db.session.delete(mark_stock)
            db.session.commit()
            return {'code': 1, 'message': '删除成功', 'data': {}}
        except Exception as e:
            return {'code': 0, 'message': '删除数据库失败'}