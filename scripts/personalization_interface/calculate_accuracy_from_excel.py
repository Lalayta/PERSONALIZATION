import re
import json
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


#========== ✅ 获取文本 ==========
def get_results_response(response, model="deepseek"):
    """
    提取模型返回结果中的 JSON 内容
    支持 model=["deepseek", "chatgpt"]
    """
    try:
        if model.lower() == "chatgpt":
            text = response['data']['text']
            json_match = re.search(r'```json\n(.*?)\n```', text, re.DOTALL)
            if not json_match:
                print("未找到 JSON 格式内容。")
                return []
            json_str = json_match.group(1)
            json_str = re.sub(r",\s*([\]}])", r"\1", json_str)  # 移除尾逗号
            return json.loads(json_str)

        elif model.lower() == "deepseek":
            content = response['choices'][0]['message']['content']

            # ✅ 第一步：提取 JSON 块（最稳妥）
            json_match = re.search(r'```json\s*(.*?)\s*```', content, re.DOTALL)
            if not json_match:
                print("❌ 未找到 JSON 代码块")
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
        print(f"[错误] 提取 JSON 时出错: {e}")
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
        print(f"[BLEU计算失败] ref={reference}, gen={generated}, error: {e}")
        bleu = 0.0

    try:
        emb_ref = model.encode(reference)
        emb_gen = model.encode(generated)
        cos_sim = float(np.dot(emb_ref, emb_gen) / (np.linalg.norm(emb_ref) * np.linalg.norm(emb_gen)))
    except Exception as e:
        print(f"[相似度计算失败] ref={reference}, gen={generated}, error: {e}")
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
def validate_entities(generated_text: str, golden_entities: List[str]) -> float:
    doc = nlp(generated_text)
    detected_entities = set([ent.text for ent in doc.ents])
    if not golden_entities:
        return 1.0  # 无需匹配则默认一致
    return len(detected_entities & set(golden_entities)) / len(golden_entities)


# ========== ✅ 主处理函数 ==========
def evaluate_excel(
    input_path: str,
    output_path: str,
    model_path: str,
    sheet_name: str = "Sheet1",
    mode: str = "similarity"  # 可选项："similarity" 或 "fact"
):
    df = read_excel_columns(
        file_path=input_path,
        sheet_name=sheet_name,
        columns=["问题", "生成内容", "标准答案"]
    )

    model = SentenceTransformer(model_path)
    results = []

    for index, row in df.iterrows():
        
        query = str(row["问题"])
        generated = str(row["生成内容"]).strip()
        # raw_generated = str(row["生成内容"]).strip()
        # # 提取 data.result
        # try:
        #     json_data = json.loads(raw_generated)
        #     generated = json_data.get("data", {}).get("result", "").strip()
        # except json.JSONDecodeError:
        #     print(f"行 {index + 1} 的生成内容不是合法的JSON，使用原始内容")
        #     generated = raw_generated

        reference = str(row["标准答案"]).strip()
        print(f"\n📌 正在处理第 {index+1} 行，查询问题是：{query}")

        result = {
            "Query": query,
            "Generated": generated,
            "Reference": reference
        }

        if mode == "similarity":
            metrics = get_model_accuracy(generated, reference, model)
            result.update({
                "BLEU": metrics["BLEU"],
                "CosineSimilarity": metrics["CosineSimilarity"]
            })

        # 语义相似度判断
        # elif mode == "fact":
            # 将标准答案中的“实体”作为 golden_entities（也可以自定义来源）
            # golden_entities = list(jieba.cut(reference))  # 简化做法：用分词做实体模拟
            # fact_score = validate_entities(generated, golden_entities)
            # result["EntityConsistency"] = fact_score

        elif mode == "deepseek":
            response = get_deepseek_accuracy(query,generated, reference)
            data = get_results_response(response, model="deepseek")

            # 拼接查询问题，生成的答案和参考答案以及deepseek的判断结果
            if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                result.update(data[0])  # 合并 iscontain 字段

                # 🧩 合并 text_1 和 text_2，如果存在
                texts = []
                if "text_1" in data[0]:
                    texts.append(data[0]["text_1"])
                if "text_2" in data[0]:
                    texts.append(data[0]["text_2"])
                
                if texts:
                    result["MissingInfo"] = "；".join(texts)  # 注意：使用中文分号拼接
            else:
                result["iscontain"] = "解析失败"
        else:
            raise ValueError("mode 参数必须是 'similarity' 或 'fact'")

        results.append(result)

    print(f"{results}")

    pd.DataFrame(results).to_excel(output_path, index=False)
    print(f"\n✅ 评估完成，结果已保存至：{output_path}")


# ========== ✅ 脚本入口 ==========
if __name__ == "__main__":
    input_excel = r"D:\downloads\knowledgerestesting-AIM_PL_2025_03 (1)\knowledgerestesting-AIM_PL_2025_03\output\公共服务\wiki\智能客服_完整输出_20250528_180133.xlsx"
    output_excel = r"D:\downloads\knowledgerestesting-AIM_PL_2025_03 (1)\knowledgerestesting-AIM_PL_2025_03\output\公共服务\wiki\智能客服_cos.xlsx"
    model_path = r"D:\project\paraphrase-multilingual-MiniLM-L12-v2"

    # 可选："similarity" 或 "fact"
    evaluate_excel(
        input_path=input_excel,
        output_path=output_excel,
        model_path=model_path,
        mode="similarity"  # 或 "fact"
    )
