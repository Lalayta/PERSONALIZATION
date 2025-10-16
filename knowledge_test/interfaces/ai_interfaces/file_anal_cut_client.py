import os
import sys
import json
import requests
from pathlib import Path
from urllib3.exceptions import InsecureRequestWarning
from dotenv import load_dotenv
# 加载环境变量
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)
from knowledge_test.utils.logger import Logger
from knowledge_test.interfaces.get_session import SessionManager
from knowledge_test.interfaces.file_upload_client import FileUploadClient
from knowledge_test.interfaces.ai_interfaces.decode_ffsId import DecodeFfsID

# 初始化日志
logger = Logger.get_logger("FileAnalysisAndCut")

# 禁用 SSL 证书验证警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)


class FileAnalysisAndCut:
    """知识库文件上传客户端，对接 /aim_knowledge_server/upload 接口"""

    def __init__(self, env="prod", config_path=None, session=None):
        self.env = env
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
        if config_path is None:
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        # 加载配置
        all_config = self.load_config(config_path)
        if self.env not in all_config:
            raise ValueError(f"{self.env} 配置不合法, 可用环境: {list(all_config.keys())}")

        self.config = all_config[self.env]
        self.session = session or requests.Session()

        if self.env in ("test","prod"):
            service_code = "aim_knowledge_server-pre"
        elif self.env == "formal":
            service_code = "aim_knowledge_server"

        # 默认请求头
        default_headers = {
            "Content-Type": "application/json",
            "Open-ID": "jHnWgXo1Q3QvtMaequ",            # 可以替换为真实值或从 config.json 读取
            "Developer-Secret": "i2osUJvk",  # 同上
            "Service-Code": service_code
        }
        merged_headers = {**default_headers, **self.config.get("headers",{})}
        self.session.headers.update(merged_headers)
        self.session.proxies = {}
        # 文件解析服务的网关地址可能和上传的不一样
        self.base_url = self.config.get("analysis_base_url", "http://fosp-gateway.vemic.com")

        logger.info(f"文件解析和切片接口初始化完成 headers={self.session.headers}, proxies={self.session.proxies}")

    @staticmethod
    def load_config(config_path: str) -> dict:
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            logger.error(f"配置文件不存在: {config_path}")
        except json.JSONDecodeError as e:
            logger.error(f"配置文件格式错误: {e}")
        return {}

    def upload(self, uuid: str, file_type: str, file_name: str, ffs_key: str,
               file_label: str = "generic", storage_form: str = "knowledge",
               mode: str = "1", test: bool = True, max_slicelen: int = 3867) -> dict:
        """上传文件到知识库"""

        if self.env in ("test","prod"):
            url = f"{self.base_url}/aim_knowledge_server-pre/upload"
            test = True
        elif self.env == "formal":
            url = f"{self.base_url}/aim_knowledge_server/upload"
            test = False

        payload = {
            "uuid": uuid,
            "fileType": file_type,
            "fileName": file_name,
            "ffsKey": ffs_key,
            "fileLabel": file_label,
            "storageForm": storage_form,
            "mode": mode,
            "test": test,
            "maxSlicelen": max_slicelen
        }

        logger.info(f"这个是文件切片和解析的接口请求内容：{payload}")

        try:
            response = self.session.post(url, json= payload, verify=False)
            response.raise_for_status()
            logger.info(f"上传成功, status={response.status_code}")
            logger.debug(f"文件解析和切片的响应内容: {response.text}")
            format_result = response.json()
            task_id = format_result["data"]["task_id"]
            return {"task_id":task_id}
        except requests.RequestException as e:
            logger.error(f"上传失败: {e}")
            return {"error": str(e)}


# ========== 使用示例 ==========
if __name__ == "__main__":
    
    env = "prod"
    user_name = "zhuli1001"
    file_path = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\input\表格\多主题表格数据_20250626_140918.xlsx"

    # 1、登陆获取session_id
    session_manager = SessionManager(env= env)
    session_id = session_manager.get_session_id(user_name)
    # 1.1 判断session_id是否为空
    if not session_id:
      logger.info("获取 SESSION_ID 失败，无法继续上传。")
    session_manager.session.cookies.set("SESSION_ID", session_id)# 设置 Cookie

    # 2、文件上传获取
    upload_client = FileUploadClient(env= env, session= session_manager.session)
    client_result = upload_client.upload_file(file_path= file_path)

    # 3、获取ffs_id并且解析
    ffsID = client_result["ffsId"]
    logger.info(f"这个是文件上传的加密id{ffsID}")
    decode_ffsId_client = DecodeFfsID(env= env, session= session_manager.session)
    ffs_id = decode_ffsId_client.decode_ffsid(ffsID) # 解析后的密码

    # 4、文件切片解析
    fileType = client_result["fileExtension"]
    fileName = client_result["name"]
    ffsKey = ffs_id["ffsKey"]

    client = FileAnalysisAndCut(env= env, session= session_manager.session)
    result = client.upload(
        uuid= "359cd891-f04b-465c-ab58-8f97de8cb5fd",
        file_type= fileType,
        file_name= fileName,
        ffs_key= ffsKey
    )
    print("解析和切片的结果为:", result)
