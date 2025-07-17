import logging
from seatable_api import Base

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

class SeaTableClient:
    def __init__(self, api_token: str, table_name: str, server_url: str = 'https://seatable.vemic.com/'):
        """
        初始化 SeaTable 客户端

        :param api_token: 用户的 API Token
        :param table_name: 要操作的表格名称
        :param server_url: SeaTable 服务器地址（默认：https://seatable.vemic.com/）
        """
        self.api_token = api_token
        self.table_name = table_name
        self.server_url = server_url.rstrip('/')
        self.base = None
        self.authenticate()

    def authenticate(self):
        """
        初始化 Base 并认证
        """
        self.base = Base(self.api_token, self.server_url)
        self.base.auth()

        # 添加 list_rows 方法

    def list_rows(self):
        """获取表的所有行"""
        return self.base.list_rows(self.table_name)

    def get_all_rows(self):
        """
        获取表中所有行的数据
        :return: 行数据列表
        """
        if not self.base:
            self.authenticate()
        return self.base.list_rows(table_name=self.table_name)
    
    def get_column_values(self, column_names):
        """
        获取指定列或多列的所有值

        :param column_names: 列名字符串 或 字符串列表，如 'column9' 或 ['column9', 'column3']
        :return: 
            - 单列：返回值列表 [val1, val2, ...]
            - 多列：返回字典列表 [{'column9': val1, 'column3': val2}, ...]
        """
        if not self.base:
            self.authenticate()

        rows = self.get_all_rows()

        # 如果是单列，返回值列表
        if isinstance(column_names, str):
            return [row[column_names] for row in rows if column_names in row and row[column_names] is not None]
        
        # 多列，返回包含指定列的字典列表
        elif isinstance(column_names, list):
            result = []
            for row in rows:
                filtered_row = {col: row[col] for col in column_names if col in row and row[col] is not None}
                if filtered_row:  # 跳过全空的行
                    result.append(filtered_row)
            return result


    def print_rows(self):
        """
        打印所有行数据
        """
        rows = self.get_all_rows()
        for row in rows:
            logging.info(row)

# 示例用法
if __name__ == '__main__':
    # 用户输入部分
    token = '81ecc3a8e29dd4e5c4f8af8b450a3831f51f2b53'
    table = '智能客服-相似问题'
    # 可选自定义 server_url
    client = SeaTableClient(api_token=token, table_name=table)

    # 获取单列
    # col_data = client.get_column_values('问题')
    # print("单列 column9 内容：")
    # print(col_data)

    # 获取多列
    multi_col_data = client.get_column_values(['问题', '相似问题'])
    logging.info("多列 column9 和 column3 内容：")
    logging.info(multi_col_data)