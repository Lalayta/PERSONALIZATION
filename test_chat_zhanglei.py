import os
import sys
import json
import logging
import requests
import datetime
import pandas as pd
from pathlib import Path
from urllib3.util.retry import Retry
import time
import ssl
from requests.adapters import HTTPAdapter
from urllib3.poolmanager import PoolManager
from scripts.utils.get_excel_content import ExcelReader
from scripts.utils.get_seatable_content import SeaTableClient
from scripts.utils.write_seatable_content import InputSeaTableClient
from scripts.aipublic_interface.get_session import SessionManager
from scripts.aipublic_interface.knowledge_chat_client import KnowledgeChatClient

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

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
    read_seatable_columns = config['read_seatable_columns']
    kb_id = config['kb_id']
    write_column = config['write_column']
    token = config['token']
    output_dir = config['output_dir']
    read_content_type = config['type']
    file_path = config['filepath']
    sheetName = config['sheetName']
    read_excel_columns = config['read_excel_columns']

    session_manager = SessionManager(env=env)
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
        print("[错误] 无法获取 SESSION_ID，程序终止")
        return

    # 创建自定义会话
    custom_session = requests.Session()

    # 设置会话Cookie
    custom_session.headers.update({
        "Cookie": f"SESSION_ID={session_id}",
        "User-Agent": "KnowledgeChatClient/1.0"
    })

    # 初始化聊天客户端
    query_client = KnowledgeChatClient(env=env, session=custom_session)

    PROMPT_complex = """
            请按照下面的步骤顺序，一步一步来给出的答案
            1. 信息抽取：这一步要求从用户问题中抽取出实体和意图信息
            2. 知识ID内容选择：在这一步，需要从提供的参考知识信息中找到能够回答用户问题的一个或者多个知识片段。
            3. 实体概念确认：这一步需要确认步骤1抽取的实体信息是否出现在步骤2选择的知识ID内容中，如果字面值不一样，则代表实体信息不一致，不要根据参考知识信息来判断问题实体与知识ID实体是否一致，返回'是'或者'否', 并给出原因
            4. 答案总结生成：如果步骤3中实体概念不一致，告诉用户你无法回答他的问题；如果步骤3实体概念一致，则需要根据步骤2选择的知识ID内容，结合步骤1抽取的实体和意图信息，生成最终的答案，如果步骤2中选择了多个与用户问题相关知识ID内容，请综合多个知识ID内容来回答用户的问题
            步骤1-3是你的思考过程，不需要输出到回答中,你只需要输出步骤4中答案总结后面的内容
            参考知识信息如下：{knowledge_str}
            用户问题: {query}
            你的回答:
            """
    PROMPT_simple = """
            请按照下面的步骤顺序，一步一步来给出的答案
            1. 信息抽取：这一步要求从用户问题中抽取出实体和意图信息
            2. 知识ID内容选择：在这一步，需要从提供的参考知识信息中找到能够回答用户问题的一个或者多个知识片段。
            3. 答案总结生成：根据步骤2选择的知识ID内容，结合步骤1抽取的实体和意图信息，生成最终的答案，如果步骤2中选择了多个与用户问题相关知识ID内容，请综合多个知识ID内容来回答用户的问题
            步骤1-2是你的思考过程，不需要输出到回答中,你只需要输出步骤3中答案总结后面的内容
            参考知识信息如下：{knowledge_str}
            用户问题: {query}
            你的回答:
            """

    # 从SeaTable读取数据

    if read_content_type == 'seatable':
        df = get_seatable_columns(table=table_name, column_values=read_seatable_columns, token=token)
        logging.info("读取的seatable的表格内容")
    elif read_content_type == 'excel':
        df = ExcelReader.read_columns(file_path= file_path,sheet_name= sheetName,columns= read_excel_columns)
        logging.info("读取的是本地excel文本内容")
    querys = pd.DataFrame(df).iloc[:]
    output_records = []

    for idx, row in querys.iterrows():
        origin_question = row["question"]
        stardand_answer = row["answer"]
        logging.info(f"正在处理问题[{idx + 1}/{len(querys)}]，问题是：{origin_question},他的参考答案是：{stardand_answer}")

        try:
            # 调用聊天接口
            response = query_client.chat(query=origin_question,prompt=PROMPT_complex,knowledge_base_id=kb_id)

            # 响应结果
            result = json.dumps(response, ensure_ascii=False, indent=2)
            data = json.loads(result) # 转换成json
            logging.info(f"这个是接口的响应结果{result}")

            # 保存结果
            output_records.append({
                "question" : origin_question,
                "answer" : stardand_answer,
                "生成回答2 -- 放宽限制" : data["data"]["result"]
            })
            logging.info(f"问题是：{origin_question},他的参考答案是：{stardand_answer},本轮知识库生成的答案是{data['data']['result']}")
        except requests.exceptions as e:
            logging.error(f"发生错误，错误内容为：{e}")
    output_df = pd.DataFrame(output_records)
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    output_file = Path(output_dir) / f"麦可百科_PROMPT_complex_生成_{timestamp}.xlsx"
    output_df.to_excel(output_file, index=False)
    logging.info(f"查询结果已写入Excel文件：{output_file}")



if __name__ == "__main__":
    # ====================== 配置区 ======================
    # 在这里设置所有配置参数
    config = {
        # 会话配置
        'env': "formal",  # 环境配置：formal/prod/test
        'user_name': "cuiwenjie",  # 用户名

        # SeaTable配置
        'table_name': "链接数据",  # 表名（读写同一张表）
        'read_seatable_columns': ['问题', '标准答案'],  # 要读取的列名
        'write_column': '生成内容',  # 写入的列名
        'token': '14ae3c82ec669afd66ab20d343bf2a6ad7815441',  # SeaTable API token

        # 知识库配置
        'kb_id': 60924,  # 知识库ID
        'type': "excel",
        'filepath':r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen-07\input\智能客服\交易在线客服+麦可百科测试对话6.30.xlsx",
        'sheetName':"麦可百科",
        'read_excel_columns':["question","answer"],

        # 输出配置
        'output_dir': r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen-07\output\张蕾"  # 回退输出目录
    }
    # ====================== 配置区结束 ======================

    # 使用配置字典运行主函数
    main(config)