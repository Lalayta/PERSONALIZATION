import os
import sys
import json
import time
import requests
from pathlib import Path
from typing import List
from urllib3.exceptions import InsecureRequestWarning
from dotenv import load_dotenv
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)
from knowledge_test.utils.logger import Logger
from knowledge_test.interfaces.ai_interfaces.decode_ffsId import DecodeFfsID
from knowledge_test.interfaces.get_session import SessionManager
from knowledge_test.interfaces.ai_interfaces.file_anal_cut_client import FileAnalysisAndCut
from knowledge_test.interfaces.file_upload_client import FileUploadClient

logger = Logger.get_logger("TaskResultClient")

# 禁止日志冒泡到 root，避免重复打印
logger.propagate = False

# 禁用 SSL 警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)


class TaskResultClient:
    """获取任务结果并轮询状态的客户端"""

    def __init__(self, env= "prod", config_path= None, session= None):
        self.env = env
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
        if config_path is None:
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        # 加载配置
        all_config = self.load_config(config_path)
        if env not in all_config:
            raise ValueError(f"{env} 配置不合法, 可用环境: {list(all_config.keys())}")

        self.config = all_config[env]
        self.session = session or requests.Session()

        if self.env in ("test", "prod"):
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

    def get_task_result(self, task_id: str) -> dict:
        """
        获取指定任务的结果
        """

        if self.env in ("test", "prod"):
            url = f"{self.base_url}/aim_knowledge_server-pre/task_result/{task_id}"
        elif self.env == "formal":
            url = f"{self.base_url}/aim_knowledge_server/task_result/{task_id}"          
        logger.info(f"请求任务结果接口: {url}")

        try:
            response = self.session.get(url, verify=False, timeout=30)
            response.raise_for_status()  # HTTP 错误抛出异常
            res_data = response.json()

            # 统一解析
            status = res_data.get("status", "")
            success_flag = res_data.get("success", 0)
            code = res_data.get("code", -1)
            msg = res_data.get("msg", "")
            data = res_data.get("data", {})

            # 记录日志
            if success_flag == 1 or status == "success":
                logger.info(f"任务 {task_id} 成功完成")
            else:
                logger.warning(f"任务 {task_id} 执行失败: code={code}, msg={msg}, data={data}")

            # 返回统一格式
            return {
                "task_id": data.get("task_id", task_id),
                "status": status,
                "success": bool(success_flag),
                "code": code,
                "msg": msg,
                "data": data
            }

        except requests.RequestException as e:
            logger.error(f"获取任务结果失败: {e}")
            return {
                "task_id": task_id,
                "status": "error",
                "success": False,
                "msg": str(e),
                "data": {}
            }
        
def get_file_paths(file_fold_path: str, extensions: List[str] = None) -> List[str]:

    """
    根据输入路径获取文件列表：
    - 如果是文件，直接返回 [文件路径]
    - 如果是目录，返回目录下所有文件的路径（支持扩展名过滤）

    :param file_fold_path: 文件或目录路径
    :param extensions: 可选，指定文件扩展名过滤，例如 ['.pdf', '.docx']
    :return: 文件路径列表
    """
    p = Path(file_fold_path)
    if not p.exists():
        raise FileNotFoundError(f"路径不存在: {file_fold_path}")

    result_files = []

    if p.is_file():
        # 如果传入的是文件
        if extensions:
            if p.suffix.lower() in extensions:
                result_files.append(str(p.resolve()))
        else:
            result_files.append(str(p.resolve()))

    elif p.is_dir():
        # 如果传入的是目录
        for file in p.rglob("*"):  # rglob 支持递归遍历
            if file.is_file():
                if extensions:
                    if file.suffix.lower() in extensions:
                        result_files.append(str(file.resolve()))
                else:
                    result_files.append(str(file.resolve()))

    return result_files

# ========== 使用示例 ==========
if __name__ == "__main__":
  
    env = "formal"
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

    # 5.获取参数名称
    task_id = result['task_id']
    task_client = TaskResultClient(env= env, session= session_manager.session)

    max_retries = 200
    retries = 0
    polling_interval = 0.5
    task_result = ""

    while(retries <= max_retries):
        task_result = task_client.get_task_result(task_id= task_id)
        logger.info(f"这个是第{retries+1}次轮询！，返回内容为{task_result}")
        if task_result["status"] == "processing":
            retries += 1
            time.sleep(polling_interval)
            continue
        
        else:
            logger.info(f"轮询结束！")
            break
