# utils/response_parser.py
import json5
import logging
import json, re, traceback
from typing import Union, Optional, List, Dict, Callable

"""
调用方式：
result = ResponseParser.parse_response(response, model="chatgpt")
"""

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

MODEL_PARSERS = {}

def register_model_parser(model_name: str):
    def decorator(func):
        MODEL_PARSERS[model_name.lower()] = func
        return func
    return decorator

class ResponseParser:
    @staticmethod
    def parse_response(
        response: Union[Dict, str],
        model: str,
    ) -> Optional[List[Dict]]:
        """统一入口，自动选择模型解析方法"""
        model = model.lower()
        parser = MODEL_PARSERS.get(model)
        if not parser:
            raise ValueError(f"不支持的模型类型: {model}")
        return parser(response)

@register_model_parser("chatgpt")
def parse_chatgpt(response: Dict) -> Optional[List[Dict]]:
    if not (isinstance(response, dict) and response.get("success")):
        return None
    raw = response.get("data", {}).get("text", "")
    text = re.sub(r"^```json\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE | re.MULTILINE)
    text = re.sub(r'\\"', '"', text)

    for parse_func in [_parse_standard, _parse_loose, _parse_chunk, _parse_json5]:
        try:
            parsed = parse_func(text)
            if parsed:
                return parsed if isinstance(parsed, list) else [parsed]
        except Exception:
            continue
    return None

@register_model_parser("deepseek")
def parse_deepseek(response: Dict) -> Optional[List[Dict]]:
    try:
        content = response['choices'][0]['message']['content']
        match = re.search(r'```json\n(.*?)\n```', content, re.DOTALL)
        if match:
            data = json.loads(match.group(1))
            return data if isinstance(data, list) else [data]
    except Exception:
        pass
    return None

@register_model_parser("qianwen")
def parse_qianwen(response: dict) -> Optional[list[dict]]:
    try:
        logging.info("正在调用 qianwen 模型结果提取器")
        content = response['choices'][0]['message']['content']
        
        # 去掉 <think> 标签
        clean_content = content.replace("<think>", "").replace("</think>", "").strip()
        
        # 解析 JSON
        data = json.loads(clean_content)
        
        # 确保返回的是列表
        if isinstance(data, dict):
            data = [data]
        logging.info(f"这个是提取后的内容: {data}")
        return data
    except Exception as e:
        logging.error(f"解析失败: {e}")
        return None


# === 通用解析策略函数 ===

def _parse_standard(text: str):
    return json.loads(text)

def _parse_loose(text: str):
    return json.loads(text, strict=False)

def _parse_chunk(text: str):
    chunks = re.findall(r'\{[^{}]*\}', text, re.DOTALL) or re.findall(r'\{.*?\}', text, re.DOTALL)
    return [json.loads(chunk) for chunk in chunks]

def _parse_json5(text: str):
    return json5.loads(text)
