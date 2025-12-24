import os
import pandas as pd
import numpy as np

# -----------------------------
# 配置
# -----------------------------
INPUT_DIR = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\result\非结构化"
OUTPUT_SUMMARY = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\result\非结构化\整体字段召回率.xlsx"

# A + B
COLUMN_A_KEYWORDS = ["success", "pass", "ok", "实际召回推荐字段数"]
COLUMN_B_KEYWORDS = ["extra", "实际召回字段数"]

# C + D
COLUMN_C_KEYWORDS = ["total", "count", "all", "期望召回推荐字段数"]
COLUMN_D_KEYWORDS = ["extra_total", "期望召回字段数"]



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
    col_c = match_column(df, COLUMN_C_KEYWORDS)
    col_d = match_column(df, COLUMN_D_KEYWORDS)

    if None in (col_a, col_b, col_c, col_d):
        print(f"⚠ 文件 {filepath} 未找到完整目标列，跳过")
        return None

    a_sum = pd.to_numeric(df[col_a], errors="coerce").sum()
    b_sum = pd.to_numeric(df[col_b], errors="coerce").sum()
    c_sum = pd.to_numeric(df[col_c], errors="coerce").sum()
    d_sum = pd.to_numeric(df[col_d], errors="coerce").sum()

    numerator = a_sum + b_sum
    denominator = c_sum + d_sum
    ratio = numerator / denominator if denominator != 0 else np.nan

    result = {
        "file": os.path.basename(filepath),
        "folder": os.path.relpath(folder, INPUT_DIR),

        "column_A": col_a,
        "column_B": col_b,
        "column_C": col_c,
        "column_D": col_d,

        "A_sum": a_sum,
        "B_sum": b_sum,
        "C_sum": c_sum,
        "D_sum": d_sum,

        "A_plus_B": numerator,
        "C_plus_D": denominator,
        "ratio": ratio
    }

    return result


def main():
    results = []
    total_ab = 0
    total_cd = 0

    for root, dirs, files in os.walk(INPUT_DIR):
        for fname in files:
            if fname.endswith(".xlsx"):
                filepath = os.path.join(root, fname)
                print(f"处理文件：{filepath}")

                res = analyze_file(filepath, root)
                if res:
                    results.append(res)
                    total_ab += res["A_plus_B"]
                    total_cd += res["C_plus_D"]

    summary_df = pd.DataFrame(results)

    if total_cd != 0:
        summary_df = pd.concat(
            [
                summary_df,
                pd.DataFrame([{
                    "file": "ALL",
                    "folder": "ALL",
                    "column_A": "ALL",
                    "column_B": "ALL",
                    "column_C": "ALL",
                    "column_D": "ALL",
                    "A_plus_B": total_ab,
                    "C_plus_D": total_cd,
                    "ratio": total_ab / total_cd
                }])
            ],
            ignore_index=True
        )

    summary_df.to_excel(OUTPUT_SUMMARY, index=False)
    print(f"\n📁 已保存结果到：{OUTPUT_SUMMARY}")


if __name__ == "__main__":
    main()
