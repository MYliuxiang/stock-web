# from manger import app
from logging.config import dictConfig
from flask import Flask, send_from_directory, render_template
from flask_cors import CORS
from manger import create_app, socketio

app = create_app('product')
CORS(app, resources={
    r"/*": {
        "origins": "*",
        "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        "allow_headers": ["Content-Type", "Authorization"]
    }
})

@app.route('/api/data')
def get_data():
    return {'data': 'Hello, CORS with global settings!'}

dictConfig({
        "version": 1,
        "disable_existing_loggers": False,  # 不覆盖默认配置
        "formatters": {  # 日志输出样式
            "default": {
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
            }
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",  # 控制台输出
                "level": "DEBUG",
                "formatter": "default",
            },
            "log_file": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": "INFO",
                "formatter": "default",   # 日志输出样式对应formatters
                "filename": "./logs/flask.log",  # 指定log文件目录
                "maxBytes": 1*1024*1024,   # 文件最大20M
                "backupCount": 10,          # 最多10个文件
                "encoding": "utf8",         # 文件编码
            },

        },
        "root": {
            "level": "DEBUG",  # # handler中的level会覆盖掉这里的level
            "handlers": ["console", "log_file"],
        },
    }
)

@app.route('/')
def index():
    return render_template('index.html', title='index')

@app.route('/stock')
def index_stock():
    return render_template('index.html', title='index')

@app.route('/assets/<path:path>')
def send_static(path):
    return send_from_directory('../static/assets', path)

@app.route('/video/<path:path>')
def get_video(path):
    return send_from_directory('../static/video', path)

if __name__ == '__main__':
    # app.run(port=8000)
    socketio.run(app, host='0.0.0.0', port=8000, debug=True, allow_unsafe_werkzeug=True)