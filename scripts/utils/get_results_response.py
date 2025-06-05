# -*- coding: utf-8 -*-
import re
import ast
import json

def get_results_response(response, model="deepseek"):
    """
    根据模型类型提取 JSON 内容：
    - deepseek: 使用自定义逻辑清洗 <think> 标签和格式问题
    - chatgpt: 从 response['data']['text'] 提取 ```json 包裹的内容
    """
    try:
        if model.lower() == "chatgpt":
            
            text = response.get("data", {}).get("text", "")
            json_match = re.search(r'```json\n(.*?)\n```', text, re.DOTALL)

            if not json_match:
                print("[错误] 未找到 JSON 格式内容。")
                return []

            json_str = json_match.group(1)

            # 清理尾部多余的逗号
            json_str = re.sub(r",\s*([\]}])", r"\1", json_str)

            try:
                data = json.loads(json_str)
                if isinstance(data, list):
                    return [item for item in data if isinstance(item, dict)]
                elif isinstance(data, dict):
                    return [data]
                else:
                    print("[错误] JSON 内容不是 dict 或 list 类型。")
                    return []
            except Exception as e:
                print(f"[错误] JSON 解析失败：{e}")
                return []

        elif model.lower() == "deepseek":
            # 提取 deepseek 响应中的 message 内容
            content = response['choices'][0]['message']['content']

            # 1. 移除 <think> 标签及其内容
            cleaned_content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)

            # 2. 清理 ```json ... ``` 包裹
            json_match = re.search(r"```json\n(.*?)\n```", cleaned_content, re.DOTALL)
            if not json_match:
                print("[错误] 未找到 JSON 格式内容。")
                return []

            # 3. 提取并清理 JSON 内容
            json_str = json_match.group(1).strip()
            
            # 4. 清理尾部多余的逗号
            json_str = re.sub(r",\s*([\]}])", r"\1", json_str)

            # 5. 解析 JSON
            try:
                data = json.loads(json_str)
                return [data] if isinstance(data, dict) else data
            except json.JSONDecodeError as e:
                print(f"[错误] JSON 解析失败：{e}")
                return None
            
        elif model.lower() == "qianwen":
            try:
                # 提取 message 内容
                content = response['choices'][0]['message']['content']
                
                # 使用正则匹配大括号中的 JSON
                json_match = re.search(r"\{.*?\}", content, re.DOTALL)
                
                # 如果匹配到 JSON 内容
                if json_match:
                    json_str = json_match.group(0).strip()
                    
                    # 尝试解析为 Python 字典
                    data = json.loads(json_str)
                    return [data] if isinstance(data, dict) else data
                
                else:
                    print("[错误] 未找到 JSON 格式内容。")
                    return None
            
            except Exception as e:
                print(f"[错误] JSON 解析失败：{e}")
                return None

        else:
            raise ValueError(f"未知的模型类型: {model}")

    except Exception as e:
        print(f"[错误] 提取 JSON 时出错: {e}")
        return None
    

if __name__=='__main__':
    str = """
            {'success': True, 'code': 'AS0000', 'message': 'Success.', 'data': {'text': '```json\n{\n    "是否准确": "否，\'不连贯的语句原始内容\': \'在 VO 任意页面点击 AI 麦可头像，点击“产品发布”，选择“重复产品调整” 2）选择需要调整的重复产品名称，点击生成标题 3）生成成功后,点击待替换,可以直接替换,也可以微调名称后进行替换 详见： https://service.made-in-china.com/help/guide/mai/14568.htm 标准问题: 产品图册智能排版是什么? 答案:在线生成的图册效果不满意?智能排版帮你: √一键重新排版产品图册，多样化呈现 √支持同时批量排版多个产品图册 操作方法见操作指南——五、产品图册智能排版:https://service.made-in- china.com/help/guide/mai/14569.htm 标准问题：如果对产品图册智能排版的效果不满意，想换回原来的图册怎么办? 答案:进入对应图册的编辑页面,点击“提交”按钮,即可恢复原本“在线生成”类型的产品 图册。\' "\n}\n```', 'reasoningContent': None, 'functionCall': None, 'functionCalls': None, 'finishReason': 'stop', 'usage': {'promptTokens': 1246, 'completionTokens': 260, 'totalTokens': 1506}, 'requestSensitiveWordResult': None, 'responseSensitiveWordResult': None, 'equivalenceChannel': None}}
          """
    try:
        # 使用 ast.literal_eval 安全转换为 Python 字典对象
        response = ast.literal_eval(str)
        result = get_results_response(response, model="chatgpt")
        print("提取结果：")
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as e:
        print(f"[主程序错误] 无法解析原始响应：{e}")
