import os
import sys
import json
import requests
from urllib3.exceptions import InsecureRequestWarning
from dotenv import load_dotenv
# 加载环境变量
load_dotenv()
#python_path = os.getenv("PYTHONPATH")
#if python_path and python_path not in sys.path:
#    sys.path.insert(0, python_path)
from knowledge_test.utils.logger import Logger


# 初始化日志
logger = Logger.get_logger("SessionManager")

# 忽略 SSL 证书警告（仅用于测试环境）
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

class SessionManager:

    """
    - python定义的构造函数，当使用命令初始化'client = SessionManager()'时会调用这个方法。
    - 参数 `config_path=None` 表示：默认不传配置文件路径时，会使用内部的默认路径。
    "headers": {
        //"Cookie": "f_x=7e60cc74c89c41018f31eb107a66752b; SESSION_ID=cb674952-5bdc-42a8-9390-cb9394daf7bc"
    },
    """
    def __init__(self,env: str = "formal", config_path: str = None, session = None):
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
            raise ValueError(f"get_Session接口配置文件中不存在环境标识 '{env}'，请检查 config 文件")
        
        self.config = all_config[env]
        self.session = session or requests.Session()

        # 设置请求头
        default_headers = self.config.get("headers",{})
        if default_headers:
            self.session.headers.update(default_headers)
        # self.session.headers.update(default_headers)

        # 设置代理
        proxies = self.config.get("proxies",{})
        if proxies:
            self.session.proxies.update(proxies)
        # self.session.proxies.update(proxies)

        # 设置base_url
        self.base_url = self.config.get("base_url", "https://aipublic.vemic.com")

    @staticmethod
    def load_config(config_path: str) -> dict:
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.info(f"get_Session接口加载配置文件失败: {e}")
            return {}

    def get_session_id(self, user_name: str) -> str:
        """获取 SESSION_ID 用于后续认证"""
        login_url = f"{self.base_url}/auth/login"
        logger.info(f"{login_url}")
        params = {"userName": user_name}

        # 设置Content-Type
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36",
            "Accept": "*/*",
            "Connection": "keep-alive"
        }

        try:
            response = self.session.get(login_url, params=params, headers=headers, verify=False)
            res_data = response.json()
            session_id = res_data.get("data")

            if session_id:
                logger.info(f"get_Session接口登录用户 {user_name} 成功，SESSION_ID: {session_id}")
                return session_id
            else:
                logger.info(f"get_Session接口登录成功但未获取到 SESSION_ID：{res_data}")
                return ""

        except requests.RequestException as e:
            logger.info(f"get_Session接口登录失败: {e}")
            return ""


if __name__ == "__main__":
    user_name = "chenjialing"
    session_manager = SessionManager()
    session_id = session_manager.get_session_id(user_name)
    logger.info(session_id)
