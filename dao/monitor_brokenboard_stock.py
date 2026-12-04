from sqlalchemy.dialects.mysql import LONGTEXT
from manger import db
from marshmallow import Schema, fields, post_load
from datetime import datetime

class MonitorBrokenBoardStock(db.Model):
    __tablename__ = 'monitor_brokenboard_stocks'
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(50), nullable=False)
    date = db.Column(db.Date, nullable=False)

    stock_info = db.Column(LONGTEXT, nullable=True) # JSON blob
    trigger_time = db.Column(db.DateTime, nullable=True)
    notice_time = db.Column(db.DateTime, nullable=True)
    create_time = db.Column(db.DateTime, default=datetime.now)
    pre_low = db.Column(db.Float, default=0)
    ma5 = db.Column(db.Float, default=0)
    ma10 = db.Column(db.Float, default=0)
    ma20 = db.Column(db.Float, default=0)
    bro_type = db.Column(db.String(20), default='0')
    trigger_type = db.Column(db.String(20), default='')  # 放量/缩量

class MonitorBrokenBoardStockSchema(Schema):
    id = fields.Integer()
    code = fields.String()
    name = fields.String()
    date = fields.Date()
    stock_info = fields.String()
    yesterday = fields.Integer()
    trigger_time = fields.DateTime()
    notice_time = fields.DateTime()
    create_time = fields.DateTime()

    pre_low = fields.Float()
    ma5 = fields.Float()
    ma10 = fields.Float()
    ma20 = fields.Float()
    bro_type = fields.String()
    trigger_type = fields.String()

    @post_load
    def make_monitor_brokenboard_stock(self, data, **kwargs):
        return MonitorBrokenBoardStock(**data)
