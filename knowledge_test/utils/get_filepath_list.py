"""
文件路径工具类
"""
import os
import sys
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from knowledge_test.utils.logger import Logger

logger = Logger.get_logger("FilePathUtil") # 初始化已有的日志工具类

class FilePathUtil:
    """
    文件路径工具类：判断路径是文件还是目录，并返回符合条件的文件列表。
    """

    @staticmethod
    def get_file_paths(file_fold_path: str,
                       extensions: Optional[List[str]] = None,
                       absolute: bool = True) -> List[str]:
        """
        根据输入路径获取文件列表：
        - 如果是文件，直接返回 [文件路径]
        - 如果是目录，返回目录下所有文件的路径（支持扩展名过滤）

        :param file_fold_path: 文件或目录路径
        :param extensions: 可选，指定文件扩展名过滤，例如 ['.pdf', '.docx']
        :param absolute: 是否返回绝对路径，默认 True，False 则返回相对路径
        :return: 文件路径列表
        """
        logger = Logger.get_logger("FilePathUtil")
        p = Path(file_fold_path)

        if not p.exists():
            logger.error(f"路径不存在: {file_fold_path} (请确认是文件还是目录)")
            raise FileNotFoundError(f"路径不存在: {file_fold_path}")

        # 统一扩展名格式
        if extensions:
            extensions = [ext.lower() if ext.startswith('.') else f".{ext.lower()}" for ext in extensions]

        def format_path(path: Path) -> str:
            return str(path.resolve()) if absolute else str(path)

        result_files: List[str] = []

        if p.is_file():
            logger.info(f"输入的是文件: {p}")
            if not extensions or p.suffix.lower() in extensions:
                result_files.append(format_path(p))
        elif p.is_dir():
            logger.info(f"输入的是目录: {p}, 开始遍历...")
            for file in p.rglob("*"):
                if file.is_file():
                    if not extensions or file.suffix.lower() in extensions:
                        result_files.append(format_path(file))

        logger.info(f"共获取到 {len(result_files)} 个文件")
        return result_files

    @staticmethod
    def get_file_info(file_fold_path: str,
                      extensions: Optional[List[str]] = None) -> List[dict]:
        """
        获取文件详细信息，包括完整路径、文件名、文件名（不含扩展名）、文件类型

        :param file_fold_path: 文件或目录路径
        :param extensions: 可选，指定文件扩展名过滤，例如 ['.pdf', '.docx']
        :return: 包含文件信息的字典列表
        """
        logger = Logger.get_logger("FilePathUtil")
        file_paths = FilePathUtil.get_file_paths(file_fold_path, extensions, absolute=True)

        file_info_list = []
        for file_path in file_paths:
            p = Path(file_path)
            file_info = {
                'full_path': file_path,
                'filename': p.name,
                'name_without_ext': p.stem,
                'extension': p.suffix.lstrip('.')
            }
            file_info_list.append(file_info)

        return file_info_list

    @staticmethod
    def print_file_info(file_fold_path: str,
                        extensions: Optional[List[str]] = None):
        """
        按照指定格式打印文件信息
        格式：
        完整路径
        文件名
        文件名（不含扩展名）
        文件类型

        :param file_fold_path: 文件或目录路径
        :param extensions: 可选，指定文件扩展名过滤
        """
        logger = Logger.get_logger("FilePathUtil")

        try:
            file_info_list = FilePathUtil.get_file_info(file_fold_path, extensions)

            for file_info in file_info_list:
                print(file_info['full_path'])
                print(file_info['filename'])
                print(file_info['name_without_ext'])
                print(file_info['extension'])
                print()  # 空行分隔

        except Exception as e:
            logger.error(f"处理文件信息时出错: {e}")
            raise

    @staticmethod
    def print_file_details(file_fold_path: str,
                          extensions: Optional[List[str]] = None):
        """
        按照指定格式输出文件详细信息
        输出格式（每个文件4行）：
        - 完整路径
        - 文件名（含扩展名）
        - 文件名（不含扩展名）
        - 文件扩展名

        :param file_fold_path: 文件或目录路径
        :param extensions: 可选，指定文件扩展名过滤
        """
        logger = Logger.get_logger("FilePathUtil")

        try:
            file_paths = FilePathUtil.get_file_paths(file_fold_path, extensions, absolute=True)

            for file_path in file_paths:
                p = Path(file_path)
                print(file_path)                    # 完整路径
                print(p.name)                       # 文件名（含扩展名）
                print(p.stem)                       # 文件名（不含扩展名）
                print(p.suffix.lstrip('.'))         # 文件扩展名（去掉点号）

        except Exception as e:
            logger.error(f"处理文件详细信息时出错: {e}")
            raise


# ========== 调用示例 ==========
if __name__ == "__main__":

    # # 示例 1：输入文件路径
    # file_path = r"data/input/picture/pic_test.docx"
    # try:
    #     files = FilePathUtil.get_file_paths(file_path, extensions=[".docx", ".pdf"])
    #     logger.info(f"文件模式输出结果: {files}")
    # except Exception as e:
    #     logger.error(f"处理文件时出错: {e}")

    # 示例 2：输入目录路径
    folder_path = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\input"
    try:
        files = FilePathUtil.get_file_paths(folder_path, extensions= [".doc", ".docx", ".pdf", ".txt", ".xlsx", ".xls", ".csv"])
        logger.info(f"目录模式输出结果: {files}")
    except Exception as e:
        logger.error(f"处理目录时出错: {e}")

    print("\n" + "="*60)
    print("按照指定格式输出文件详细信息:")
    print("="*60)

    # 示例 3：按照指定格式输出文件名称信息
    try:
        FilePathUtil.print_file_details(folder_path, extensions=[".doc", ".docx", ".pdf", ".txt", ".xlsx", ".xls", ".csv"])
    except Exception as e:
        logger.error(f"输出文件详细信息时出错: {e}")
