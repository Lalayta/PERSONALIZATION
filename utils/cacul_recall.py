import pandas as pd

def calculate_recall(df, column_names):
    """计算指定列的召回率"""
    recall_rates = {}
    total = len(df)
    
    for col in column_names:
        # 统一处理布尔值和数字类型
        correct = df[col].apply(lambda x: 
            1 if str(x).strip() in ['是', '1'] else 
            0 if str(x).strip() in ['否', '0'] else 
            None
        )
        valid_count = correct.count()  # 忽略空值
        recall = correct.sum() / valid_count if valid_count > 0 else 0
        recall_rates[col] = f"{recall:.2%}"
    
    return recall_rates


if __name__=="__main__":

    file_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\II\智能客服\wiki\wiki_query_collectins_checked_20250512_183331.xlsx"

    # 读取Excel文件
    df = pd.read_excel(file_path, sheet_name="Sheet1")

    # 指定需要统计的列（根据实际列名调整）
    target_columns = ["top1准确性"]  # 假设实际列名无".1"后缀

    # 计算召回率
    results = calculate_recall(df, target_columns)

    # 输出结果
    print("召回率统计结果：")
    for col, rate in results.items():
        print(f"- {col}: {rate}")