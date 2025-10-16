"""
自定义 LangChain ChatModel 封装
兼容 AIGCClient 请求结构
"""
import os
import sys
import requests
import json
from dotenv import load_dotenv
load_dotenv()# 加载 .env文件
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0,python_path)

from knowledge_test.utils.logger import Logger
from typing import Optional, Dict, Any, List
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

logger = Logger.get_logger('AIGCClient')
# 禁止日志冒泡到 root，避免重复打印
logger.propagate = False

class AIGCClient(BaseChatModel):
    """
    封装 AIGCClient 的调用，适配 LangChain ChatModel
    """

    url: str
    headers: Dict[str, str]
    model: str
    channel: Optional[str] = None
    max_tokens: int = 1000  # 默认值
    enable_stream: bool = False  # >>> 优化位置：支持流式参数
    temperature: float = 0.7  # >>> 优化位置：支持温度参数
    top_p: float = 1.0  # >>> 优化位置：支持 top_p 参数

    # >>> 优化位置：LangChain >=0.2.x 要求显式字段定义（pydantic v2兼容）
    def __init__(self, default_params: Optional[Dict[str, Any]] = None, **kwargs: Any):
        if default_params:
            kwargs.update(default_params)  # 将 default_params 展开合并
        super().__init__(**kwargs)

    def _convert_messages(self, messages: List[BaseMessage]) -> List[Dict[str, str]]:
        """LangChain 的 BaseMessage 转换成 API 消息格式"""
        result = []
        for msg in messages:
            if isinstance(msg, HumanMessage):
                result.append({"role": "user", "content": msg.content})
            elif isinstance(msg, SystemMessage):
                result.append({"role": "system", "content": msg.content})
            elif isinstance(msg, AIMessage):
                result.append({"role": "assistant", "content": msg.content})
            else:
                raise ValueError(f"不支持的消息类型: {type(msg)}")
        return result

    def _generate(
        self, messages: List[BaseMessage], stop: Optional[List[str]] = None, **kwargs: Any
    ) -> ChatResult:
        """
        核心方法：返回 ChatResult，而不是 dict
        """

        payload = {
            "model": self.model,
            "maxTokens": self.max_tokens,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "messages": self._convert_messages(messages),
            "session": "123e4567-e89b-12d3-a456-426614174000", 
        }

        if self.channel:
            payload["channel"] = self.channel

        # >>> 优化位置：kwargs 会覆盖默认参数
        payload["stream"] = self.enable_stream
        payload.update(kwargs)

        logger.info(f"这个是请求内容{payload}")
        logger.info(f"这个是请求头{self.headers}")
        logger.info(f"这个是url{self.url}")

        try:
            response = requests.post(self.url, headers=self.headers, json=payload, timeout=60, proxies={"http":None,"https":None})
            response.raise_for_status()
            data = response.json()

            # >>> 优化位置：兼容多种响应结构
            if "data" in data and isinstance(data["data"], dict) and "text" in data["data"]:
                text = data["data"]["text"]
            elif "choices" in data and len(data["choices"]) > 0:
                # OpenAI 风格
                text = data["choices"][0]["message"]["content"]
            elif "output" in data:
                # DeepSeek / Qianwen 风格
                text = data["output"]
            else:
                raise ValueError(f"未能解析响应: {data}")

            # 转换成 AIMessage
            ai_msg = AIMessage(content=text)
            generation = ChatGeneration(message=ai_msg)
            return ChatResult(generations=[generation])

        except requests.RequestException as e:
            raise RuntimeError(f"请求出错: {e}")

    @property
    def _llm_type(self) -> str:
        return "custom_chat_llm"

# 使用示例
if __name__ == "__main__":

    llm_chat = AIGCClient(
        url= "http://fosp-gateway.vemic.com/aigc-direct/api/aigc-server-t2/mix/v1/chat/completion/plus",
        headers= {
                "Content-Type": "application/json",
                "Open-ID": "Im14F3LHQa72ool5Od",
                "Developer-Secret": "lRMpLoRP",
                "Service-Code": "aigc-direct",
                "Service-Type": "3",
                "User-Flag": "auto_test_answer_quality"
                },

        default_params={
            "model": "gpt-4.1",
            "channel": "OpenAI",
            "maxTokens": 10000,
        },
        vendor="chatgpt",
    )

    llm_qianwen = AIGCClient(
        url= "http://192.168.25.10:32317/v1/chat/completions",
        headers= {"Content-Type": "application/json"},
        model= "/Qwen3-32B-AWQ",
        stream= False,
        max_tokens= 5012,
        frequency_penalty= 0.0,
        presence_penalty= 0.0,
        top_p= 1.0,
        vendor= "qianwen"
    )

    result = llm_chat.invoke([
        SystemMessage(content="你是一个聊天机器人"),
        HumanMessage(content="你好，请用JSON格式回答我：今天的心情如何？")
    ])
    print(f"{result}")