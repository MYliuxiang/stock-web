from manger import db
from marshmallow import Schema, fields, post_load

class DbCacheInfo(db.Model):

    __tablename__ = 'db_cache_info'
    date = db.Column(db.DateTime, nullable=False,primary_key=True)
    content = db.Column(db.String, nullable=False)
    type = db.Column(db.String, nullable=False)



class DbCacheInfoSchema(Schema):
    class Meta:
        ordered = True

    date = fields.DateTime()
    content = fields.String()
    type = fields.String()

    @post_load  # 反序列化成一个对象，给schema的一个方法加上post_load装饰器
    def post_load(self, data, **kwargs):
        return DbCacheInfo(**data)


