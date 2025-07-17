import os
import sys
import re
import logging
import json
import pandas as pd
from datetime import datetime
import requests
from scripts.utils.write_seatable_content import InputSeaTableClient
from scripts.utils.get_aigc_api import AIGCClient
from scripts.aipublic_interface.knowledge_list_client import KnowledgeListClient
from scripts.aipublic_interface.get_session import SessionManager

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# 系统提示词（用于 AI 评估）
system_prompt = """
你是一位专业的文档切片质量评估专家，任务是根据以下标准对用户提供的文本切片进行分析，并返回固定格式的JSON结果。

你将从三个维度判断切片质量，请根据每条切片的实际内容，严格做出判断：

1. **语义连贯**
   - 切片内部的句子是否通顺自然、有清晰的逻辑结构
   - 是否存在断裂、不通顺、上下句无关联等现象

2. **语义完整**
   - 切片是否构成一个完整的语义单元
   - 是否缺失必要的上下文（如前置定义、因果说明、主语缺失等）

3. **重叠度合适**
   - 切片是否存在明显冗余（内容重复、前后段重复）
   - 是否存在前文/后文过多引用或切割过碎导致语义重复或缺失

⚠️返回要求：
- 请只返回以下JSON结构（不要输出任何其他内容，如说明、标点、开场白、```json标签），且只能用“是”或“否”回答每个维度：
- 返回示例
{
  "语义连贯": "是",         // 只能是 "是" 或 "否"
  "语义完整": "否",         // 只能是 "是" 或 "否"
  "重叠度合适": "否"        // 只能是 "是" 或 "否"
}
"""

def evaluate_slices(full_data: dict) -> list:
    aigc_client = AIGCClient()
    slice_data = full_data.get("data", {}).get("items", [])
    evaluated_results = []

    for idx, item in enumerate(slice_data, 1):
        content = item.get("content", "")
        raw_item_str = json.dumps(item, ensure_ascii=False)

        user_prompt = f"""
                    请基于以下文本切片内容，严格判断“语义连贯”、“语义完整”、“重叠度合适”三个指标，每项只能是“是”或“否”。

                    只返回严格符合如下格式的JSON，不要有任何其他内容：

                    {{
                    "语义连贯": "是" 或 "否",
                    "语义完整": "是" 或 "否",
                    "重叠度合适": "是" 或 "否"
                    }}

                    文本切片内容：
                    \"\"\"{content}\"\"\""""

        # print(f"[Info] 正在评估第 {idx} 条切片...")

        response = aigc_client.call_api(
            model_type="qianwen",
            system_prompt=system_prompt,
            user_prompt=user_prompt
        )

        if not response or "choices" not in response:
            logging.info(f"[警告] 第 {idx} 条切片评估失败，接口无有效返回")
            result = {
                "raw_slice_item": raw_item_str,
                "content": content,
                "语义连贯": None,
                "语义完整": None,
                "重叠度合适": None
            }
        else:
            try:
                answer_text = response['choices'][0]['message']['content']
                logging.info(f"\n[Debug] 原始返回内容第 {idx} 条:\n{answer_text}\n")

                # 清理特殊字符并提取 JSON
                answer_text = answer_text.replace("“", '"').replace("”", '"').replace("：", ':')
                json_candidates = re.findall(r"\{[\s\S]*?\}", answer_text)
                result_dict = {}

                for candidate in json_candidates:
                    try:
                        result_dict = json.loads(candidate)
                        break
                    except json.JSONDecodeError:
                        continue

                if not result_dict:
                    raise ValueError("无法提取有效JSON")

            except Exception as e:
                logging.info(f"[错误] 第 {idx} 条切片JSON解析失败: {e}")
                result_dict = {
                    "语义连贯": None,
                    "语义完整": None,
                    "重叠度合适": None
                }

            result = {
                "raw_slice_item": raw_item_str,
                "content": content,
                "语义连贯": result_dict.get("语义连贯"),
                "语义完整": result_dict.get("语义完整"),
                "重叠度合适": result_dict.get("重叠度合适"),
            }

        evaluated_results.append(result)

    return evaluated_results


