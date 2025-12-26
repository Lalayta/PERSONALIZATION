import os
import json
import logging
import requests
from ..get_session import SessionManager
from urllib3.exceptions import InsecureRequestWarning

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# 忽略 SSL 警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

class KnowledgeListClient:
    def __init__(self, env: str = "prod", config_path: str = None, session=None):
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
        if config_path is None:
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        all_config = self.load_config(config_path)
        print(all_config)
        if env not in all_config:
            raise ValueError(f"[错误] 配置文件中不存在环境标识 '{env}'，请检查 config 文件")

        self.config = all_config[env]
        self.session = session or requests.Session()

        default_headers = self.config.get("headers", {})
        self.session.headers.update(default_headers)

        proxies = self.config.get("proxies", {})
        self.session.proxies.update(proxies)

        self.base_url = self.config.get("base_url", "https://aipublic.vemic.com")

    @staticmethod
    def load_config(config_path: str) -> dict:
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logging.info(f"[错误] 加载配置文件失败: {e}")
            return {}

    def list_knowledge(self, knowledge_base_id: int, page_no: int = 1, page_size: int = 20) -> dict:
        """调用知识切分接口"""
        list_url = f"{self.base_url}/knowledge-base/slice-list-non-structed"
        params = {
            "knowledgeId": knowledge_base_id,
            "pageNo": page_no,
            "pageSize": page_size
        }

        request_headers = self.session.headers.copy()
        request_headers["Content-Type"] = "application/x-www-form-urlencoded"

        try:
            response = self.session.get(list_url, params=params, headers=request_headers, verify=False)
            response.raise_for_status()
            result = response.json()

            if result.get("code") == 404:
                logging.info(f"[提示] knowledgeId={knowledge_base_id} 不存在或无权限")
            else:
                logging.info(f"[成功] 查询成功，返回 {len(result.get('data', []))} 条结果")

            return result
        except requests.RequestException as e:
            logging.info(f"[错误] 查询失败: {e}")
            return {}

if __name__ == "__main__":
    env = "prod"
    kb_id = 232704 # 对应页面上的知识ID
    user_name = "chenjialing"

    session = requests.Session()
    session_manager = SessionManager(env=env)
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
        logging.info("[错误] 无法获取 SESSION_ID，终止测试")
        exit(1)

    session.headers["Cookie"] = f"SESSION_ID={session_id}"

    list_client = KnowledgeListClient(env=env, session=session)
    result = list_client.list_knowledge(knowledge_base_id=kb_id)

    logging.info(json.dumps(result, indent=2, ensure_ascii=False))
