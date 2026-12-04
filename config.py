import os
from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv()

class Config:
    REDIS_HOST = os.getenv('REDIS_HOST', '106.55.226.103')
    MY_HOST = os.getenv('MY_HOST', '106.55.226.103')
    REDIS_PORT = int(os.getenv('REDIS_PORT', 6379))
    REDIS_PASSWORD = os.getenv('REDIS_PASSWORD', '')
    SQLALCHEMY_DATABASE_URI = os.getenv('SQLALCHEMY_DATABASE_URI', '')
    SQLALCHEMY_COMMIT_ON_TEARDOWN = False

class AIConfig:
    DEEPSEEK_API_KEY = os.getenv('DEEPSEEK_API_KEY', '')
    DEEPSEEK_API_URL = os.getenv('DEEPSEEK_API_URL', "https://api.deepseek.com/chat/completions")
    MCP_CONFIG = {
        "search_news": {
            "url": os.getenv('MCP_SEARCH_NEWS_URL', "http://106.55.226.103:3333/mcp"),
            "type": "streamableHttp"
        }
    }

class ProductConfig(Config):
    pass

config_dict = {
    "product": ProductConfig,
}
