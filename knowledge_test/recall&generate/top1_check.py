import json
import datetime
import os
import logging
import sys
import pandas as pd
import chardet
import json
import re
import time
import ast
import logging


 

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ..utils.get_aigc_api import AIGCClient
from knowledge_test.utils.get_results_response import ResponseParser



logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')


def detect_encoding(file_path):
    """检测文件编码"""
    with open(file_path, 'rb') as f:
        raw_data = f.read(4096)
    result = chardet.detect(raw_data)
    result = "gbk"
    return result
    #return result.get("encoding", "gbk")


def process_dataframe(df, aigc_client):
    """
    处理 DataFrame，判断召回内容与问题的匹配关系
    """
    
    system_prompt = """
    你是一个专业的RAG评估助手，负责根据标准答案和用户问题评估召回内容是否正确，输出判断结果，并说明判断原因。

    请严格按照以下步骤执行，不进行任何解释或额外说明：
    **不允许任何过程性解释或思考标签**，**必须只输出一个纯 JSON 对象**，格式与字段必须完全遵循下列说明。

    【输入内容】
    我会提供：
    - 用户问题（question）
    - 标准答案（standard_answer）
    - 召回内容（recall_json），召回片段包含 id、knowledgeName、content 等字段。

    【判断规则】
    召回片段的content若为英文，请先将其翻译成中文再进行判断
    1. 召回片段的 content能直接或间接回答用户问题
    2. 召回片段的 content 包含标准答案中的关键信息或与其语义、意思相似，若content的内容为英文，其翻译的意思需要和标准答案中的关键信息相似
    3. 能从召回片段的 content 中直接或间接推理出标准答案
    满足任意一点即可认为召回内容是正确的
   

    【输出要求】
    请返回一个 JSON 对象，包含以下字段（**严格 JSON，且仅输出 JSON，不要任何多余文本**）：
    {
        relevant：1或0（视为“正确”（Relevant=1），否则为“不正确”（Relevant=0））
        reason：说明判断召回内容是否正确的原因
    }

    最后再次强调：**输出必须是纯 JSON 对象**，不能包含任何解释性文字或 <think> 标签等。
    """


     # === 结果容器 ===
    result_list, reason_list,  raw_outputs = [], [], []

    for idx, row in df.iterrows():
        question = str(row.get('question', '')).strip()
        recall_json = str(row.get('search_recall', '')).strip()
        standard_answer = str(row.get('标准答案', '')).strip()

        # defaults
        default_result = []
        default_reason = []

        if not question or not recall_json:
            result_list.append(default_result)
            reason_list.append(default_reason)
            raw_outputs.append("")
            continue

        user_prompt = f"""
【问题】
{question}

【标准答案】
{standard_answer}

【召回内容】
{recall_json}
"""

        
        parsed_result = {}

        max_retries = 2
        for attempt in range(1, max_retries + 1):
            try:
                logging.info(f"[调试] 正在调用 qianwen API... (第 {attempt} 次尝试)")

                response = aigc_client.call_api(
                    model_type="qianwen",
                    system_prompt=system_prompt,
                    user_prompt=user_prompt
                )

                # ResponseParser.parse_response 依你的实现返回字符串或可能的其它类型
                output = ResponseParser.parse_response(response, model="qianwen")
                raw = output if output is not None else ""
                #raw_outputs.append(str(raw))

                # --- 清理常见噪音：去掉 <think>...</think> 内容 ---
                if isinstance(raw, str):
                    # remove <think>...</think> blocks if any
                    raw_clean = re.sub(r"<think>[\s\S]*?</think>", "", raw, flags=re.IGNORECASE).strip()
                else:
                    # if output is not a string, keep original
                    raw_clean = raw

                # 尝试解析为 JSON 字符串
                if isinstance(raw_clean, str):
                    try:
                        parsed_result = json.loads(raw_clean)
                        # parsed_result may be dict or list; we'll normalize below
                        break
                    except json.JSONDecodeError:
                        # try to extract JSON object or array embedded in text
                        match_obj = re.search(r"\{[\s\S]*\}", raw_clean)
                        match_arr = re.search(r"\[[\s\S]*\]", raw_clean)
                        candidate = None
                        if match_obj:
                            candidate = match_obj.group(0)
                        elif match_arr:
                            candidate = match_arr.group(0)

                        if candidate:
                            try:
                                parsed_result = json.loads(candidate)
                                break
                            except json.JSONDecodeError:
                                # try python literal_eval (handles single quotes, trailing commas sometimes)
                                try:
                                    parsed_result = ast.literal_eval(candidate)
                                    break
                                except Exception:
                                    parsed_result = {}
                        else:
                            # 尝试 ast.literal_eval 对整个文本（在一些模型返回 Python 风格时有用）
                            try:
                                parsed_result = ast.literal_eval(raw_clean)
                                break
                            except Exception:
                                parsed_result = {}
                else:
                    # raw not str: maybe it's already a dict or list
                    if isinstance(raw_clean, dict) or isinstance(raw_clean, list):
                        parsed_result = raw_clean
                        break

                # 如果到这里仍未解析出有意义结果，重试（若有剩余重试）
                logging.warning(f"[解析未成功] 第 {idx+1} 行，第 {attempt} 次尝试未解析出 JSON，内容片段: {str(raw)[:200]}")
                if attempt < max_retries:
                    time.sleep(1.0 * attempt)  # 简短退避
                    continue
                else:
                    parsed_result = {}
                    break

            except Exception as e:
                logging.warning(f"调用/解析异常（第 {idx+1} 行，第 {attempt} 次尝试）：{e}")
                if attempt < max_retries:
                    time.sleep(1.0 * attempt)
                    continue
                else:
                    parsed_result = {}
                    break

        # 规范化 parsed_result 至期望 dict
        # 可能情况： parsed_result 是 dict (好)，或 list（例如模型直接返回 list 包含 dict），或空
        if isinstance(parsed_result, list):
            # 若是 list，取第一个 dict 或尝试合并
            # 常见情况是模型误返回 [ {...} ]
            first = None
            for item in parsed_result:
                if isinstance(item, dict):
                    first = item
                    break
            parsed_result = first or {}

        if not isinstance(parsed_result, dict):
            parsed_result = {}

        # 自动补齐字段，类型安全化
        try:
            result_val = float(parsed_result.get("relevant",default_result)) if parsed_result.get("relevant",None) is not None  else default_result
            
        except Exception:
            result_val = default_result
        try:
            reason_val = float(parsed_result.get("reason", default_reason)) if parsed_result.get("reason", None) is not None else default_reason
        except Exception:
            reason_val = default_reason
        

        
        
        raw_outputs.append(str(raw))

        result_list.append(result_val)
        reason_list.append(reason_val)
        
    # 将 raw outputs 挂回 DF（便于排查）
    df["raw_output"] = raw_outputs
    df["reslut"] =result_list
   

    return df




