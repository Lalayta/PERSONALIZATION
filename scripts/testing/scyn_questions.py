import pandas as pd
from openpyxl import load_workbook


def process_similar_questions(input_file):
    # 读取Excel文件
    wb = load_workbook(input_file)
    ws = wb.active

    # 获取列头信息
    headers = [cell.value for cell in ws[1]]
    similar_start = headers.index("相似问题1")  # 定位相似问题起始列

    # 创建新工作簿
    new_wb = load_workbook(input_file)
    new_ws = new_wb.active
    new_ws.delete_rows(2, new_ws.max_row)  # 清空原有数据（保留标题）

    # 遍历原始数据行
    for row in ws.iter_rows(min_row=2, values_only=True):
        # 添加标准问题行
        base_data = list(row[:similar_start + 1])  # 取到答案列
        new_ws.append(base_data + [""] * (len(headers) - similar_start - 1))

        # 处理相似问题
        for col_idx in range(similar_start, len(headers)):
            if row[col_idx] and str(row[col_idx]).strip():
                # 创建新行数据
                new_row = [
                    row[col_idx],  # 标准问题
                    *row[1:similar_start],  # 分类数据
                    *[""] * (len(headers) - similar_start)  # 清空相似问题列
                ]
                new_ws.append(new_row)

    # 保存结果
    output_file = input_file.replace(".xlsx", "_processed.xlsx")
    new_wb.save(output_file)
    print(f"文件已生成：{output_file}")
    print(f"原始行数：{ws.max_row - 1} → 处理后行数：{new_ws.max_row - 1}")


if __name__ == "__main__":
    input_file = "D:\\Users\\zhuli1001\\pyprojects\\knowledgetesting\\knowledgeGen\\input\\II\\aiTesting\\pdf\\knowledage_ai_customer_service.xlsx"  # 修改为实际文件名
    process_similar_questions(input_file)