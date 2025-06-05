# -*- coding: utf-8 -*-
import requests
import json


class AIGCClient:
    def __init__(self):
        # 模型配置，可以灵活扩展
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
                "default_params":{
                    "model": "/Qwen3-32B-AWQ",
                    "stream": False,
                    "max_tokens": 5012,
                    "frequency_penalty": 0.0,
                    "presence_penalty": 0.0,
                    "top_p": 1.0,
                }
            }
        }


    def call_api(self, model_type, system_prompt, user_prompt, **extra_params):
        # 检查模型类型是否支持
        if model_type not in self.models:
            raise ValueError(f"不支持的模型类型: {model_type}")

        model_config = self.models[model_type]
        url = model_config["url"]
        headers = model_config["headers"]

        # 组装请求数据
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        # 合并默认参数和额外参数
        data = model_config["default_params"].copy()
        data["messages"] = messages
        data.update(extra_params)

        try:
            # 发起请求
            response = requests.post(url, headers=headers, json=data)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            print(f"[错误] 调用 {model_type} API 失败: {e}")
            return None


if __name__ == '__main__':
    client = AIGCClient()

    # ChatGPT 模型
    chatgpt_response = client.call_api(
        model_type="chatgpt",
        system_prompt="你是一个聊天机器人",
        user_prompt="你好"
    )
    print("ChatGPT Response:", chatgpt_response)

    # Deepseek 模型
    deepseek_response = client.call_api(
        model_type="deepseek",
        system_prompt="你是一个智能问答机器人",
        user_prompt="你好",
        extra_params={"temperature": 0.8, "top_p": 0.9}
    )
    print("Deepseek Response:", deepseek_response)

    # qianwen 模型
    qianwen_response = client.call_api(
        model_type="qianwen",
        system_prompt="你是一个聊天机器人",
        user_prompt="你好"
    )
    print("Qianwen Response:", qianwen_response)
