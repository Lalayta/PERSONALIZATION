import os
import sys
import json
import logging
import datetime
import pandas as pd
from pathlib import Path
from scripts.aipublic_interface.get_session import SessionManager
from scripts.aipublic_interface.knowledge_chat_client import KnowledgeChatClient
import requests
from urllib3.util.retry import Retry   
import time
import ssl
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from requests.adapters import HTTPAdapter
from urllib3.poolmanager import PoolManager

# 确保路径设置正确
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.utils.get_seatable_content import SeaTableClient
from scripts.utils.write_seatable_content import InputSeaTableClient

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

class TlsAdapter(HTTPAdapter):
    """自定义 TLS 适配器 (兼容更多协议)"""

    def init_poolmanager(self, connections, maxsize, block=False, **pool_kwargs):
        ctx = ssl.create_default_context()
        ctx.set_ciphers('DEFAULT:@SECLEVEL=1')
        ctx.options |= ssl.OP_NO_SSLv2
        ctx.options |= ssl.OP_NO_SSLv3
        self.poolmanager = PoolManager(
            num_pools=connections,
            maxsize=maxsize,
            block=block,
            ssl_context=ctx,
            **pool_kwargs
        )


def get_seatable_columns(table: str, column_values, token: str):
    client = SeaTableClient(api_token=token, table_name=table)
    rows = client.list_rows()

    multi_col_data = []
    for row in rows:
        item = {"_id": row.get("_id")}
        for col in column_values:
            item[col] = row.get(col)
        multi_col_data.append(item)
    return multi_col_data


def main(config):
    """
    主函数，接收配置字典作为参数
    """
    # 从配置字典中获取值
    env = config['env']
    user_name = config['user_name']
    table_name = config['table_name']
    read_columns = config['read_columns']
    kb_id = config['kb_id']
    write_column = config['write_column']
    token = config['token']
    output_dir = config['output_dir']

    session_manager = SessionManager(env=env)
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
        logging.info("[错误] 无法获取 SESSION_ID，程序终止")
        return

    # 创建自定义会话
    custom_session = requests.Session()

    # 添加重试机制
    retry_strategy = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["POST"]
    )

    # 添加 SSL 适配器
    custom_session.mount('https://', TlsAdapter())
    custom_session.mount('https://', HTTPAdapter(max_retries=retry_strategy))

    # 设置会话Cookie
    custom_session.headers.update({
        "Cookie": f"SESSION_ID={session_id}",
        "User-Agent": "KnowledgeChatClient/1.0"
    })

    # 初始化聊天客户端
    query_client = KnowledgeChatClient(env=env, session=custom_session)

    PROMPT = (
        """
        请按照下面的步骤顺序，一步一步来给出的答案
        1. 信息抽取：这一步要求从用户问题中抽取出实体和意图信息
        2. 知识ID内容选择：在这一步，需要从提供的参考知识信息中找到能够回答用户问题的一个或者多个知识片段。
        3. 实体概念确认：这一步需要确认步骤1抽取的实体信息是否出现在步骤2选择的知识ID内容中，如果字面值不一样，则代表实体信息不一致，不要根据参考知识信息来判断问题实体与知识ID实体是否一致，返回'是'或者'否', 并给出原因
        4. 答案总结生成：如果步骤3中实体概念不一致，告诉用户你无法回答他的问题；如果步骤3实体概念一致，则需要根据步骤2选择的知识ID内容，结合步骤1抽取的实体和意图信息，生成最终的答案，如果步骤2中选择了多个与用户问题相关知识ID内容，请综合多个知识ID内容来回答用户的问题
        步骤1-3是你的思考过程，不需要输出到回答中,你只需要输出步骤4中答案总结后面的内容
        参考知识信息如下：{knowledge_str}
        用户问题: {query}
        你的回答:/no_think"""
    )

    # 从SeaTable读取数据
    df = get_seatable_columns(table=table_name, column_values=read_columns, token=token)
    querys = pd.DataFrame(df).iloc[:]
    output_records = []

    for idx, row in querys.iterrows():
        row_id = row['_id']
        original_question = row[read_columns[0]]  # 假设第一个读取列是问题列

        logging.info(f"正在处理问题[{idx + 1}/{len(querys)}]: {original_question}")
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # 调用聊天接口
                result = query_client.chat(
                    query=original_question,
                    prompt=PROMPT,
                    knowledge_base_id=kb_id
                )

                # 保存结果
                output_records.append({
                    "_id": row_id,
                    write_column: json.dumps(result, ensure_ascii=False, indent=2),
                })
                break  # 成功则跳出重试循环

            except requests.exceptions.SSLError as e:
                if attempt < max_retries - 1:
                    retry_delay = 2 ** attempt  # 指数退避
                    logging.info(f"[SSL错误] 重试 {attempt + 1}/{max_retries} ({retry_delay}秒后): {str(e)}")
                    time.sleep(retry_delay)
                else:
                    logging.info(f"[严重错误] SSL重试失败: {str(e)}")
                    output_records.append({
                        "_id": row_id,
                        write_column: f"SSL_ERROR: {str(e)}",
                    })

            except Exception as e:
                logging.info(f"[请求错误] 查询失败: {str(e)}")
                output_records.append({
                    "_id": row_id,
                    write_column: f"ERROR: {str(e)}",
                })
                break  # 非SSL错误不重试

    # 写回同一个SeaTable
    try:
        output_client = InputSeaTableClient(
            api_token=token,
            table_name=table_name,
            server_url='https://seatable.vemic.com/'
        )

        # 批量更新行
        rows_to_update = [
            {
                "row_id": rec["_id"],
                "row": {write_column: rec[write_column]}  
            }
            for rec in output_records
        ]
        
        output_client.batch_update_rows(rows_to_update, chunk_size=100)  
        logging.info(f"[完成] 已批量更新 {len(output_records)} 条记录到 SeaTable 表：{table_name}")

    except Exception as e:
        logging.info(f"[严重错误] 更新SeaTable失败: {str(e)}")

        # 回退到Excel写入
        output_df = pd.DataFrame(output_records)
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = Path(output_dir) / f"{table_name}_生成_{timestamp}.xlsx"
        output_df.to_excel(output_file, index=False)
        logging.info(f"[回退] 查询结果已写入Excel文件：{output_file}")


if __name__ == "__main__":
    # ====================== 配置区 ======================
    # 在这里设置所有配置参数
    config = {
        # 会话配置
        'env': "prod",  # 环境配置：prod/test
        'user_name': "gexinyi0212",  # 用户名

        # SeaTable配置
        'table_name': "知识管理平台",  # 表名（读写同一张表）
        'read_columns': ['问题', '标准答案'],  # 要读取的列名
        'write_column': '生成内容2',  # 写入的列名
        'token': 'abf6181cdc30967b96033ccad7bcaac0f63af997',  # SeaTable API token

        # 知识库配置
        'kb_id': 61074,  # 知识库ID

        # 输出配置
        'output_dir': r"D:\project\knowledgerestesting_lgl\output"  # 回退输出目录
    }
    # ====================== 配置区结束 ======================

    # 使用配置字典运行主函数
    main(config)