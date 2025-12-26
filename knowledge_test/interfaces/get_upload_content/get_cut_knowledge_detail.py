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
logger = Logger.get_logger("KnowledgeListDetailBaseClient")
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)


# ========== 2. 客户端类封装 ==========
class KnowledgeListDetailBaseClient:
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

    def get_slice_list(self, knowledge_id: int, page_no: int = 1, page_size: int = 20) -> dict:
        """获取切片数据（非结构化知识库）"""
        url = f"{self.base_url}/knowledge-base/slice-list-non-structed"
        params = {
            "knowledgeId": knowledge_id,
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

    @staticmethod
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
                "content_id": item.get("id"),
                "content": item.get("content")
            })
        
        return completed_items


# ========== 3. 使用示例 ==========
if __name__ == "__main__":
    ENV = "prod"
    USER_NAME = "chenjialing"

    # 登录获取 Session
    session_manager = SessionManager(env=ENV)
    session_id = session_manager.get_session_id(USER_NAME)

    if not session_id:
        logger.error("获取 SESSION_ID 失败，无法继续")
        sys.exit(1)

    session_manager.session.cookies.set("SESSION_ID", session_id)  # 设置 Cookie
    client = KnowledgeListDetailBaseClient(env=ENV, session=session_manager.session)

    # 知识库 ID 示例
    KNOWLEDGE_ID = 62304
    
    result = client.get_slice_list(knowledge_id=KNOWLEDGE_ID, page_no=1, page_size=5)

    # 解析结果
    completed = client.get_completed_items(result)
    logger.info(f"总共筛选到 {len(completed)} 条处理完成的数据")
    print(json.dumps(completed, indent=2, ensure_ascii=False))
