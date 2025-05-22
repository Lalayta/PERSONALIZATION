# import re
# import json

# def get_results_response(response, model="deepseek"):
#     """
#     根据模型类型提取 JSON 内容：
#     - deepseek: 使用自定义逻辑清洗 <think> 标签和格式问题
#     - chatgpt: 从 response['data']['text'] 提取 ```json 包裹的内容
#     """
#     try:
#         if model.lower() == "chatgpt":
#             # 提取 ```json ... ``` 包裹的 JSON 内容
#             text = response['data']['text']
#             json_match = re.search(r'```json\n(.*?)\n```', text, re.DOTALL)
#             if not json_match:
#                 print("未找到 JSON 格式内容。")
#                 return []

#             json_str = json_match.group(1)
#             # 安全清理尾部多余的逗号
#             json_str = re.sub(r",\s*([\]}])", r"\1", json_str)
#             data = json.loads(json_str)
#             # 只保留字典类型的数据
#             if isinstance(data, list):
#                 data = [item for item in data if isinstance(item, dict)]
#             return data

#         elif model.lower() == "deepseek":
#             # 提取 deepseek 响应中的 message 内容
#             content = response['choices'][0]['message']['content']

#             # 1. 移除 <think> 标签及其内容
#             cleaned_content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)

#             # 2. 清理 ```json ... ``` 包裹
#             json_match = re.search(r"```json\n(.*?)\n```", cleaned_content, re.DOTALL)
#             if not json_match:
#                 print("[错误] 未找到 JSON 格式内容。")
#                 return []

#             # 3. 提取并清理 JSON 内容
#             json_str = json_match.group(1).strip()
            
#             # 4. 清理尾部多余的逗号
#             json_str = re.sub(r",\s*([\]}])", r"\1", json_str)

#             # 5. 解析 JSON
#             try:
#                 data = json.loads(json_str)
#                 return [data] if isinstance(data, dict) else data
#             except json.JSONDecodeError as e:
#                 print(f"[错误] JSON 解析失败：{e}")
#                 return None
            
#         elif model.lower() == "qianwen":
#             try:
#                 # 提取 message 内容
#                 content = response['choices'][0]['message']['content']
                
#                 # 使用正则匹配大括号中的 JSON
#                 json_match = re.search(r"\{.*?\}", content, re.DOTALL)
                
#                 # 如果匹配到 JSON 内容
#                 if json_match:
#                     json_str = json_match.group(0).strip()
                    
#                     # 尝试解析为 Python 字典
#                     data = json.loads(json_str)
#                     return [data] if isinstance(data, dict) else data
                
#                 else:
#                     print("[错误] 未找到 JSON 格式内容。")
#                     return None
            
#             except Exception as e:
#                 print(f"[错误] 解析 JSON 时出错：{e}")
#                 return None

#         else:
#             raise ValueError(f"未知的模型类型: {model}")

#     except Exception as e:
#         print(f"[错误] 提取 JSON 时出错: {e}")
#         return None
    

