import json
import logging
from flask import Blueprint, request, jsonify
import json
from .llm_client import LLMClient
from fastmcp import Client
from .user_client import UserClient
from config import AIConfig
import asyncio


ai = Blueprint('ai', __name__)

# 配置日志记录
logging.basicConfig(level=logging.DEBUG)

@ai.route('/aiquestion', methods=['GET', 'POST'])
async def get_ai_answer():
    try:
        question = request.form.get('question')
        if not question:
            return jsonify({'code': 0, 'message': '请输入要问的问题'}), 400
    except Exception as e:
        logging.error(f"请求参数错误: {e}")
        return jsonify({'code': 0, 'message': f'请求参数错误: {e}'}), 400
    try:
        async with Client("http://121.37.13.67:3333/mcp") as mcp_client:
            # 初始化LLM客户端，使用deepseek
            llm_client = LLMClient(model_name='deepseek-chat', api_key=AIConfig.DEEPSEEK_API_KEY,
                                   url='https://api.deepseek.com')
            # 获取可用工具列表并格式化为系统提示的一部分
            tools = await mcp_client.list_tools()
            dict_list = [tool.__dict__ for tool in tools]
            tools_description = json.dumps(dict_list, ensure_ascii=False)
            # 系统提示，指导LLM如何使用工具和返回响应
            system_message = f'''
                    你是一个金融分析助手。当需要获取市场数据或趋势时，请优先使用你所掌握的工具来获取实时信息。：
                    可用工具：{tools_description},直接返回结果即可
                    '''
            # 启动聊天会话
            chat_session = UserClient(llm_client=llm_client, mcp_client=mcp_client)
            data = await chat_session.start(system_message=system_message, question=question)
            return jsonify({'code': 1, 'message': f'成功', 'data': data})
    except Exception as e:
        return jsonify({'code': 0, 'message': f'请求失败: {e}'}), 400
