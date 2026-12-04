from manger import db
from marshmallow import Schema, fields, post_load

class ZpFactor(db.Model):

    __tablename__ = 'zpfactor'
    date = db.Column(db.DateTime, nullable=False,primary_key=True)
    content = db.Column(db.String, nullable=False)


class ZpFactorSchema(Schema):
    class Meta:
        ordered = True

    date = fields.DateTime()
    content = fields.String()
    pidType = fields.Integer()



    @post_load  # 反序列化成一个对象，给schema的一个方法加上post_load装饰器
    def post_load(self, data, **kwargs):
        return ZpFactor(**data)


