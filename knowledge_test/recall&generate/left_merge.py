import pandas as pd

# 读取两个 xlsx
dfA = pd.read_excel(r"C:\Users\chenjialing\Desktop\销售sim\gen-cover\销售问答QA.xlsx")
dfB = pd.read_excel(r"C:\Users\chenjialing\Desktop\销售sim\f-qa\f_api_results.xlsx")

# 指定按哪些列对齐，如 ["id"] 或 ["name", "date"]
key_cols = ["qa_id"]

# 按 key 列合并，以 A 为准（left join）
df_merged = dfA.merge(dfB, on=key_cols, how="left")

# 导出结果
df_merged.to_excel(r"C:\Users\chenjialing\Desktop\销售sim\f-qa\merged.xlsx", index=False)
