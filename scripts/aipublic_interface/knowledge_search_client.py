import os
import json
import requests
from get_session import SessionManager
from urllib3.exceptions import InsecureRequestWarning


# 忽略 SSL 警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)


class KnowledgeSearchClient:
    """
    - python定义的构造函数，当使用命令初始化'client = SessionManager()'时会调用这个方法。
    - 参数 `config_path=None` 表示：默认不传配置文件路径时，会使用内部的默认路径。
    "headers": {
        //"Cookie": "f_x=7e60cc74c89c41018f31eb107a66752b; SESSION_ID=cb674952-5bdc-42a8-9390-cb9394daf7bc"
    },
    """
    def __init__(self,env: str = "prod", config_path: str = None, session = None):
        """
        __file__：表示当前脚本文件的路径
        os.path.dirname(__file__)：获取当前脚本的目录路径
        os.path.join(...,"../../")：向上跳两级目录，找到项目根路径
        os.path.abspath(...)：将这个相对路径转化为绝对路径
        """
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
        if config_path is None:
            """
            - 如果没有传入 `config_path`，就使用默认路径：`项目根目录/config/aipublic_config.json`。
            - 这是一个**可选配置参数的默认值设置**方法。
            """
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        all_config = self.load_config(config_path)

        # 标识不存在配置文件中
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
            print(f"[错误] 加载配置文件失败: {e}")
            return {}

    def search_knowledge(self, query: str, knowledge_base_id: int, recall_count: int = 5,
                         page_no: int = 1, page_size: int = 20) -> dict:
        """调用知识搜索接口"""
        search_url = f"{self.base_url}/knowledge-base/search"
        params = {
            "pageNo": page_no,
            "pageSize": page_size,
            "query": query,
            "recallCount": recall_count,
            "knowledgeBaseId": knowledge_base_id
        }

        # 从当前的requests.Session实例中赋值一份请求头
        request_headers = self.session.headers.copy()
        request_headers["Content-Type"] = "application/x-www-form-urlencoded"

        try:
            response = self.session.get(search_url, params=params, headers= request_headers, verify=False)
            response.raise_for_status()
            result = response.json()
            print(f"[成功] 查询成功: {query} -> 返回 {len(result.get('data', []))} 条结果")
            return result
        except requests.RequestException as e:
            print(f"[错误] 查询失败: {e}")
            return {}


if __name__ == "__main__":

    """
    使用生产环境
    client = KnowledgeClient(env="prod")
    """
    env = "prod"
    kb_id = 80125
    query = "请帮我转人工"
    user_name = "zhuli1001"
    
    # 创建共享session 并设置Session_ID
    session = requests.Session()
    session_manager = SessionManager(env=env)
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
        print("[错误] 无法获取 SESSION_ID，终止测试")
        exit(1)

    session.headers["Cookie"] = f"SESSION_ID={session_id}"

    search_client = KnowledgeSearchClient(env=env,session=session)
    result = search_client.search_knowledge(query, knowledge_base_id=kb_id)

    print(json.dumps(result, indent=2, ensure_ascii=False))
