import pandas as pd
import glob
import os
import sys

def calc_relevant_ratio(input_folder):
    output_file = os.path.join(input_folder, "summary_relevant_ratio.xlsx")
    summary = []

    for file_path in glob.glob(os.path.join(input_folder, "*.xlsx")):
        file_name = os.path.basename(file_path)

        # 跳过汇总文件
        if file_name == "summary_relevant_ratio.xlsx":
            continue

        try:
            df = pd.read_excel(file_path)

            # 检查列存在性
            available_cols = [c for c in ["relevant_ids", "相关召回切片"] if c in df.columns]
            if len(available_cols) < 2:
                print(f"⚠️ 文件 {file_name} 不包含两列可比较，跳过。")
                continue

            total_rows = len(df)
            if total_rows == 0:
                print(f"⚠️ 文件 {file_name} 为空，跳过。")
                continue

            # --- 计算每列空列表比例 ---
            empty_ratio = {}
            for col in available_cols:
                df[col] = df[col].astype(str).str.strip()
                empty_count = (df[col] == "[]").sum()
                empty_ratio[col] = empty_count / total_rows

            # --- 判断 human 和 machine 列 ---
            sorted_cols = sorted(empty_ratio.items(), key=lambda x: x[1], reverse=True)  # 空列表比例多排前
            human_col = sorted_cols[0][0]
            machine_col = sorted_cols[1][0]

            # --- 重命名列 ---
            df = df.rename(columns={human_col: "human", machine_col: "machine"})

            # --- 保存修改后的文件（覆盖原文件） ---
            df.to_excel(file_path, index=False)

            # --- 计算汇总比例 ---
            human_check = (df["human"] != "[]").sum() / total_rows
            top5_success = (df["machine"] != "[]").sum() / total_rows

            # --- 获取文件名列 ---
            file_name_col = None
            if "file_name" in df.columns:
                non_nulls = df["file_name"].dropna()
                if len(non_nulls) > 0:
                    file_name_col = str(non_nulls.iloc[0]).strip()
            if not file_name_col:
                file_name_col = file_name

            # --- 记录结果 ---
            summary.append({
                "file_name": file_name_col,
                "human_check": round(human_check, 4),
                "top5成功率": round(top5_success, 4)
            })

            print(f"✅ {file_name}: human={human_col}, machine={machine_col}, human_check={human_check:.4f}, top5成功率={top5_success:.4f}")

        except Exception as e:
            print(f"❌ 处理文件 {file_name} 时出错: {e}")

    # --- 保存汇总结果 ---
    summary_df = pd.DataFrame(summary, columns=["file_name", "human_check", "top5成功率"])
    summary_df.to_excel(output_file, index=False)
    print(f"\n✅ 已保存结果到: {output_file}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        input_folder = sys.argv[1]
    else:
        input_folder = r"C:\Users\chenjialing\Desktop\recalltop1data\en_top5\C4\search-recall-check-result"

    if not os.path.isdir(input_folder):
        print(f"错误：输入路径不是文件夹或不存在: {input_folder}")
        sys.exit(1)

    calc_relevant_ratio(input_folder)
