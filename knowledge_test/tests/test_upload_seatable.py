import os
import sys
import requests
from dotenv import load_dotenv
load_dotenv()# 加载 .env文件
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0,python_path)

from knowledge_test.utils.logger import Logger
from knowledge_test.interfaces.file_upload_client import FileUploadClient
from knowledge_test.interfaces.get_session import SessionManager

logging = Logger.get_logger('test_upload')

def main(config):

    """读取配置相关参数"""
    env = config['env']
    user_name = config['user_name']
    table_name = config['table_name']
    read_seatable_columns = config['read_seatable_columns']
    write_column = config['write_column']
    token = config['token']
    kb_id = config['kb_id']
    file_type = config['type']
    filepath = config['filepath']
    sheet_name = config['sheet_name']
    read_excel_column = config['read_excel_columns']
    output_dir = config['output_dir']

    session = SessionManager(env= env)
    session_id = session.get_session_id(user_name= user_name)

    if not session_id:
        logging.error(f"无法获取Session_id，程序结束")
        return

    # 创建自定义会话
    custom_session = requests.Session()

    # 设置会话Cookie
    custom_session.headers.update({
        "Cookie": f"SESSION_ID={session_id}",
        "User-Agent": "Chrome/139.0.0.0 Safari/537.36"
    })

    # 初始化文件上传客户端
    file_upload_client = FileUploadClient(env= env, session= session_id)
    file_upload_result = file_upload_client.upload_file(file_path= filepath)
    ffs_id = file_upload_result['ffs_id']

    # 初始化文件解析与切片接口
    return

if __name__ == "__main__":
    # 配置相关参数
    config = {
        # 会话配置
        'env': "prod",
        'user_name':"zhuli1001",

        # SeaTable配置
        'table_name': "链接数据",  # 表名（读写同一张表）
        'read_seatable_columns': ['问题', '标准答案'],  # 要读取的列名
        'write_column': '生成内容',  # 写入的列名
        'token': '14ae3c82ec669afd66ab20d343bf2a6ad7815441',  # SeaTable API token        

        # 知识库配置
        'kb_id' : 61584,# 知识库ID
        'type' : "excel",
        'filepath' : r"",
        'sheet_name' : "",
        'read_excel_columns': ["相似文法1"],

        # 输出配置
        'output_dir' : r""
    }

    main(config=config)