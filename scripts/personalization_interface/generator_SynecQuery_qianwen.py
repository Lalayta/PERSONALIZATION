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
import json



def exist_collections_by_model(filepath):


    system_prompt = """
                    你是一个AI助手，负责通过问题生成相似问题，请严格按照json格式输出/no_think
                    """
    df = read_excel_columns(filepath,["问题"],sheet_name="Sheet1")

    datas = []
    for idx,row in df.iterrows():
        print(f"开始读取第{idx}行数据")
        query = row['问题']

        json_example = json.dumps({
                    "原始问题": query,
                    "相似问题": "请帮我转人工。"
                    }, ensure_ascii=False, indent=4)



        user_prompt = f"""
                        你是一个AI助手，任务是通过问题生成相似问题。 

                        任务要求：
                        1. 针对每个问题生成一个相应的相似问题。
                        

                        输入：
                        - 答案（query）：{query}

                        输出：
                        - 生成相应答案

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
        if '相似问题' not in df.columns:
            df['相似问题'] = ''


        # 写入准确性数据
        for idx, result in enumerate(datas):
            if idx >= len(df):
                break
            df.at[idx, '相似问题'] = result.get('相似问题', '')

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

    file_path = r"D:\project\knowledgerestesting_v4\output\II\智能客服\wiki\total_recall.xlsx"

    # 调用deepseek统计找回内容是否准确
    datas = exist_collections_by_model(file_path)

    write_recall_to_new_excel(file_path, 'Sheet1', datas)
    
    # df = read_excel_columns(file_path,["问题"],sheet_name="Sheet1")
    # print(df)

## 运行指令
## python -m knowledgerestesting.scripts.personalization_interface.generator_SynecQuery_qianwen