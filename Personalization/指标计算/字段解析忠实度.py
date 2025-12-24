import os
import pandas as pd
import numpy as np

# -----------------------------
# 配置
# -----------------------------
INPUT_DIR = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\result\非结构化"
OUTPUT_SUMMARY = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\result\结构化\非字段解析忠实度.xlsx"

# 目标列关键词（用于匹配“是否为1”的列）
TARGET_COLUMN_KEYWORDS = ["success", "flag", "result", "status", "捏造字段数"]


def is_target_column(col_name):
    """判断是否为目标列"""
    col = str(col_name).lower()
    return any(k in col for k in TARGET_COLUMN_KEYWORDS)


def analyze_file(filepath, folder):
    df = pd.read_excel(filepath)

    target_cols = [col for col in df.columns if is_target_column(col)]

    if not target_cols:
        print(f"⚠ 文件 {filepath} 未找到目标列，跳过")
        return None

    file_results = []

    for col in target_cols:
        s = df[col].dropna()

        if len(s) == 0:
            print(f"⚠ 文件 {filepath} 的列 {col} 无有效数据，跳过")
            continue

        total_count = len(s)
        one_count = (s == 0).sum()
        ratio = one_count / total_count

        stats = {
            "file": os.path.basename(filepath),
            "folder": os.path.relpath(folder, INPUT_DIR),
            "column": col,
            "total_count": total_count,
            "one_count": one_count,
            "one_ratio": ratio
        }

        file_results.append(stats)

    if not file_results:
        return None

    return file_results


def main():
    all_results = []
    all_total = 0
    all_one = 0

    # 遍历所有子文件夹
    for root, dirs, files in os.walk(INPUT_DIR):
        for fname in files:
            if fname.endswith(".xlsx"):
                filepath = os.path.join(root, fname)
                print(f"处理文件：{filepath}")

                file_results = analyze_file(filepath, root)

                if file_results:
                    all_results.extend(file_results)
                    for r in file_results:
                        all_total += r["total_count"]
                        all_one += r["one_count"]

    summary_df = pd.DataFrame(all_results)

    # 计算全局统计
    if all_total > 0:
        global_stats = {
            "file": "ALL",
            "folder": "ALL",
            "column": "ALL",
            "total_count": all_total,
            "one_count": all_one,
            "one_ratio": all_one / all_total
        }

        summary_df = pd.concat(
            [summary_df, pd.DataFrame([global_stats])],
            ignore_index=True
        )

    print("\n====== 统计结果汇总 ======")
    print(summary_df)

    summary_df.to_excel(OUTPUT_SUMMARY, index=False)
    print(f"\n📁 已保存汇总结果到：{OUTPUT_SUMMARY}")


if __name__ == "__main__":
    main()