def export_to_excel(evaluated_results: list, output_dir: str):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    now_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"slice_evaluation_{now_str}.xlsx"
    output_path = os.path.join(output_dir, filename)

    df = pd.DataFrame(evaluated_results)
    df = df[["raw_slice_item", "content", "语义连贯", "语义完整", "重叠度合适"]]  # 修改列顺序

    df.to_excel(output_path, index=False)
    logging.info(f"[完成] 评估结果已保存到 {output_path}")


def upload_to_seatable(evaluated_results: list):
    """
    将评估结果批量上传到 SeaTable 表格中。
    
    :param evaluated_results: 评估后的结果列表
    """
    # 配置 SeaTable 连接参数
    api_token = '14ae3c82ec669afd66ab20d343bf2a6ad7815441'  # 替换为你的实际 API Token
    table_name = '上传文本切片质量评估'       # 表名可自定义
    server_url = 'https://seatable.vemic.com/'

    # 初始化客户端
    client = InputSeaTableClient(api_token=api_token, table_name=table_name, server_url=server_url)

    # 构造要插入的数据
    rows_data = []
    for idx, result in enumerate(evaluated_results, start=1):
        row = {
            "原始数据": result["raw_slice_item"],
            "内容": result["content"],
            "语义连贯": result["语义连贯"] or "",
            "语义完整": result["语义完整"] or "",
            "重叠度合适": result["重叠度合适"] or ""
        }
        rows_data.append(row)

    # 确保表和列存在，并上传数据
    expected_columns = {
        "原始数据": "long-text",
        "内容": "long-text",
        "语义连贯": "long_text",
        "语义完整": "long_text",
        "重叠度合适": "long_text"
    }

    client.ensure_columns_exist(expected_columns)
    client.append_rows(rows_data)

    logging.info(f"[完成] 成功上传 {len(rows_data)} 条评估结果到 SeaTable 表 [{table_name}]")


if __name__ == "__main__":
    env = "prod"
    user_name = "cuiwenjie"
    knowledge_base_id = 43695

    session = requests.Session()
    session_manager = SessionManager(env=env)
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
        logging.info("[错误] 无法获取 SESSION_ID，终止测试")
        exit(1)

    session.headers["Cookie"] = f"SESSION_ID={session_id}"
    client = KnowledgeListClient(env=env, session=session)

    # 分页获取所有 items
    all_slice_data = []
    page_no = 1
    page_size = 400

    while True:
        result = client.list_knowledge(knowledge_base_id=knowledge_base_id, page_no=page_no, page_size=page_size)
        if not result:
            logging.info(f"[警告] 第 {page_no} 页查询失败或无数据，停止获取")
            break

        items = result.get("data", {}).get("items", [])
        total_item = result.get("data", {}).get("totalItem", 0)
        logging.info(f"[Info] 第 {page_no} 页获取到 {len(items)} 条数据，共 {total_item} 条")

        all_slice_data.extend(items)

        if len(all_slice_data) >= total_item:
            logging.info(f"[完成] 已获取全部 {total_item} 条数据")
            break

        page_no += 1

    if not all_slice_data:
        logging.info("[警告] 未提取到任何切片内容，请检查接口返回结果")
    else:
        # 构造每条切片对应的完整响应
        full_responses = []
        original_data = result.get("data", {})

        for item in all_slice_data:
            new_data = {
                **original_data,
                "items": [item]
            }

            full_response = {
                "success": True,
                "code": 0,
                "msg": "",
                "data": new_data
            }

            full_responses.append(full_response)

        # 对每个独立的完整响应进行评估
        evaluated_results = []
        for idx, single_response in enumerate(full_responses, 1):
            current_item = single_response.get("data", {}).get("items", [{}])[0]
            item_id = current_item.get("id", "unknown")
            logging.info(f"\n[Info] 正在评估第 {idx} 条切片 (ID={item_id}) ...")
            results = evaluate_slices(single_response)
            evaluated_results.extend(results)

        # 导出到 seatable
        # export_to_excel(evaluated_results, output_dir=r"D:\\project\\knowledgerestesting_v7\\output\\IIII")
        if not all_slice_data:
            logging.info("[警告] 未提取到任何切片内容，请检查接口返回结果")
        else:
            # export_to_excel(evaluated_results, output_dir=r"D:\\project\\knowledgerestesting_v7\\output\\IIII")

            # 上传到 SeaTable
            upload_to_seatable(evaluated_results)