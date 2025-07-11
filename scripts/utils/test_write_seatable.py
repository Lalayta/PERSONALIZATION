import enum
import logging
from seatable_api.constants import ColumnTypes
from seatable_api import Base
import os
import time

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

def create_recall_column():
    """创建名为'召回内容'的长文本列"""
    # ===== 配置区域 =====
    # 1. SeaTable认证配置
    SERVER_URL = 'https://seatable.vemic.com/'  # 替换为你的服务器地址
    API_TOKEN = '097362e6dd3218e66555c2a98f25d3a13381f7bd'  # 替换为你的API令牌
    TABLE_NAME = 'Table1'  # 替换为目标表名

    try:
        # 初始化并认证
        logging.info("🔄 正在连接SeaTable服务器...")
        base = Base(API_TOKEN, SERVER_URL)
        base.auth()
        logging.info("✅ 认证成功")

        # 1. 创建新行来触发列创建
        logging.info("🚀 创建临时行以触发列创建...")

        # result = base.rename_column(TABLE_NAME, '0000',"召回内容")
        column_name = "新字段"
        column_type = ColumnTypes.LONG_TEXT # 使用枚举值  # 可选类型如 text、long-text、number、date、single-select 等
        result = base.insert_column(TABLE_NAME, column_name, column_type)
        logging.info(result)


    except Exception as e:
        logging.info(f"❌ 操作失败: {str(e)}")
        return False


if __name__ == "__main__":
    # 执行创建操作
    logging.info("=" * 50)
    logging.info("SeaTable 长文本列创建工具")
    logging.info("=" * 50)

    success = create_recall_column()

    # 提供用户反馈
    if success:
        logging.info("\n🎉 操作成功完成！'召回内容'列已添加到表中")
    else:
        logging.info("\n💥 操作失败，请检查错误信息")
        logging.info("=" * 50)
        logging.info("故障排除指南:")
        logging.info("1. 检查SeaTable表名是否完全匹配")
        logging.info("2. 确认API令牌有编辑权限")
        logging.info("3. 尝试手动在SeaTable中创建列")
        logging.info("4. 检查网络连接是否正常")

    logging.info("\n操作结束")