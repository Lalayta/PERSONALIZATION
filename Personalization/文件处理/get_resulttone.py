import pandas as pd
import json

# 1. 读取 Excel
input_file = r"C:\Users\chenjialing\Desktop\文风分类解析-100-EN.xlsx"
df = pd.read_excel(input_file)

# 2. JSON 所在列名
json_col = "更新画像"

# 3. 提取 review_text 的函数
def extract_review_text(json_str):
    try:
        data = json.loads(json_str)
        # 直接安全获取 basic_profile -> review_text -> value
        return data.get("basic_profile", {}).get("text_content", {}).get("value")
    except Exception as e:
        # 如果 JSON 无效或者结构不对，返回 None
        return None

# 4. 应用函数，新增 review_text 列
df["text_content"] = df[json_col].apply(extract_review_text)

# 5. 写回 Excel（覆盖原文件）
df.to_excel(input_file, index=False)

print("已成功写回原文件，新增列：review_text")
