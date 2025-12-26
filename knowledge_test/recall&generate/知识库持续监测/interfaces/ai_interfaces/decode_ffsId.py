import os
import sys
import json
import requests
from urllib3.exceptions import InsecureRequestWarning

from dotenv import load_dotenv
# 1. 加载 .env 文件
load_dotenv()
# 2. 读取 PYTHONPATH 环境变量
python_path = os.getenv("PYTHONPATH")
# 3. 如果路径存在并且没在 sys.path 里，就加进去
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from knowledge_test.utils.logger import Logger
from knowledge_test.interfaces.get_session import SessionManager
logger = Logger.get_logger('DecodeFfsID')

# 禁用 SSL 证书验证警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

class DecodeFfsID:
    def __init__(self, env="prod", config_path=None, session=None):
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
        if config_path is None:
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        # 加载整个config文件
        all_config = self.load_config(config_path)

        if env not in all_config:
            raise Exception(f"{env} is not a valid environment")

        self.config = all_config[env]  # 只取对应环境的配置部分
        self.session = session or requests.Session()
        self.session.headers.update(self.config.get("headers", {}))
        self.session.proxies.update(self.config.get("proxies", {}))
        self.base_url = self.config.get("base_url", "https://aipublic.vemic.com")

        logger.info(f"这个是请求的相关内容：headers= {self.session.headers}, proxies= {self.session.proxies}")

    @staticmethod
    def load_config(config_path: str) -> dict:
        """加载配置文件"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.error(f"配置文件不存在: {config_path}")
        except json.JSONDecodeError as e:
            logger.error(f"配置文件格式错误: {e}")
        return {}        

    def decode_ffsid(self, ffs_id: str) -> dict:
        """解码文件上传的ffsid"""

        # 判断输入参数是否为空
        if not ffs_id:
            logger.error(f"输入参数ffs_id为空")
            return {}

        url = f"{self.base_url}/test/test_decode"
        
        payload = {"idStr": ffs_id}

        try:
          response = self.session.get(url= url, params= payload)
          response.raise_for_status()

          # 输出响应日志
          logger.info(f"这个是响应内容{response.text}")

          decode_ffsId = response.text

          if decode_ffsId:
              logger.info(f"这个是解码后的数据{decode_ffsId}")
              return {
                  "ffsKey": decode_ffsId
              }

          else:
              logger.info(f"解码失败")
              return

        except requests.RequestException as e:
          logger.error(f"解码失败，这个是详细信息：{e}")
          return

if __name__ == "__main__":
    
    env = "prod"

    user_name = "chenjialing"
    session_manager = SessionManager(env= env)
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
      logger.info("获取 SESSION_ID 失败，无法继续上传。")
    session_manager.session.cookies.set("SESSION_ID", session_id)# 设置 Cookie


    idStr = "zEQmqSPbRnHu"
    decode_clent = DecodeFfsID(env = "prod", session= session_manager.session)
    ffskey = decode_clent.decode_ffsid(ffs_id= idStr)
    print(ffskey)