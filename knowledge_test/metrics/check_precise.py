import os
import sys
import re
import logging
import requests
import pandas as pd
import argparse
import json
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.get_seatable_content import SeaTableClient
from utils.write_seatable_content import InputSeaTableClient

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

def verify_generated_answers():
    """
    验证生成内容的正确性（默认使用SeaTable）
    """
    # ================ SeaTable配置 ================
    api_token = 'abf6181cdc30967b96033ccad7bcaac0f63af997'
    table_name = "知识管理平台"
    server_url = 'https://seatable.vemic.com/'

    logging.info(f"使用SeaTable配置:")
    logging.info(f"  API Token: {api_token[:10]}...{api_token[-5:]}")
    logging.info(f"  表名: {table_name}")
    logging.info(f"  服务器: {server_url}")

    # ================ 公共函数 ================
    def split_content(text, max_length=2000):
        """智能分割生成内容"""
        if not text.strip():
            return []

        paragraphs = [p.strip() for p in re.split(r'\n{2,}', text) if p.strip()]
        segments = []
        current_segment = []
        current_length = 0

        for para in paragraphs:
            para_len = len(para) + 2  # 保留段落间距
            if current_length + para_len > max_length:
                segments.append("\n\n".join(current_segment))
                current_segment = [para]
                current_length = para_len
            else:
                current_segment.append(para)
                current_length += para_len

        if current_segment:
            segments.append("\n\n".join(current_segment))

        return segments

    def verify_segment(standard: str, segment: str) -> int:
        """调用API验证单个片段"""
        prompt = f"""
        【验证任务】判断生成内容是否符合标准答案要求

        ███ 验证标准 ███
        通过条件（结论=1）：
        1. 包含至少一个标准答案的核心要点
        2. 关键数据/步骤准确
        3. 无事实性错误

        ███ 对比内容 ███
        [标准答案]（完整）
        {standard}

        [生成内容]（当前分段）
        {segment}

        ███ 输出要求 ███
        只需返回单个数字：
        1（通过） 或 0（不通过）
        """

        try:
            response = requests.post(
                api_url,
                headers=headers,
                json={
                    "messages": [
                        {"role": "system", "content": "您是严格的质量审核员，只需返回结论数字"},
                        {"role": "user", "content": prompt}
                    ],
                    "model": "gpt-4o-mini",
                    "temperature": 0.1,
                    "maxTokens": 100
                },
                timeout=30
            )

            if response.status_code == 200:
                result = response.json().get("data", {}).get("text", "").strip()
                return 1 if result == "1" else 0
        except Exception as e:
            logging.info(f"API验证异常：{str(e)}")

        return 0

    # ================ API配置 ================
    api_config = {
        "url": "http://fosp-gateway.vemic.com/aigc-direct/api/aigc-server-t2/mix/v1/chat/completion/plus",
        "headers": {
            "Content-Type": "application/json",
            "Open-ID": "Im14F3LHQa72ool5Od",
            "Developer-Secret": "lRMpLoRP",
            "Service-Code": "aigc-direct",
            "Service-Type": "3",
            "User-Flag": "auto_test_answer_quality"
        }
    }
    api_url = api_config["url"]
    headers = api_config["headers"]

    # ================ SeaTable模式 ================
    logging.info("\n[SeaTable模式]")

    # 初始化SeaTable客户端
    client = SeaTableClient(api_token, table_name, server_url)

    # 确保表存在
    input_client = InputSeaTableClient(api_token, table_name, server_url)
    input_client.ensure_table_exists()

    # 确保必要的列存在
    required_columns = {"标准答案": "text", "生成内容": "long-text", "生成正确2": "number"}
    input_client.ensure_columns_exist(required_columns)

    # 获取所有行数据
    rows = client.get_all_rows()
    logging.info(f"从SeaTable获取到 {len(rows)} 条记录")

    rows_to_update = []  # 收集所有待更新行
    # 处理每行数据
    for row in rows:
        row_id = row.get('_id')
        standard = str(row.get("标准答案", "")).strip()

        # 只提取JSON中的 data.result 字段
        raw_generated = row.get("生成内容", "")  # 这里可能是JSON字符串

        try:
            # 尝试解析JSON
            generated_json = json.loads(raw_generated)

            # 根据图片中的响应结构，提取 data.result 字段
            generated = str(generated_json.get('data', {}).get('result', '')).strip()

            # 打印提取状态
            logging.info(f"行 {row_id}: 成功提取 data.result 字段")

        except (TypeError, json.JSONDecodeError):
            # 如果无法解析JSON，直接使用原始值
            generated = str(raw_generated).strip()
            logging.info(f"行 {row_id}: 无法解析JSON，使用原始值")

        final_result = 0  # 默认不通过

        logging.info(f"\n处理行 {row_id}")
        logging.info(f"标准答案: {standard[:50]}{'...' if len(standard) > 50 else ''}")
        logging.info(f"生成内容: {generated[:50]}{'...' if len(generated) > 50 else ''}")

        # 分割生成内容并逐段验证
        segments = split_content(generated, 3800)
        for seg in segments:
            if verify_segment(standard, seg) == 1:
                final_result = 1
                break  # 发现有效段落即终止

        # 更新SeaTable中的结果
        # input_client.update_row(row_id, {"生成正确": final_result})
        rows_to_update.append({
            "row_id": row["_id"],
            "row": {"生成正确2": final_result}
        })
        logging.info(f"更新结果: 生成正确2 = {final_result}")
    input_client.batch_update_rows(rows_to_update)
    logging.info(f"\nSeaTable处理完成！表名: {table_name}")


if __name__ == '__main__':
    logging.info("=" * 60)
    logging.info("生成内容验证系统 - SeaTable模式")
    logging.info("=" * 60)

    # 直接运行SeaTable验证
    verify_generated_answers()