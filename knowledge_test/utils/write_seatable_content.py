import os
import sys
import time
import requests
import urllib3
from dotenv import load_dotenv
load_dotenv()# 加载 .env文件
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0,python_path)
from seatable_api import Base
from seatable_api.constants import ColumnTypes
from typing import List, Dict, Union, Any
from knowledge_test.utils.logger import Logger

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logger = Logger.get_logger('AIGCClient')
# 禁止日志冒泡到 root，避免重复打印
logger.propagate = False

class InputSeaTableClient:
    def __init__(self, api_token: str, table_name: str, server_url: str = 'https://seatable.vemic.com/'):
        self.api_token = api_token
        self.table_name = table_name
        self.server_url = server_url.rstrip('/')
        self.base = None
        self.dtable_uuid = None
        self.authenticate()  # 初始化时自动认证

    def authenticate(self):
        """认证并获取dtable_uuid"""
        self.base = Base(self.api_token, self.server_url)
        self.base.auth()
        self.dtable_uuid = self.base.dtable_uuid

    def ensure_table_exists(self):
        """确保表存在，不存在则创建"""
        if not self.base:
            self.authenticate()

        # 获取所有表
        table_list = self.base.get_metadata().get('tables', [])
        table_names = [t['name'] for t in table_list]

        # 如果表不存在则创建
        if self.table_name not in table_names:
            logger.info(f"表格 [{self.table_name}] 不存在，正在创建...")
            self.base.add_table(self.table_name)
            return True
        return False

    def ensure_columns_exist(self, columns: Dict[str, str]):
        """
        确保所有列存在，不存在则创建
        :param columns: 列名到列类型的映射，如 {"问题": "text", "召回内容": "long-text"}
        """
        if not self.base:
            self.authenticate()

        # 确保表存在
        self.ensure_table_exists()

        # 获取已有列
        existing_columns = self.base.list_columns(self.table_name)
        existing_column_names = [col['name'] for col in existing_columns]

        # 创建缺失列
        for col_name, col_type in columns.items():
            if col_name not in existing_column_names:
                logger.info(f"列 [{col_name}] 不存在，正在添加({col_type})...")
                self.add_column(col_name, col_type)

    def add_column(self, col_name: str, col_type: str):
        """
        添加列（优先使用API方法，失败时使用直接API请求）
        :param col_name: 列名
        :param col_type: 列类型（text, long-text, number, date, datetime等）
        """
        # 映射列类型到SeaTable API接受的类型
        type_mapping = {
            "text": "text",
            "long-text": "long-text",
            "number": "number",
            "date": "date",
            "datetime": "datetime",
            "single-select": "single-select",
            "image": "image"
        }

        # 获取API接受的类型
        api_col_type = type_mapping.get(col_type, "text")

        try:
            # 尝试使用SeaTable API添加列
            if api_col_type == "long-text":
                self.base.insert_column(self.table_name, col_name, ColumnTypes.LONG_TEXT)
            elif api_col_type == "number":
                self.base.insert_column(self.table_name, col_name, ColumnTypes.NUMBER)
            elif api_col_type == "date":
                self.base.insert_column(self.table_name, col_name, ColumnTypes.DATE)
            elif api_col_type == "datetime":
                # 直接使用字符串类型
                self.base.insert_column(self.table_name, col_name, "datetime")
            elif api_col_type == "single-select":
                self.base.insert_column(self.table_name, col_name, ColumnTypes.SINGLE_SELECT)
            elif api_col_type == "image":
                self.base.insert_column(self.table_name, col_name, ColumnTypes.IMAGE)
            else:  # 默认为文本类型
                self.base.insert_column(self.table_name, col_name, ColumnTypes.TEXT)
            logger.info(f"✅ 列 [{col_name}]({col_type}) 创建成功")
            return True
        except Exception as e:
            logger.info(f"❌ SeaTable API创建列失败: {str(e)}，尝试直接API创建...")
            return self.add_column_via_api(col_name, api_col_type)

    def add_column_via_api(self, col_name: str, col_type: str, max_retries=3):
        """使用直接API请求添加列（带重试机制）"""
        for attempt in range(max_retries):
            try:
                # 修复API路径：/dtable/ → /dtables/
                url = f"{self.server_url}/api/v2.1/dtables/{self.dtable_uuid}/columns/"
                headers = {
                    'Authorization': f'Token {self.api_token}',
                    'Content-Type': 'application/json'
                }
                json_data = {
                    "table_name": self.table_name,
                    "column_name": col_name,
                    "column_type": col_type
                }

                logger.info(f"尝试 #{attempt + 1}: 创建列 {col_name} ({col_type})")
                response = requests.post(url, headers=headers, json=json_data, verify=False)

                if response.status_code == 201:
                    logger.info(f"✅ 使用API成功创建列 [{col_name}]({col_type})")
                    return True
                elif response.status_code == 404:
                    # 尝试备用API路径
                    return self.try_alternative_api(col_name, col_type)
                else:
                    error_msg = f"API返回错误: {response.status_code}, {response.text[:200]}"
                    logger.info(f"❌ {error_msg}")
                    raise Exception(error_msg)
            except Exception as e:
                logger.info(f"❌ API创建列失败: {str(e)}")
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt  # 指数退避
                    logger.info(f"等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                else:
                    logger.info(f"❌ 创建列失败，已达最大重试次数")
                    return False
        return False
    def append_row(self, row_data: Dict[str, str]):
        """添加单行数据，自动创建缺失列"""
        if not self.base:
            self.authenticate()

        # 确保所有需要的列都存在
        self.ensure_columns_exist({k: self.guess_column_type(v) for k, v in row_data.items()})

        # 添加行
        self.base.append_row(self.table_name, row_data)

    def try_alternative_api(self, col_name: str, col_type: str):
        """尝试备用API路径"""
        try:
            # 尝试使用旧版API路径
            url = f"{self.server_url}/api/v1/dtables/{self.dtable_uuid}/columns/"
            headers = {
                'Authorization': f'Token {self.api_token}',
                'Content-Type': 'application/json'
            }
            json_data = {
                "table_name": self.table_name,
                "column_name": col_name,
                "column_type": col_type
            }

            logger.info(f"尝试备用API路径: {url}")
            response = requests.post(url, headers=headers, json=json_data, verify=False)

            if response.status_code == 201:
                logger.info(f"✅ 使用备用API成功创建列 [{col_name}]({col_type})")
                return True
            else:
                error_msg = f"备用API返回错误: {response.status_code}, {response.text[:200]}"
                logger.info(f"❌ {error_msg}")
                raise Exception(error_msg)
        except Exception as e:
            logger.info(f"❌ 备用API创建列失败: {str(e)}")
            return False

    def append_rows(self, rows_data: List[Dict[str, str]]):
        """批量添加行数据，自动创建缺失列"""
        if not self.base:
            self.authenticate()

        # 收集所有列名
        all_keys = set()
        for row in rows_data:
            all_keys.update(row.keys())

        # 确保所有需要的列都存在
        self.ensure_columns_exist({k: self.guess_column_type(rows_data[0].get(k, "")) for k in all_keys})

        # 批量添加行
        self.base.batch_append_rows(self.table_name, rows_data)

    def update_row(self, row_id, update_data: Dict[str, str]):
        """更新指定行数据，自动创建缺失列"""
        if not self.base:
            self.authenticate()

        # 确保所有需要的列都存在
        self.ensure_columns_exist({k: self.guess_column_type(v) for k, v in update_data.items()})

        # 更新行
        self.base.update_row(self.table_name, row_id, update_data)

    def guess_column_type(self, value: str) -> str:
        """根据值内容猜测列类型"""
        if value is None:
            return "text"

        # 尝试转换为数字
        if isinstance(value, (int, float)):
            return "number"

        if isinstance(value, str):
            # 尝试转换为数字
            try:
                float(value)
                return "number"
            except (ValueError, TypeError):
                pass

            # 尝试解析为日期时间
            try:
                from dateutil import parser
                parser.parse(value)
                if len(value) > 10:  # 包含时间部分
                    return "text"
                return "date"
            except (ValueError, TypeError, ImportError):
                pass

            # 长文本判断
            if len(value) > 255:
                return "long-text"

        # 默认为文本
        return "text"

    def get_all_rows(self):
        """获取所有行数据"""
        if not self.base:
            self.authenticate()
        return self.base.list_rows(self.table_name)

    def print_rows(self):
        """打印所有行数据"""
        rows = self.get_all_rows()
        for idx, row in enumerate(rows):
            logger.info(f"行 {idx + 1}: {row}")


    def get_column_names(self):
        """获取表中所有列的名称列表"""
        if not self.base:
            self.authenticate()

        # 获取列定义信息
        columns = self.base.list_columns(self.table_name)

        # 提取列名
        return [col['name'] for col in columns]

    def batch_update_rows(
            self,
            rows_data: List[Dict[str, Any]],
            chunk_size: int = 100     
        ):

        if not self.base:
            self.authenticate()

        all_columns = set()
        normalized_updates = []      

        for item in rows_data:
            row_dict = item.get("row")
            if row_dict is None:
                raise ValueError("每项必须含 'row' 键")

            all_columns.update(row_dict.keys())
            normalized_updates.append({"row_id": item["row_id"], "row": row_dict})

        # 自动添加
        self.ensure_columns_exist({c: self.guess_column_type("") for c in all_columns})

        # 分块批量提交 
        for i in range(0, len(normalized_updates), chunk_size):
            chunk = normalized_updates[i:i + chunk_size]
            self.base.batch_update_rows(self.table_name, chunk)
            

if __name__ == '__main__':
    token = '14ae3c82ec669afd66ab20d343bf2a6ad7815441'
    table = '智能客服555'
    client = InputSeaTableClient(api_token=token, table_name=table)

    # 测试数据
    test_data = [
        {
            '问题': '如何退款',
            '召回内容': '退款流程：1.登录账户 2.进入订单页面 3.选择需要退款的订单 4.点击"申请退款"按钮 5.填写退款原因并提交 6.等待审核通过后，款项将在3-5个工作日内退回原支付账户。',
            '优先级': '1',
            '创建时间': '2023-06-15 14:30:00'
        },
        {
            '问题': '修改密码',
            '召回内容': '修改密码步骤：1.登录账户 2.点击右上角头像进入"账户设置" 3.选择"安全设置" 4.点击"修改密码" 5.输入当前密码和新密码 6.确认修改。注意：新密码需包含大小写字母和数字，长度至少8位。',
            '优先级': '2',
            '创建时间': '2023-06-16 09:15:00'
        }
    ]

    # 添加单行数据（自动创建缺失列）
    logger.info("\n添加单行数据:")
    client.append_row(test_data[0])

    # 批量添加行数据（自动创建缺失列）
    logger.info("\n批量添加行数据:")
    client.append_rows(test_data)

    # 更新行数据（自动创建缺失列）
    logger.info("\n更新行数据:")
    rows = client.get_all_rows()

    # 显示结果
    logger.info("\n当前表格内容:")
    client.print_rows()