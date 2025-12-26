
import csv
import os
import json
import time
import logging
import requests
from urllib3.exceptions import InsecureRequestWarning
from glob import glob
from ..get_session import SessionManager
from .knowledge_clear_client import KnowledgeclearClient
import chardet
import pandas as pd

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)
"""


【脚本作用】
-------------------------------------------------
本脚本用于对chat接口进行【批量测试 + 多轮对话控制】。

核心功能：
1. 从指定目录中批量读取 CSV / Excel 测试文件
2. 逐行读取 question 字段作为用户问题
3. 支持通过 times 字段控制“是否开启新一轮对话”
4. 根据对话轮次自动清空知识库上下文（调用clear接口）
5. 调用知识库 Chat 接口获取模型回答
6. 将结果原地写回文件，便于人工评测与回归对比

【与单问单答脚本的主要区别】
-------------------------------------------------
- 本脚本支持“多轮对话评测”
- 是否清空上下文由每一行的 times 字段控制：
    - times == 0 ：表示新一轮对话，先清空知识库
    - times != 0 ：表示同一对话的后续轮次，保留上下文

【输入文件要求】
-------------------------------------------------
CSV / Excel 中至少包含以下字段：
- question : 用户提问内容（必填）
- times    : 对话轮次标识（必填，用于控制是否清空上下文）

【输出结果（自动新增列）】
-------------------------------------------------
- 生成答案
- 召回内容
- 响应时间
- 接口JSON

【注意事项】
-------------------------------------------------
- 脚本会覆盖写回原文件，运行前请做好备份
- times 字段建议使用数字（0 / 1 / 2 ...）
"""



# -------------------- 原始类（未简化） --------------------
class KnowledgeChatClient:
    def __init__(self, env="P1", config_path=None, session=None):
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
             model: int = 3, recall_count: int = 5, conversation_id: str = None) -> dict:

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

        try:
            start_time = time.perf_counter()
            response = self.session.post(chat_url, json=params, headers=headers, verify=False, timeout=120)
            elapsed = time.perf_counter() - start_time
            response.raise_for_status()
            result = response.json()
            result["response_time"] = round(elapsed, 5)

            if result.get("success"):
                logging.info(f"[成功] {result.get('data', {}).get('result', '')}")
                return result
            else:
                logging.info(f"[API错误] {result.get('message', 'Unknown API error')}")
                return result

        except requests.RequestException as e:
            logging.info(f"[请求错误] {str(e)}")
            return {}
        except json.JSONDecodeError:
            logging.info(f"[响应错误] 无效的JSON响应: {response.text[:200]}")
            return {}


# -------------------- 自动识别编码 --------------------
def detect_encoding(path):
    with open(path, "rb") as f:
        raw = f.read(4096)
        return chardet.detect(raw).get("encoding", "utf-8")


# -------------------- 加载输入文件 --------------------
def read_csv_file(path):
    try:
        enc = detect_encoding(path)
        with open(path, "r", encoding=enc, errors="ignore") as f:
            return list(csv.DictReader(f))
    except Exception as e:
        logging.error(f"[CSV读取失败] {path} : {e}")
        return []
def read_excel_file(path):
    try:
        df = pd.read_excel(path, sheet_name=0, dtype=str)
        df = df.fillna("")   # 防止 NaN
        return df.to_dict(orient="records")
    except Exception as e:
        logging.error(f"[Excel读取失败] {path} : {e}")
        return []
def load_input_file(path):
    lower = path.lower()
    if lower.endswith(".csv"):
        return read_csv_file(path)
    elif lower.endswith(".xlsx") or lower.endswith(".xls"):
        return read_excel_file(path)
    else:
        logging.error(f"[不支持的文件格式] {path}")
        return []



