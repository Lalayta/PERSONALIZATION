import re
import json
import traceback
from typing import List, Dict, Union, Optional


def get_results_response(response: Union[Dict, str], model: str = "deepseek", task_type: str = "default") -> Optional[List[Dict]]:
    """
    增强版的API响应处理器，特别修复了ChatGPT响应解析问题
    """
    try:
        # 1. 基础响应检查
        if not response:
            print("[错误] 空响应对象")
            return None

        # 2. 模型特定处理
        if model.lower() == "chatgpt":
            print("\n=== 响应结构诊断 ===")
            print("响应类型:", type(response))
            if isinstance(response, dict):
                print("响应键:", response.keys())
                if 'data' in response and 'text' in response['data']:
                    print("data.text内容片段:", str(response['data']['text'])[:100], "...")
            print("====================\n")

            if isinstance(response, dict) and response.get('success'):
                raw_text = response.get('data', {}).get('text', '')
                print(f"[调试] 原始text内容长度: {len(raw_text)}")

                # === 清洗 markdown 代码块的包裹 ===
                cleaned_text = re.sub(r"^```json\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE | re.MULTILINE)

                # 1. 修复转义符号
                fixed_text = re.sub(r'\\"', '"', cleaned_text)

                # 2. 输出修复后文本片段
                print("\n=== 修复后文本片段 ===")
                print(fixed_text[:500])
                print("===================\n")

                # 保存修复后文本用于调试
                with open("debug_fixed_text.json", "w", encoding="utf-8") as f:
                    f.write(fixed_text)


                # 3. 尝试直接解析
                try:
                    parsed_data = json.loads(fixed_text)
                    print("[成功] 直接解析成功")

                    # 验证数据结构
                    if not validate_parsed_data(parsed_data):
                        print("[错误] 解析结果结构验证失败")
                        return None

                    return parsed_data if isinstance(parsed_data, list) else [parsed_data]

                except json.JSONDecodeError as e:
                    print(f"[警告] 直接解析失败: {str(e)}")

                    # 详细错误诊断
                    print("\n=== 详细错误诊断 ===")
                    print(f"错误位置: {e.pos}")
                    print(f"错误行: {e.lineno}, 列: {e.colno}")
                    error_context = fixed_text[max(0, e.pos - 50):e.pos + 50]
                    print(f"错误上下文: {error_context}")
                    print("===================\n")

                    # 4. 尝试宽松解析
                    try:
                        print("[尝试宽松解析]")
                        parsed_data = json.loads(fixed_text, strict=False)
                        print("[成功] 宽松解析成功")

                        if not validate_parsed_data(parsed_data):
                            print("[错误] 宽松解析结果结构验证失败")
                            return None

                        return parsed_data if isinstance(parsed_data, list) else [parsed_data]
                    except Exception as e:
                        print(f"[错误] 宽松解析失败: {str(e)}")
                        print(traceback.format_exc())

                    # 5. 尝试分块解析
                    try:
                        print("[尝试分块解析]")
                        # 使用简单的非贪婪匹配
                        chunks = re.findall(r'\{[^{}]*\}', fixed_text, re.DOTALL)

                        # 如果没有找到，尝试更宽松的匹配
                        if not chunks:
                            chunks = re.findall(r'\{.*?\}', fixed_text, re.DOTALL)

                        parsed_objects = []
                        for chunk in chunks:
                            try:
                                # 修复常见JSON问题
                                # 1. 修复尾部逗号
                                chunk = re.sub(r',\s*([\]}])', r'\1', chunk)

                                # 2. 修复被错误包裹在引号中的数组
                                # 使用函数代替 lambda 避免 f-string 中的反斜杠问题
                                def fix_quoted_array(match):
                                    inner = match.group(1)
                                    return f'"关键字": [{inner}]'

                                chunk = re.sub(
                                    r'"关键字"\s*:\s*"$$(.*?)$$"',
                                    fix_quoted_array,
                                    chunk,
                                    flags=re.DOTALL
                                )

                                # 3. 修复数组中的双引号问题
                                # 使用函数代替 lambda 避免 f-string 中的反斜杠问题
                                def escape_array_quotes(match):
                                    array_content = match.group(1)
                                    escaped = re.sub(r'(?<!\\)"', r'\\"', array_content)
                                    return f'"关键字": [{escaped}]'

                                chunk = re.sub(
                                    r'"关键字"\s*:\s*$$(.*?)$$',
                                    escape_array_quotes,
                                    chunk,
                                    flags=re.DOTALL
                                )

                                # 4. 修复键名问题
                                # 修改 f-string 避免反斜杠问题
                                chunk = re.sub(
                                    r'([{,]\s*)([^\s"{$$$$,:]+)\s*:',
                                    r'\1"\2":',
                                    chunk
                                )

                                # 5. 尝试解析
                                obj = json.loads(chunk)
                                if validate_parsed_data(obj):
                                    parsed_objects.append(obj)
                            except Exception as e:
                                print(f"[分块错误] 解析块失败: {str(e)}")
                                # 输出失败块内容
                                print(f"失败块内容: {chunk[:200]}")
                                continue

                        if parsed_objects:
                            print(f"[成功] 分块解析找到 {len(parsed_objects)} 个对象")
                            return parsed_objects
                        else:
                            print("[错误] 分块解析未找到有效对象")
                            return None
                    except Exception as e:
                        print(f"[错误] 分块解析失败: {str(e)}")
                        print(traceback.format_exc())
                        return None

                    # 6. 最终尝试使用json5解析
                    try:
                        print("[最终尝试] 使用json5解析")
                        import json5
                        parsed_data = json5.loads(fixed_text)
                        print("[成功] json5解析成功")

                        if not validate_parsed_data(parsed_data):
                            print("[错误] json5解析结果结构验证失败")
                            return None

                        return parsed_data if isinstance(parsed_data, list) else [parsed_data]
                    except ImportError:
                        print("[提示] 未安装json5库，跳过最终解析尝试")
                    except Exception as e:
                        print(f"[错误] json5解析失败: {str(e)}")
                        return None

        elif model.lower() == "deepseek":
            # Deepseek模型处理逻辑
            if not isinstance(response, dict):
                print("[错误] Deepseek响应应为字典类型")
                return None

            if 'choices' not in response:
                print("[错误] 缺少choices字段")
                return None

            try:
                content = response['choices'][0]['message']['content']
                # 提取JSON部分
                json_match = re.search(r'```json\n(.*?)\n```', content, re.DOTALL)
                if json_match:
                    json_str = json_match.group(1).strip()
                    data = json.loads(json_str)
                    return [data] if isinstance(data, dict) else data
                else:
                    print("[错误] 未找到JSON代码块")
                    return None
            except Exception as e:
                print(f"[错误] 解析Deepseek响应失败: {str(e)}")
                return None

        elif model.lower() == "qianwen":
            # 千问模型处理逻辑
            if not isinstance(response, dict):
                print("[错误] 千问响应应为字典类型")
                return None

            try:
                content = response['choices'][0]['message']['content']
                json_match = re.search(r'\{.*?\}', content, re.DOTALL)
                if json_match:
                    return json.loads(json_match.group())
                else:
                    print("[错误] 未找到JSON内容")
                    return None
            except Exception as e:
                print(f"[错误] 解析千问响应失败: {str(e)}")
                return None

        else:
            raise ValueError(f"不支持的模型类型: {model}")

    except Exception as e:
        print(f"[错误] 处理响应时发生异常: {str(e)}")
        print(traceback.format_exc())
        return None


# def validate_parsed_data(data: Union[List, Dict]) -> bool:
#     """验证解析后的数据结构"""
#     required_fields = ["段落内容摘要", "关键字", "查询问题_1", "标准答案_1"]

#     if isinstance(data, list):
#         for item in data:
#             if not all(field in item for field in required_fields):
#                 print(f"[校验失败] 缺少必要字段: {item}")
#                 return False
#         return True
#     elif isinstance(data, dict):
#         return all(field in data for field in required_fields)
#     return False
FIELD_MAPPINGS = {
    "code_test": ["代码摘要", "查询问题", "标准答案", "文件路径"],
    "table":["主题", "子主题", "内容要点", "示例或应用","关键术语", "技术分类", "常见挑战"],
    "table_test": ["子主题", "文件路径", "查询问题", "标准答案"],
    "default": ["段落内容摘要", "关键字", "查询问题_1", "标准答案_1"]
}

def validate_parsed_data(data: Union[List, Dict], task_type="table_test") -> bool:
    required_fields = FIELD_MAPPINGS.get(task_type, FIELD_MAPPINGS["default"])

    # 后续校验逻辑同上

    if isinstance(data, list):
        for item in data:
            if not all(field in item for field in required_fields):
                print(f"[校验失败] 缺少必要字段: {item}")
                return False
        return True
    elif isinstance(data, dict):
        return all(field in data for field in required_fields)
    return False

# 测试代码
if __name__ == '__main__':
    # 测试修复后的响应
    test_response = {
        'success': True,
        'code': 'AS0000',
        'message': 'Success.',
        'data': {
            'text': """[
                {
                    "段落内容摘要": "测试摘要内容",
                    "关键字": ["测试", "示例"],
                    "查询问题_1": "这是一个测试问题吗？",
                    "标准答案_1": "是的，这是一个测试示例"
                }
            ]"""
        }
    }

    print("=== 测试1: 正常响应 ===")
    result = get_results_response(test_response, "chatgpt")
    print("解析结果:", json.dumps(result, indent=2, ensure_ascii=False))

    # 测试有格式问题的响应
    bad_response = {
        'success': True,
        'data': {
            'text': """[
                {
                    "段落内容摘要": "错误"测试,
                    "关键字": ["测试"],
                    "查询问题_1": "问题"示例",
                    "标准答案_1": "答案"
                }
            ]"""
        }
    }

    print("\n=== 测试2: 错误格式响应 ===")
    result = get_results_response(bad_response, "chatgpt")
    print("修复后结果:", json.dumps(result, indent=2, ensure_ascii=False) if result else "解析失败")