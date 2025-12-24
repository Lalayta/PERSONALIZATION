import os
import pandas as pd

# -----------------------------
# 配置
# -----------------------------
INPUT_DIR = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\result\结构化"
OUTPUT_SUMMARY = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\result\结构化\捏造.xlsx"

TARGET_COLUMN = "捏造字段数"  # 要统计的列名

def analyze_file(filepath):
    df = pd.read_excel(filepath)
    if TARGET_COLUMN not in df.columns:
        print(f"⚠ 文件 {filepath} 未找到列 {TARGET_COLUMN}，跳过")
        return None, None

    col_series = df[TARGET_COLUMN].astype(str).str.strip()
    true_mask = col_series == "0"

    file_stats = {
        "file": os.path.basename(filepath),
        "true_ratio": true_mask.mean()
    }

    return file_stats, true_mask

def main():
    all_results = []
    total_true = 0
    total_count = 0

    for root, dirs, files in os.walk(INPUT_DIR):
        for fname in files:
            if fname.endswith(".xlsx"):
                filepath = os.path.join(root, fname)
                file_stats, true_mask = analyze_file(filepath)
                if file_stats:
                    all_results.append(file_stats)
                    total_true += true_mask.sum()
                    total_count += len(true_mask)

    # 每个文件的 true 比例
    summary_df = pd.DataFrame(all_results)

    # 整体 true 比例
    overall_ratio = total_true / total_count if total_count > 0 else 0
    print("\n====== 每个文件 true 比例 ======")
    print(summary_df)
    print(f"\n整体 true 比例: {overall_ratio:.4f}")

    # 保存 Excel
    summary_df.to_excel(OUTPUT_SUMMARY, index=False)
    print(f"\n📁 已保存每个文件统计结果到：{OUTPUT_SUMMARY}")

if __name__ == "__main__":
    main()
