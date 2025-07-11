# -*- coding: utf-8 -*-
import os
import json
import sys
import logging
import time
import pandas as pd
from typing import List, Dict, Optional

# 添加项目根目录到sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.get_aigc_api import AIGCClient
from utils.get_results_response import get_results_response

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

def generate_table_batch(theme: str, batch_size: int = 20) -> Optional[List[Dict]]:
    """
    单次调用大模型，生成指定主题的一批表格数据（默认20条）
    """
    system_prompt = f"""
你是一个专业的知识数据整理助手，请根据用户提供的主题，生成结构化、详实的表格数据。

【任务目标】
请围绕指定主题“{theme}”，输出一组结构化数据，每条记录表示一个相关子主题的详细信息。

【输出要求】
请生成不少于 {batch_size} 条结构化记录，每条记录是一个 JSON 对象，字段包括：

{{
  "主题": "{theme}",
  "子主题": "与主题密切相关的子分类或知识点",
  "内容要点": "简要描述该子主题的关键内容",
  "示例或应用": "该子主题在真实场景中的应用案例",
  "关键术语": "该子主题中涉及的关键术语（多个用逗号分隔）",
  "技术分类": "该子主题所属的技术领域，如自然语言处理、图像识别等",
  "常见挑战": "该子主题在实践中常见的问题或挑战"
}}

【格式要求】
- 严格输出 JSON 数组（即一组 JSON 对象构成的数组）
- 不输出任何 Markdown、HTML、注释等格式
- 字段必须完整、内容具体，禁止输出空值、重复内容
"""

    user_prompt = f"请根据主题“{theme}”生成结构化表格数据，共 {batch_size} 条。"

    client = AIGCClient()
    try:
        response = client.call_api(model_type="chatgpt",
                                   system_prompt=system_prompt,
                                   user_prompt=user_prompt)

        logging.info("✅ 批次响应成功，尝试解析 JSON 数据...")
        return get_results_response(response, model="chatgpt")

    except Exception as e:
        logging.info(f"[错误] 批次生成失败: {e}")
        return None


def save_table_to_excel(data: List[Dict], output_path: str):
    """
    将数据保存到 Excel 文件（使用完整 8 个字段）
    """
    rows = []
    for item in data:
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
    logging.info(f"🎉 共保存 {len(df)} 条数据至 Excel 文件：{output_path}")


def generate_large_table_data(theme: str, output_path: str, target_rows: int = 250, batch_size: int = 20):
    """
    循环调用大模型，批量生成结构化数据，直到满足指定行数
    """
    all_data = []
    seen_keys = set()
    max_attempts = 20
    attempts = 0

    logging.info(f"🚀 正在为主题【{theme}】生成约 {target_rows} 条表格数据...\n")

    while len(all_data) < target_rows and attempts < max_attempts:
        batch = generate_table_batch(theme, batch_size)
        if batch:
            new_items = []
            for item in batch:
                key = (item.get("子主题", ""), item.get("内容要点", ""))
                if key not in seen_keys:
                    seen_keys.add(key)
                    new_items.append(item)

            all_data.extend(new_items)
            logging.info(f"✅ 第 {attempts + 1} 次调用，新增 {len(new_items)} 条，当前总数：{len(all_data)}")
        else:
            logging.info(f"⚠️ 第 {attempts + 1} 次调用失败，跳过...")

        attempts += 1
        time.sleep(1.5)  # 控制调用频率

    if all_data:
        save_table_to_excel(all_data[:target_rows], output_path)
    else:
        logging.info("❌ 未能生成任何有效数据")


if __name__ == '__main__':
    # ✅ 1. 设置你的主题
    theme = "数据标注方法"

    # ✅ 2. 设置输出路径
    output_path = r"D:\project\knowledgerestesting_lgl\output\表格"
    
    # ✅ 3. 自动生成输出文件路径（含主题名）
    os.makedirs(output_path, exist_ok=True)
    output_path = os.path.join(output_path, f"{theme}_表格数据.xlsx")

    # ✅ 3. 生成目标数据
    generate_large_table_data(theme=theme, output_path=output_path, target_rows=250, batch_size=20)
