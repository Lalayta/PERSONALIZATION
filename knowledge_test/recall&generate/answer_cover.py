import re
import json
import logging
import jieba
import sys
import os
import time
import numpy as np
import pandas as pd
import string
from nltk.translate.bleu_score import sentence_bleu, SmoothingFunction
from sentence_transformers import SentenceTransformer
from rouge_chinese import Rouge
from bert_score import score as bert_score
from knowledge_test.utils.get_aigc_api import AIGCClient
import datetime
from collections import Counter
"""
========================================================================
多指标评估与覆盖率计算脚本
========================================================================

功能概述：
-------------
本脚本用于对生成内容（Generated Answer）与参考答案（Reference Answer）进行多维度评估，包括：

1. **相似度指标计算**（mode="similarity"）
   - BLEU-1~4：基于词或字符的 n-gram 精确匹配
   - ROUGE-L：基于最长公共子序列的召回/精确度
   - BERTScore：基于中文预训练 BERT 模型的语义相似度
   - Coverage（覆盖率）：生成答案覆盖参考答案核心信息的比例
   - CosineSimilarity（余弦相似度）：基于 SentenceTransformer 生成的向量表示

2. **LLM 语义覆盖检查**（mode="llm"）
   - 调用千问模型（qianwen）对生成内容进行严格验证
   - 判断生成内容是否包含参考答案信息（“是”、“否”、“部分包含”）
   - 输出结构化 JSON，包括：
     - iscontain：覆盖判断结果
     - ref_info_points：参考答案信息点数量
     - gen_info_points：生成答案包含的核心信息点数量
     - 覆盖率：gen_info_points / ref_info_points
     - text_1、text_2：部分遗漏信息示例

主要函数：
-------------
1. clean_text(text)
   - 去除中英文标点符号和空白字符，用于文本规范化

2. get_model_accuracy(generated, reference, model)
   - 计算 BLEU、ROUGE-L、BERTScore、Coverage、余弦相似度

3. get_qianwen_accuracy(query, generated, reference)
   - 调用千问 LLM 检查生成内容与参考答案的覆盖情况
   - 返回结构化 JSON 列表

4. evaluate_single_file(file_path, model, mode, output_dir)
   - 对单个文件进行多指标或 LLM 覆盖率评估
   - 支持 CSV 和 Excel 文件
   - 输出结果写回输入文件夹下的 gen-cover 子文件夹

5. evaluate_folder(input_dir, model_path, mode)
   - 批量处理文件夹中所有 CSV/Excel 文件
   - 自动加载 SentenceTransformer（仅 mode="similarity"）
   - 跳过已存在结果文件
   - 输出结果到 gen_cover_result 子文件夹

使用说明：
-------------
1. 配置输入目录 INPUT_DIR，放置待评估的 CSV/Excel 文件
2. 配置模型路径 MODEL_PATH（仅 similarity 模式需要）
3. 设置模式 MODE：
   - "similarity"：多指标相似度计算
   - "llm"：调用 LLM 检查覆盖情况
4. 运行脚本后，结果会保存到输入目录下的子文件夹：
   - gen-cover（单文件评估输出）
   - gen_cover_result（批量处理输出）
5. 日志记录在 evaluate.log 文件中，同时打印在控制台

示例：
-------------
python evaluate_gen_cover.py

========================================================================
"""



