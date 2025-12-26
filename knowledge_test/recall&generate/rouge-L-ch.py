import os
import jieba
from rouge import Rouge
import pandas as pd
import logging

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

rouge = Rouge()

def recalc_rouge_l(file_path):
    df = pd.read_excel(file_path)
    updated = False

    for i, row in df.iterrows():
        ref = str(row.get('standard_answer', '')).strip()
        gen = str(row.get('生成答案', '')).strip()
        if not ref or not gen:
            continue

        # 只更新空或为0的ROUGE-L
        if pd.isna(row.get('ROUGE-L')) or row.get('ROUGE-L') == 0:
            try:
                ref_tokens = " ".join(jieba.cut(ref))
                gen_tokens = " ".join(jieba.cut(gen))
                rouge_result = rouge.get_scores(gen_tokens, ref_tokens)[0]
                df.at[i, 'ROUGE-L'] = rouge_result["rouge-l"]["f"]
                updated = True
            except Exception as e:
                logging.warning(f"[ROUGE计算失败] 行{i+1}: {e}")

    if updated:
        df.to_excel(file_path, index=False)
        logging.info(f"✅ ROUGE-L 已更新: {file_path}")
    else:
        logging.info(f"ℹ️ 文件无需更新: {file_path}")


def recalc_rouge_folder(folder_path):
    """批量处理文件夹下所有Excel文件"""
    for file_name in os.listdir(folder_path):
        if file_name.endswith(".xlsx"):
            file_path = os.path.join(folder_path, file_name)
            logging.info(f"📂 处理文件: {file_name}")
            recalc_rouge_l(file_path)


if __name__ == "__main__":
    folder_path = r"C:\Users\chenjialing\Desktop\销售sim\gen-cover"
    recalc_rouge_folder(folder_path)
    logging.info("✅ 批量ROUGE-L计算完成！")
