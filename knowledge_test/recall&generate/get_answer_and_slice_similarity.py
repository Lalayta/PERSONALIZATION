import pandas as pd
import jieba
from nltk.translate.bleu_score import sentence_bleu, SmoothingFunction
from rouge_score import rouge_scorer
from bert_score import score as bert_score
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity


# =============================
# 中文自动分句
# =============================
import re

def chinese_sent_tokenize(text):
    if not isinstance(text, str):
        return [""]
    # 使用常见中文标点分句
    sentences = re.split(r"(?<=[。！？!?.])", text)
    return [s.strip() for s in sentences if s.strip()]


# =============================
# 中文分词 (Jieba)
# =============================
def tokenize(text):
    if not isinstance(text, str):
        return []
    return list(jieba.cut(text))


# =============================
# 计算中文文本相似度指标
# =============================
def compute_metrics(pred, ref, model):

    # Jieba 分词
    pred_tokens = tokenize(pred)
    ref_tokens = tokenize(ref)

    # --- BLEU ---
    smoothie = SmoothingFunction().method1
    bleu1 = sentence_bleu([ref_tokens], pred_tokens, weights=(1, 0, 0, 0), smoothing_function=smoothie)
    bleu2 = sentence_bleu([ref_tokens], pred_tokens, weights=(0.5, 0.5, 0, 0), smoothing_function=smoothie)
    bleu3 = sentence_bleu([ref_tokens], pred_tokens, weights=(0.33, 0.33, 0.33, 0), smoothing_function=smoothie)
    bleu4 = sentence_bleu([ref_tokens], pred_tokens, weights=(0.25, 0.25, 0.25, 0.25), smoothing_function=smoothie)

    # --- ROUGE-L ---
    scorer = rouge_scorer.RougeScorer(["rougeL"], use_stemmer=False)
    rougeL = scorer.score(ref, pred)["rougeL"].fmeasure

    # --- BERTScore ---
    P, R, F1 = bert_score([pred], [ref], model_type="bert-base-chinese", lang="zh", verbose=False)
    bert_f1 = float(F1[0])

    # --- 句向量余弦相似度 ---
    emb_pred = model.encode(pred, convert_to_numpy=True)
    emb_ref = model.encode(ref, convert_to_numpy=True)
    cos_sim = float(cosine_similarity([emb_pred], [emb_ref])[0][0])

    return bleu1, bleu2, bleu3, bleu4, rougeL, bert_f1, cos_sim


# =============================
# 主函数：读取文件并计算
# =============================
def process_file(input_path, col_pred, col_ref, output_path):

    df = pd.read_excel(input_path)
    model = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")

    results = {
        "BLEU1": [],
        "BLEU2": [],
        "BLEU3": [],
        "BLEU4": [],
        "ROUGE-L": [],
        "BERTScore-F1": [],
        "CosineSim": []
    }

    for idx, row in df.iterrows():
        pred = str(row[col_pred])
        ref = str(row[col_ref])

        bleu1, bleu2, bleu3, bleu4, rougeL, bert_f1, cos_sim = compute_metrics(pred, ref, model)

        results["BLEU1"].append(bleu1)
        results["BLEU2"].append(bleu2)
        results["BLEU3"].append(bleu3)
        results["BLEU4"].append(bleu4)
        results["ROUGE-L"].append(rougeL)
        results["BERTScore-F1"].append(bert_f1)
        results["CosineSim"].append(cos_sim)

        print(f"Row {idx} done.")

    # 合并回原表
    for key in results:
        df[key] = results[key]

    df.to_excel(output_path, index=False)
    print(f"\n计算完成，已保存到：{output_path}")


# =============================
# 运行
# =============================
if __name__ == "__main__":
    process_file(
        input_path=r"C:\Users\chenjialing\Desktop\销售sim\gen-cover\销售问答QA.xlsx",
        col_pred="生成答案",     # 修改为你文件中的列名
        col_ref="standard_answer",      # 修改为你文件中的列名
        output_path=r"C:\Users\chenjialing\Desktop\销售sim\gen-cover\result.xlsx"
    )
