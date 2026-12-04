from sqlalchemy.dialects.mysql import LONGTEXT
from manger import db
from marshmallow import Schema, fields, post_load

class LimitUpStock(db.Model):

    __tablename__ = 'limit_up_stock'
    date = db.Column(db.DateTime, nullable=False,primary_key=True)
    content = db.Column(LONGTEXT, nullable=False)
    pidType = db.Column(db.Integer, nullable=False)

class LimitUpStockSchema(Schema):
    class Meta:
        ordered = True

    date = fields.DateTime()
    content = fields.String()
    pidType = fields.Integer()



    @post_load  # 反序列化成一个对象，给schema的一个方法加上post_load装饰器
    def post_load(self, data, **kwargs):
        return LimitUpStock(**data)


