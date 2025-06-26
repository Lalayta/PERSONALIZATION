"""
AIGC API 客户端模块
提供多模型支持的统一调用接口
"""

import requests
import json
from typing import Optional, Dict, Any, List


class AIGCClient:
    """
    AIGC服务客户端，支持多种模型调用
    特性：
    - 多模型配置管理
    - 请求参数自动合并
    - 响应结构验证
    - 详细的错误日志
    """

    def __init__(self):
        """初始化模型配置"""
        self.models = {
            "chatgpt": {
                "url": "http://fosp-gateway.vemic.com/aigc-direct/api/aigc-server-t2/mix/v1/chat/completion/plus",
                "headers": {
                    "Content-Type": "application/json",
                    "Open-ID": "hrIjaJ495biYds56jT",
                    "Developer-Secret": "sxnEM90Q",
                    "Service-Code": "aigc-direct",
                    "Service-Type": "3",
                    "User-Flag": "auto_test_answer_quality"
                },
                "default_params": {
                    "model": "gpt-4o-mini",
                    "channel": "OpenAI",
                    "maxTokens": 10000,
                }
            },
            "deepseek": {
                "url": "http://192.168.25.10:30061/v1/chat/completions",
                "headers": {
                    "Content-Type": "application/json",
                },
                "default_params": {
                    "model": "/xuhao/xcxhy/models/QwQ-32B-AWQ",
                    "stream": False,
                    "max_tokens": 5012,
                    "frequency_penalty": 0.0,
                    "presence_penalty": 0.0,
                    "top_p": 1.0,
                }
            },
            "qianwen": {
                "url": "http://192.168.25.10:32317/v1/chat/completions",
                "headers": {
                    "Content-Type": "application/json",
                },
                "default_params": {
                    "model": "/Qwen3-32B-AWQ",
                    "stream": False,
                    "max_tokens": 5012,
                    "frequency_penalty": 0.0,
                    "presence_penalty": 0.0,
                    "top_p": 1.0,
                }
            }
        }

    def call_api(
            self,
            model_type: str,
            system_prompt: str,
            user_prompt: str,
            **extra_params
    ) -> Optional[Dict[str, Any]]:
        """
        调用指定模型的API

        参数:
            model_type: 模型类型（chatgpt/deepseek/qianwen）
            system_prompt: 系统提示词
            user_prompt: 用户提示词
            extra_params: 额外参数（将覆盖默认参数）

        返回:
            API响应数据（失败时返回None）
        """
        # 参数校验
        if model_type not in self.models:
            raise ValueError(f"不支持的模型类型: {model_type}")
        if not system_prompt or not user_prompt:
            raise ValueError("system_prompt 和 user_prompt 不能为空")

        model_config = self.models[model_type]
        url = model_config["url"]
        headers = model_config["headers"]

        # 构建请求消息
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        # 合并参数
        data = {**model_config["default_params"], **extra_params}
        data["messages"] = messages

        try:
            print(f"[调试] 正在调用 {model_type} API...")
            response = requests.post(url, headers=headers, json=data, timeout=300)

            # 添加原始响应日志
            print("\n=== 原始API响应 ===")
            print(f"HTTP状态码: {response.status_code}")
            print(f"响应内容: {response.text[:500]}...")
            print("=================\n")

            response.raise_for_status()

            try:
                result = response.json()
                # 添加解析后的响应日志
                print("\n=== 解析后的API响应 ===")
                print(json.dumps(result, indent=2, ensure_ascii=False)[:500] + "...")
                print("=====================\n")

                return result
            except json.JSONDecodeError:
                print("[错误] 无法解析API响应为JSON")
                print("原始响应:", response.text[:500])
                return None

        except requests.RequestException as e:
            print(f"[错误] 调用 {model_type} API 失败: {str(e)}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"错误响应内容: {e.response.text[:500]}")
            return None


if __name__ == '__main__':
    client = AIGCClient()

    # 测试ChatGPT模型
    chatgpt_response = client.call_api(
        model_type="chatgpt",
        system_prompt="你是一个聊天机器人",
        user_prompt="你好，请返回JSON格式的测试响应"
    )
    print("ChatGPT Response:", chatgpt_response)

    # 测试Deepseek模型
    deepseek_response = client.call_api(
        model_type="deepseek",
        system_prompt="你是一个智能问答机器人",
        user_prompt="你好",
        temperature=0.8,
        top_p=0.9
    )
    print("Deepseek Response:", deepseek_response)

    # 测试Qianwen模型
    qianwen_response = client.call_api(
        model_type="qianwen",
        system_prompt="你是一个聊天机器人",
        user_prompt="你好"
    )
    print("Qianwen Response:", qianwen_response)