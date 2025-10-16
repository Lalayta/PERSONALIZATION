import os
import re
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
from knowledge_test.utils.get_aigc_api import AIGCClient
from langchain_core.messages import HumanMessage, SystemMessage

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


def get_checkout_list(file_list: List[str], suffix: str = "_checkout.xlsx") -> List[str]:
    """
    获取所有以 '_checkout.xlsx' 结尾的文件
    """
    return [f for f in file_list if f.endswith(suffix)]

def resolve_file_paths(input_path: str, extensions: List[str]) -> List[str]:
    """根据输入路径解析文件列表，只保留.pdf、.docx 和不以数字开头的.xlsx"""
    files = []
    if os.path.isdir(input_path):
        files = FilePathUtil.get_file_paths(input_path, extensions=extensions)
    elif os.path.isfile(input_path):
        files = [input_path] if any(input_path.endswith(ext) for ext in extensions) else []

    filtered_files = []
    for f in files:
        fname = os.path.basename(f)
        if f.endswith((".pdf", ".docx")):
            filtered_files.append(f)
        elif f.endswith(".xlsx") and not re.match(r"^\d", fname):  # 不是数字开头
            filtered_files.append(f)

    return filtered_files

if __name__ == "__main__":

    # 输入路径（目录或文件）
    input_path = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\output\knowledge_cut_compare"

    try:
        # 确定输出目录
        if os.path.isdir(input_path):
            output_dir = input_path
        else:
            output_dir = os.path.dirname(input_path)

        output_file = os.path.join(output_dir, "汇总结果.xlsx")

        # 如果汇总文件已存在且不为空，则跳过
        if os.path.exists(output_file):
            try:
                existing_df = pd.read_excel(output_file)
                if not existing_df.empty:
                    logger.info(f"{output_file} 已存在且有数据，跳过汇总生成")
                    checkout_list, all_data = [], []
                else:
                    logger.info(f"{output_file} 已存在但为空，将重新生成")
                    existing_df = None
            except Exception as e:
                logger.warning(f"读取 {output_file} 出错，将重新生成：{e}")
                existing_df = None
        else:
            existing_df = None

        if existing_df is None:  # 只有在不存在或为空时才执行
            if os.path.isdir(input_path):
                excel_file_path = FilePathUtil.get_file_paths(input_path, extensions=[".xlsx"])
            elif os.path.isfile(input_path):
                excel_file_path = [input_path] if input_path.endswith(".xlsx") else []
            else:
                excel_file_path = []
                logger.error(f"输入路径无效: {input_path}")

            checkout_list = get_checkout_list(file_list=excel_file_path)
            logger.info(f"一共获取到了 {len(checkout_list)} 个文件")

            all_data = []
            for file in checkout_list:
                df = modify_header(file)
                if not df.empty:
                    all_data.append(df)

            if all_data:
                final_df = pd.concat(all_data, ignore_index=True)
                final_df.to_excel(output_file, index=False)
                logger.info(f"汇总结果已保存到 {output_file}")
            else:
                logger.warning("没有生成任何汇总结果")
    except Exception as e:
        logger.error(f"处理目录时出错：{e}")

    """对文档进行复杂度分析并保存结果（即使中途报错也能写入已有数据）"""
    all_files = resolve_file_paths(input_path, [".xlsx", ".docx", ".pdf"])