# -------------------- 处理单个 CSV 文件 --------------------
def process_one_csv(input_path, client, clear_client, kb_id, PROMPT):
    logging.info(f"\n=== 处理文件：{input_path} ===")
    rows = load_input_file(input_path)
    if not rows:
        logging.info(f"[跳过] 文件无内容: {input_path}")
        return
    # ⭕ 新增：处理文件前先清空知识
    logging.info(f"[CLEAN] 更换测试文件，调用chat")
    clear_client.clear_knowledge(kb_id)
    # 增加三个字段：answer、recall、response_time、json
    new_fields = ["生成答案", "召回内容", "响应时间", "接口JSON"]
    fieldnames = list(rows[0].keys())
    for nf in new_fields:
        if nf not in fieldnames:
            fieldnames.append(nf)

    # 遍历每一行
    for i, row in enumerate(rows, 1):
        query = row.get("question", "").strip()
        def is_zero(value):
            try:
                return float(str(value).strip()) == 0.0
            except:
                return False

        dialogue_tag = row.get("times", "").strip()
        if not query:
            continue

        if is_zero(dialogue_tag):
            logging.info(f"[CLEAN] 开始新对话，调用clear")
            clear_client.clear_knowledge(kb_id)
        logging.info(f"[{i}] 处理 query: {query}")

        # 调接口
        res = client.chat(
            query=query,
            prompt=PROMPT,
            knowledge_base_id=kb_id
        )

        # 写入结果
        data_field = res.get("data", {})
        row["生成答案"] = data_field.get("result", "")
        row["召回内容"] = json.dumps(data_field.get("refer", ""), ensure_ascii=False)
        row["响应时间"] = res.get("response_time", "")
        row["接口JSON"] = json.dumps(res, ensure_ascii=False)

    # 覆盖写回文件
    with open(input_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    logging.info(f"[完成] 已写回文件：{input_path}")


# -------------------- 主程序：批量处理 CSV --------------------
if __name__ == "__main__":
    input_dir = r"C:\Users\chenjialing\Desktop\RAG知识库\多轮QA测试数据\测试QA对\回归125\多轮QA" #输入文件
    # 匹配 CSV/XLS/XLSX
    all_files = []
    for ext in ["*.csv", "*.xlsx", "*.xls"]:
        pattern = os.path.join(input_dir, ext)
        all_files.extend(glob(pattern))

    sm = SessionManager(env="P1")
    sid = sm.get_session_id("chenjialing")
    sm.session.cookies.set("SESSION_ID", sid)

    client = KnowledgeChatClient(env="P1", session=sm.session)
    clear_client = KnowledgeclearClient(env="P1", session=sm.session)
    kb_id = 62304

    PROMPT = f"""
        '''
        请按照下面的步骤顺序，一步一步来给出的答案
        1.信息抽取（内部）
            抽取问题中的：实体（人、组织、地点、术语等）、时间范围、欲求（意图：事实查询/比较/建议/生成/证明等）、约束（语言、格式、长度、引用需求）和任何隐含假设。
            将歧义点标记，但不要立即向用户提问；在多数情况下先做合理假设并在最终答案中列出这些假设（见下）。
            知识检索与选择（内部）
            在可用知识库/网络上检索候选证据（若问题时效性或细节敏感，必须实时检索）
            保留并排序最相关的5条“承重”证据（即支持关键断言的证据），记录每条证据的来源与发布日期。
        2.实体/概念一致性检验（内部）
            检查步骤1抽取的实体是否在步骤2选中的知识片段中出现（逐字比对与语义比对）。
            若字面不一致但语义一致，标注为“语义一致”；若不一致，标注为“不一致并说明差异的具体点（例如：命名差、范围差、时间点差）”。
        3.答案合成（内部）
            如果实体概念不一致：在最终输出中明确说明不能基于现有知识可靠回答，并列出需要的澄清或正确实体形式。
            如果实体概念一致或语义可对齐：基于所选证据综合回答，优先用高质量来源，必要时并列不同观点与不确定性。
            对所有重要事实性断言，附上对应的证据引用。
            对时间敏感或易变信息，加入“信息检索时间戳”（例如：信息检索到的最新日期）。
            对数值/算术推理：在内部逐位计算并在输出中展示完整计算步骤与结果（外显计算，但不展示内部链式思考）。
            对于“陷阱式/谜题式/措辞微妙”的问题，严格遵循题面字面描述，并在答案中解释为何这样理解（必要时指出常见的变体与区别）。
        步骤1-3是你的思考过程，不需要输出到回答中,你只需要输出步骤4中答案总结后面的内容
      
        用户问题: {{query}}
        你的回答:'''
    """

    for csv_file in all_files:
        process_one_csv(csv_file, client, clear_client, kb_id, PROMPT)