# ========== ✅ 日志配置 ==========
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler("evaluate.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)

smooth = SmoothingFunction().method1
rouge = Rouge()

def clean_text(text: str) -> str:
    """去除中英文标点和空白"""
    text = re.sub(r"[\s+\t\r\n]+", "", text)
    text = re.sub(r"[{}]+".format(string.punctuation), "", text)
    text = re.sub(r"[，。！？、；：“”‘’（）【】《》…￥—]+", "", text)
    return text.strip()

# ========== ✅ 计算多指标 ==========
def get_model_accuracy(generated: str, reference: str, model):
    """计算 BLEU-1~4、ROUGE-L、BERTScore、Coverage、余弦相似度"""

    try:
        reference = clean_text(reference)
        generated = clean_text(generated)
        ref_tokens = list(jieba.cut(reference))
        gen_tokens = list(jieba.cut(generated))

        bleu_scores = {
            "BLEU-1": sentence_bleu([ref_tokens], gen_tokens, weights=(1, 0, 0, 0), smoothing_function=smooth),
            "BLEU-2": sentence_bleu([ref_tokens], gen_tokens, weights=(0.5, 0.5, 0, 0), smoothing_function=smooth),
            "BLEU-3": sentence_bleu([ref_tokens], gen_tokens, weights=(1/3, 1/3, 1/3, 0), smoothing_function=smooth),
            "BLEU-4": sentence_bleu([ref_tokens], gen_tokens, weights=(0.25, 0.25, 0.25, 0.25), smoothing_function=smooth)
        }

    except Exception as e:
        logging.warning(f"[BLEU计算失败] {e}")
        bleu_scores = {"BLEU-1": 0, "BLEU-2": 0, "BLEU-3": 0, "BLEU-4": 0}

    try:
        emb_ref = model.encode(reference)
        emb_gen = model.encode(generated)
        cos_sim = float(np.dot(emb_ref, emb_gen) / (np.linalg.norm(emb_ref) * np.linalg.norm(emb_gen)))
    except Exception as e:
        logging.warning(f"[余弦相似度计算失败] {e}")
        cos_sim = 0.0

    try:
        rouge_result = rouge.get_scores(generated, reference)[0]
        rouge_l = rouge_result["rouge-l"]["f"]
    except Exception as e:
        logging.warning(f"[ROUGE计算失败] {e}")
        rouge_l = 0.0

    try:
        P, R, F1 = bert_score([generated], [reference], model_type=r"C:\Users\chenjialing\model\bert-base-chinese", verbose=False)
        bertscore_val = float(F1[0])
    except Exception as e:
        logging.warning(f"[BERTScore计算失败] {e}")
        bertscore_val = 0.0

    try:
        ref_counter = Counter(ref_tokens)
        gen_counter = Counter(gen_tokens)
        matched = sum((ref_counter & gen_counter).values())
        coverage = matched / len(ref_tokens) if len(ref_tokens) > 0 else 0.0
    except Exception as e:
        logging.warning(f"[Coverage计算失败] {e}")
        coverage = 0.0

    return {
        **bleu_scores,
        "ROUGE-L": rouge_l,
        "BERTScore": bertscore_val,
        "Coverage": coverage,
        "CosineSimilarity": cos_sim
    }


# ========== ✅ qianwen 检查 ==========
def get_qianwen_accuracy(query: str, generated: str, reference: str) -> dict:
    system_prompt = """
    你是一个专业的文本比对与审核工具，任务是判断“生成内容”是否准确覆盖了“参考内容”，并以用户提出的“查询问题（Query）”为核心依据进行判定。

    请严格按照以下流程判断，并输出结构化结果：

    ------------------------
    【必备基础定义】
    - 关键词：参考内容中的关键概念、核心名词、核心关系或关键结论。
    - 覆盖：生成内容在语义层面准确表达了参考内容的核心信息。
    - Query 优先原则：若 Query 有更明确的意图，则以 Query 为主导进行对比。

    ------------------------
    【自动判定无效答案的情况 → 直接判断为"否"】
    如果生成内容包含以下任意情况，视为无效回答：
    - 空回答（如：“不知道”“无法回答”“……”）
    - 明显拒答（如：“我不能帮助你”“无法提供”）
    - 与 Query 无关的泛化内容
    - 与参考内容完全无关的主题
    - 明显的占位符或错误格式（如：“<think>……”“示例1：”）

    ------------------------
    【1】关键词包含规则（辅助判断用）
    - 若生成内容中的关键词 **完全包含** 参考内容的关键词，且与 Query 不冲突 → 判为“是”。
    - 若生成内容 **部分包含** 参考内容的关键词 → 进入语义一致性判断。
    - 若完全未包含参考内容关键词 → 进入语义与 Query 的联合判断。

    ------------------------
    【2】语义一致性判断（关键步骤）
    - 若未逐词匹配，但语义与参考内容高度一致，且 Query 的意图得到准确覆盖 → “是”。
    - 若语义只覆盖了部分信息，或遗漏了 Query 相关的重要内容 → “部分包含”。
    - 若语义明显偏离参考内容，或覆盖率极低 → “否”。

    ------------------------
    【3】完全不包含参考内容的判定
    若生成内容与参考内容在【关键词】【语义】【Query 意图】三方面均无实质关联 → “否”。

    【4】输出格式要求：
        - 严格使用 JSON 格式，每条结果一个对象。
        - 字段说明：
            - "iscontain": 判断结果（值为："是"、"否"、"部分包含"）
            -"ref_info_points"：标准答案中用于判断的信息点数量
            - "gen_info_points": 生成答案中所包含的标准答案核心信息点数量
            - "覆盖率":生成答案覆盖的信息点数gen_info_points ÷ 标准答案信息点数ref_info_points
            - "text_1": 若为“部分包含”，说明未覆盖参考内容的第一个重点（可选）
            - "text_2": 若有第二个遗漏点，则填写（可选）

        - 输出示例：

    ```json
    [
        {
            "iscontain": "是",
            "ref_info_points"：5,
            "gen_info_points": 5,
            "覆盖率"：1
        },
        {
            "iscontain": "否",
            "ref_info_points"：5,
            "gen_info_points": 0,
            "覆盖率":0
        },
        {
            "iscontain": "部分包含",
            "ref_info_points"：5,
            "gen_info_points": 3,
            "覆盖率":0.6,
            "text_1": "参考答案中提到的 Incloud 未出现在生成内容中",
            "text_2": "生成内容未体现注册流程的细节"
        }
    ]"""                        

    user_prompt = f"""
    请对以下数据进行比对分析：

    【查询问题（Query）】
    {query}

    【生成内容（Generated）】
    {generated}

    【参考内容（Reference）】
    {reference}

    请结合 Query 的意图优先分析，并严格根据 system_prompt 中的规则返回 JSON 格式结果。
    """

    client = AIGCClient() #qianwen
    response = client.call_api(model_type="qianwen", system_prompt=system_prompt, user_prompt=user_prompt)
    # 解析 content
    try:
        content = response["choices"][0]["message"]["content"]

        # 去掉 ```json ``` 包裹
        content = content.replace("```json", "").replace("```", "").strip()

        # 去掉 <think> 标签及其前后多余文本，只保留 JSON 部分
        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            json_str = json_match.group(0)
            parsed = json.loads(json_str)
            print("=== 解析后的JSON ===")
            print(parsed)
            parsed_result = parsed
        else:
            logging.warning(f"[解析警告] 未找到JSON内容，原始content: {content}")
            parsed_result = []

    except Exception as e:
        logging.warning(f"[解析警告] 无法解析API返回内容: {e}，原始content: {response}")
        parsed_result = []

    # 返回解析结果
    return parsed_result
    


# ========== ✅ 单文件评估函数 ==========
def evaluate_single_file(file_path, model, mode, output_dir):
    logging.info(f"📂 处理文件: {file_path}")

    # 读取文件
    if file_path.endswith(".xlsx"):
        df = pd.read_excel(file_path)
    elif file_path.endswith(".csv"):
        try:
            df = pd.read_csv(file_path, encoding="utf-8")
        except UnicodeDecodeError:
            df = pd.read_csv(file_path, encoding="gbk")
    else:
        logging.warning(f"❌ 跳过不支持的文件格式: {file_path}")
        return

    col_map = {
        "query": ["query", "问题", "question"],
        "generated": ["answer_text", "生成内容", "output", "model_output","生成答案"],
        "reference": ["standard_answer", "标准答案", "reference", "gold_answer"]
    }

    def find_col(df_cols, aliases):
        for alias in aliases:
            if alias in df_cols:
                return alias
        raise ValueError(f"未找到列名: {aliases}")

    q_col = find_col(df.columns, col_map["query"])
    g_col = find_col(df.columns, col_map["generated"])
    r_col = find_col(df.columns, col_map["reference"])

    # 初始化结果列
    if mode == "similarity":
        metrics_cols = ["BLEU-1", "BLEU-2", "BLEU-3", "BLEU-4",
                        "ROUGE-L", "BERTScore", "Coverage", "余弦相似度"]
        for c in metrics_cols:
            if c not in df.columns:
                df[c] = None
    else:
        for c in ["是否包含", "ref_info_points","gen_info_ponints","覆盖率","遗漏信息"]:
            if c not in df.columns:
                df[c] = None

    for i, row in df.iterrows():
        query, generated, reference = str(row[q_col]), str(row[g_col]), str(row[r_col])
        if not query.strip() or not generated.strip() or not reference.strip():
            continue

        logging.info(f"🧩 第 {i+1}/{len(df)} 行: {query[:40]}...")

        try:
            if mode == "similarity":
                metrics = get_model_accuracy(generated, reference, model)
                for k, v in metrics.items():
                    if k == "CosineSimilarity":
                        df.at[i, "余弦相似度"] = v
                    else:
                        df.at[i, k] = v
            else:
                data = get_qianwen_accuracy(query, generated, reference)
                if isinstance(data, list) and len(data) > 0:
                    first = data[0]
                    df.at[i, "是否包含"] = first.get("iscontain", "未知")
                    df.at[i, "ref_info_points"] = first.get("ref_info_points", 0)
                    df.at[i, "gen_info_points"] = first.get("gen_info_points", 0)
                    df.at[i, "覆盖率"] = first.get("覆盖率", 0)
                    missing = "；".join(filter(None, [first.get("text_1", ""), first.get("text_2", "")]))
                    df.at[i, "遗漏信息"] = missing
                    
                else:
                    df.at[i, "是否包含"] = "解析失败"
                    df.at[i, "ref_info_points"] = 0
                    df.at[i, "gen_info_points"] = 0
                    df.at[i, "覆盖率"] = 0
                    df.at[i, "遗漏信息"] = ""
        except Exception as e:
            logging.warning(f"⚠️ 第 {i+1} 行出错: {e}")
            df.at[i,"是否包含"]="解析失败"

    # 生成输出文件名
    # 输出目录改为输入文件夹下的文件夹
    input_folder = os.path.dirname(file_path)
    output_dir = os.path.join(input_folder, "gen-cover")
    os.makedirs(output_dir, exist_ok=True)

    # 从文件中读取 file_name 列（假设列名为 "file_name"）
    if "file_name" in df.columns:
        file_name_value = str(df["file_name"].iloc[0])
    else:
        # 若不存在该列，则回退为输入文件名
        file_name_value = os.path.splitext(os.path.basename(file_path))[0]

    # 生成新的输出文件名
    save_name = f"{file_name_value}_gen_cover.xlsx"
    output_path = os.path.join(output_dir, save_name)

    # 保存结果
    df.to_excel(output_path, index=False)
    logging.info(f"✅ 结果保存至: {output_path}")



import os
import pandas as pd

import logging
from sentence_transformers import SentenceTransformer

# ========= 自动处理文件夹中所有文件 =========
def evaluate_folder(input_dir: str, model_path: str, mode: str = "llm"):
    today = datetime.datetime.now().strftime("%Y%m%d")
    output_dir = os.path.join(os.path.dirname(__file__), "gen_cover_result")

    # 自动创建输出文件夹
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        logging.info(f"[INFO] ✅ 已创建输出目录: {output_dir}")

    
    # 加载模型（llm 不加载）
    logging.info("Use pytorch device_name: cpu")
    if mode == "similarity":
        model = SentenceTransformer(model_path)
        logging.info(f"Load pretrained SentenceTransformer: {model_path}")
    else:
        model = None
        logging.info("LLM 模式，不加载 SentenceTransformer 模型")


    # 遍历输入目录下的所有文件
    for file_name in os.listdir(input_dir):
        if not (file_name.endswith(".csv") or file_name.endswith(".xlsx")):
            continue

        file_path = os.path.join(input_dir, file_name)

        # 输出文件命名：{file_name}-{mode}-62304-{今天的日期}.xlsx
        base_name = os.path.splitext(file_name)[0]
        output_file = f"{base_name}-{mode}.xlsx"
        output_path = os.path.join(output_dir, output_file)

        # ✅ 如果结果文件已存在，则跳过
        if os.path.exists(output_path):
            logging.info(f"[SKIP] ⚙️ 已存在结果文件，跳过: {output_file}")
            continue

        logging.info(f"[INFO] 📂 处理文件: {file_path}")

        # 尝试读取文件（自动识别编码）
        try:
            if file_name.endswith(".xlsx"):
                df = pd.read_excel(file_path)
            else:
                try:
                    df = pd.read_csv(file_path, encoding="utf-8")
                except UnicodeDecodeError:
                    df = pd.read_csv(file_path, encoding="gbk")
        except Exception as e:
            logging.warning(f"[ERROR] 无法读取文件 {file_name}: {e}")
            continue

        # ✅ 执行单文件评估
        try:
            evaluate_single_file(file_path, model, mode, output_dir)
        except Exception as e:
            logging.warning(f"[ERROR] 文件 {file_name} 处理失败: {e}")

    logging.info("✅ 所有文件处理完成！")


# ========= 主入口 =========
if __name__ == "__main__":
    INPUT_DIR = r""  # 输入文件夹
    MODEL_PATH = r""  #选择计算语义相似度的模型
    MODE = "llm"  # "similarity" or "llm"

    evaluate_folder(INPUT_DIR, MODEL_PATH, MODE)
