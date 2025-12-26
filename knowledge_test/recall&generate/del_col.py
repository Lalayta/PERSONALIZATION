import os
import pandas as pd

# 需要保留的列
keep_columns = [
    "knowledge_id", "file_name", "standard_answer", "生成答案",
    "响应时间", "接口JSON", "verify_result", "覆盖率",
    "BLEU-1", "BLEU-2", "BLEU-3", "BLEU-4",
    "ROUGE-L", "BERTScore", "余弦相似度",
    "question","query"
]

metric_columns = [
    "BLEU-1", "BLEU-2", "BLEU-3", "BLEU-4",
    "ROUGE-L", "BERTScore", "余弦相似度","覆盖率"
]

# 输入文件夹路径（原地覆盖）
folder = r"C:\Users\chenjialing\Desktop\生成测试数据\对比测试数据"

summary_rows = []   # 用于保存每个文件的统计
total_df_list = []  # 全部文件合并用于整体统计

# 遍历文件夹
for file in os.listdir(folder):
    if file.endswith(".xlsx") and file != "summary.xlsx":
        file_path = os.path.join(folder, file)
        print(f"Processing: {file}")

        # 读取 Excel
        df = pd.read_excel(file_path)

        # 删除 query 为空的行
        df = df[~df["file_name"].isna() & (df["file_name"].astype(str).str.strip() != "")]
        #df = df[~df["question"].isna() & (df["question"].astype(str).str.strip() != "")]
        # 只保留存在的指定列
        exist_cols = [col for col in keep_columns if col in df.columns]
        df = df[exist_cols]

        # 覆盖保存
        df.to_excel(file_path, index=False)

        # 计算 verify_result == 1 占比
        if "verify_result" in df.columns:
            verify_rate = df["verify_result"].eq(1).mean()
        else:
            verify_rate = None

        # 计算各个 metric 的均值
        metrics_mean = df[metric_columns].mean(numeric_only=True)

        # 添加到每文件的 summary
        summary_row = {
            "file_name": file,
            "verify_result_1_ratio": verify_rate
        }
        summary_row.update(metrics_mean.to_dict())
        summary_rows.append(summary_row)

        # 收集用于整体统计
        total_df_list.append(df)

print("逐文件处理完成，开始生成 summary 文件...")

# ======= 整体统计 =======
if total_df_list:
    total_df = pd.concat(total_df_list, ignore_index=True)

    overall_verify_rate = total_df["verify_result"].eq(1).mean()

    overall_metrics = total_df[metric_columns].mean(numeric_only=True)

    overall_row = {
        "file_name": "OVERALL",
        "verify_result_1_ratio": overall_verify_rate
    }
    overall_row.update(overall_metrics.to_dict())

    # 加入 summary_rows
    summary_rows.append(overall_row)

# 转 DataFrame
summary_df = pd.DataFrame(summary_rows)

# 输出文件
summary_path = os.path.join(folder, "summary.xlsx")
summary_df.to_excel(summary_path, index=False)

print(f"全部处理完成！summary.xlsx 已生成：\n{summary_path}")
