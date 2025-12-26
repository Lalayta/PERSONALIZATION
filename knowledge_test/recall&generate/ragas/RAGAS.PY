API_KEY = "sk-bkgptnpjkmnwhndvcnnyqvgzsqbuvzwhsasiyyvudrktjfuk"
BASE_URL = "https://api.siliconflow.cn/v1"
import pandas as pd
from datasets import Dataset
from ragas import evaluate
import ast

from openai import OpenAI
from ragas.llms import llm_factory
from ragas.embeddings import OpenAIEmbeddings


def load_input_file(input_path):
    """读取csv或excel文件，标准化字段名，处理上下文，返回DataFrame"""
    if input_path.endswith('.csv'):
        df = pd.read_csv(input_path)
    else:
        df = pd.read_excel(input_path)
    #df["contexts"] = df["contexts"].apply(
    #    lambda x: ast.literal_eval(x) if isinstance(x, str) else x)    
    df = df.fillna('')
    return df

def run_ragas_evaluation(df):
    """用LLM+Embedding+RAGAS评估输入数据，返回带指标的DataFrame"""
    import os
    from datasets import Dataset
    from ragas import evaluate
    from ragas.metrics import (
        faithfulness,
        answer_relevancy,
        context_precision,
        context_recall,
        answer_similarity,
        answer_correctness,
    )

    openai_client = OpenAI(api_key=API_KEY,base_url=BASE_URL)
    evaluator_llm = llm_factory("Qwen/Qwen2-7B-Instruct",client=openai_client)
    evaluator_embedding =  OpenAIEmbeddings(
        model="text-embedding-3-small",  
        client=openai_client  
        )
    required_columns = ['question', 'answer','ground_truth']
    dataset = Dataset.from_pandas(df[required_columns])

    metrics = [
        answer_similarity,
        answer_correctness,
    ]

    result = evaluate(
        dataset=dataset,
        metrics=metrics,
        llm=evaluator_llm,
        embeddings=evaluator_embedding, 
        raise_exceptions=False,
    )
    df_results = result.to_pandas()

    # ✅ keep 3 decimal digits
    df_results = df_results.round(3)

    return df_results


def save_results_to_csv(df_results, output_path):
    """保存评估结果为CSV文件"""
    df_results.to_csv(output_path, index=False, encoding='utf-8-sig')

# 只需如下调用即可实现csv输入和输出
# Input
df = load_input_file(r"C:\Users\chenjialing\model\knowledge_test\knowledge_test\ragas\test.xlsx")

# Ragas Processing
df_results = run_ragas_evaluation(df)

# Output
save_results_to_csv(df_results, "output.csv")