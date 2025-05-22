import datetime
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils import get_filepath_list
from utils.get_file_content import DocumentReader
from utils.get_excel_content import read_excel_columns
from utils.get_aigc_api import AIGCClient
from utils.get_results_response import get_results_response
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook


def exist_collections_by_model(filepath):


    system_prompt = """
                    你是一个AI助手，负责验证生成的答案是否存在于给定的召回内容中,请严格按照json格式输出/no_think
                    """
    df = read_excel_columns(filepath,["生成内容","召回内容"],sheet_name="Sheet1")

    datas = []
    for idx,row in df.iterrows():
        print(f"开始读取第{idx}行数据")
        generated_answer = row['生成内容']
        recall_content = row['召回内容']

        json_example = """
        {
            "search_0_match": "是" 或 "否",
            "full_recall_match": "是" 或 "否"
        }
        """

        user_prompt = f"""
                        你是一个AI助手，任务是验证生成的答案是否在召回内容中出现。 

                        任务要求：
                        1. 检查生成内容是否出现在召回内容的 "search[0]" 部分。
                        2. 如果在 "search[0]" 中未找到，再检查是否出现在整个召回内容中。
                        3. 只要关键词一致或者语义相近，即可视为找到，即使字面表达有所不同。
                        4. 如果内容不是标准的json格式，那么就使用获取到的第一个分割线以上的内容，处理逻辑与前面三个相同

                        输入：
                        - 生成内容（generated_answer）：{generated_answer}
                        - 召回内容（recalled_content）：{recall_content}

                        输出：
                        - search[0] 中是否存在：是/否
                        - 召回内容中是否存在：是/否

                        输出格式（JSON）：
                        {json_example}/no_think
                        """
        client = AIGCClient()
        data = client.call_api(model_type="qianwen",system_prompt=system_prompt,user_prompt=user_prompt)
        output_data = get_results_response(data,"qianwen")
        if isinstance(output_data, list) and len(output_data) == 1:
            output_data = output_data[0] 
        print(f"这个是返回的响应内容：{output_data}")
        datas.append(output_data)

    return datas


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

    file_path = r"D:\project\knowledgerestesting_v3\knowledgerestesting\output\III\wiki_generate_collections_by_syncquery_checked_20250516_135949_checked_20250516_185109.xlsx"

    # 调用deepseek统计找回内容是否准确
    datas = exist_collections_by_model(file_path)

    write_recall_to_new_excel(file_path, 'Sheet1', datas)


## 运行指令
## python -m knowledgerestesting.scripts.personalization_interface.judge_collections_by_deepseek
    