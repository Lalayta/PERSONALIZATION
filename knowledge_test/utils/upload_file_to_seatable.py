import os
import logging
import mimetypes
import traceback
import time
from datetime import datetime
from seatable_api import Base

# === 配置 ===
API_TOKEN = '097362e6dd3218e66555c2a98f25d3a13381f7bd'               # ⚠️ 替换为你的实际 token
SERVER_URL = 'https://seatable.vemic.com/'   # ⚠️ 替换为你的 SeaTable 地址
TABLE_NAME = '知识库数据集'               # ⚠️ 替换为你的表名
FOLDER_PATH = r'D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen-07\input\覆盖场景\图片'                      # ⚠️ 本地文件夹路径
SUPPORTED_EXTENSIONS = {'.pdf', '.doc', '.docx', '.xlsx'}  # 支持的文件扩展名

# === 日志配置 ===
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

def initialize_seatable_connection():
    """初始化 SeaTable 连接"""
    try:
        base = Base(API_TOKEN, SERVER_URL)
        base.auth()
        logger.info("✅ 成功连接到 SeaTable")
        return base
    except Exception as e:
        logger.error(f"❌ 连接失败: {str(e)}")
        logger.error(traceback.format_exc())
        return None

def verify_table_exists(base, table_name):
    """验证表是否存在"""
    try:
        tables = base.list_tables()
        table_names = [table['name'] for table in tables]
        
        if table_name in table_names:
            logger.info(f"✅ 表 '{table_name}' 存在")
            return True
        else:
            logger.error(f"❌ 表 '{table_name}' 不存在")
            logger.info(f"可用表列表: {', '.join(table_names)}")
            return False
    except Exception as e:
        logger.error(f"❌ 获取表列表失败: {str(e)}")
        logger.error(traceback.format_exc())
        return False

def get_mime_type(filename):
    """获取文件的 MIME 类型"""
    mime_type, _ = mimetypes.guess_type(filename)
    return mime_type or 'application/octet-stream'

def upload_to_seatable(base, file_path):
    """上传文件到 SeaTable 并返回文件信息"""
    try:
        filename = os.path.basename(file_path)
        logger.info(f"开始上传: {filename}")
        
        # 上传文件 - 使用 'file' 类型（非图片）
        upload_result = base.upload_local_file(
            file_path=file_path,
            file_type='file'  # 指定为普通文件类型
        )
        
        if not upload_result or 'url' not in upload_result:
            logger.error(f"❌ 文件上传失败: {filename}")
            return None
            
        logger.info(f"✅ 上传成功: {filename}")
        return upload_result
    except Exception as e:
        logger.error(f"❌ 上传过程中出错: {str(e)}")
        logger.error(traceback.format_exc())
        return None

def create_table_row(base, file_path, upload_info):
    """在 SeaTable 中创建包含附件信息的行"""
    try:
        filename = os.path.basename(file_path)
        logger.info(f"这个是文件的名称{filename}")
        title = os.path.splitext(filename)[0]
        file_size = os.path.getsize(file_path)
        mime_type = get_mime_type(filename)
        
        # 确定文件类型（PDF 或 Word）
        if filename.lower().endswith('.pdf'):
            doc_type = 'PDF'
        elif filename.lower().endswith(('.doc', '.docx')):
            doc_type = 'Word'
        else:
            doc_type = 'Document'
        
        # === 自动递增索引号 ===
        all_rows = base.list_rows(TABLE_NAME)
        next_num = len(all_rows) + 1
        index_str = f"DOC-{next_num:04d}"  # 比如 DOC-0001

        # 确保多选列存在且是正确类型
        ensure_multiple_select_column(base, TABLE_NAME, '使用场景')
        
        file_source,label,file_name = extract_last_3_folders(file_path)
        # 构建附件列数据
        attachment = [{
            'name': filename,
            'url': upload_info['url'],
            'size': file_size,
            'type': mime_type
        }]
        
        # 构建行数据
        row_data = {
            '索引号': index_str,
            '文档类型': doc_type,
            '附件': attachment,
            '文件名称': filename,
            '文件大小': f"{file_size/1024:.2f} KB",
            '上传时间': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            '状态': '已上传',
            '使用场景': ['知识库'],
            # '文档来源': file_source,
            # '标签': label
            '文档来源': '图片',
            '标签': '图片'
        }
        
        # 添加行到表
        result = base.append_row(TABLE_NAME, row_data)
        
        if result:
            logger.info(f"✅ 已添加行: {title}")
            return True
        else:
            logger.error(f"❌ 添加行失败: {title}")
            return False
    except Exception as e:
        logger.error(f"❌ 创建行时出错: {str(e)}")
        logger.error(traceback.format_exc())
        return False

