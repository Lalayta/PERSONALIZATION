import os
import json
import ast
from openpyxl import load_workbook

# Excel 文件路径
xlsx_path = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_data\data_generator\base_profile\自定义新解析.xlsx"

# 列名
PROFILE_COL = "当前画像"
NEW_PROFILE_COL = "当前画像_JSON"  # 可选，新列保存 JSON

# 加载 Excel
wb = load_workbook(xlsx_path)
ws = wb.active

# 获取列索引
def get_column_index_by_name(ws):
    col_map = {}
    for col in range(1, ws.max_column + 1):
        header = ws.cell(row=1, column=col).value
        if header:
            col_map[str(header).strip()] = col
    return col_map

col_map = get_column_index_by_name(ws)

# 如果新列不存在，就添加一列
if NEW_PROFILE_COL not in col_map:
    ws.cell(row=1, column=ws.max_column + 1, value=NEW_PROFILE_COL)
    col_map[NEW_PROFILE_COL] = ws.max_column

# 遍历每一行，把 Python 字典字符串转成 JSON
for row in range(2, ws.max_row + 1):
    profile_str = ws.cell(row=row, column=col_map[PROFILE_COL]).value
    if not profile_str:
        continue
    try:
        # 用 ast.literal_eval 安全解析 Python 字典字符串
        profile_dict = ast.literal_eval(profile_str)
        # 转成合法 JSON 字符串
        profile_json = json.dumps(profile_dict, ensure_ascii=False)
        # 写回 Excel
        ws.cell(row=row, column=col_map[NEW_PROFILE_COL], value=profile_json)
    except Exception as e:
        print(f"行 {row} 解析失败: {e}")
        ws.cell(row=row, column=col_map[NEW_PROFILE_COL], value=f"ERROR: {e}")

# 保存 Excel
wb.save(xlsx_path)
print("✅ Excel 已更新完成")
