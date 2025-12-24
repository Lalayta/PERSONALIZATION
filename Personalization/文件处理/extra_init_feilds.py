import pandas as pd
import ast

# 读取 Excel 文件
file_path = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\结构化-en-明确\结构化-en-明确_result.xlsx"  # 原文件路径
df = pd.read_excel(file_path)

# 定义提取函数
def extract_config_info(config_str):
    try:
        # 将字符串转为字典
        config_dict = ast.literal_eval(config_str)
        # 提取所需字段
        function_summary = config_dict.get('function_summary', '')
        basic_fields = config_dict.get('basic_fields', [])
        # 转为字符串方便写入 Excel
        basic_fields_str = ', '.join(basic_fields)
        return pd.Series([function_summary, basic_fields_str])
    except Exception as e:
        return pd.Series(['', ''])

# 应用提取函数
df[['function_summary', 'basic_fields']] = df['config'].apply(extract_config_info)

# 覆盖原文件
df.to_excel(file_path, index=False)

print(f"处理完成，结果已写回 {file_path}")
