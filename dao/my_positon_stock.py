from manger import db
from marshmallow import Schema, fields, post_load

class MyPositionStock(db.Model):

    __tablename__ = 'my_position_stocks'
    code = db.Column(db.String, nullable=False,primary_key=True)
    line15 = db.Column(db.Float, nullable=False)
    line30 = db.Column(db.Float, nullable=False)
    diff = db.Column(db.Float, nullable=False, default=0)
    date = db.Column(db.DateTime, nullable=False)

class MyPositionSchema(Schema):
    class Meta:
        ordered = True

    code = fields.String()
    line15 = fields.Float()
    line30 = fields.Float()
    diff = fields.Float()
    date = fields.DateTime()


    @post_load  # 反序列化成一个对象，给schema的一个方法加上post_load装饰器
    def post_load(self, data, **kwargs):
        return MyPositionStock(**data)


