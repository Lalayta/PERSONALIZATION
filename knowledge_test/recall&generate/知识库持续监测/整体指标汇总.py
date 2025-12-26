import os
import pandas as pd
import numpy as np
"""
========================================================================
多文件评估汇总脚本
========================================================================

功能概述：
-------------
本脚本用于对指定文件夹下的 Excel 文件（xlsx）进行结果汇总统计，统计指标包括：

1. 响应时间（响应时间列：RESP_TIME_COL）
   - 平均响应时间（Mean）
   - P95 响应时间（95th Percentile）
   - 标准差（Standard Deviation）

2. verify_result 列统计（VERIFY_COL）
   - verify_result=1 的占比，用于评估通过率

3. 覆盖率列统计（COVERAGE_COL）
   - 覆盖率均值，用于评估生成内容的覆盖情况

脚本流程：
-------------
1. 遍历输入目录 input_dir 下所有 xlsx 文件（忽略临时文件 ~\$ 开头）
2. 读取每个文件，并对响应时间、verify_result 和覆盖率列进行统计
3. 保存每个文件的统计结果到 results 列表
4. 汇总所有文件数据，计算整体指标（ALL 行）
5. 将结果保存到指定输出文件 output_file

配置说明：
-------------
- input_dir：待处理 Excel 文件夹路径
- output_file：汇总结果输出路径
- VERIFY_COL：用于统计通过率的列名
- RESP_TIME_COL：响应时间列名
- COVERAGE_COL：覆盖率列名

输出说明：
-------------
- 输出 Excel 文件包含每个文件的统计数据以及一行整体汇总（文件名=ALL）
- 输出列包括：
    - 文件名
    - 平均响应时间
    - P95响应时间
    - 响应时间标准差
    - verify_result=1占比
    - 覆盖率均值

示例：
-------------
python summary_statistics.py

========================================================================
"""

# ========= 配置 =========
input_dir = r""   # 上传评测结果目录
output_file = os.path.join(input_dir, "summary_result.xlsx")

# 列名（如与你的文件不一致，可在这里修改）
VERIFY_COL = "verify_result"
RESP_TIME_COL = "响应时间"
COVERAGE_COL = "覆盖率"
# ========================

results = []
all_data = []

for file in os.listdir(input_dir):
    if file.endswith(".xlsx") and not file.startswith("~$"):
        file_path = os.path.join(input_dir, file)
        df = pd.read_excel(file_path)
        df.columns = df.columns.str.strip()


        # 保存用于总体统计
        all_data.append(df)

        # 响应时间统计
        resp_time = df[RESP_TIME_COL].dropna()
        avg_resp = resp_time.mean()
        p95_resp = np.percentile(resp_time, 95)
        std_resp = resp_time.std()

        # verify_result = 1 占比
        verify_ratio = (df[VERIFY_COL] == 1).mean()

        # 覆盖率均值
        coverage_mean = df[COVERAGE_COL].mean()

        results.append({
            "文件名": file,
            "平均响应时间": avg_resp,
            "P95响应时间": p95_resp,
            "响应时间标准差": std_resp,
            "verify_result=1占比": verify_ratio,
            "覆盖率均值": coverage_mean
        })

# ================== 汇总所有文件 ==================
all_df = pd.concat(all_data, ignore_index=True)

resp_time_all = all_df[RESP_TIME_COL].dropna()
summary_row = {
    "文件名": "ALL",
    "平均响应时间": resp_time_all.mean(),
    "P95响应时间": np.percentile(resp_time_all, 95),
    "响应时间标准差": resp_time_all.std(),
    "verify_result=1占比": (all_df[VERIFY_COL] == 1).mean(),
    "覆盖率均值": all_df[COVERAGE_COL].mean()
}

results.append(summary_row)

# ================== 输出 ==================
result_df = pd.DataFrame(results)
result_df.to_excel(output_file, index=False)

print(f"统计完成，结果已保存至：{output_file}")
