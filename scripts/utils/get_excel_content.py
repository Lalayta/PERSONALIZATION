# excel_utils/reader.py

import pandas as pd
from typing import Union, List

def read_excel_columns(
    file_path: str,
    columns: Union[str, List[str]],
    sheet_name: Union[int, str] = 0
) -> pd.DataFrame:
    """
    从 Excel 文件中读取指定列的数据。

    :param file_path: Excel 文件路径（支持 .xls, .xlsx）。
    :param columns: 需要读取的列名，可以是字符串（一个列名）或字符串列表（多个列名）。
    :param sheet_name: 要读取的 sheet，默认为第一个表（0），也可以传入 sheet 名称或索引。
    :return: 只包含指定列的 pandas.DataFrame。
    :raises: FileNotFoundError, ValueError（当列名不存在时）。
    使用示例：
    # 单列
    df1 = read_excel_columns("data.xlsx", "标题")

    # 多列
    df2 = read_excel_columns("data.xlsx", ["标题", "正文"])
    """
    if isinstance(columns, str):
        columns = [columns]

    try:
        df = pd.read_excel(file_path, sheet_name=sheet_name, usecols=columns)
    except FileNotFoundError:
        raise FileNotFoundError(f"找不到文件：{file_path}")
    except ValueError as e:
        raise ValueError(f"读取列时出错：{e}")
    return df