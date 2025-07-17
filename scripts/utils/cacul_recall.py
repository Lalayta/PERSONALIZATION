import logging
import pandas as pd

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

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

    file_path = r"C:\Users\zhuli1001\Downloads\knowledage_ai_customer_service_total_verified_checked_20250513_201324.xlsx"

    # 读取Excel文件
    df = pd.read_excel(file_path, sheet_name="Sheet1")

    # 指定需要统计的列（根据实际列名调整）
    target_columns = ["top1准确性"]  # 假设实际列名无".1"后缀

    # 计算召回率
    results = calculate_recall(df, target_columns)

    # 输出结果
    logging.info("召回率统计结果：")
    for col, rate in results.items():
        logging.info(f"- {col}: {rate}")