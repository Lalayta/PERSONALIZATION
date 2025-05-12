import os
import re
import json
import datetime
from utils import get_filepath_list
from utils.get_file_content import DocumentReader
from utils.get_excel_content import read_excel_columns
from utils.get_deepseek_api import call_deepseek_api
from utils.get_chatgpt_api import call_chatgpt_api
from utils.get_results_response import get_results_response
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook


# def output_wiki_collections(filepath, output_filepath, data):
#     rows = []

#     for item in data:
#         section_text = item.get("section_text", "")
#         key_entities = ",".join(item.get("key_entities", []))  # 列表转字符串

#         # 查找所有 generated_query_N 并提取编号
#         for key in item:
#             if key.startswith("generated_query_") and "_answer" not in key:
#                 query_value = item[key]
#                 query_num = key.split("_")[-1]  # 获取编号，例如 "1"、"2"

#                 # 尝试获取对应答案
#                 answer_key = f"generated_query_{query_num}_answer"
#                 answer_value = item.get(answer_key, "")

#                 row = {
#                     "section_text": section_text,
#                     "key_entities": key_entities,
#                     "generated_query": query_value,
#                     "generated_answer": answer_value,
#                     "召回内容": "",
#                     "filepath": filepath
#                 }
#                 rows.append(row)

#     df = pd.DataFrame(rows)

#     # 将提取到的数据追加写入Excel
#     try:
#         existing_df = pd.read_excel(output_filepath)
#         df = pd.concat([existing_df, df], ignore_index=True)
#     except FileNotFoundError:
#         # 如果文件不存在，直接新建
#         pass

#     df.to_excel(output_filepath, index=False)
#     print(f"生成内容已经保存到文件：{output_filepath}")


def exist_collections_by_deepseek(filepath):


    system_prompt = """
                    你是一个AI助手，负责验证生成的答案是否存在于给定的召回内容中
                    """
    df = read_excel_columns(filepath,["generated_answer","召回内容"],sheet_name="Sheet4")

    datas = []
    for idx,row in df.iterrows():
        print(f"开始读取第{idx}行数据")
        generated_answer = row['generated_answer']
        recall_content = row['召回内容']
        # print(f"这是第{idx}行的内容，\ngenerated_answer：{generated_answer}\n，recall_content:{recall_content}\n")
        try:
            parsed_recall_content = json.loads(recall_content)
        except json.JSONDecodeError:
            print(f"第 {idx} 行 recall_content 无法解析为 JSON：{recall_content}")
            parsed_recall_content = {}

        json_example = """
        {
            "search_0_match": "是" 或 "否",
            "full_recall_match": "是" 或 "否"
        }
        """

        user_prompt = f"""
                        你是一个AI助手，任务是验证生成的答案是否在召回内容中出现。 

                        任务要求：
                        1. 检查生成的答案是否出现在召回内容的 "search[0]" 部分。
                        2. 如果在 "search[0]" 中未找到，再检查是否出现在整个召回内容中。
                        3. 只要关键词一致或者语义相近，即可视为找到，即使字面表达有所不同。

                        输入：
                        - 生成的答案（generated_answer）：{generated_answer}
                        - 召回内容（recalled_content）：{parsed_recall_content}

                        输出：
                        - search[0] 中是否存在：是/否
                        - 召回内容中是否存在：是/否

                        输出格式（JSON）：
                        {json_example}
                        """

        data = call_deepseek_api(system_prompt=system_prompt,user_prompt=user_prompt)
        output_data = get_results_response(data)
        print(output_data)
        datas.append(output_data)

    return datas


def write_wiki_collections_by_deepseek(file_path):

    sheet_name = 'Sheet1'  # 根据你的文件实际情况修改

    # 读取Excel文件
    try:
        df = pd.read_excel(file_path, sheet_name=sheet_name)

        # 遍历DataFrame的每一行
        for index, row in df.iterrows():
            try:
                # 解析JSON内容
                recall_result = json.loads(row['返回内容'])

                # 提取需要的字段并写入DataFrame
                df.at[index, 'top1准确性'] = recall_result.get('search_0_match', '')
                df.at[index, '召回内容准确性'] = recall_result.get('full_recall_match', '')
            except json.JSONDecodeError as e:
                print(f"JSON解析错误，行 {index} 内容：{row['返回内容']} - 错误信息：{e}")

        # 保存更新后的Excel文件
        output_file = 'updated_' + file_path
        df.to_excel(output_file, index=False)
        print(f"数据处理完成，文件已保存到 {output_file}")
    except FileNotFoundError as e:
        print(f"文件未找到：{e}")
    except Exception as e:
        print(f"发生错误：{e}")


def write_recall_to_new_excel(filepath, sheetname, datas):
    """
    将datas中的准确性结果写入到新的Excel文件中，并保留原始数据。
    文件名中加入时间戳避免覆盖。
    """
    try:
        # 读取原始Excel
        df = pd.read_excel(filepath, sheet_name=sheetname)

        # 检查列是否存在，不存在则新建
        if 'top1准确性' not in df.columns:
            df['top1准确性'] = ''
        if '召回内容准确性' not in df.columns:
            df['召回内容准确性'] = ''

        # 写入准确性数据
        for idx, result in enumerate(datas):
            if idx >= len(df):
                break
            df.at[idx, 'top1准确性'] = result.get('search_0_match', '')
            df.at[idx, '召回内容准确性'] = result.get('full_recall_match', '')

        # 构造新的文件名，加入时间戳
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        new_filename = Path(filepath).stem + f'_checked_{timestamp}.xlsx'
        new_filepath = str(Path(filepath).parent / new_filename)

        # 保存为新文件
        df.to_excel(new_filepath, index=False)
        print(f"写入完成，文件已保存到: {new_filepath}")

    except Exception as e:
        print(f"写入新Excel文件时发生错误: {e}")


if __name__ == '__main__':

    file_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\II\智能客服\wiki\wiki_query_collections_recall_II.xlsx"

    # 调用deepseek统计找回内容是否准确
    datas = exist_collections_by_deepseek(file_path)
    print(datas)
    write_recall_to_new_excel(file_path, 'Sheet4', datas)
    