import sys
import json
import logging
import datetime
import pandas as pd
import argparse
import os
from pathlib import Path
from get_session import SessionManager
from knowledge_search_client import KnowledgeSearchClient
import requests
import ssl
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from requests.adapters import HTTPAdapter
from urllib3.poolmanager import PoolManager
from urllib3.exceptions import InsecureRequestWarning
from utils.write_seatable_content import InputSeaTableClient
from utils.get_seatable_content import SeaTableClient
import time

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# 禁用SSL警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)


class TlsAdapter(HTTPAdapter):
    """自定义TLS适配器 (安全配置)"""

    def init_poolmanager(self, connections, maxsize, block=False, **pool_kwargs):
        ctx = ssl.create_default_context()
        ctx.set_ciphers('HIGH:!aNULL:!eNULL:!MD5')
        ctx.options |= ssl.OP_NO_SSLv2
        ctx.options |= ssl.OP_NO_SSLv3
        try:
            # 避免弃用警告
            if hasattr(ssl, 'OP_NO_TLSv1'):
                ctx.options |= ssl.OP_NO_TLSv1
            if hasattr(ssl, 'OP_NO_TLSv1_1'):
                ctx.options |= ssl.OP_NO_TLSv1_1
        except AttributeError:
            pass  # 如果属性不存在则跳过

        self.poolmanager = PoolManager(
            num_pools=connections,
            maxsize=maxsize,
            block=block,
            ssl_context=ctx,
            **pool_kwargs
        )


def main(config):
    """
    主函数，接收配置字典作为参数
    """
    # 从配置字典中获取值
    env = config['env']
    user_name = config['user_name']
    table_name = config['table_name']  # 单一表名用于读写
    kb_id = config['kb_id']
    source_columns = config['source_columns']
    recall_column = config['recall_column']  # 召回内容存储列名
    token = config['token']
    server_url = config['server_url']

    # 初始化 SeaTable 客户端 - 用于读取
    read_client = SeaTableClient(api_token=token, table_name=table_name, server_url=server_url)

    # 初始化 SessionManager 并获取 SESSION_ID
    session_manager = SessionManager(env=env)
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
        logging.info("[错误] 无法获取 SESSION_ID，程序终止")
        return

    # 设置会话
    session = requests.Session()
    adapter = TlsAdapter()
    session.mount('https://', adapter)
    session.headers.update({
        "Cookie": f"SESSION_ID={session_id}",
        "User-Agent": "KnowledgeSearchClient/1.0"
    })

    # 初始化 KnowledgeSearchClient
    search_client = KnowledgeSearchClient(env=env, session=session)

    # 获取源数据 - 从同一张表中读取
    rows = read_client.get_all_rows()

    # 提取需要的列数据
    source_data = []
    for row in rows:
        item = {"_id": row.get("_id")}
        for col in source_columns:
            item[col] = row.get(col)
        source_data.append(item)

    querys = pd.DataFrame(source_data)

    # 初始化写入客户端
    write_client = InputSeaTableClient(
        api_token=token,
        table_name=table_name,
        server_url=server_url
    )

    # 检查并添加召回内容列（如果不存在）
    columns = read_client.base.list_columns(table_name)
    column_names = [col['name'] for col in columns]

    if recall_column not in column_names:
        logging.info(f"添加新列: {recall_column}")
        write_client.add_column(recall_column, "long-text")

    # 准备写入的数据
    output_records = []

    # 遍历并处理每个问题
    for idx, row in querys.iterrows():
        row_id = row['_id']
        # 使用第一个列作为问题（可以根据需要调整）
        original_question = row[source_columns[0]] if source_columns and len(source_columns) > 0 else ""

        logging.info(f"正在处理行[{idx + 1}/{len(querys)}]: {original_question[:30]}...")

        max_retries = 3
        for attempt in range(max_retries):
            try:
                result = search_client.search_knowledge(
                    original_question,
                    knowledge_base_id=kb_id
                )
                output_records.append({
                    "_id": row_id,
                    recall_column: json.dumps(result, ensure_ascii=False, indent=2),
                })
                break
            except requests.exceptions.SSLError as e:
                if attempt < max_retries - 1:
                    retry_delay = 2 ** attempt
                    logging.info(f"[SSL错误] 重试 {attempt + 1}/{max_retries} ({retry_delay}秒后): {str(e)}")
                    time.sleep(retry_delay)
                else:
                    logging.info(f"[严重错误] SSL重试失败: {str(e)}")
                    output_records.append({
                        "_id": row_id,
                        recall_column: f"SSL_ERROR: {str(e)}",
                    })
            except Exception as e:
                logging.info(f"[请求错误] 查询失败: {str(e)}")
                output_records.append({
                    "_id": row_id,
                    recall_column: f"ERROR: {str(e)}",
                })
                break

    # 更新到同一个表
    try:
        for record in output_records:
            write_client.update_row(
                row_id=record["_id"],
                update_data={recall_column: record[recall_column]}
            )

        logging.info(f"[完成] 已更新 {len(output_records)} 条记录到表: {table_name}")

    except Exception as e:
        logging.info(f"[严重错误] 更新SeaTable失败: {str(e)}")
        output_df = pd.DataFrame(output_records)
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = Path.cwd() / f"{table_name}_召回_{timestamp}.xlsx"
        output_df.to_excel(output_file, index=False)
        logging.info(f"[回退] 查询结果已写入Excel文件: {output_file}")


if __name__ == "__main__":
    # ====================== 配置区 ======================
    # 在这里设置所有配置参数
    config = {
        # SeaTable配置
        'token': '14ae3c82ec669afd66ab20d343bf2a6ad7815441',  # SeaTable API Token
        'server_url': 'https://seatable.vemic.com/',  # SeaTable服务器地址

        # 使用同一张表进行读写
        'table_name': "table_test2",  # 表名（读写同一张表）

        # 列配置
        'source_columns': ['问题', '标准答案'],  # 需要处理的源列名
        'recall_column': '召回内容',  # 召回内容存储列名

        # 知识库配置
        'kb_id': 120265,  # 知识库ID

        # 会话配置
        'env': "prod",  # 环境配置
        'user_name': "liuguolian"  # 用户名
    }
    # ====================== 配置区结束 ======================

    # 方式1：直接使用配置字典运行
    main(config)