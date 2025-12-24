import os
import pandas as pd

def batch_rename_column(root_dir, old_name="custom_fields", new_name="custom_profile"):
    """
    批量遍历 root_dir（包含子文件夹），
    将所有 .xlsx 文件中列名 old_name 重命名为 new_name。
    """

    for folder, subfolders, files in os.walk(root_dir):
        for file in files:
            if file.endswith(".xlsx") and not file.startswith("~$"):  # 跳过临时文件
                file_path = os.path.join(folder, file)
                print(f"Processing: {file_path}")

                try:
                    df = pd.read_excel(file_path)

                    # 如果有该列再改名
                    if old_name in df.columns:
                        df.rename(columns={old_name: new_name}, inplace=True)
                        df.to_excel(file_path, index=False)
                        print(f"✔ Renamed column {old_name} → {new_name}")
                    else:
                        print(f"✘ Column '{old_name}' not found in {file}")
                except Exception as e:
                    print(f"Error processing {file_path}: {e}")


# 使用示例
if __name__ == "__main__":
    folder_path = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_data\data_generator\custom_config"   # ← 修改为你的文件夹路径
    batch_rename_column(folder_path, old_name="custom_fields", new_name="custom_profile")
