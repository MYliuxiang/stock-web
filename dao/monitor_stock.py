from manger import db
from marshmallow import Schema, fields, post_load
from datetime import datetime

class MonitorStock(db.Model):
    __tablename__ = 'monitor_stocks'
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(50), nullable=False)
    price = db.Column(db.Float, nullable=False)  # 预警价格
    mark_concepts = db.Column(db.String(255), nullable=True) # 涨停原因/概念
    create_time = db.Column(db.DateTime, default=datetime.now) # 创建时间
    status = db.Column(db.Integer, default=0) # 0: 监控中, 1: 已触发
    message = db.Column(db.String(255), nullable=True) # 触发时的消息或备注
    trigger_time = db.Column(db.DateTime, nullable=True) # 触发时间
    filter_date = db.Column(db.Date, nullable=True) # 筛选时间

class MonitorStockSchema(Schema):
    id = fields.Integer()
    code = fields.String()
    name = fields.String()
    price = fields.Float()
    mark_concepts = fields.String()
    create_time = fields.DateTime()
    status = fields.Integer()
    message = fields.String()
    trigger_time = fields.DateTime()
    filter_date = fields.Date()

    @post_load
    def make_monitor_stock(self, data, **kwargs):
        return MonitorStock(**data)