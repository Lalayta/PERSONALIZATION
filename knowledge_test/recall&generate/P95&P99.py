import os
import pandas as pd
import numpy as np

# 要读取的文件夹路径（当前目录写 "."）
folder = r"C:\Users\chenjialing\Desktop\生成测试数据\gen-cover"

# 需要计算的列名（你可修改）
column_name = "响应时间"

all_values = []

# 遍历文件夹中的所有文件（不进入子目录）
for filename in os.listdir(folder):
    if filename.endswith(".xlsx"):
        file_path = os.path.join(folder, filename)

        print(f"正在读取文件：{file_path}")

        # 读取 Excel
        df = pd.read_excel(file_path)

        # 检查列是否存在
        if column_name not in df.columns:
            print(f"⚠️ 文件 {filename} 中没有列 '{column_name}'，跳过")
            continue

        # 追加非 NaN 值
        data = df[column_name].dropna()
        all_values.extend(data.values)

# 检查是否有数据
if len(all_values) == 0:
    print("❌ 没有任何有效数据可用于计算！")
else:
    # 转成 numpy array
    all_values = np.array(all_values)

    # 计算整体 P95 和 P99
    p95 = np.percentile(all_values, 95)
    p99 = np.percentile(all_values, 99)

    print("\n📊 整体计算结果：")
    print(f"P95: {p95}")
    print(f"P99: {p99}")

    # 输出到 Excel
    result_df = pd.DataFrame({
        "Metric": ["P95", "P99"],
        "Value": [p95, p99]
    })

    save_path = os.path.join(folder, "summary_overall_P95_P99.xlsx")
    result_df.to_excel(save_path, index=False)

    print(f"\n✅ 已输出整体结果到：{save_path}")
