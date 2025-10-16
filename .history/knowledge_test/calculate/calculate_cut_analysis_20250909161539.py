import os
import sys
from dotenv import load_dotenv
from typing import List
import pandas as pd

# 1. 加载 .env 文件
load_dotenv()
# 2. 读取 PYTHONPATH 环境变量
python_path = os.getenv("PYTHONPATH")
# 3. 如果路径存在并且没在 sys.path 里，就加进去
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from knowledge_test.utils.logger import Logger
from knowledge_test.utils.get_filepath_list import FilePathUtil

logger = Logger.get_logger("calculate_cut_analysis")


def modify_header(file_path: str) -> pd.DataFrame:
    """
    修改第1列表头为 '检查方式' 并返回第一个sheet的DataFrame
    """
    try:
        df = pd.read_excel(file_path, sheet_name=0)

        # 修改第1列表头
        first_col = df.columns[0]
        if first_col != "检查方式":
            df.rename(columns={first_col: "检查方式"}, inplace=True)
            # 覆盖保存
            df.to_excel(file_path, index=False)
            logger.info(f"{file_path} 表头修改成功")

        df["来源文件"] = os.path.basename(file_path)
        return df

    except Exception as e:
        logger.error(f"处理文件 {file_path} 出错：{e}")
        return pd.DataFrame()


def get_checkout_list(file_list: List[str]) -> List[str]:
    """
    获取所有以 '_checkout.xlsx' 结尾的文件
    """
    return [f for f in file_list if f.endswith("_checkout.xlsx")]

def get_file_complex(file_list: List[str]) -> dict:

    



    return {}

if __name__ == "__main__":

    # 输入路径（目录或文件）
    input_path = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\output\knowledge_cut_compare"

    try:
        if os.path.isdir(input_path):
            excel_file_path = FilePathUtil.get_file_paths(input_path, extensions=[".xlsx"])
        elif os.path.isfile(input_path):
            excel_file_path = [input_path] if input_path.endswith(".xlsx") else []
        else:
            excel_file_path = []
            logger.error(f"输入路径无效: {input_path}")

        checkout_list = get_checkout_list(file_list=excel_file_path)
    except Exception as e:
        logger.error(f"处理目录时出错：{e}")
        checkout_list = []

    logger.info(f"一共获取到了 {len(checkout_list)} 个文件")

    all_data = []

    for file in checkout_list:
        df = modify_header(file)
        if not df.empty:
            all_data.append(df)

    if all_data:
        final_df = pd.concat(all_data, ignore_index=True)

        # 确定输出目录
        if os.path.isdir(input_path):
            output_dir = input_path
        else:
            output_dir = os.path.dirname(input_path)

        output_file = os.path.join(output_dir, "汇总结果.xlsx")
        final_df.to_excel(output_file, index=False)
        logger.info(f"汇总结果已保存到 {output_file}")
    else:
        logger.warning("没有生成任何汇总结果")