# if __name__=='__main__':
#     str = """
#           {'id': 'chatcmpl-45ddd684d7d54778bc1a0cc201b265f6', 'object': 'chat.completion', 'created': 1747041180, 'model': '/xuhao/xcxhy/models/QwQ-32B-AWQ', 'choices': [{'index': 0, 'message': {'role': 'assistant', 'reasoning_content': None, 'content': '好的，我现在需要处理用户的查询，验证生成的答案是否
# 在召回内容中出现。首先，用户提供的答案是：“V0.7版本只做小程序版本及提供背调功能，由陈燕华更新。” \n\n接下来，我要检查这个答案是否出现在召回内容的search[0]部分，也就是第一个知识条目。召回内容的search数组里有几个条目，我需要仔细看一下每个部分的内容。\n\n首先看第一个条目（search[0]），它的knowledgec内容是“【创新线3⽉】买家背调\\x01文档变更记录（转测后）\\n文档修订记录”，关键词包括“Other Information”和“Document Change Record”。这里提到的内容主要是文档变更记录，没有提到V0.7版本的具体信息，也没有陈燕华的名字。因此，search[0]应该不包含答案中的信息，所以search_0_match是“否”。\n\n接下来，我需要检查整个召回内容中是否包含答案中的关键词。查看其他条目，特别是第三个条目（knowledge_index为3的那个）。它的knowledgec内容包含一个表格，里面详细列出了各个版本的更新记录，包括V0.5、V0.6和V0.7。其中V0.7那一行明确写着：“本期只做小程序版本及提供背调功能”，更新者是陈燕华，日期是2025-3-11。这与生成的答
# 案完全一致，所以full_recall_match应该是“是”。\n\n不过，我需要确认其他条目是否有可能包含这些信息。例如，第二个条目虽然讨论了需求内容中的买家背调功能，但并没有提到版本更新和陈燕华的贡献。而第四个和第五个条目属于国内线的内容，和生成的答案无关。因此，确定第三个条目确实包含了所需的信息，所以总匹配是“是”。\n</think>\n\n```json\n{\n    "search_0_match": "否",\n    "full_recall_match": "是"\n}\n```', 'tool_calls': []}, 'logprobs': None, 'finish_reason': 'stop', 'stop_reason': None}], 'usage': {'prompt_tokens': 3205, 'total_tokens': 3621, 'completion_tokens': 416, 'prompt_tokens_details': None}, 'prompt_logprobs': None}
#           """
#     data = get_results_response(str,"deepseek")
#     # 展开嵌套列表
#     print(data)

import re
import json

def get_results_response(response, model="deepseek"):
    try:
        if model.lower() == "chatgpt":
            if not isinstance(response, dict):
                print("[错误] ChatGPT 输入不是字典")
                return None

            # 尝试提取 JSON 字符串
            if 'data' in response and 'text' in response['data']:
                text = response['data']['text']
            elif 'choices' in response and isinstance(response['choices'], list):
                text = response['choices'][0].get('message', {}).get('content', '')
            else:
                print("[错误] ChatGPT 响应结构无法识别")
                return None

            # 判断是否包裹在 ```json``` 中
            json_match = re.search(r'```json\s*(.*?)\s*```', text, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
            else:
                json_str = text  # 直接作为 JSON 处理

            # 清理多余逗号
            json_str = re.sub(r",\s*([\]}])", r"\1", json_str)

            try:
                data = json.loads(json_str)
                return [data] if isinstance(data, dict) else data
            except json.JSONDecodeError as e:
                print(f"[错误] ChatGPT JSON 解析失败: {e}")
                print("这个是返回的响应内容：", text)
                return None

        elif model.lower() == "deepseek":
            content = response['choices'][0]['message']['content']
            cleaned_content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)
            json_match = re.search(r"```json\s*(.*?)\s*```", cleaned_content, re.DOTALL)
            if not json_match:
                print("[错误] 未找到 JSON 格式内容。")
                return None
            json_str = json_match.group(1).strip()
            json_str = re.sub(r",\s*([\]}])", r"\1", json_str)
            data = json.loads(json_str)
            return [data] if isinstance(data, dict) else data

        elif model.lower() == "qianwen":
            try:
                content = response['choices'][0]['message']['content']
                json_match = re.search(r"\{.*?\}", content, re.DOTALL)
                if json_match:
                    json_str = json_match.group(0).strip()
                    data = json.loads(json_str)
                    return [data] if isinstance(data, dict) else data
                else:
                    print("[错误] 未找到 JSON 格式内容。")
                    return None
            except Exception as e:
                print(f"[错误] 解析 JSON 时出错：{e}")
                return None

        else:
            raise ValueError(f"未知的模型类型: {model}")

    except Exception as e:
        print(f"[错误] 提取 JSON 时出错: {e}")
        return None
if __name__ == '__main__':
    # 这是你打印出来的实际 data
    response_data = {
        'success': True,
        'code': 'AS0000',
        'message': 'Success.',
        'data': {
            'text': '{\n    "semantics_match": "是"\n}',
            'reasoningContent': None,
            'functionCall': None,
            'functionCalls': None,
            'finishReason': 'stop',
            'usage': {
                'promptTokens': 538,
                'completionTokens': 11,
                'totalTokens': 549
            },
            'requestSensitiveWordResult': None,
            'responseSensitiveWordResult': None,
            'equivalenceChannel': None
        }
    }

    result = get_results_response(response_data, model="chatgpt")
    print("提取结果：", result)

