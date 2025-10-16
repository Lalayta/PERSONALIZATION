import os
import sys
import json
import requests
import mimetypes
import pandas as pd
from pathlib import Path
from urllib3.exceptions import InsecureRequestWarning
from dotenv import load_dotenv
load_dotenv() # 加载.env文件
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)
from knowledge_test.utils.logger import Logger
from knowledge_test.interfaces.get_session import SessionManager

logger = Logger.get_logger('FileUploadClient')

# 禁用 SSL 证书验证警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

class FileUploadClient:
    def __init__(self, env= "prod", config_path= None, session= None):
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__),"../../"))
        if config_path is None:
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        # 加载整个config文件
        all_config = self.load_config(config_path)

        if env not in all_config:
            logger.error(f"{env}配置文件不合法")

        self.config = all_config[env]
        self.session = session or requests.Session() # 调用时传了session，就用它，否则就新建一个默认的requests.Session
        self.session.headers.update(self.config.get("headers",{}))
        self.session.proxies.update(self.config.get("proxies",{}))
        self.base_url = self.config.get("base_url","https://aipublic.vemic.com")
        logger.info(f"这个是FileUploadClient请求的相关内容，请求头：{self.session.headers},请求代理：{self.session.proxies}")

    @staticmethod
    def load_config(config_path) -> dict:
        try:
            with open(config_path, 'r', encoding= 'utf-8') as f:
              return json.load(f)
        except FileNotFoundError:
            logger.error(f"配置文件不存在：{config_path}")
            return
        except json.JSONDecodeError as e:
            logger.error(f"配置文件格式错误：{e}")
            return
        
    def check_structured_document(self, file_path: str) -> str:
        """判断Excel文件是否符合QA格式"""
        try:
          df = pd.read_excel(file_path, nrows = 1)    
          structured_excel = [
                  '标准问题', '一级分类', '二级分类', '三级分类', 
                  '答案', '相似问题1', '相似问题2', '相似问题3', '相似问题4'
                ]
          if list(df.columns[:len(structured_excel)]) == structured_excel:
              return "qa"
          else:
              return "knowledge"
        
        except Exception as e:
            logger.info(f"读取excel文件，页头内容非结构化页头：{e}")
            return "knowledge"


    def upload_file(self, file_path: str, biz_type: str = "6") -> dict:
        """上传文件并返回相关信息"""
        upload_url = f"{self.base_url}/file/upload"
        payload = {'bizType': biz_type}

        if not os.path.exists(file_path):
            logger.info(f"文件不存在：{file_path}")
            return
        
        logger.info(f"这个是上传的文件路径{file_path}")

        file_base_name = os.path.basename(file_path)
        name = os.path.splitext(file_base_name)[0]

        logger.info(f"这个是文件名称{file_base_name}")

        mime_type, _ = mimetypes.guess_type(file_path)
        mime_type = mime_type or "application/octet-stream"

        try:
            with open(file_path, 'rb') as file:
                files = {'file': (file_base_name, file, mime_type)}
                response = self.session.post(upload_url, data= payload, files= files, verify= False)
                logger.info(f"这个是文件上传接口的返回结果：{response.text}")

                response.raise_for_status()

                response_data = response.json()
                ffsId = response_data.get("data",{}).get("ffsId", "")
                file_name = response_data.get("data",{}).get("fileName", "")
                storageForm = response_data.get("data",{}).get("fileExtension", "")
                file_size = response_data.get("data",{}).get("fileSize", "")
            
                return {
                    "ffsId": ffsId,
                    "file_name": file_name,
                    "name": os.path.splitext(file_name)[0],
                    "fileExtension": storageForm,
                    "fileSize":file_size
                }
        except requests.RequestException as e:
            logger.info(f"文件上传失败{e}")
            return

if __name__ == "__main__":
    env = "formal"
    user_name = "zhuli1001"
    file_path = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\input\url\url_long.pdf"

    # 获取登录会话
    session_manager = SessionManager(env= env)
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
        logger.info("[错误] 获取 SESSION_ID 失败，无法继续上传。")

    # 设置 Cookie
    session_manager.session.cookies.set("SESSION_ID", session_id)

    # 使用已认证的 session 初始化上传客户端
    uploade = FileUploadClient(env= env, session=session_manager.session)

    # 执行上传并获取结果
    result = uploade.upload_file(file_path= file_path)
    logger.info(f"[上传结果]: {result}")
