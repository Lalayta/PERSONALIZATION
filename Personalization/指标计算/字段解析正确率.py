import os
import pandas as pd
import numpy as np

# -----------------------------
# 配置
# -----------------------------
INPUT_DIR = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\result\结构化"
OUTPUT_SUMMARY = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\result\结构化\解析字段正确率.xlsx"

# 目标列关键词（分别用于匹配 A 列 和 B 列）
COLUMN_A_KEYWORDS = ["success", "pass", "ok","正确解析字段数"]
COLUMN_B_KEYWORDS = ["total", "count", "all","解析字段总数"]


def match_column(df, keywords):
    """根据关键词匹配列名（匹配到第一个就返回）"""
    for col in df.columns:
        col_lower = str(col).lower()
        if any(k in col_lower for k in keywords):
            return col
    return None


def analyze_file(filepath, folder):
    df = pd.read_excel(filepath)

    col_a = match_column(df, COLUMN_A_KEYWORDS)
    col_b = match_column(df, COLUMN_B_KEYWORDS)

    if col_a is None or col_b is None:
        print(f"⚠ 文件 {filepath} 未找到目标列，跳过")
        return None

    # 转为数值，非数值自动变 NaN
    a_sum = pd.to_numeric(df[col_a], errors="coerce").sum()
    b_sum = pd.to_numeric(df[col_b], errors="coerce").sum()

    ratio = a_sum / b_sum if b_sum != 0 else np.nan

    result = {
        "file": os.path.basename(filepath),
        "folder": os.path.relpath(folder, INPUT_DIR),
        "column_A": col_a,
        "column_B": col_b,
        "A_sum": a_sum,
        "B_sum": b_sum,
        "A_div_B": ratio
    }

    return result


def main():
    results = []
    total_a = 0
    total_b = 0

    for root, dirs, files in os.walk(INPUT_DIR):
        for fname in files:
            if fname.endswith(".xlsx"):
                filepath = os.path.join(root, fname)
                print(f"处理文件：{filepath}")

                res = analyze_file(filepath, root)
                if res:
                    results.append(res)
                    total_a += res["A_sum"]
                    total_b += res["B_sum"]

    summary_df = pd.DataFrame(results)

    # 全局汇总
    if total_b != 0:
        summary_df = pd.concat(
            [
                summary_df,
                pd.DataFrame([{
                    "file": "ALL",
                    "folder": "ALL",
                    "column_A": "ALL",
                    "column_B": "ALL",
                    "A_sum": total_a,
                    "B_sum": total_b,
                    "A_div_B": total_a / total_b
                }])
            ],
            ignore_index=True
        )

    print("\n====== 汇总结果 ======")
    print(summary_df)

    summary_df.to_excel(OUTPUT_SUMMARY, index=False)
    print(f"\n📁 已保存结果到：{OUTPUT_SUMMARY}")


if __name__ == "__main__":
    main()
