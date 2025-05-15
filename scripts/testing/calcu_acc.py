import pandas as pd

def calculate_accuracy_from_excel(file_path: str, column_name: str = "iscontain"):
    # 读取 Excel 文件
    df = pd.read_excel(file_path)

    # 去除空值
    df = df[df[column_name].notna()]

    # 统计总数与“是”的数量
    total = len(df)
    correct = (df[column_name] == "是").sum()

    # 计算准确率
    accuracy = correct / total if total > 0 else 0

    print(f"总样本数: {total}")
    print(f"正确数量（iscontain == '是'）: {correct}")
    print(f"准确率: {accuracy:.2%}")

    return accuracy

# 使用示例
file_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\II\aiTesting\wiki\accuracy\deepseek准确率.xlsx"
calculate_accuracy_from_excel(file_path)
