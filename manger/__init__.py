from flask import Flask
from redis import StrictRedis
from flask_apscheduler import APScheduler
from config import Config, config_dict
from flask_sqlalchemy import SQLAlchemy
from flask_marshmallow import Marshmallow
from flask_socketio import SocketIO
from flask_migrate import Migrate

scheduler = APScheduler()
socketio = SocketIO(cors_allowed_origins="*", async_mode='threading')
redis_store = None

db = SQLAlchemy()
ma = Marshmallow()
migrate = Migrate()

def init_scheduler(app: Flask):
    if not scheduler.running:
        scheduler.app = app  # 绑定 app 上下文
        scheduler.start()
def create_app(config_name):
    app = Flask(__name__, static_folder='../static', template_folder='../static')
    init_scheduler(app)

    config = config_dict[config_name]
    app.config.from_object(config)

    global redis_store
    redis_store = StrictRedis(host=config.REDIS_HOST, port=config.REDIS_PORT, password=config.REDIS_PASSWORD, decode_responses=True)

    global db
    db.init_app(app)

    global migrate
    migrate.init_app(app, db)

    global ma
    ma.init_app(app)

    socketio.init_app(app)

    from views import kpl, sdata, my_scheduler, position, hiskpl, mark, dtb, ai
    app.register_blueprint(position, url_prefix='/position')
    app.register_blueprint(kpl, url_prefix='/kpl')
    app.register_blueprint(hiskpl, url_prefix='/hiskpl')
    app.register_blueprint(mark, url_prefix='/mark')
    app.register_blueprint(sdata, url_prefix='/sdata')
    app.register_blueprint(my_scheduler, url_prefix='/scheduler')
    app.register_blueprint(dtb, url_prefix='/dtb')
    app.register_blueprint(ai, url_prefix='/ai')

    from views.monitor_view import monitor_bp
    app.register_blueprint(monitor_bp, url_prefix='/monitor')

    return app

