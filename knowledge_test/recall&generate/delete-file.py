import os
import logging

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

def delete_files_with_keyword(folder_path, keyword):
    """删除文件夹中包含关键字的文件"""
    if not os.path.exists(folder_path):
        logging.warning(f"文件夹不存在: {folder_path}")
        return

    deleted_count = 0
    for file_name in os.listdir(folder_path):
        if keyword in file_name:
            file_path = os.path.join(folder_path, file_name)
            try:
                os.remove(file_path)
                deleted_count += 1
                logging.info(f"已删除: {file_path}")
            except Exception as e:
                logging.warning(f"删除失败: {file_path} | {e}")

    logging.info(f"✅ 完成，共删除 {deleted_count} 个文件")

if __name__ == "__main__":
    folder = r"C:\Users\chenjialing\Desktop\recalltop1data\searchtop1\C1"
    keyword = "failure"
    delete_files_with_keyword(folder, keyword)
