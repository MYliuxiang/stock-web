import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from app import app, socketio

# Gunicorn 入口
application = app