"""
文件路径处理模块

功能：
1. 获取目录中指定格式的文件路径
2. 支持递归遍历和自定义文件类型
3. 完善的异常处理和日志记录
"""

import os
import logging
from typing import List, Tuple

# 模块配置
DEFAULT_EXTENSIONS = ('.docx', '.pdf', '.doc', '.txt')
LOGGER = logging.getLogger(__name__)

def is_supported_file(filename: str, extensions: Tuple[str] = DEFAULT_EXTENSIONS) -> bool:
    """检查文件是否属于支持的类型"""
    return filename.lower().endswith(extensions)

def get_supported_files(
    dir_path: str,
    extensions: Tuple[str] = DEFAULT_EXTENSIONS,
    recursive: bool = False
) -> List[str]:
    """
    获取目录中指定格式的文件路径列表
    
    :param dir_path: 目标目录路径
    :param extensions: 支持的文件后缀列表，默认包含文档类型
    :param recursive: 是否递归搜索子目录，默认False
    :return: 符合条件的文件绝对路径列表
    :raises FileNotFoundError: 当路径不存在时
    :raises NotADirectoryError: 当路径不是目录时
    """
    # 参数校验
    if not os.path.exists(dir_path):
        raise FileNotFoundError(f"路径不存在: {dir_path}")
    if not os.path.isdir(dir_path):
        raise NotADirectoryError(f"需要目录路径: {dir_path}")

    file_list = []
    try:
        for root, _, files in os.walk(dir_path):
            for file in files:
                if is_supported_file(file, extensions):
                    abs_path = os.path.join(root, file)
                    file_list.append(abs_path)
                    LOGGER.debug(f"找到匹配文件: {abs_path}")
            
            if not recursive:
                break
    except PermissionError as e:
        LOGGER.warning(f"无权限访问目录: {root}，错误信息: {str(e)}")
    
    return file_list