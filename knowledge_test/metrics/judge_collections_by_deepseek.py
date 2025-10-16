import json
import datetime
import os
import logging
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.get_aigc_api import AIGCClient
from utils.get_results_response import get_results_response
from utils.get_seatable_content import SeaTableClient
from utils.write_seatable_content import InputSeaTableClient

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

def extract_content_from_recall(recall_json):
    """
    从召回内容的JSON中提取content字段
    :param recall_json: JSON格式的召回内容字符串
    :return: 提取出的content字符串，如果解析失败返回空字符串
    """
    try:
        data = json.loads(recall_json)
        # 提取第一个items元素的content字段
        if data and "data" in data and "items" in data["data"]:
            items = data["data"]["items"]
            if items and isinstance(items, list) and len(items) > 0:
                first_item = items[0]
                if "content" in first_item:
                    return str(first_item["content"]).strip()

        logging.info(f"❌ JSON中未找到有效的content字段: {recall_json}")
        return ""
    except (json.JSONDecodeError, TypeError) as e:
        logging.info(f"❌ 解析召回内容失败: {str(e)}\n内容: {recall_json}")
        return ""
    except Exception as e:
        logging.info(f"❌ 提取content失败: {str(e)}\n内容: {recall_json}")
        return ""


def exist_collections_by_seatable(api_token, server_url, table_name):
    """从Seatable读取数据并验证召回内容准确性"""
    # 初始化Seatable读取客户端
    read_client = SeaTableClient(api_token=api_token,
                                 table_name=table_name,
                                 server_url=server_url)

    # 获取所有行数据（包含行ID）
    rows = read_client.get_all_rows()
    logging.info(f"从Seatable读取到 {len(rows)} 条记录")

    system_prompt = """
    你是一个AI助手，负责验证标准答案是否与召回内容中的文本语义相符或者与召回内容中的代码的含义相符,请严格按照json格式输出/no_think
    """

    json_example = """
    {
        "search_0_match": "是" 或 "否",
        "full_recall_match": "是" 或 "否"
    }
    """

    results = []  # 存储行ID和对应的结果

    for idx, row in enumerate(rows):
        logging.info(f"开始处理第{idx + 1}条记录")
        answer = row.get('标准答案', '')
        recall_json = row.get('召回内容', '')

        # 从JSON中提取content内容
        recall_content = extract_content_from_recall(recall_json) if recall_json else ""

        if not answer or not recall_content:
            logging.info(f"第{idx + 1}条记录数据不完整，跳过处理")
            # 将错误结果转换为数值型
            results.append({
                "row_id": row.get('_id'),
                "search_0_match": 0,
                "full_recall_match": 0
            })
            continue

        user_prompt = f"""
        你是一个AI助手，任务是验证标准答案是否与召回内容中的文本语义相符。 

        任务要求：
        1. 比较标准答案和召回内容文本是否语义相符
        2. 只要关键词一致或者语义相近，即可视为相符，即使字面表达有所不同
        3. 在做出判断前，先简要说明分析理由
        4. 只考虑召回内容中文本内容的语义，不考虑JSON格式中的其他信息
        5. 最终结果请严格使用指定的JSON格式输出

        输入：
        - 标准答案：{answer}
        - 召回内容中的文本：{recall_content}

        输出：
        - search_0_match: 是否相符（"是"或"否"）
        - full_recall_match: 是否相符（"是"或"否"，这里含义与search_0_match相同）

        输出格式（JSON）：
        {json_example}/no_think
        """

        client = AIGCClient()
        data = client.call_api(model_type="qianwen",
                               system_prompt=system_prompt,
                               user_prompt=user_prompt)

        output_data = get_results_response(data, "qianwen")
        if isinstance(output_data, list) and len(output_data) == 1:
            output_data = output_data[0]

        logging.info(f"原始处理结果：{output_data}")

        # 将"是/否"转换为1/0
        processed_data = {
            "row_id": row.get('_id'),  # 保存行ID用于更新
            "search_0_match": 1 if output_data.get("search_0_match") == "是" else 0,
            "full_recall_match": 1 if output_data.get("full_recall_match") == "是" else 0
        }

        logging.info(f"数值化结果：{processed_data}")
        results.append(processed_data)

    return results


def update_seatable_with_results(api_token, server_url, table_name, results):
    """更新Seatable中已有的行"""
    # 初始化Seatable写入客户端
    write_client = InputSeaTableClient(api_token=api_token,
                                       table_name=table_name,
                                       server_url=server_url)

    # 确保结果列存在
    write_client.ensure_columns_exist({
        "top1准确性": "number",
        "召回内容准确性": "number"
    })

    # 更新每一行
    for result in results:
        row_id = result["row_id"]
        if not row_id:
            logging.info("缺少行ID，跳过更新")
            continue

        update_data = {
            "top1准确性": result["search_0_match"],
            "召回内容准确性": result["full_recall_match"]
        }

        logging.info(f"更新行 {row_id}: {update_data}")
        write_client.update_row(row_id, update_data)

    logging.info(f"成功更新 {len(results)} 条记录")


if __name__ == '__main__':
    # SeaTable配置信息
    API_TOKEN = '14ae3c82ec669afd66ab20d343bf2a6ad7815441'  # 替换为实际的API Token
    SERVER_URL = 'https://seatable.vemic.com/'  # SeaTable服务器地址
    TABLE_NAME = 'table_test2'  # SeaTable中的表名

    # 从Seatable读取数据并处理
    results = exist_collections_by_seatable(
        api_token=API_TOKEN,
        server_url=SERVER_URL,
        table_name=TABLE_NAME
    )

    # 更新Seatable中的行
    update_seatable_with_results(
        api_token=API_TOKEN,
        server_url=SERVER_URL,
        table_name=TABLE_NAME,
        results=results
    )