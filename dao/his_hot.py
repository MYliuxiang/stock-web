from manger import db
from marshmallow import Schema, fields, post_load

class HisHot(db.Model):

    __tablename__ = 'his_hot'
    date = db.Column(db.DateTime, nullable=False, primary_key=True)
    hots = db.Column(db.String, nullable=False)

class HisHotSchema(Schema):
    class Meta:
        ordered = True
    date = fields.DateTime()
    hots = fields.String()

    @post_load  # 反序列化成一个对象，给schema的一个方法加上post_load装饰器
    def post_load(self, data, **kwargs):
        return HisHot(**data)


