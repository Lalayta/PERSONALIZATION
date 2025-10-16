import os
import sys
import time
import requests
from dotenv import load_dotenv
load_dotenv()# 加载 .env文件
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0,python_path)

from knowledge_test.utils.logger import Logger
from knowledge_test.interfaces.file_upload_client import FileUploadClient
from knowledge_test.interfaces.get_session import SessionManager
from knowledge_test.utils.get_filepath_list import FilePathUtil
from knowledge_test.interfaces.server_interfaces.knowledge_cut_client import KnowledgeCutClient
from urllib3.exceptions import InsecureRequestWarning

logger = Logger.get_logger('test_upload_local')
# 禁止日志冒泡到 root，避免重复打印
logger.propagate = False

# 禁用 SSL 警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

if __name__ == "__main__":
    
    # 全局变量
    ENV = "formal"
    USER_NAME = "zhuli1001"
    KB_ID = 121884
    FOLDER_FILE_PATH = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\source-input\download_20251010_163742"
    SESSION_MAX_RETRIES = 10 # 重试次数
    SESSION_RETRY_INTERVAL = "2" # 每次重试间隔时间

    # 获取文件路径
    try:
        file_list = FilePathUtil.get_file_paths(file_fold_path= FOLDER_FILE_PATH, extensions= [".doc", ".docx", ".pdf", ".txt", ".xlsx", ".xls", ".csv"])
    except Exception as e:
        logger.error(f"处理文件目录时出错：{e}")
    

    # 遍历文件路径并且串行调用上传接口
    for idx, f in enumerate(file_list, start= 1):

        # 初始化session并增加重试次数
        session_manager = SessionManager(env= ENV)

        session_id = None

        for attempt in range(1, SESSION_MAX_RETRIES+1):
            session_id = session_manager.get_session_id(USER_NAME)

            if session_id:
                logger.info(f"第{attempt} 次尝试成功获取Session_id:{session_id}")
                break
            
            else:
                logger.warning(f"第{attempt}次尝试获取session_id失败，将在{SESSION_RETRY_INTERVAL}s后重试")
                time.sleep(SESSION_RETRY_INTERVAL)

        if not session_id:
            logger.info("获取 SESSION_ID 失败，无法继续上传。")
        else:
            session_manager.session.cookies.set("SESSION_ID", session_id)# 设置 Cookie

        logger.info(f"正在处理第{idx}/{len(file_list)} 个文件：{f}")

        # 初始化文件上传客户端
        file_upload_clent = FileUploadClient(env= ENV, session= session_manager.session)
        file_upload_result = file_upload_clent.upload_file(file_path= f)
        logger.info(f"文件上传结果：{file_upload_result}")

        if not file_upload_result or not file_upload_result.get("ffsId"):
            logger.info(f"错误，试穿失败，中止切割流程")
            break

        # 获取文件上传结果
        knowledge_cut_client = KnowledgeCutClient(env= ENV, session= session_manager.session)
        cut_client_result = knowledge_cut_client.knowledge_cut(upload_result= file_upload_result, knowledge_base_id= KB_ID)

        if not cut_client_result or not cut_client_result.get("success"):
            logger.info(f"文件切片失败")