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
from knowledge_test.interfaces.get_upload_content.get_cut_knowledge_detail import KnowledgeListDetailBaseClient
from knowledge_test.interfaces.get_upload_content.get_knowledge_list import KnowledgeListBaseClient
logger = Logger.get_logger("KnowledgeBaseClient")
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

import os
import json
import openpyxl
from openpyxl.utils import get_column_letter

def save_to_excel(knowledge_id: int, file_name: str, content: list, output_dir: str = "data/output/knowledge_cut"):
    """
    将 knowledge_id, file_name, content 写入 Excel 文件
    :param knowledge_id: 知识库 ID
    :param file_name: 文件名
    :param content: 知识库内容（list[dict]）
    :param output_dir: 输出目录
    """

    # 1. 确保输出目录存在
    os.makedirs(output_dir, exist_ok=True)

    # 2. 构造文件名
    safe_file_name = "".join(c if c.isalnum() else "_" for c in file_name)  # 防止非法字符
    excel_file = os.path.join(output_dir, f"{knowledge_id}_{safe_file_name}.xlsx")

    # 3. 创建 Excel 工作簿
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "KnowledgeContent"

    # 4. 写表头
    headers = ["knowledge_id", "file_name", "content_json"]
    ws.append(headers)

    # 5. 写入每条 content 数据
    for item in content:
        ws.append([knowledge_id, file_name, json.dumps(item, ensure_ascii=False)])

    # 6. 自动调整列宽
    for col_num, col_title in enumerate(headers, 1):
        max_length = max(len(str(cell.value)) for cell in ws[get_column_letter(col_num)])
        ws.column_dimensions[get_column_letter(col_num)].width = min(max_length + 2, 80)

    # 7. 保存文件
    wb.save(excel_file)
    print(f"已保存: {excel_file}")


if __name__ == "__main__":
    KB_ID = 1704
    ENV = "prod"
    USER_NAME = "zhuli1001"

    # 登录获取 Session
    session_manager = SessionManager(env=ENV)
    session_id = session_manager.get_session_id(USER_NAME)

    if not session_id:
        logger.error("获取 SESSION_ID 失败，无法继续")

    session_manager.session.cookies.set("SESSION_ID", session_id)  # 设置 Cookie

    # 初始化列表接口数据
    client = KnowledgeListBaseClient(env=ENV, session=session_manager.session)
    # 获取响应数据
    knowledge_list_json = client.get_knowledge_list(KB_ID = KB_ID, page_no= 1, page_size= 500)
    # 获取详细列表数据
    knowledge_list = KnowledgeListBaseClient.get_completed_items(knowledge_list_json) # 获取指定列表数据
    logger.info(f"知识库列表数据{knowledge_list}")

    #遍历列表中的id
    for dict_knowledge in knowledge_list:
        logger.info(f"正在处理第{dict_knowledge}知识库列表数据")
        knowledge_id = dict_knowledge['id']
        file_name = dict_knowledge['name']

        knowledge_detail_client = KnowledgeListDetailBaseClient(env= ENV, session= session_manager.session)
        result = knowledge_detail_client.get_slice_list(knowledge_id= knowledge_id, page_no= 1, page_size= 500)
        content = KnowledgeListDetailBaseClient.get_completed_items(result)
        logger.info(f"总共筛选到 {len(content)} 条处理完成的数据")
        print(json.dumps(content, indent=2, ensure_ascii=False))
        # 保存到 Excel
        save_to_excel(knowledge_id, file_name, content)
