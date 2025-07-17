import os
import json
import logging
import requests
from urllib3.exceptions import InsecureRequestWarning
from .get_session import SessionManager

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# 忽略 SSL 警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)


class KnowledgeChatClient:
    def __init__(self, env="prod", config_path=None, session=None):
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
        if config_path is None:
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        all_config = self.load_config(config_path)

        if env not in all_config:
            raise ValueError(f"[错误] 配置文件中不存在环境标识 '{env}'，请检查 config 文件")

        self.config = all_config[env]
        self.session = session or requests.Session()

        # 设置请求头
        default_headers = self.config.get("headers",{})
        self.session.headers.update(default_headers)

        # 设置代理
        proxies = self.config.get("proxies",{})
        self.session.proxies.update(proxies)

        # 设置base_url
        self.base_url = self.config.get("base_url", "https://aipublic.vemic.com")

    @staticmethod
    def load_config(config_path: str) -> dict:
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logging.info(f"[错误] 加载配置失败: {e}")
            return {}

    def chat(self, query: str, prompt: str, knowledge_base_id: int, model: int = 1, recall_count: int = 5) -> dict:
        """调用知识问答接口"""
        chat_url = f"{self.base_url}/knowledge-base/chat"
        params = {
            "query": query,
            "prompt": prompt,
            "model": model,
            "recallCount": recall_count,
            "knowledgeBaseId": knowledge_base_id
        }

        # 从当前的requests.Session实例中赋值一份请求头
        request_headers = self.session.headers.copy()
        request_headers["Content-Type"] = "application/json"

        try:
            # 修复：使用 json 参数而不是 params
            response = self.session.post(
                chat_url,
                json=params,  # 自动处理 JSON 序列化
                headers=request_headers,
                verify=False,
                timeout=30  # 添加超时
            )
            response.raise_for_status()  # 检查 HTTP 错误

            result = response.json()
            if result.get("success"):
                logging.info(f"[成功] {result.get('data', {}).get('result', '')}")
                return result
            else:
                error_msg = result.get("message", "Unknown API error")
                logging.info(f"[API错误] {error_msg}")
                return {}

        except requests.RequestException as e:
            logging.info(f"[请求错误] 调用问答接口失败: {str(e)}")
            return {}
        except json.JSONDecodeError:
            logging.info(f"[响应错误] 无效的JSON响应: {response.text[:200]}")
            return {}


if __name__ == "__main__":
    client = KnowledgeChatClient(env="test")
    query = "你好，我该如何连接公司的打印机。"
    PROMPT = (
        "我需要你扮演一个专业的客服，请以正式的风格回答用户的问题\n"
        "在你的回答中，不要出现“上下文信息”等字段。\n"
        "请按照下面的步骤顺序，一步一步来给出的答案\n"
        "1. **信息抽取**：这一步要求从用户问题中抽取出实体和意图信息\n"
        "2. **知识ID内容选择**：从参考知识信息中找到能够回答用户问题的一个或多个知识片段。\n"
        "3. **实体概念确认**：确认步骤1抽取的实体是否出现在步骤2选择的知识内容中，如不一致则返回‘否’并给出原因\n"
        "4. **答案总结生成**：如果实体一致，根据知识内容和用户意图生成最终回答"
    )
    result = client.chat(query=query, prompt=PROMPT, knowledge_base_id=80125)

    logging.info(json.dumps(result, indent=2, ensure_ascii=False))
