import csv
import os
import json
import time
import logging
import requests
import chardet
import uuid
import pandas as pd
import shutil
from urllib3.exceptions import InsecureRequestWarning
from ..get_session import SessionManager

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)


class KnowledgeChatClient:
    def __init__(self, env="prod", config_path=None, session=None):
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
        if config_path is None:
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        all_config = self.load_config(config_path)
        if env not in all_config:
            raise ValueError(f"[错误] 配置文件中不存在环境标识 '{env}'")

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
            logging.info(f"[错误] 加载配置失败: {e}")
            return {}

    def chat(self, query: str, prompt: str, knowledge_base_id: int,
             model: int = 1, recall_count: int = 5, conversation_id: str = None) -> dict:
        """调用知识问答接口，带响应时间保护"""
        chat_url = f"{self.base_url}/knowledge-base/chat"
        params = {
            "query": query,
            "prompt": prompt,
            "model": model,
            "recallCount": recall_count,
            "knowledgeBaseId": knowledge_base_id
        }
        if conversation_id:
            params["conversationId"] = conversation_id

        headers = self.session.headers.copy()
        headers["Content-Type"] = "application/json"

        start_time = time.time()
        try:
            response = self.session.post(chat_url, json=params, headers=headers, verify=False, timeout=120)
            elapsed = round(time.time() - start_time, 3)
            response.raise_for_status()
            result = response.json()
            result["_response_time"] = elapsed
            return result
        except requests.RequestException as e:
            elapsed = round(time.time() - start_time, 3)
            logging.info(f"[请求错误] {str(e)} (耗时 {elapsed}s)")
            return {"_response_time": elapsed, "data": {}}
        except json.JSONDecodeError:
            elapsed = round(time.time() - start_time, 3)
            logging.info(f"[响应错误] 无效的JSON响应 (耗时 {elapsed}s)")
            return {"_response_time": elapsed, "data": {}}


def detect_encoding(file_path):
    """检测文件编码"""
    try:
        with open(file_path, "rb") as f:
            raw = f.read(4096)
        detected = chardet.detect(raw)
        encoding = detected.get("encoding", "gbk")
        confidence = detected.get("confidence", 0)
        logging.info(f"[检测编码] {os.path.basename(file_path)} -> {encoding} (置信度 {confidence:.2f})")

        return encoding
    except Exception as e:
        logging.warning(f"[警告] 无法检测编码，默认使用utf-8: {e}")
        return "utf-8"


def safe_write_csv(df, input_file, src_encoding):
    """安全写出UTF-8版本"""
    base, ext = os.path.splitext(input_file)
    utf8_file = base + "_utf8" + ext
    try:
        df.to_csv(utf8_file, index=False, encoding="utf-8-sig")
        logging.info(f"[保存成功] 已生成 UTF-8 编码文件: {utf8_file}（原编码: {src_encoding}）")
        return utf8_file
    except Exception as e:
        logging.error(f"[错误] 写入UTF-8文件失败: {e}")
        return None


def process_csv_file(client, input_file, kb_id, debug=False, backup=True):
    """处理单个CSV文件"""
    encoding = detect_encoding(input_file)

    try:
        df = pd.read_csv(input_file, encoding=encoding, dtype=str)
    except Exception as e:
        logging.warning(f"[跳过] 无法读取文件 {input_file}: {e}")
        return None

    expected_cols = { "question", "standard_answer","f-question","source_file"}
    if not expected_cols.issubset(set(df.columns)):
        logging.warning(f"[跳过] 缺少必要列: {input_file}")
        return None

    # 备份
    if backup:
        backup_path = input_file + ".bak"
        shutil.copy2(input_file, backup_path)
        logging.info(f"[备份] 已保存原文件副本: {backup_path}")

    # 添加结果列
    for col in ["answer_text", "recall_text", "response_time"]:
        if col not in df.columns:
            df[col] = ""

    PROMPT = (
        '''
        请严格按照以下步骤思考，但**只输出最终答案**，不要输出步骤1-3的内容或你的思考过程：

        1. 信息抽取：从用户问题中提取出实体和意图。
        2. 知识选择：从提供的参考知识信息中找到与用户问题最相关的一个或多个知识片段。
        3. 实体验证：确认步骤1提取的实体是否与步骤2选出的知识片段中的实体一致。如果不一致，仅返回“否”，并简述原因；如果一致，返回“是”。
        4. 答案生成：  
        - 如果步骤3实体验证为“否”，请直接告诉用户无法回答该问题。  
        - 如果步骤3为“是”，请结合步骤2选出的知识片段和步骤1提取的实体与意图，生成完整、准确、简明的回答。  
        - 如果使用了多个知识片段，请综合信息，不重复内容。

        参考知识信息如下：{knowledge_str}
        用户问题: {query}
        你的回答:'''
        )


    conv_id = "conv-" + uuid.uuid4().hex
    all_times = []

    subset_df = df.head(5) if debug else df

    for i, row in subset_df.iterrows():
        query = str(row["f-question"]).strip()
        if not query:
            continue

        logging.info(f"[{os.path.basename(input_file)} 第{i+1}条] 提问: {query}")
        res = client.chat(query=query, prompt=PROMPT, knowledge_base_id=kb_id, conversation_id=conv_id)
        data_field = res.get("data", {})

        df.at[i, "answer_text"] = data_field.get("result", "")
        df.at[i, "recall_text"] = json.dumps(data_field.get("refer", ""), ensure_ascii=False)
        df.at[i, "response_time"] = res.get("_response_time", "")

        if "_response_time" in res:
            all_times.append(res["_response_time"])

    # 写出文件
    safe_write_csv(df, input_file, encoding)

    if all_times:
        avg_time = round(sum(all_times) / len(all_times), 3)
        logging.info(f"[完成] 文件 {os.path.basename(input_file)} 平均响应时间: {avg_time}s")
        return avg_time
    return None


def batch_process_folder(folder_path, kb_id, debug=False):
    """批量或调试模式处理"""
    sm = SessionManager(env="prod")
    sid = sm.get_session_id("chenjialing")
    sm.session.cookies.set("SESSION_ID", sid)
    client = KnowledgeChatClient(env="prod", session=sm.session)

    csv_files = [os.path.join(folder_path, f) for f in os.listdir(folder_path) if f.endswith(".csv")]
    if not csv_files:
        logging.warning(f"[警告] 文件夹中未检测到 CSV 文件: {folder_path}")
        return

    logging.info(f"[任务开始] 共检测到 {len(csv_files)} 个CSV文件")

    summary = []
    target_files = csv_files[:1] if debug else csv_files

    for fpath in target_files:
        avg_time = process_csv_file(client, fpath, kb_id, debug=debug)
        summary.append({
            "file_name": os.path.basename(fpath),
            "avg_response_time(s)": avg_time if avg_time else "无数据"
        })

    summary_path = os.path.join(folder_path, "response_summary.xlsx")
    pd.DataFrame(summary).to_excel(summary_path, index=False)
    logging.info(f"\n✅ 全部任务完成，结果已保存至: {summary_path}")


if __name__ == "__main__":
    folder = r"C:\Users\chenjialing\Desktop\en-QA\fqa"
    kb_id = 62274
    debug_flag = False  # True = 仅处理1个文件前5条；False = 全量批处理
    batch_process_folder(folder, kb_id, debug=debug_flag)
