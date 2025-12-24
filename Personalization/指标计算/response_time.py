import os
import pandas as pd
import numpy as np

# -----------------------------
# 配置
# -----------------------------
INPUT_DIR = r"C:\Users\chenjialing\Desktop\RAG知识库\持续监测数据\20251222\测试QA\新增"
OUTPUT_SUMMARY = r"C:\Users\chenjialing\Desktop\RAG知识库\持续监测数据\20251222\测试QA\新增\res_result_total.xlsx"

# 响应时间关键词
RESPONSE_TIME_KEYWORDS = ["response_time", "响应时间", "rt", "latency_ms","elapsed_time_s"]




def is_response_time_column(col_name):
    col = str(col_name).lower()
    return any(k in col for k in RESPONSE_TIME_KEYWORDS)


def analyze_file(filepath, folder):
    df = pd.read_excel(filepath)

    

    target_cols = [col for col in df.columns if is_response_time_column(col)]

    if not target_cols:
        print(f"⚠ 文件 {filepath} 未找到响应时间列，跳过")
        return None, None

    file_results = []
    collected_series = []

    for col in target_cols:
        s = df[col].dropna()

        if len(s) == 0:
            print(f"⚠ 文件 {filepath} 的列 {col} 在过滤后无有效数据，跳过该列")
            continue

        collected_series.append(s)

        stats = {
            "file": os.path.basename(filepath),
            "folder": os.path.relpath(folder, INPUT_DIR),  # 子文件夹名
            "column": col,
            "mean": s.mean(),
            "std": s.std(),
            "P95": np.percentile(s, 95),
            "P99": np.percentile(s, 99),
            "count": len(s)
        }
        file_results.append(stats)

    if not file_results:
        return None, None

    return file_results, pd.concat(collected_series)




def main():
    all_results = []
    all_values = []

    # 遍历所有子文件夹
    for root, dirs, files in os.walk(INPUT_DIR):
        for fname in files:
            if fname.endswith(".xlsx"):
                filepath = os.path.join(root, fname)
                print(f"处理文件：{filepath}")

                file_results, values = analyze_file(filepath, root)  # ★ 传入 root

                if file_results:
                    all_results.extend(file_results)
                    all_values.append(values)


    summary_df = pd.DataFrame(all_results)

    # 计算总统计
    if all_values:
        all_values_concat = pd.concat(all_values).dropna()

        global_stats = {
            "file": "ALL",
            "column": "ALL",
            "mean": all_values_concat.mean(),
            "std": all_values_concat.std(),
            "P95": np.percentile(all_values_concat, 95),
            "P99": np.percentile(all_values_concat, 99),
            "count": len(all_values_concat)
        }

        summary_df = pd.concat([summary_df, pd.DataFrame([global_stats])], ignore_index=True)

    print("\n====== 统计结果汇总 ======")
    print(summary_df)

    summary_df.to_excel(OUTPUT_SUMMARY, index=False)
    print(f"\n📁 已保存汇总结果到：{OUTPUT_SUMMARY}")


if __name__ == "__main__":
    main()
