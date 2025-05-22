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
                    你是一个AI助手，负责验证生成内容和标准答案在语义上是否一致,请严格按照json格式输出/no_think
                    """
    df = read_excel_columns(filepath,["标准答案","生成内容"],sheet_name="Sheet1")

    datas = []
    for idx,row in df.iterrows():
        print(f"开始读取第{idx}行数据")
        standard_answer = row['标准答案']
        generated_answer = row['生成内容']
        

        json_example = """
        {
            "semantics_match": "是" 或 "否"
        }
        """


        user_prompt = f"""
            你是一个 AI 助手，任务是判断“生成内容”是否和“标准答案”在语义上是一致的，即是否传达了相同的信息。

            【判断标准】
            请基于如下三条标准判断两段内容语义是否一致：
            1. 两者是否包含相同的核心要点（如关键操作步骤、流程顺序、事实性信息）；
            2. 虽然表述风格、语言顺序不同，但意思是否表达一致；
            3. 不要求逐字一致，但逻辑与信息传达应等效。

            ✅ 判定为“是”（语义一致），需满足：
            - 表达方式不同，但核心信息一致；
            - 所涉及步骤和意图大致相同；
            - 存在合理表达差异，但不会影响理解与实际使用。

            ❌ 判定为“否”（语义不一致），可出现：
            - 与标准答案无关；
            - 核心步骤缺失或顺序颠倒影响理解；
            - 存在事实性错误或误导性信息。

            输入：
            - 标准答案（recalled_content）：{standard_answer}
            - 生成内容（generated_answer）：{generated_answer}

            输出：
            请判断生成内容是否在语义上与标准答案一致。

            仅返回如下 JSON 格式：
            {json_example}/no_think
            """

        client = AIGCClient()
        data = client.call_api(model_type="chatgpt",system_prompt=system_prompt,user_prompt=user_prompt)
        # print("data",data)
        output_data = get_results_response(data,"chatgpt")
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
        if '生成的准确性' not in df.columns:
            df['生成的准确性'] = ''
        

        # 写入准确性数据
        for idx, result in enumerate(datas):
            if idx >= len(df):
                break
            df.at[idx, '生成的准确性'] = result.get('semantics_match', '')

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

    file_path = r"D:\project\knowledgerestesting_v3\knowledgerestesting\output\III\wiki_generate_collections_by_syncquery_checked_20250516_135949_checked_20250516_185109_checked_20250519_115829.xlsx"

    # 调用deepseek统计找回内容是否准确
    datas = exist_collections_by_model(file_path)

    write_recall_to_new_excel(file_path, 'Sheet1', datas)


## 运行指令
## python -m knowledgerestesting.scripts.personalization_interface.generator_precise_by_models
    