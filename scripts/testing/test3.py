import pandas as pd
import ast

# Excel路径和Sheet
excel_file = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\II\aiTesting\wiki\wiki_query_collection_need.xlsx"
sheet_name = "Sheet1"

# 读取数据
df = pd.read_excel(excel_file, sheet_name=sheet_name)

# 通用解析函数
def extract_fields(text, keys):
    try:
        if isinstance(text, str) and text.startswith("{") and text.endswith("}"):
            data = ast.literal_eval(text)
            return [data.get(k, "") for k in keys]
        else:
            return [""] * len(keys)
    except (ValueError, SyntaxError) as e:
        print(f"Error parsing row: {text} - {e}")
        return [""] * len(keys)

# 提取top1准确性字段
if "top1准确性" in df.columns:
    df[['Transformers', 'Sentence']] = df['top1准确性'].apply(lambda x: pd.Series(extract_fields(x, ['Transformers', 'Sentence'])))

# 提取召回内容准确性字段
if "召回内容准确性" in df.columns:
    df[['Transformers.1', 'Sentence.1']] = df['召回内容准确性'].apply(lambda x: pd.Series(extract_fields(x, ['Transformers.1', 'Sentence.1'])))

# 保存Excel
with pd.ExcelWriter(excel_file, mode='a', if_sheet_exists='replace') as writer:
    df.to_excel(writer, sheet_name=sheet_name, index=False)

print("Excel file updated successfully!")
