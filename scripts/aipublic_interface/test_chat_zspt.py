import os
import sys
import json
import datetime
import pandas as pd
from pathlib import Path
from get_session import SessionManager
from knowledge_search_client import KnowledgeSearchClient
from knowledge_chat_client import KnowledgeChatClient
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.utils.get_seatable_content import SeaTableClient
from scripts.utils.get_excel_content import read_excel_columns

def get_seatable_columns(table: str,column_values):
    # 用户输入部分
    token = '81ecc3a8e29dd4e5c4f8af8b450a3831f51f2b53'
    # 可选自定义 server_url
    client = SeaTableClient(api_token=token, table_name=table)

    #获取指定列内容
    multi_col_data = client.get_column_values(column_values)
    return multi_col_data

def main():
    # 指定环境和用户名
    env = "prod"
    user_name = "luobin"

    # 初始化 SessionManager 并获取 SESSION_ID
    session_manager = SessionManager(env=env)
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
        print("[错误] 无法获取 SESSION_ID，程序终止")
        return

    # 初始化 KnowledgeSearchClient
    # search_client = KnowledgeSearchClient(env=env)
    query_client = KnowledgeChatClient(env=env)

    # query = "你好，我该如何连接公司的打印机。"
    # 智能客服默认prompt
    PROMPT = (
        "我需要你扮演一个专业的客服，请以正式的风格回答用户的问题\n"
        "在你的回答中，不要出现“上下文信息”等字段。\n"
        "请按照下面的步骤顺序，一步一步来给出的答案\n"
        "1. **信息抽取**：这一步要求从用户问题中抽取出实体和意图信息\n"
        "2. **知识ID内容选择**：从参考知识信息中找到能够回答用户问题的一个或多个知识片段。\n"
        "3. **实体概念确认**：确认步骤1抽取的实体是否出现在步骤2选择的知识内容中，如不一致则返回‘否’并给出原因\n"
        "4. **答案总结生成**：如果实体一致，根据知识内容和用户意图生成最终回答"
    )

    # 更新 session 中的 Cookie 头部
    cookie_str = f"SESSION_ID={session_id}"
    if 'Cookie' in query_client.session.headers:
        # 如果已有 Cookie，追加
        query_client.session.headers['Cookie'] += f"; {cookie_str}"
    else:
        query_client.session.headers['Cookie'] = cookie_str

    # 调用查询接口
    df = get_seatable_columns(table="知识管理平台汇总",column_values=['问题','标准答案'])
    # df = read_excel_columns(file_path=r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\公共服务\wiki\知识管理平台.xlsx",columns=['相似问题','标准答案'])
    querys = pd.DataFrame(df).iloc[:]
    kb_id = 80125   # 查询知识库
    output_records = []
    # 遍历并输出“相似问题”列
    for idx, row in querys.iterrows():
        standard_answer = row['标准答案']
        origional_question = row['问题']
        # file_path = row['file_path']
        
        print(f"我的查询问题是：{origional_question}")
        try:
            result = query_client.chat(query=origional_question, prompt=PROMPT, knowledge_base_id=kb_id)

            # 保存每条记录
            output_records.append({
                "问题": origional_question,
                "标准答案": standard_answer,
                "生成内容": json.dumps(result,ensure_ascii=False,indent=2),
                # "file_path": file_path
            })

        except Exception as e:
            print(f"[错误] 查询失败：{origional_question} -> {str(e)}")
            # 保存每条记录
            output_records.append({
                "问题": origional_question,
                "标准答案": standard_answer,
                "生成内容": json.dumps(result,ensure_ascii=False,indent=2),# 将字典转化为一个结构清晰，缩进2个空格的Json字符串
                # "file_path": file_path
            })


    # 写入到新的Excel文件
    output_df = pd.DataFrame(output_records)
    output_file = Path(r"D:\downloads\knowledgerestesting-AIM_PL_2025_03\output\公共服务\wiki")
    # 自动创建该目录（如果不存在）
    output_file.mkdir(parents=True, exist_ok=True)

    # ✅ 构建带时间戳的文件名
    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    output_file = output_file / f"知识管理平台_完整输出_{timestamp}.xlsx"

    # ✅ 写入 Excel 文件
    output_df.to_excel(output_file, index=False)
    print(f"[完成] 查询结果写入文件：{output_file}")


if __name__ == "__main__":
    # D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\公共服务\wiki
    main()
