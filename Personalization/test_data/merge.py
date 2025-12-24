import os
import pandas as pd

# 指定要合并的目录
INPUT_DIR = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\结构化-en-明确\generated_descriptions"
# 输出文件
OUTPUT_FILE = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\结构化-en-明确\结构化-en-明确.xlsx"

def main():
    if not os.path.exists(INPUT_DIR):
        print(f"❌ 路径不存在: {INPUT_DIR}")
        return

    excel_files = [f for f in os.listdir(INPUT_DIR) if f.endswith(".xlsx")]

    if not excel_files:
        print(f"❌ 目录 {INPUT_DIR} 中没有找到 xlsx 文件")
        return

    df_list = []

    for file in excel_files:
        filepath = os.path.join(INPUT_DIR, file)
        print(f"读取：{filepath}")

        df = pd.read_excel(filepath)

        # 跳过空文件
        if df.empty:
            print(f"⚠ 文件 {file} 为空，跳过")
            continue

        df_list.append(df)

    if not df_list:
        print("❌ 没有可合并的数据")
        return

    # 垂直拼接
    merged_df = pd.concat(df_list, ignore_index=True)

    # 输出文件路径（保存在脚本所在目录）
    merged_df.to_excel(OUTPUT_FILE, index=False)

    print(f"\n🎉 合并完成！输出文件：{OUTPUT_FILE}")
    print(f"共合并 {len(df_list)} 个文件，最终行数：{len(merged_df)}")


if __name__ == "__main__":
    main()
