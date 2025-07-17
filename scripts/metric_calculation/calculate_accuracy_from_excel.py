import re
import json
import logging
import jieba
# import spacy
import sys
import os
import numpy as np
import pandas as pd
from typing import List
from nltk.translate.bleu_score import sentence_bleu
from sentence_transformers import SentenceTransformer
from scripts.utils.get_excel_content import read_excel_columns
from scripts.utils.get_aigc_api import AIGCClient
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# ✅ 导入SeaTable客户端
from scripts.utils.get_seatable_content import SeaTableClient  # 读取客户端
from scripts.utils.write_seatable_content import InputSeaTableClient  # 写入客户端

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

#========== ✅ 获取文本 ==========
def get_results_response(response, model="deepseek"):
    """
    提取模型返回结果中的 JSON 内容
    支持 model=["deepseek", "chatgpt"]
    """
    try:
        if model.lower() == "chatgpt":
            text = response['data']['result']
            json_match = re.search(r'```json\n(.*?)\n```', text, re.DOTALL)
            if not json_match:
                logging.info("未找到 JSON 格式内容。")
                return []
            json_str = json_match.group(1)
            json_str = re.sub(r",\s*([\]}])", r"\1", json_str)  # 移除尾逗号
            return json.loads(json_str)

        elif model.lower() == "deepseek":
            content = response['choices'][0]['message']['content']

            # ✅ 第一步：提取 JSON 块（最稳妥）
            json_match = re.search(r'```json\s*(.*?)\s*```', content, re.DOTALL)
            if not json_match:
                logging.info("❌ 未找到 JSON 代码块")
                return []

            json_str = json_match.group(1).strip()

            # ✅ 第二步：去除尾逗号，避免 JSONDecodeError
            json_str = re.sub(r",\s*([\]}])", r"\1", json_str)

            # ✅ 第三步：安全解析 JSON
            data = json.loads(json_str)

            # ✅ 第四步：确保是 dict 列表
            if isinstance(data, list):
                data = [item for item in data if isinstance(item, dict)]

            return data

        else:
            raise ValueError(f"未知的模型类型: {model}")

    except Exception as e:
        logging.info(f"[错误] 提取 JSON 时出错: {e}")
        return None


# ========== ✅ 模型加载 ==========

# nlp = spacy.load("zh_core_web_sm")


# ========== ✅ 文本相似度评估 ==========
def get_model_accuracy(
    generated: str,
    reference: str,
    model: SentenceTransformer,
    use_jieba: bool = True
) -> dict:
    try:
        if use_jieba:
            ref_tokens = list(jieba.cut(reference))
            gen_tokens = list(jieba.cut(generated))
        else:
            ref_tokens = [reference]
            gen_tokens = generated.split()

        bleu = sentence_bleu([ref_tokens], gen_tokens)
    except Exception as e:
        logging.info(f"[BLEU计算失败] ref={reference}, gen={generated}, error: {e}")
        bleu = 0.0

    try:
        emb_ref = model.encode(reference)
        emb_gen = model.encode(generated)
        cos_sim = float(np.dot(emb_ref, emb_gen) / (np.linalg.norm(emb_ref) * np.linalg.norm(emb_gen)))
    except Exception as e:
        logging.info(f"[相似度计算失败] ref={reference}, gen={generated}, error: {e}")
        cos_sim = 0.0

    return {
        "Reference": reference,
        "Generated": generated,
        "BLEU": bleu,
        "CosineSimilarity": cos_sim
    }