import os
import logging
import pandas as pd
from tqdm import tqdm


logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')


def process_file(file_path):
    """
    处理单个 Excel 或 CSV 文件
    """
    logging.info(f"开始处理文件: {file_path}")
    ext = os.path.splitext(file_path)[1].lower()

    try:
        # === 读取文件 ===
        if ext == ".csv":
            encoding = detect_encoding(file_path)
            df = pd.read_csv(file_path, encoding=encoding)
        elif ext in [".xls", ".xlsx"]:
            df = pd.read_excel(file_path)
        else:
            logging.warning(f"⚠️ 不支持的文件类型: {file_path}")
            return

        # === 检查必要列 ===
        if "question" not in df.columns or "search_recall" not in df.columns:
            logging.warning(f"⚠️ 文件缺少必要列（question / search_recall）: {file_path}")
            return

        # === 如果缺失“file_name”列，则自动生成 ===
        if "file_name" not in df.columns:
            df["file_name"] = os.path.splitext(os.path.basename(file_path))[0]
            logging.info(f"自动添加列 'file_name': {df['file_name'].iloc[0]}")

        # === AICG 模型处理 ===
        aigc_client = AIGCClient()
        df = process_dataframe(df, aigc_client)

        # === 构建输出目录 ===
        input_dir = os.path.dirname(os.path.abspath(file_path))
        output_dir = os.path.join(input_dir, "search-recalltop1-check-result")
        os.makedirs(output_dir, exist_ok=True)

        # === 获取文件名列的唯一值 ===
        try:
            file_name_values = df["file_name"].dropna().unique()
            if len(file_name_values) == 0:
                file_name_value = os.path.splitext(os.path.basename(file_path))[0]
            else:
                if len(file_name_values) > 1:
                    logging.warning(f"文件 {file_path} 中 'file_name' 列包含多个不同值，使用第一个值。")
                file_name_value = str(file_name_values[0]).strip()
        except Exception:
            file_name_value = os.path.splitext(os.path.basename(file_path))[0]

        # === 构建输出路径 ===
        output_path = os.path.join(output_dir, f"{file_name_value}_recalltop1_check.xlsx")

        # === 保存结果 ===
        df.to_excel(output_path, index=False)
        logging.info(f"✅ 结果已保存至: {output_path}")

    except Exception as e:
        logging.error(f"[ERROR] 处理文件失败: {file_path}, 错误: {e}")


def process_folder(folder_path):
    """递归处理文件夹内所有 Excel/CSV 文件"""
    for root, _, files in os.walk(folder_path):
        for f in tqdm(files, desc=f"Processing in {os.path.basename(root)}"):
            if f.lower().endswith((".xlsx", ".xls", ".csv")):
                process_file(os.path.join(root, f))


if __name__ == "__main__":
    input_path = input("请输入要处理的文件或文件夹路径: ").strip()

    if os.path.isfile(input_path):
        process_file(input_path)
    elif os.path.isdir(input_path):
        process_folder(input_path)
    else:
        logging.error("❌ 输入路径无效，请提供正确的文件或文件夹路径。")

