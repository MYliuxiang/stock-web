import json
from .llm_client import LLMClient
from fastmcp import Client

class UserClient:
    """聊天会话，处理用户输入和LLM响应，并与MCP工具交互"""

    def __init__(self, llm_client: LLMClient, mcp_client: Client, ) -> None:
        self.llm_client: LLMClient = llm_client
        self.mcp_client: Client = mcp_client

    async def process_llm_response(self, llm_response: str) -> str:
        """处理LLM响应，解析工具调用并执行"""
        try:
            # 尝试移除可能的markdown格式
            if llm_response.startswith('```json'):
                llm_response = llm_response.strip('```json').strip('```').strip()
            tool_call = json.loads(llm_response)
            if "tool" in tool_call and "arguments" in tool_call:
                # 检查工具是否可用
                tools = await self.mcp_client.list_tools()
                if any(tool.name == tool_call["tool"] for tool in tools):
                    try:
                        # 执行工具调用
                        result = await self.mcp_client.call_tool(
                            tool_call["tool"], tool_call["arguments"]
                        )

                        return f"Tool execution result: {result}"
                    except Exception as e:
                        error_msg = f"Error executing tool: {str(e)}"
                        return error_msg
                return f"No server found with tool: {tool_call['tool']}"
            return llm_response
        except json.JSONDecodeError:
            # 如果不是JSON格式，直接返回原始响应
            return llm_response

    async def start(self, system_message,question) -> None:
        """启动聊天会话的主循环"""
        messages = [{"role": "system", "content": system_message}]
        messages.append({"role": "user", "content": question})


        # 获取LLM的初始响应
        llm_response = self.llm_client.get_response(messages)
        print("助手: ", llm_response)

        # 处理可能的工具调用
        result = await self.process_llm_response(llm_response)

        messages.append({"role": "assistant", "content": llm_response})
        messages.append({"role": "system", "content": result})

        # 将工具执行结果发送回LLM获取新响应
        llm_response = self.llm_client.get_response(messages)
        result = await self.process_llm_response(llm_response)
        print("助手: ", llm_response)
        return llm_response

        # messages.append({"role": "assistant", "content": llm_response})


