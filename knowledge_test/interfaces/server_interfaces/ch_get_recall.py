import os
import json
import logging
import requests
import pandas as pd
from datetime import datetime
from ..get_session import SessionManager
from urllib3.exceptions import InsecureRequestWarning

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

#中文测试数据获取调用search接口
class KnowledgeSearchClient:
    def __init__(self, env: str = "prod", config_path: str = None, session=None):
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
        if config_path is None:
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        all_config = self.load_config(config_path)
        if env not in all_config:
            raise ValueError(f"[错误] 配置文件中不存在环境标识 '{env}'，请检查 config 文件")

        self.config = all_config[env]
        self.session = session or requests.Session()
        self.session.headers.update(self.config.get("headers", {}))
        self.session.proxies.update(self.config.get("proxies", {}))
        self.base_url = self.config.get("base_url", "https://aipublic.vemic.com")

    @staticmethod
    def load_config(config_path: str) -> dict:
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logging.info(f"[错误] 加载配置文件失败: {e}")
            return {}

    def search_knowledge(self, query: str, knowledge_base_id: int, recall_count: int = 1,
                         page_no: int = 1, page_size: int = 20) -> dict:
        search_url = f"{self.base_url}/knowledge-base/search"
        params = json.dumps({
            "pageNo": page_no,
            "pageSize": page_size,
            "query": query,
            "recallCount": recall_count,
            "knowledgeBaseId": knowledge_base_id
        })
        request_headers = self.session.headers.copy()
        request_headers["Content-Type"] = "application/json"

        try:
            logging.info(f"Query: {query}")
            import time
            start_time = time.time()
            response = self.session.post(search_url, data=params, headers=request_headers, verify=False)
            elapsed_time = round(time.time() - start_time, 3)
            result = response.json()
            return {"result": result, "elapsed_time": elapsed_time}
        except requests.RequestException as e:
            logging.info(f"[错误] 查询失败: {e}")
            return {"result": {}, "elapsed_time": None}


import json

def process_file_group(df_group, kb_id, search_client, file_name):
    output_rows = []
    df_group["文件名称"] = file_name

    # 输出目录
    out_dir = r"C:\Users\chenjialing\Desktop\ch_QA_recallandanswer\searchtop1"
    os.makedirs(out_dir, exist_ok=True)
    date_str = datetime.now().strftime("%Y%m%d")
    out_file = os.path.join(out_dir, f"{file_name}-searchcount=1.xlsx")

    # Step 1: 检查是否已有文件，若有则加载
    existing_questions = set()
    existing_df = None
    if os.path.exists(out_file):
        try:
            existing_df = pd.read_excel(out_file)
            existing_questions = set(existing_df["问题"].dropna().tolist())
            logging.info(f"[信息] 已找到现有文件 {out_file}，跳过 {len(existing_questions)} 条已完成问题。")
        except Exception as e:
            logging.warning(f"[警告] 读取已有文件失败，将重新生成: {e}")

    # Step 2: 遍历输入问题，只处理未召回的
    for _, row in df_group.iterrows():
        question = row.get("问题", "")
        if not question or question in existing_questions:
            continue  # 跳过已完成的

        response = search_client.search_knowledge(question, knowledge_base_id=kb_id)
        items = response["result"].get("data", {}).get("items", [])
        recall_content = json.dumps(items, ensure_ascii=False)

        output_rows.append({
            "kb_id": kb_id,
            "文件名称": file_name,
            "问题": question,
            "标准答案": row.get("标准答案", ""),
            "召回内容": recall_content,
            "响应时间": response["elapsed_time"]
        })

    # Step 3: 若有新增结果，合并并保存
    if output_rows:
        new_df = pd.DataFrame(output_rows)
        if existing_df is not None:
            merged_df = pd.concat([existing_df, new_df], ignore_index=True)
        else:
            merged_df = new_df
        merged_df.to_excel(out_file, index=False)
        logging.info(f"[完成] 已更新文件: {out_file}（新增 {len(output_rows)} 条）")
    else:
        logging.info(f"[跳过] 文件 {file_name} 所有问题均已召回，无需更新。")




if __name__ == "__main__":
    kb_id = 62304
    user_name = "chenjialing"

    # 获取登录会话
    session_manager = SessionManager(env="prod")
    session_id = session_manager.get_session_id(user_name)
    if not session_id:
        logging.info("[错误] 获取 SESSION_ID 失败，无法继续。")
        exit(1)

    session_manager.session.cookies.set("SESSION_ID", session_id)
    search_client = KnowledgeSearchClient(env="prod", session=session_manager.session)

    # 上传文件，必须包含“文件名称”和“问题”列
    upload_file_path = os.path.join(os.path.dirname(__file__), r"C:\Users\chenjialing\Desktop\ch_QA_recallandanswer\qa_export_20251023_170936.xlsx")
    df = pd.read_excel(upload_file_path)

    if '文件名称' not in df.columns or '问题' not in df.columns:
        logging.info("[错误] 上传文件中必须包含 '文件名称' 和 '问题' 列")
        exit(1)

    # 按“文件名称”列分组，每组生成一个文件
    grouped = df.groupby("文件名称")
    for file_name, df_group in grouped:
        process_file_group(df_group, kb_id, search_client, file_name)
