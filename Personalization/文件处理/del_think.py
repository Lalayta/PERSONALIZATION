import pandas as pd
import os
import re

# 设置文件夹路径和列名
folder_path = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\结构化-en-明确"
target_column = 'initialData'       # 指定需要处理的列名

# 遍历文件夹中的所有xlsx文件
for filename in os.listdir(folder_path):
    if filename.endswith('.xlsx'):
        file_path = os.path.join(folder_path, filename)
        
        # 读取Excel
        df = pd.read_excel(file_path)
        
        if target_column in df.columns:
            # 去掉 <think> 标签及其内部内容
            df[target_column] = df[target_column].astype(str).apply(
                lambda x: re.sub(r'<think>.*?</think>', '', x, flags=re.DOTALL)
            )
        
            # 保存修改后的文件（可以覆盖原文件或另存为新文件）
            df.to_excel(file_path, index=False)
            print(f'{filename} 处理完成')
        else:
            print(f'{filename} 中没有列 {target_column}')
