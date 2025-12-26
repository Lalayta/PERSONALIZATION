import os
import json
import logging
import requests
import pandas as pd
from urllib3.exceptions import InsecureRequestWarning
from ..get_session import SessionManager
import time
logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# 忽略 SSL 警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)


class KnowledgeSearchClient:
    """知识搜索客户端"""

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
        """调用知识搜索接口"""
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
            start_time = time.time()  # ✅ 记录开始时间
            response = self.session.post(search_url, data=params, headers=request_headers, verify=False)
            duration = time.time() - start_time  # ✅ 计算接口耗时
            result = response.json()
            if result.get("success"):
                items = result.get("data", {}).get("items", [])
                if items:
                    logging.info(f"[成功] 查询成功: {query} -> 返回 {len(items)} 条结果")
                else:
                    logging.info(f"[提示] 查询无结果: {query}")
                return {"items": items, "duration": duration}
            else:
                logging.info(f"[失败] 查询失败: {result}")
                return []
        except requests.RequestException as e:
            logging.info(f"[错误] 查询失败: {e}")
            return []


def batch_process_files(input_dir: str, kb_id: int, session_manager: SessionManager):
    """
    批量处理文件：
    - 每个文件中包含 'question' 列
    - 对每个 question 调用 search 接口
    - 将召回结果追加保存到新文件（文件名加后缀 '-searchcount=1'）
    """
    search_client = KnowledgeSearchClient(env="prod", session=session_manager.session)

    for file_name in os.listdir(input_dir):
        if not file_name.lower().endswith(('.csv', '.xls', '.xlsx')):
            continue

        file_path = os.path.join(input_dir, file_name)
        logging.info(f"🔍 正在处理文件: {file_name}")

        try:
            # 读取文件（编码GBK）
            if file_name.lower().endswith('.csv'):
                df = pd.read_csv(file_path,encoding='gbk')
            else:
                df = pd.read_excel(file_path)

            if 'question' not in df.columns:
                logging.warning(f"[跳过] 文件 {file_name} 中未找到 'question' 列。")
                continue

            results = []
            times = []
            for q in df['question']:
                if not isinstance(q, str) or not q.strip():
                    results.append('')
                    times.append(0.0)
                    continue

                result = search_client.search_knowledge(q, knowledge_base_id=kb_id)
                items = result.get("items", [])
                duration = result.get("duration", 0.0)
                times.append(round(duration, 3))
                # ✅ 直接保存完整 items 结果（转为 JSON 字符串）
                if items:
                    results.append(json.dumps(items, ensure_ascii=False))
                else:
                    results.append('')

            df['search_recall'] = results
            df['response_time'] = times

            # 构造新文件名
            base, ext = os.path.splitext(file_name)
            new_file_name = f"{base}-search{ext}"
            new_file_path = os.path.join(input_dir, new_file_name)

            # 保存为新文件（不覆盖原文件）
            if ext.lower() == '.csv':
                try:
                    df.to_csv(new_file_path, index=False, encoding='gbk', errors='ignore')
                except Exception as e:
                    logging.warning(f"[警告] 写入 GBK 文件失败，将使用 UTF-8 编码。错误: {e}")
                    df.to_csv(new_file_path, index=False, encoding='utf-8-sig')
            else:
                df.to_excel(new_file_path, index=False)


            logging.info(f"✅ 文件处理完成: {new_file_name}")

        except Exception as e:
            logging.error(f"[错误] 处理文件 {file_name} 失败: {e}")


if __name__ == "__main__":
    # ========== 参数配置 ==========
    input_dir = r"C:\Users\chenjialing\Desktop\en-QA\input\QA"      # 包含question列的文件目录
    kb_id = 62274                      # 知识库ID
    user_name = "chenjialing"          # 用户名

    # 获取登录会话
    session_manager = SessionManager(env="prod")
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
        logging.info("[错误] 获取 SESSION_ID 失败，无法继续。")
        exit(1)

    session_manager.session.cookies.set("SESSION_ID", session_id)

    # 批量处理
    batch_process_files(input_dir, kb_id, session_manager)
