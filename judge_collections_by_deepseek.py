import os
import re
import json
import datetime
from utils import get_filepath_list
from utils.get_file_content import DocumentReader
from utils.get_excel_content import read_excel_columns
from utils.get_deepseek_api import call_deepseek_api
from utils.get_chatgpt_api import call_chatgpt_api
from utils.get_qianwen_api import call_qianwen_api
from utils.get_results_response import get_results_response
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook


def exist_collections_by_deepseek_gpt(filepath):


    system_prompt = """
                    你是一个AI助手，负责验证生成的答案是否存在于给定的召回内容中,请严格按照json格式输出/no_think
                    """
    df = read_excel_columns(filepath,["generated_answer","召回内容"],sheet_name="Sheet3")

    datas = []
    for idx,row in df.iterrows():
        print(f"开始读取第{idx}行数据")
        generated_answer = row['generated_answer']
        recall_content = row['召回内容']
        # print(f"这是第{idx}行的内容，\ngenerated_answer：{generated_answer}\n，recall_content:{recall_content}\n")
        # try:
        #     parsed_recall_content = json.loads(recall_content)
        # except json.JSONDecodeError:
        #     print(f"第 {idx} 行 recall_content 无法解析为 JSON：{recall_content}")
        #     parsed_recall_content = {}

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
                        4. 如果内容不是标准的json格式，那么就使用获取到的第一个分割线以上的内容，处理逻辑与前面三个相同

                        输入：
                        - 生成的答案（generated_answer）：{generated_answer}
                        - 召回内容（recalled_content）：{recall_content}

                        输出：
                        - search[0] 中是否存在：是/否
                        - 召回内容中是否存在：是/否

                        输出格式（JSON）：
                        {json_example}/no_think
                        """

        data = call_qianwen_api(system_prompt=system_prompt,user_prompt=user_prompt)
        output_data = get_results_response(data,"qianwen")
        if isinstance(output_data, list) and len(output_data) == 1:
            output_data = output_data[0] 
        print(f"这个是返回的响应内容：{output_data}")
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

    file_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\II\智能客服\wiki\top1\Intelligent_customer_service_collections.xlsx"

    # 调用deepseek统计找回内容是否准确
    datas = exist_collections_by_deepseek_gpt(file_path)

    write_recall_to_new_excel(file_path, 'Sheet3', datas)
    