def ensure_multiple_select_column(base, table_name, column_name):
    """
    确保指定列是 Multiple Select 类型，如果不是则修改
    """
    logger.info(f"检测列类型: {column_name}")
    columns = base.list_columns(table_name)
    target_col = next((col for col in columns if col['name'] == column_name), None)
    
    if not target_col:
        logger.error(f"列 {column_name} 不存在，请先在 SeaTable 前端创建！")
        return False
    
    if target_col['type'] != 'multiple-select':
        logger.info(f"列 {column_name} 当前类型是 {target_col['type']}，尝试修改为 multiple-select")
        # 修改为 multiple-select, 默认添加一个选项
        options = {"options": [{"name": "知识库"}]}
        base.modify_column(
            table_name, 
            target_col['name'], 
            'multiple-select', 
            options=options
            )
        logger.info(f"✅ 已修改列 {column_name} 为 multiple-select")
    else:
        logger.info(f"列 {column_name} 已经是 multiple-select")
    return True

def extract_last_3_folders(path):
    """
    提取路径中的最后三个目录名
    """
    # 将路径拆分成列表
    parts = os.path.normpath(path).split(os.sep)
    
    if len(parts) >= 3:
        return parts[-3:]  # 返回最后三个
    else:
        return parts  # 如果不足三个，返回全部

def process_documents(base):
    """处理文件夹中的所有文档文件"""
    # 检查文件夹
    if not os.path.exists(FOLDER_PATH):
        logger.error(f"❌ 文件夹不存在: {FOLDER_PATH}")
        return False
    if not os.path.isdir(FOLDER_PATH):
        logger.error(f"❌ 路径不是文件夹: {FOLDER_PATH}")
        return False
    
    logger.info(f"开始处理文件夹: {FOLDER_PATH}")
    
    # 创建进度计数器
    total_files = 0
    success_count = 0
    skipped_count = 0
    error_files = []
    
    # 遍历文件夹
    for filename in os.listdir(FOLDER_PATH):
        file_path = os.path.join(FOLDER_PATH, filename)
        
        # 跳过目录
        if not os.path.isfile(file_path):
            continue
            
        # 检查文件扩展名
        _, ext = os.path.splitext(filename)
        ext = ext.lower()
        
        # 只处理支持的文档类型
        if ext not in SUPPORTED_EXTENSIONS:
            logger.warning(f"⚠️ 不支持的文件类型: {filename}，跳过")
            skipped_count += 1
            continue
            
        total_files += 1
        logger.info(f"处理文件 ({total_files}): {filename}")
        
        # 上传文件
        upload_info = upload_to_seatable(base, file_path)
        
        if not upload_info:
            error_files.append(filename)
            continue
            
        # 创建表行
        if create_table_row(base, file_path, upload_info):
            success_count += 1
        else:
            error_files.append(filename)
        
        # 添加延迟避免服务器限制
        time.sleep(1)
    
    # 生成报告
    logger.info("\n" + "="*50)
    logger.info(f"处理完成! 总数: {total_files}")
    logger.info(f"成功上传: {success_count}")
    logger.info(f"失败文件: {len(error_files)}")
    logger.info(f"跳过文件: {skipped_count}")
    
    if error_files:
        logger.info("\n失败文件列表:")
        for i, filename in enumerate(error_files, 1):
            logger.info(f"{i}. {filename}")
    
    return True

def main():
    """主函数"""
    # 初始化连接
    base = initialize_seatable_connection()
    if not base:
        return
    
    # 验证表存在
    if not verify_table_exists(base, TABLE_NAME):
        return
    
    # 处理文档
    process_documents(base)
    
    logger.info("✅ 脚本执行完成")

if __name__ == '__main__':
    # 初始化 MIME 类型数据库
    mimetypes.init()
    
    main()
