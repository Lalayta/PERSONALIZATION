import pandas as pd
import json

# 读取 Excel 文件
file_path = r"C:\Users\chenjialing\Desktop\文风情感解析-100-CH.xlsx"  # 替换为你的文件路径
df = pd.read_excel(file_path)

def compare_review(row):
    try:
        user_data_str = str(row['user_data'])
        user_data_json = json.loads(user_data_str)
        
        # 从 JSON 的 "text" 字段获取
        user_text_content = str(user_data_json.get('review_text', '')).strip()
        
        text_content = str(row['review_text']).strip()
        
        # 去掉所有空白字符再比较
        user_text_clean = ''.join(user_text_content.split())
        text_clean = ''.join(text_content.split())
        
        return 1 if user_text_clean == text_clean else 0
    except Exception as e:
        print('解析异常:', e)
        return 0



# 添加新列 'compare_result'
df['compare_result'] = df.apply(compare_review, axis=1)

# 写回原 Excel 文件
df.to_excel(file_path, index=False)

print("比对完成，结果已写回原文件。")
