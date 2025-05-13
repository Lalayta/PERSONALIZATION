import pandas as pd
import random
import string
import os
import requests
import json


def call_chatgpt_api(system_prompt: str, user_prompt: str,
                    url: str = "http://fosp-gateway.vemic.com/aigc-direct/api/aigc-server-t2/mix/v1/chat/completion/plus",
                    ):
    headers = {
        "Content-Type": "application/json",
        "Open-ID": "hrIjaJ495biYds56jT",
        "Developer-Secret": "sxnEM90Q",
        "Service-Code": "aigc-direct",
        "Service-Type": "3",
        "User-Flag": "auto_test_answer_quality"
    }
    
    data = {
        "model": "gpt-4o-mini",
        "channel": "OpenAI",
        "maxTokens": 10000,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
    }

    try:
        response = requests.post(url, headers=headers, json=data)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        print(f"调用Deepseek失败: {e}")
        return None


    return None


if __name__ == '__main__':

    system_prompt = "你是一个聊天机器人"

    user_prompt = "你好"

    data = call_chatgpt_api(system_prompt=system_prompt,user_prompt=user_prompt)
    print(data)