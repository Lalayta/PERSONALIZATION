# -*- coding: utf-8 -*-
"""
脚本名称：generate_table_data.py
功能描述：
    本脚本用于批量生成与多个指定主题相关的结构化知识表格数据，数据通过大模型自动生成并去重，最终保存为 Excel 文件。
    每条记录包含主题、子主题、内容要点、示例或应用、关键术语、技术分类、常见挑战等字段，适用于知识整理、数据标注、RAG 测试等场景。

主要功能：
    1. 调用大模型 API（如 ChatGPT）根据输入主题批量生成结构化 JSON 数据；
    2. 对生成数据进行子主题去重，确保唯一性和语义差异；
    3. 支持多主题批处理，自动合并所有结果；
    4. 最终输出为 Excel 文件，保存在指定目录中。

使用说明：
    - 在 __main__ 中配置主题列表（themes）；
    - 设置生成条数（默认每个主题 30 条）；
    - 输出文件包含所有主题合并后的结构化数据。

输出示例字段：(如要修改输出的表头字段，请到 get_results_response.py 中 FIELD_MAPPINGS 修改字段)
    - 主题
    - 子主题
    - 内容要点
    - 示例或应用
    - 关键术语
    - 技术分类
    - 常见挑战

作者：lgl
"""
import os
import json
import sys
import logging
import time
import pandas as pd
from typing import List, Dict, Optional
import datetime

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.get_aigc_api import AIGCClient
from utils.get_results_response import get_results_response

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

def generate_table_batch(theme: str, batch_size: int = 20) -> Optional[List[Dict]]:
    system_prompt = f"""
你是一个专业的知识数据整理助手，请根据用户提供的主题，生成结构化、详实且**彼此差异明显**的表格数据。

【任务目标】
请围绕指定主题“{theme}”，输出一组结构化数据，每条记录表示一个**语义独立、不可重复的子主题**详细信息。

【输出要求】
请生成不少于 {batch_size} 条结构化记录，每条记录是一个 JSON 对象，字段包括：

{{
  "主题": "{theme}",
  "子主题": "与主题密切相关的子分类或知识点，必须确保**每个子主题完全唯一、不可重复**。禁止使用词义相近或句式变化来伪造差异（如“图像标注”与“图像标注技术”将视为重复）。",
  "内容要点": "简要描述该子主题的关键内容，**不可与其他记录内容近似或表达相同含义**",
  "示例或应用": "结合实际场景给出具体案例，避免与其他记录中的案例重复或相似",
  "关键术语": "列出该子主题中涉及的重要术语（多个用逗号分隔），应与子主题内容高度对应，不可雷同",
  "技术分类": "该子主题所属的技术领域，如自然语言处理、图像识别等",
  "常见挑战": "说明该子主题在实际应用中的难点，必须具有针对性且不可重复"
}}

【格式要求】
- 输出严格为 JSON 数组（由多个 JSON 对象组成）
- **每条记录的“子主题”必须完全唯一**，不得包含类似或同义表达的内容；
- 内容要点、应用示例、挑战等字段也必须差异显著；
- 不输出任何 Markdown、HTML、注释等格式；
- 禁止生成任何字段为空、缺失、含义模糊或内容重复的记录。
"""
    user_prompt = f"请根据主题“{theme}”生成结构化表格数据，共 {batch_size} 条。"

    client = AIGCClient()
    try:
        response = client.call_api(model_type="chatgpt",
                                   system_prompt=system_prompt,
                                   user_prompt=user_prompt)

        logging.info(f"✅ 主题【{theme}】批次响应成功，解析中...")
        return get_results_response(response, model="chatgpt", task_type="table")

    except Exception as e:
        logging.info(f"[错误] 生成失败: {e}")
        return None


def generate_data_for_theme(theme: str, target_rows: int = 50) -> List[Dict]:
    logging.info(f"\n🚀 正在一次性生成主题【{theme}】的表格数据（目标 {target_rows} 条）...\n")
    data = generate_table_batch(theme, batch_size=target_rows)
    if data:
        # 去除子主题重复项
        seen = set()
        filtered = []
        for item in data:
            key = item.get("子主题", "").strip().lower()
            if key and key not in seen:
                seen.add(key)
                filtered.append(item)
        logging.info(f"✅ 实际保留记录：{len(filtered)} / {target_rows}")
        return filtered
    else:
        logging.info("❌ 生成失败，返回空列表")
        return []


def save_all_to_excel(all_data: List[Dict], output_path: str):
    rows = []
    for item in all_data:
        rows.append({
            "主题": item.get("主题", ""),
            "子主题": item.get("子主题", ""),
            "内容要点": item.get("内容要点", ""),
            "示例或应用": item.get("示例或应用", ""),
            "关键术语": item.get("关键术语", ""),
            "技术分类": item.get("技术分类", ""),
            "常见挑战": item.get("常见挑战", "")
        })

    df = pd.DataFrame(rows, columns=["主题", "子主题", "内容要点", "示例或应用", "关键术语", "技术分类", "常见挑战"])
    df.to_excel(output_path, index=False)
    logging.info(f"\n🎉 全部主题已保存，共 {len(df)} 行 → {output_path}")


if __name__ == '__main__':
    # ✅ 设置多个主题
    themes = [
        "数据标注方法",
        "图像识别技术",
        "语义分割方法",
        "模型压缩策略",
        "多模态融合",
        "图神经网络",
        "知识蒸馏方法",
        "大模型微调",
        "弱监督学习",
        "医学图像分析"
    ]

    # ✅ 设置输出 Excel 文件路径
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    output_excel_path = fr"D:\project\knowledgerestesting_lgl\output\表格\多主题表格数据_{timestamp}.xlsx"
    os.makedirs(os.path.dirname(output_excel_path), exist_ok=True)

    # ✅ 合并所有数据
    combined_data = []
    for theme in themes:
        data = generate_data_for_theme(theme=theme, target_rows=30)  # 选择目标行数为30，为了防止模型生成太多无法解析
        combined_data.extend(data)

    # ✅ 保存为单个 Excel 文件
    save_all_to_excel(combined_data, output_excel_path)
