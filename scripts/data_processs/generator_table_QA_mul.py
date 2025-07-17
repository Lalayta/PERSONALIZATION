# -*- coding: utf-8 -*-
import os
import json
import logging
import sys
import random
import pandas as pd
import urllib3
from typing import List, Dict, Union

from pathlib import Path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.get_aigc_api import AIGCClient
from utils.get_results_response import get_results_response
from utils.write_seatable_content import InputSeaTableClient

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# ✅ 固定标签池
candidate_tags = [
    "【定义解释】", "【内容要点】", "【实际应用】",
    "【关键术语理解】", "【分类理解】", "【典型挑战】",
    "【使用建议】", "【比较分析】"
]

# ✅ 优化后的 system_prompt
system_prompt = """
你是一个结构化知识测试数据集生成器，目标是验证 RAG 系统对知识表格的理解和问答能力。

【任务目标】
请为每一行表格内容生成 2 条结构化测试问答数据。你将收到两个指定的问题类型标签，只能从这两个标签中各生成一条问题，不能使用其它标签。

【输出格式】
[
  {
    "子主题": "...",
    "文件路径": "...",
    "查询问题": "【使用建议】...",
    "标准答案": "..."
  },
  {
    "子主题": "...",
    "文件路径": "...",
    "查询问题": "【比较分析】...",
    "标准答案": "..."
  }
]

【生成要求】
- 严格输出两条问答数据，问题类型标签与提供的标签完全一致
- 每条问答必须完整、准确、基于该行内容生成
- 所有字段必须有值，内容不能重复或编造
- 输出格式为合法 JSON 数组，语言专业、自然、中文
"""

def generate_table_data_QA_by_model(filepath):
    df = pd.read_excel(filepath)
    rows = df.to_dict(orient="records")
    client = AIGCClient()
    all_results = []

    for idx, row in enumerate(rows):
        # ✅ 每行随机抽取两个不同的问题标签
        chosen_tags = random.sample(candidate_tags, 2)
        tag_prompt = f"请基于下列内容，分别使用问题类型标签 {chosen_tags[0]} 和 {chosen_tags[1]} 各生成一条结构化问答："

        user_prompt = f"{tag_prompt}\n{json.dumps([row], ensure_ascii=False, indent=2)}"

        try:
            response = client.call_api(
                model_type="chatgpt",
                system_prompt=system_prompt,
                user_prompt=user_prompt
            )

            logging.info(f"\n=== 第 {idx+1} 行 API 响应 ===")
            if response:
                logging.info(json.dumps(response, ensure_ascii=False)[:300])
            else:
                logging.info("响应为空")
            logging.info("================================\n")

            result = get_results_response(response, "chatgpt")
            if result:
                all_results.extend(result)
        except Exception as e:
            logging.info(f"[⚠️警告] 第 {idx+1} 行处理失败: {str(e)}")

    logging.info(f"✅ 共生成 QA 对数：{len(all_results)}")
    return all_results

def output_table_data_QA(filepath, output_filepath, data):
    rows = []
    for item in data:
        rows.append({
            "子主题": item.get("子主题", ""),
            "文件路径": filepath,
            "问题": item.get("查询问题", ""),
            "标准答案": item.get("标准答案", "")
        })

    df = pd.DataFrame(rows, columns=["子主题", "文件路径", "问题", "标准答案"])
    try:
        existing_df = pd.read_excel(output_filepath)
        df = pd.concat([existing_df, df], ignore_index=True)
    except FileNotFoundError:
        pass

    df.to_excel(output_filepath, index=False)
    logging.info(f"📄 生成内容已保存到文件：{output_filepath}")

def output_table_data_QA_to_seatable(filepath, data, seatable_config):
    client = InputSeaTableClient(
        api_token=seatable_config['api_token'],
        table_name=seatable_config['table_name'],
        server_url=seatable_config.get('server_url', 'https://seatable.vemic.com/')
    )

    rows = []
    for item in data:
        rows.append({
            "子主题": item.get("子主题", ""),
            "文件路径": filepath,
            "问题": item.get("查询问题", ""),
            "标准答案": item.get("标准答案", "")
        })

    if rows:
        try:
            client.append_rows(rows)
            logging.info(f"✅ 成功写入 {len(rows)} 条数据到 SeaTable 表 {seatable_config['table_name']}")
        except Exception as e:
            logging.info(f"❌ 写入 SeaTable 失败: {str(e)}")
    else:
        logging.info("⚠️ 没有需要写入的数据")

if __name__ == '__main__':
    input_file = r"D:\project\knowledgerestesting_lgl\output\表格\小数据测试.xlsx"
    seatable_config = {
        'api_token': '14ae3c82ec669afd66ab20d343bf2a6ad7815441',
        'table_name': 'table_test2',
        'server_url': 'https://seatable.vemic.com/'
    }

    if os.path.isfile(input_file) and input_file.endswith((".pdf", ".docx", ".doc", ".xlsx")):
        logging.info(f"🚀 开始处理文件：{input_file}")
        data = generate_table_data_QA_by_model(input_file)
        if data:
            output_table_data_QA_to_seatable(input_file, data, seatable_config)
        else:
            logging.info("❌ 未生成有效数据，终止。")
    else:
        logging.info("❗请输入正确的 PDF/DOCX/DOC/XLSX 文件路径。")
