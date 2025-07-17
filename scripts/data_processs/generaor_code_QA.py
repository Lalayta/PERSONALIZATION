# -*- coding: utf-8 -*-
import os
import re
import logging
import json
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils import get_filepath_list
from utils.get_file_content import DocumentReader
from utils.get_aigc_api import AIGCClient
from utils.get_excel_content import read_excel_columns
from utils.get_results_response import get_results_response
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook
import requests
import urllib3
from typing import List, Dict, Union

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from utils.write_seatable_content import InputSeaTableClient  # 使用文档2中的类

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

def generate_code_data_QA_by_model(filepath):
    system_prompt = """
你是一个专业的代码测试数据集生成器，请根据上传文档中的每段代码块，生成结构化的高质量测试数据集。

【任务目标】
请为文档中每段代码块生成 **不少于 10 套完整的测试数据**。  
每套数据包含以下四种任务类型：

1. 代码注释（Comment Generation）  
2. 函数 Docstring 生成（Docstring Generation）  
3. 代码摘要（Summary Generation）  
4. 多类型代码问答（Code QA Generation）

【输出格式】
每组测试数据必须为一个 JSON 对象，结构如下：

{
  "代码摘要": "[function_name] 功能描述",
  "文件路径": "example/path/to/file.py",
  "查询问题": "任务类型 + 问题内容（如【参数解析】get_statistics 的参数 text 有什么作用？）",
  "标准答案": "自然语言标准答案"
}

总输出应为一个 JSON 数组（由 10 个完整组组成，共 40 个 JSON 对象）。每组中包含 1 个 Comment、1 个 Docstring、1 个 Summary、1 个 QA，共 4 条。

---

【任务具体说明】

▶️ 每个代码块请生成不少于 10 组完整任务，每组包括以下四个内容：

1️⃣ 代码注释（Comment Generation）
- 生成一条自然语言注释，简要说明代码核心功能（不超过 2 句话）

2️⃣ Docstring（Docstring Generation）
- 为该函数/类生成符合 PEP257 风格的中文 docstring，含参数/返回值说明

3️⃣ 代码摘要（Summary Generation）
- 摘要格式必须为：“[function_name] 功能描述”，总字数不超过 50 字

4️⃣ 问答（Code QA Generation）
- 每组 QA 必须使用 **不同的问题类型**（从下面列表中依次选取）
- 问题类型（必须覆盖下列 10 类中的至少 7 类，尽可能轮换使用）：
  - 【功能解释】
  - 【参数解析】
  - 【返回值说明】
  - 【时间复杂度】
  - 【异常处理】
  - 【边界情况】
  - 【使用场景】
  - 【扩展性建议】
  - 【安全性问题】
  - 【副作用影响】

⚠️ 所有 QA 的“查询问题”字段中必须以【问题类型】开头，如：
- 【异常处理】如果输入参数为空，会发生什么？
- 【副作用影响】该函数会修改全局变量吗？

---

【输出要求】
- 输出为严格合法的 JSON 数组，由多个 JSON 对象组成（每个对象为一条任务）
- 每个代码块输出至少 40 个 JSON 对象（10组 × 4项任务）
- 所有内容为纯文本，禁止 Markdown、HTML、注释
- 不得生成格式错误、无意义或重复内容
- 所有任务描述与答案必须为中文，语言自然、专业、逻辑清晰

请严格按照以上规则生成完整的结构化测试数据。
"""





    document_content = DocumentReader().read(filepath)
    user_prompt = f"请处理以下文档内容并生成测试数据集：{document_content}"

    client = AIGCClient()
    try:
        response = client.call_api(model_type="chatgpt",
                                   system_prompt=system_prompt,
                                   user_prompt=user_prompt)

        # 添加调试日志
        logging.info("\n=== API响应原始数据 ===")
        logging.info(f"响应类型: {type(response)}")
        if response is not None:
            logging.info(f"响应内容: {json.dumps(response, indent=2, ensure_ascii=False)[:500]}...")
        else:
            logging.info("响应为None")
        logging.info("=====================\n")

        if response is None:
            logging.info("[错误] API调用返回了None响应")
            return None

        return get_results_response(response, "chatgpt")

    except Exception as e:
        logging.info(f"[错误] 生成wiki集合时发生异常: {str(e)}")
        return None


def output_code_data_QA(filepath, output_filepath, data):
    rows = []

    for item in data:
        code_summary = item.get("代码摘要", "")
        question = item.get("查询问题", "")
        answer = item.get("标准答案", "")

        row = {
            "代码摘要": code_summary,
            "文件路径": filepath,
            "问题": question,
            "标准答案": answer
        }
        rows.append(row)

    df = pd.DataFrame(rows, columns=["代码摘要", "文件路径", "问题", "标准答案"])

    try:
        existing_df = pd.read_excel(output_filepath)
        df = pd.concat([existing_df, df], ignore_index=True)
    except FileNotFoundError:
        pass

    df.to_excel(output_filepath, index=False)
    logging.info(f"生成内容已保存到文件：{output_filepath}")


def output_code_data_QA_to_seatable(filepath, data, seatable_config):
    client = InputSeaTableClient(
        api_token=seatable_config['api_token'],
        table_name=seatable_config['table_name'],
        server_url=seatable_config.get('server_url', 'https://seatable.vemic.com/')
    )

    rows = []
    for item in data:
        code_summary = item.get("代码摘要", "")
        question = item.get("查询问题", "")
        answer = item.get("标准答案", "")

        rows.append({
            "代码摘要": code_summary,
            "文件路径": filepath,
            "问题": question,
            "标准答案": answer,
        })

    if rows:
        try:
            client.append_rows(rows)
            logging.info(f"✅ 成功写入 {len(rows)} 条数据到SeaTable表 {seatable_config['table_name']}")
        except Exception as e:
            logging.info(f"❌ 写入SeaTable失败: {str(e)}")
    else:
        logging.info("⚠️ 没有需要写入的数据")


if __name__ == '__main__':
    input_file = r"D:\project\knowledgerestesting_lgl\output\代码\WORD\src\univoc\model.docx"
    seatable_config = {
        'api_token': '14ae3c82ec669afd66ab20d343bf2a6ad7815441',
        'table_name': 'code_test3',
        'server_url': 'https://seatable.vemic.com/'
    }

    if os.path.isfile(input_file) and input_file.endswith((".pdf", ".docx", ".doc")):
        logging.info(f"开始处理：{input_file}")
        data = generate_code_data_QA_by_model(input_file)
        if data:
            output_code_data_QA_to_seatable(input_file, data, seatable_config)
        else:
            logging.info("未生成有效数据，终止。")
    else:
        logging.info("请输入正确的PDF/DOCX/DOC文件路径。")