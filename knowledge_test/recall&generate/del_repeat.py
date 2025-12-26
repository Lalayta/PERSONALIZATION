import os
from glob import glob
import pandas as pd
import chardet

# ====== 可自定义部分 ======
folder = r"C:\Users\chenjialing\Desktop\recalltop1data\中文\生成\gen_recall-slice\C2"
key_columns = ['file_name', 'query']  # 用于判断重复的列名

# ==========================


def read_csv_auto(file_path):
    """自动检测编码并安全读取 CSV"""
    with open(file_path, 'rb') as f:
        raw = f.read(200000)
        encoding = chardet.detect(raw)['encoding'] or 'utf-8'
    try:
        return pd.read_csv(file_path, encoding=encoding)
    except Exception:
        with open(file_path, 'r', encoding=encoding, errors='ignore') as f:
            text = f.read()
        from io import StringIO
        return pd.read_csv(StringIO(text))


# 获取所有 CSV 和 XLSX 文件
files = glob(os.path.join(folder, "*.csv")) + glob(os.path.join(folder, "*.xlsx"))

if not files:
    print("❌ 未找到任何 CSV 或 Excel 文件！")

for file in files:
    ext = os.path.splitext(file)[-1].lower()
    try:
        if ext == '.csv':
            df = read_csv_auto(file)
        else:
            df = pd.read_excel(file, engine='openpyxl')

        df.columns = df.columns.str.strip()  # 去掉列名空格

        # 检查列是否存在
        if not all(col in df.columns for col in key_columns):
            print(f"⚠️ {os.path.basename(file)} 缺少列 {key_columns}，已跳过")
            continue

        before = len(df)
        df = df.drop_duplicates(subset=key_columns, keep='first')  # 删除重复，仅保留首条
        after = len(df)

        # ✅ 在原文件上覆盖保存
        if ext == '.csv':
            df.to_csv(file, index=False, encoding='utf-8-sig')
        else:
            df.to_excel(file, index=False, engine='openpyxl')

        print(f"✅ {os.path.basename(file)} 去重完成：删除 {before - after} 条")

    except Exception as e:
        print(f"❌ 文件 {os.path.basename(file)} 处理失败: {e}")

print("🎉 所有文件已处理完成！")
