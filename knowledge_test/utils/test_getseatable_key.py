import logging
from seatable_api import Base
import os

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# 配置参数
SERVER_URL = 'https://seatable.vemic.com/'  # 替换为你的服务器地址
API_TOKEN = '12ac28ea49970f306ac384b2d2a834aa7912c562'  # 替换为你的API令牌
TABLE_NAME = 'Table1'  # 替换为目标表名

# 初始化并认证
base = Base(API_TOKEN, SERVER_URL)
base.auth()

# 获取列信息
columns = base.list_columns(TABLE_NAME)

# 打印每一列的 name 和 key
logging.info(f"📋 表格《{TABLE_NAME}》中的列：")
for col in columns:
    logging.info(f"- 名称: {col['name']} → Key: {col['key']}")