import pandas as pd
import json

input_file = r"C:\Users\chenjialing\Downloads\文风情感解析-100-EH.xlsx"
output_file = r"C:\Users\chenjialing\Downloads\文风情感解析-100-EH.xlsx"

df = pd.read_excel(input_file)

if 'Text' not in df.columns:
    raise ValueError("Excel 中没有 'text' 列")

# 转换文本为 JSON 格式
df['Text'] = df['Text'].apply(lambda x: json.dumps({"review_text": str(x)}, ensure_ascii=False))

# 保存 Excel，指定 openpyxl 引擎
df.to_excel(output_file, index=False, engine='openpyxl')

print(f"处理完成，已保存到 {output_file}")
