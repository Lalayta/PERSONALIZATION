import os
import sys
import json
import requests
from urllib3.exceptions import InsecureRequestWarning
from dotenv import load_dotenv

# ========== 1. 初始化环境 ==========
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from knowledge_test.utils.logger import Logger
from knowledge_test.interfaces.get_session import SessionManager
logger = Logger.get_logger("KnowledgeListBaseClient")
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

# ========== 2. 客户端类封装 ==========
class KnowledgeListBaseClient:
    def __init__(self, env="prod", config_path=None, session=None):
        """初始化客户端，加载配置"""
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
        if config_path is None:
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        all_config = self.load_config(config_path)
        if env not in all_config:
            raise ValueError(f"{env} is not a valid environment, 请检查配置文件")

        self.config = all_config[env]
        self.base_url = self.config.get("base_url", "https://aipublic.vemic.com")
        self.session = session or requests.Session()

        # 初始化 headers & proxies
        self.session.headers.update(self.config.get("headers", {}))
        self.session.proxies.update(self.config.get("proxies", {}))

        logger.info(f"初始化成功，base_url={self.base_url}")

    @staticmethod
    def load_config(config_path: str) -> dict:
        """加载配置文件"""
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            logger.error(f"配置文件不存在: {config_path}")
        except json.JSONDecodeError as e:
            logger.error(f"配置文件格式错误: {e}")
        return {}

    def get_knowledge_list(self, KB_ID: int, page_no: int = 1, page_size: int = 20) -> dict:
        """获取知识库内容"""
        url = f"{self.base_url}/knowledge-base/knowledge-list"
        params = {
            "knowledgeBaseId": KB_ID,
            "pageNo": page_no,
            "pageSize": page_size,
        }

        try:
            response = self.session.get(url, params=params, timeout=10, verify=False)
            response.raise_for_status()
            logger.info(f"请求成功: {response.url}")
            return response.json()
        except requests.RequestException as e:
            logger.error(f"请求失败: {e}")
            return {}
        
    def get_completed_items(response: dict) -> list:
        """
        从API响应中筛选出所有处理完成的条目，并返回它们的ID和名称
        
        参数:
            response: API返回的JSON响应字典
            
        返回:
            包含所有处理完成条目的列表，每个条目是一个包含id和name的字典
        """

        # 获取items列表，如果路径不存在则返回空列表
        items = response.get("data", {}).get("items", {})

        # 筛选处理完成的条目
        completed_items = []
        
        for item in items:
            completed_items.append({
                "id": item.get("id"),
                "name": item.get("name")
            })
        
        return completed_items

# ========== 3. 使用示例 ==========
if __name__ == "__main__":
    ENV = "prod"
    USER_NAME = "chenjialing"

    session_manager = SessionManager(env= ENV)
    session_id = session_manager.get_session_id(USER_NAME)

    if not session_id:
      logger.info("获取 SESSION_ID 失败，无法继续上传。")
    session_manager.session.cookies.set("SESSION_ID", session_id)# 设置 Cookie

    client = KnowledgeListBaseClient(env= ENV, session= session_manager.session)

    KB_ID = 62304
    result = client.get_knowledge_list(KB_ID= KB_ID, page_no= 1, page_size= 5)
    # print(json.dumps(result, indent=2, ensure_ascii=False))

    print("=========================")
    result_list = KnowledgeListBaseClient.get_completed_items(result)
    print(result_list)