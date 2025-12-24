import os
import pandas as pd

# -------------------------------
# 配置
# -------------------------------
DIRECTORY = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_data\function_data"          # 要查找的目录
COLUMN_NAME = "configId"     # 目标列名
TARGET_VALUE = "functiontest-20251204-a2177d89"         # 匹配的值


def find_and_print_rows():
    excel_files = [f for f in os.listdir(DIRECTORY) if f.endswith(".xlsx")]

    if not excel_files:
        print("❌ 指定目录中没有找到 Excel 文件")
        return

    found_any = False

    for file in excel_files:
        file_path = os.path.join(DIRECTORY, file)
        df = pd.read_excel(file_path)

        if COLUMN_NAME not in df.columns:
            print(f"⚠ 文件 {file} 缺少列：{COLUMN_NAME}")
            continue

        matched = df[df[COLUMN_NAME] == TARGET_VALUE]

        if not matched.empty:
            found_any = True
            print(f"\n==============================")
            print(f"✔ 文件：{file} 中找到 {len(matched)} 行匹配")
            print("==============================")
            print(matched.to_string(index=False))  # 美观打印 DataFrame

    if not found_any:
        print("\n❌ 未找到任何匹配的记录")


# -------------------------------
# 主入口
# -------------------------------
if __name__ == "__main__":
    find_and_print_rows()
