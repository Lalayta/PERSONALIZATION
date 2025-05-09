import requests

def call_deepseek_api(system_prompt: str, user_prompt: str,
                      url: str = "http://192.168.25.10:31312/v1/chat/completions",
                      model: str = "/xuhao/xcxhy/models/DeepSeek-R1-Distill-Qwen-32B-AWQ",
                      max_tokens: int = 2048,
                      top_p: float = 1.0,
                      extra_params: dict = None):
    """
    统一封装调用Deepseek的方法。
    
    :param system_prompt: 系统规则提示
    :param user_prompt: 用户提问提示
    :param document_content: 文档内容
    :param url: deepseek服务地址
    :param model: 使用的模型
    :param max_tokens: 最大token
    :param top_p: 采样策略
    :param extra_params: 扩展字段，如stream、stop等
    :return: response.json()
    """
    headers = {
        "Content-Type": "application/json",
    }
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    data = {
        "messages": messages,
        "model": model,
        "stream": False,
        "max_tokens": max_tokens,
        "stop": None,
        "frequency_penalty": 0.0,
        "presence_penalty": 0.0,
        "top_p": top_p,
    }

    # 如果有额外参数，合并进data
    if extra_params:
        data.update(extra_params)

    try:
        response = requests.post(url, headers=headers, json=data)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        print(f"调用Deepseek失败: {e}")
        return None
