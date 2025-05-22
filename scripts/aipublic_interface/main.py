"""
知识库文件上传与切割主程序
功能：
1. 调用 FileUploadClient 上传文件
2. 将上传结果传递给 KnowledgeCutClient 进行知识切割
3. 支持命令行参数配置和异常处理
"""

import ssl
import argparse
import logging
import os
from typing import Dict, Optional

# 设置全局忽略SSL证书错误
ssl._create_default_https_context = ssl._create_unverified_context

# 本地模块导入
from FileUploadClient import FileUploadClient
from KnowledgeCutClient import KnowledgeCutClient

# 默认支持的文件类型（可以集中维护）
SUPPORTED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.pdf', '.doc', '.docx', '.ppt', '.pptx', '.xls', '.xlsx'}

# 配置日志格式
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)

# 设置日志
logger = logging.getLogger(__name__)

def validate_file_path(file_path: str, allowed_extensions: set = SUPPORTED_EXTENSIONS) -> bool:
    """
    验证文件路径是否合法，支持动态设置允许的文件类型
    :param file_path: 要验证的文件路径
    :param allowed_extensions: 允许上传的文件扩展名集合（以点开头）
    :return: True 表示验证通过，False 表示验证失败
    """
    if not os.path.isfile(file_path):
        logger.error(f"文件不存在或路径无效: {file_path}")
        return False

    ext = os.path.splitext(file_path)[1].lower()
    if ext not in allowed_extensions:
        logger.error(f"不支持的文件类型: {ext}，允许类型包括: {', '.join(sorted(allowed_extensions))}")
        return False

    return True

def process_knowledge_pipeline(
    file_path: str,
    biz_type: str = '6',
    knowledge_base_id: int = 415,
    max_slice_length: int = 10
) -> Optional[Dict]:
    """
    完整的知识处理流水线
    :param file_path: 待处理文件路径
    :param biz_type: 业务类型 (默认6)
    :param knowledge_base_id: 知识库ID (默认415)
    :param max_slice_length: 最大切片长度 (默认10)
    :return: 包含完整处理结果的字典
    """
    try:
        # ==================== 第一阶段：文件上传 ====================
        logger.info(f"正在初始化上传客户端...")
        upload_client = FileUploadClient()
        
        logger.info(f"开始上传文件: {os.path.basename(file_path)}")
        upload_result = upload_client.upload_file(file_path, biz_type=biz_type)
        
        if not upload_result.get("ffs_id"):
            logger.error("文件上传失败，终止流程")
            return None

        # ==================== 第二阶段：知识切割 ====================
        # 复用上传客户端的 session 保持连接一致性
        logger.info("正在初始化知识切割客户端...")
        cut_client = KnowledgeCutClient(session=upload_client.session)
        
        logger.info("启动知识切割流程...")
        cut_result = cut_client.knowledge_cut(
            upload_result,
            knowledge_base_id=knowledge_base_id,
            max_slice_length=max_slice_length
        )

        # ==================== 结果整合 ====================
        return {
            "upload_result": upload_result,
            "cut_result": cut_result,
            "success": cut_result.get("code", 1) == 0  # 根据实际接口返回码调整
        }

    except Exception as e:
        logger.exception(f"处理流程异常: {str(e)}")
        return None

def main():
    """命令行入口函数"""
    parser = argparse.ArgumentParser(description='知识库文件处理工具')
    parser.add_argument(
        '-f', '--file',
        required=True,
        help='待处理的 Excel 文件路径'
    )
    parser.add_argument(
        '-b', '--biz-type',
        default='6',
        help='业务类型标识符 (默认: 6)'
    )
    parser.add_argument(
        '-k', '--knowledge-base',
        type=int,
        default=415,
        help='目标知识库ID (默认: 415)'
    )
    parser.add_argument(
        '-s', '--slice-length',
        type=int,
        default=10,
        help='知识切片最大长度 (默认: 10)'
    )
    
    args = parser.parse_args()

    # 前置校验
    if not validate_file_path(args.file):
        return

    # 执行处理流程
    final_result = process_knowledge_pipeline(
        file_path=args.file,
        biz_type=args.biz_type,
        knowledge_base_id=args.knowledge_base,
        max_slice_length=args.slice_length
    )

    # 结果输出
    if final_result and final_result["success"]:
        logger.info("\n处理成功!\n上传结果: %s\n切割结果: %s",
            final_result["upload_result"],
            final_result["cut_result"]
        )
    else:
        logger.error("处理失败，请检查日志")

if __name__ == "__main__":
    # python main.py -f ../../input/your_file.xlsx
    # python main.py -f input.xlsx -b 6 -k 415 -s 20
    main()