# ========== ✅ deepseek大模型评估 ==========
def get_deepseek_accuracy(
    query:str,
    generated: str,
    reference: str,
) -> dict:
    
    system_prompt = """
    你是一个专业的文本比对与审核工具，任务是判断“生成内容”是否准确覆盖了“参考内容”，并以用户提出的“查询问题（Query）”为核心依据进行判定。

    请严格按照以下流程判断，并输出结构化结果：

    【1】基于 Query 的判断优先级：
        - Query 是用户的真实意图，必须作为**核心判断标准**。
        - 若参考内容中的信息不属于 Query 的范畴，则可以忽略，不应强制要求生成内容包含。
        - 若生成内容很好地回答了 Query，即便参考内容未完全覆盖，也可以判断为“是”。
        - 若参考内容中有关键点正好是 Query 关注的重点，而生成内容未体现，应视为“部分包含”或“否”。

    【2】关键词包含规则（用于辅助判断）：
        - 若生成内容中的关键词**完全包含**参考内容关键词，且与 Query 无冲突，判断为“是”。
        - 若生成内容**部分包含**参考内容关键词，则根据语义一致性继续判断。
        - 若完全未包含参考内容关键词，需结合语义与 Query 综合判断。

    【3】语义一致性判断：
        - 若生成内容未逐词匹配参考内容，但语义表达一致，且 Query 的意图已被准确覆盖，则判断为“是”。
        - 若生成内容仅表达了部分信息，或遗漏了 Query 相关的重要信息，则判断为“部分包含”。

    【4】完全不包含参考内容的处理：
        - 若生成内容与参考内容在关键词、语义、Query 意图上均无交集，判断为“否”。

    【5】如果包含下面的字样则认为没有生成答案，判断为“否”
        - 很抱歉，根据目前提供的知识信息，无法回答您关于“xxx”的问题

    【6】输出格式要求：
        - 严格使用 JSON 格式，每条结果一个对象。
        - 字段说明：
            - "iscontain": 判断结果（值为："是"、"否"、"部分包含"）
            - "text_1": 若为“部分包含”，说明未覆盖参考内容的第一个重点（可选）
            - "text_2": 若有第二个遗漏点，则填写（可选）

        - 输出示例：

    ```json
    [
        {
            "iscontain": "是"
        },
        {
            "iscontain": "否"
        },
        {
            "iscontain": "部分包含",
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
    
    client = AIGCClient()
    result = client.call_api(model_type="qianwen",system_prompt=system_prompt,user_prompt=user_prompt)

    return result


# ========== ✅ 实体验证（事实一致性） ==========
# def validate_entities(generated_text: str, golden_entities: List[str]) -> float:
#     doc = nlp(generated_text)
#     detected_entities = set([ent.text for ent in doc.ents])
#     if not golden_entities:
#         return 1.0  # 无需匹配则默认一致
#     return len(detected_entities & set(golden_entities)) / len(golden_entities)


# ========== ✅ 主处理函数（直接在原表更新） ==========
def evaluate_seatable(
        table_name: str,
        api_token: str,
        model_path: str,
        server_url: str = 'https://seatable.vemic.com/',
        mode: str = "similarity"  # 可选项："similarity" 或 "deepseek"
):
    """
    从SeaTable读取数据，评估后直接在原表更新结果

    :param table_name: 要处理的表名
    :param api_token: SeaTable API Token
    :param model_path: 句子嵌入模型路径
    :param server_url: SeaTable服务器地址
    :param mode: 评估模式 ("similarity" 或 "deepseek")
    """
    # 创建读取客户端
    read_client = SeaTableClient(api_token=api_token, table_name=table_name, server_url=server_url)

    # 创建写入客户端（使用同一张表）
    write_client = InputSeaTableClient(api_token=api_token, table_name=table_name, server_url=server_url)

    logging.info(f"✅ 从SeaTable表 {table_name} 读取数据...")
    # 获取所有行数据（包含行ID）
    all_rows = read_client.get_all_rows()

    if not all_rows:
        logging.info(f"⚠️ 表 {table_name} 中没有找到数据")
        return

    logging.info(f"📊 共读取到 {len(all_rows)} 条记录")

    # 确保评估结果列存在
    if mode == "similarity":
        write_client.ensure_columns_exist({
            "BLEU分数": "number",
            "余弦相似度": "number"
        })
    elif mode == "deepseek":
        write_client.ensure_columns_exist({
            "是否包含": "text",
            "遗漏信息": "text"
        })

    model = SentenceTransformer(model_path)

    # 处理每条记录
    for index, row in enumerate(all_rows):
        row_id = row["_id"]  # SeaTable行的唯一ID
        query = str(row.get("问题", ""))
        generated = str(row.get("生成内容", "")).strip()
        reference = str(row.get("标准答案", "")).strip()

        # 跳过空行
        if not query or not generated or not reference:
            continue

        logging.info(f"\n📌 正在处理第 {index + 1}/{len(all_rows)} 行，查询问题是：{query}")

        update_data = {}  # 要更新的字段

        if mode == "similarity":
            # 计算相似度指标
            metrics = get_model_accuracy(generated, reference, model)

            # 准备更新数据
            update_data = {
                "BLEU分数": round(metrics["BLEU"], 4),
                "余弦相似度": round(metrics["CosineSimilarity"], 4)
            }

        elif mode == "deepseek":
            # 调用DeepSeek评估
            response = get_deepseek_accuracy(query, generated, reference)
            data = get_results_response(response, model="deepseek")

            # 解析并准备更新数据
            if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                update_data = {
                    "是否包含": data[0].get("iscontain", "未知"),
                    "遗漏信息": "；".join(filter(None, [
                        data[0].get("text_1", ""),
                        data[0].get("text_2", "")
                    ]))
                }
            else:
                update_data = {
                    "是否包含": "解析失败",
                    "遗漏信息": ""
                }
        else:
            raise ValueError("mode 参数必须是 'similarity' 或 'deepseek'")

        # 更新行数据
        try:
            write_client.update_row(row_id, update_data)
            logging.info(f"✅ 成功更新行 {index + 1}: {update_data}")
        except Exception as e:
            logging.info(f"❌ 更新行 {index + 1} 失败: {str(e)}")

    logging.info(f"\n✅ 评估完成，所有结果已更新至原表 {table_name}")


# ========== ✅ 脚本入口 ==========
if __name__ == "__main__":
    # SeaTable配置信息
    API_TOKEN = '14ae3c82ec669afd66ab20d343bf2a6ad7815441'  # 替换为您的实际API Token
    TABLE_NAME = 'Table_test_sim'  # 表名
    SERVER_URL = 'https://seatable.vemic.com/'

    MODEL_PATH = r"D:\project\paraphrase-multilingual-MiniLM-L12-v2"

    # 可选："similarity" 或 "deepseek"
    # 执行评估
    evaluate_seatable(
        table_name= TABLE_NAME,
        api_token=API_TOKEN,
        model_path=MODEL_PATH,
        server_url=SERVER_URL,
        mode="similarity"  # 或 "deepseek"
    )
