import re
import json

def get_results_response(response, model="deepseek"):
    """
    根据模型类型提取 JSON 内容：
    - deepseek: 使用自定义逻辑清洗 <think> 标签和格式问题
    - chatgpt: 从 response['data']['text'] 提取 ```json 包裹的内容
    """
    try:
        if model.lower() == "chatgpt":
            # 针对 ChatGPT 格式结构
            text = response['data']['text']
            json_match = re.search(r'```json\n(.*?)\n```', text, re.DOTALL)
            if not json_match:
                print("未找到 JSON 格式内容。")
                return []

            json_str = json_match.group(1)
            json_str = re.sub(r",\s*([\]}])", r"\1", json_str)  # 安全清理尾逗号

            data = json.loads(json_str)
            if isinstance(data, list):
                data = [item for item in data if isinstance(item, dict)]
            return data

        elif model.lower() == "deepseek":
            # 针对 deepseek 响应结构
            content = response['choices'][0]['message']['content']

            # 1. 清理 <think> 标签
            cleaned_content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)

            # 2. 清理 markdown 包裹
            cleaned_content = re.sub(r"```json|```", "", cleaned_content)

            # 3. 去空白
            json_str = cleaned_content.strip()

            # 4. 找到最后一个 } 作为截断点（避免 trailing 字符）
            last_good_pos = json_str.rfind("}")
            if last_good_pos == -1:
                print("未找到 JSON 对象，返回空数组。")
                return []

            json_str = json_str[:last_good_pos + 1]

            # 5. 安全清除多余逗号
            json_str = re.sub(r",\s*([\]}])", r"\1", json_str)

            # 6. 加载 JSON
            data = json.loads(json_str)

            # 7. 如果是列表，保留字典元素
            if isinstance(data, list):
                data = [item for item in data if isinstance(item, dict)]

            return data

        else:
            raise ValueError(f"未知的模型类型: {model}")

    except Exception as e:
        print(f"[错误] 提取 JSON 时出错: {e}")
        return None
    

if __name__=='__main__':
    str = """
            {'id': 'chat-9e66818f351a41f48a76f92656b4b8f8', 'object': 'chat.completion', 'created': 1746969569, 'model': '/xuhao/xcxhy/models/DeepSeek-R1-Distill-Qwen-32B-AWQ', 'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': '<think>\n嗯，我现在需要帮用户处理他们上传的文档，按照他们给的场景来比对生成内容和参考内容。首先，我得仔细理解用户的要求，看看他们具体需要什么。用户提到他们是一个专业的文本内容比对工具
，需要根据生成内容和参考内容的关键词进行比对，然后按照不同的情况判断生成内容是否正确。\n\n首先，我要明确用户的要求有四个主要部分：\n\n1. 生成内容关键词完全包含参考内容：如果生成内容的关键词完全覆盖了参考内容的关键词，那么认为生成内容正确。\n2. 生成内容关键词部分包含参考内容：如果生成内容不完全包含参考内容，需要进一步判断。首先看生成内容的语义是否和参考内容相似，如果是，则认为正确。如果不是，再看生成内容是否部分包含
参考内容的一部分场景，如果是，则认为部分包含，并指出未包含的部分。\n3. 生成内容关键词完全不包含参考内容：这种情况直接认为生成内容不正确。\n4. 输出格式要求：必须使用JSON格式，每段一个对象，包含iscontain字段，如果是部分包含，还要包含text_1和text_2，指出未包含的部分。\n\n接下来，我需要处理用户提供的生成内容和参考内容。生成内容是一个关于注册用户使用买家背调功能的详细流程，而参考内容则是一个较简短的说明，提到所有注册用户均可使用，并参考下方用例。\n\n首先，我需要分别提取生成内容和参考内容的关键词。生成内容的关键词可能包括：注册用户、买家背调功能、登录注册、手机号、一键登录、默认引导、案例、流程操作、买家背调页面、文本输入、上传图片、手机拍照、邮箱识别、公司名称识别、背调任务、背调结果展示、开发信、挖掘相似买家、关注买家、权限请求、本地图片、摄像头权限、授权、其他功能。\n\n参考内容的关键词可能包括：所有注册用户、均可使用、注册方式、 参考下方用例。\n\n现在，我需要比较生成内容是否完全包含参考内容的关键词。生成内容提到了“注册用户”，但没有提到“所有注册用户”或者“均可使用”，也没有提到“参考下方用例”。所以，生成内容并没有完全包含参考内容的关键词。\n\n接下来，判断生成内容是否部分包含参考内容。生成内容提到了注册用户在使用买家背调功能时的详细流程，但并没有提到“所有注册用户均可使用”这一点，也没有说明注册方式参考下方用例。因此，生成内容没有包含参考内容的关 键词，也没有涵盖参考内容的语义。\n\n因此，生成内容和参考内容完全不相关，生成内容没有包含参考内容的任何部分。所以，根据规则，生成内容不正确，输出为“否”。\n\n最后，按照输出格式的要求，构建JSON对象，只包含iscontain字段，值为“否”。\n</think>\n\n```json\n[\n    {\n        "iscontain": "否"\n    }\n]\n```', 'tool_calls': []}, 'logprobs': None, 'finish_reason': 'stop', 'stop_reason': None}], 'usage': {'prompt_tokens': 792, 'total_tokens': 1413, 'completion_tokens': 621}, 'prompt_logprobs': None}
        """
    data = get_results_response(str,"deepseek")
    print(data)