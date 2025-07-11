import json
import re
import logging
import traceback
from typing import Union, Optional, List, Dict

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

class ResponseParser:
    """
    通用大模型响应解析工具类，支持多种模型（如 ChatGPT、Deepseek、Qianwen）。
    支持 Markdown 包裹、JSON5、不规则结构清洗、结构校验等能力。
    """

    FIELD_MAPPINGS = {
        "code_test": ["代码摘要", "查询问题", "标准答案", "文件路径"],
        "table": ["主题", "子主题", "内容要点", "示例或应用", "关键术语", "技术分类", "常见挑战"],
        "table_test": ["子主题", "文件路径", "查询问题", "标准答案"],
        "default": ["段落内容摘要", "关键字", "查询问题_1", "标准答案_1"],
        "product_attribute": ["cat_name", "sentence", "attribute"]
    }

    def __init__(self, task_type: str = "default"):
        self.task_type = task_type

    def parse(self, response: Union[Dict, str], model: str) -> Optional[List[Dict]]:
        """根据模型类型自动选择解析逻辑"""
        model = model.lower()
        try:
            if not response:
                logging.info("[错误] 空响应对象")
                return None

            if model == "chatgpt":
                return self._parse_chatgpt(response)
            elif model == "deepseek":
                return self._parse_deepseek(response)
            elif model == "qianwen":
                return self._parse_qianwen(response)
            else:
                raise ValueError(f"不支持的模型类型: {model}")

        except Exception as e:
            logging.info(f"[错误] 处理响应时发生异常: {e}")
            logging.info(traceback.format_exc())
            return None

    def _validate(self, data: Union[List, Dict]) -> bool:
        """校验解析后的字段结构是否符合预期"""
        required_fields = self.FIELD_MAPPINGS.get(self.task_type, self.FIELD_MAPPINGS["default"])

        def has_required_fields(item):
            if not all(field in item for field in required_fields):
                logging.info(f"[校验失败] 缺少必要字段: {item}")
                return False
            if self.task_type == "product_attribute":
                if not isinstance(item.get("attribute"), dict):
                    logging.info(f"[校验失败] attribute 字段应为 dict 类型: {item}")
                    return False
            return True

        if isinstance(data, list):
            return all(has_required_fields(item) for item in data)
        elif isinstance(data, dict):
            return has_required_fields(data)
        return False

    def _parse_chatgpt(self, response: Dict) -> Optional[List[Dict]]:
        """专用于 ChatGPT 响应的清洗与解析"""
        if not (isinstance(response, dict) and response.get("success")):
            return None

        raw_text = response.get("data", {}).get("text", "")
        logging.info(f"[调试] ChatGPT 原始响应长度: {len(raw_text)}")

        # Step 1: 清除 markdown 包裹
        cleaned_text = re.sub(r"^```json\\s*|\\s*```$", "", raw_text.strip(), flags=re.IGNORECASE | re.MULTILINE)

        # Step 2: 修复转义
        fixed_text = re.sub(r'\\"', '"', cleaned_text)

        # Step 3: 尝试不同方式解析
        for method in [self._try_standard_parse, self._try_loose_parse, self._try_chunk_parse, self._try_json5_parse]:
            result = method(fixed_text)
            if result:
                return result

        logging.info("[失败] 所有 ChatGPT 解析方法失败")
        return None

    def _try_standard_parse(self, text: str) -> Optional[List[Dict]]:
        try:
            data = json.loads(text)
            logging.info("[成功] 直接解析成功")
            if self._validate(data):
                return data if isinstance(data, list) else [data]
        except Exception as e:
            logging.info(f"[失败] 标准解析失败: {e}")
        return None

    def _try_loose_parse(self, text: str) -> Optional[List[Dict]]:
        try:
            data = json.loads(text, strict=False)
            logging.info("[成功] 宽松解析成功")
            if self._validate(data):
                return data if isinstance(data, list) else [data]
        except Exception as e:
            logging.info(f"[失败] 宽松解析失败: {e}")
        return None

    def _try_chunk_parse(self, text: str) -> Optional[List[Dict]]:
        try:
            chunks = re.findall(r'\{[^{}]*\}', text, re.DOTALL) or re.findall(r'\{.*?\}', text, re.DOTALL)
            results = []
            for chunk in chunks:
                try:
                    chunk = re.sub(r',\s*([\]}])', r'\1', chunk)
                    chunk = re.sub(r'([{,]\s*)([^\s"{}:,]+)\s*:', r'\1"\2":', chunk)
                    data = json.loads(chunk)
                    if self._validate(data):
                        results.append(data)
                except Exception:
                    continue
            if results:
                logging.info(f"[成功] 分块解析成功，提取 {len(results)} 个对象")
                return results
        except Exception as e:
            logging.info(f"[失败] 分块解析异常: {e}")
        return None

    def _try_json5_parse(self, text: str) -> Optional[List[Dict]]:
        try:
            import json5
            data = json5.loads(text)
            logging.info("[成功] JSON5 解析成功")
            if self._validate(data):
                return data if isinstance(data, list) else [data]
        except ImportError:
            logging.info("[提示] json5 未安装，跳过 JSON5 解析")
        except Exception as e:
            logging.info(f"[失败] JSON5 解析失败: {e}")
        return None

    def _parse_deepseek(self, response: Dict) -> Optional[List[Dict]]:
        if not isinstance(response, dict) or 'choices' not in response:
            logging.info("[错误] Deepseek 响应格式错误")
            return None
        try:
            content = response['choices'][0]['message']['content']
            match = re.search(r'```json\n(.*?)\n```', content, re.DOTALL)
            if match:
                json_str = match.group(1).strip()
                data = json.loads(json_str)
                return [data] if isinstance(data, dict) else data
        except Exception as e:
            logging.info(f"[错误] Deepseek 解析失败: {e}")
        return None

    def _parse_qianwen(self, response: Dict) -> Optional[List[Dict]]:
        if not isinstance(response, dict):
            logging.info("[错误] 千问响应格式错误")
            return None
        try:
            content = response['choices'][0]['message']['content']
            match = re.search(r'\{.*?\}', content, re.DOTALL)
            if match:
                data = json.loads(match.group())
                return [data] if isinstance(data, dict) else data
        except Exception as e:
            logging.info(f"[错误] 千问解析失败: {e}")
        return None
