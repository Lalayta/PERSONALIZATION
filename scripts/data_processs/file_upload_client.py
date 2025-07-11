import os
import sys
import logging
import json
import requests
import pandas as pd
from pathlib import Path
from urllib3.exceptions import InsecureRequestWarning

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# 禁用 SSL 证书验证警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

class FileUploadClient:
    def __init__(self, config_path=None):
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")) # “os.path.abspath” 是 Python 中 “os.path” 模块下的一个函数。它的作用是将指定的路径转换为绝对路径。
        if config_path is None:
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        self.config = self.load_config(config_path)
        self.session = requests.Session()
        self.session.headers.update(self.config.get("headers", {}))
        self.session.proxies.update(self.config.get("proxies", {}))
        self.base_url = self.config.get("base_url", "https://aipublic.vemic.com")

    @staticmethod
    def load_config(config_path) -> dict:
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            logging.info(f"[错误] 配置文件不存在: {config_path}")
            return {}
        except json.JSONDecodeError as e:
            logging.info(f"[错误] 配置文件格式错误: {e}")
            return {}

    def check_excel_type(self, file_path: str) -> str:
        """判断 Excel 文件是否符合 QA 格式"""
        try:
            df = pd.read_excel(file_path, nrows=1)
            expected_headers = ['标准问题', '一级分类', '二级分类', '三级分类', '答案', '相似问题1', '相似问题2', '相似问题3', '相似问题4']
            if list(df.columns[:len(expected_headers)]) == expected_headers:
                return "qa"
            else:
                return "knowledge"
        except Exception as e:
            logging.info(f"[错误] Excel 读取失败: {e}")
            return "knowledge"

    def upload_file(self, file_path: str, biz_type: str = '6') -> dict:
        """上传文件并返回相关信息"""
        upload_url = f"{self.base_url}/file/upload"
        payload = {'bizType': biz_type}

        if not os.path.exists(file_path):
            logging.info(f"[错误] 文件不存在: {file_path}")
            return {}

        # os.path.basename 是 Python 中 os.path 模块的一个函数，它用于从完整的文件路径中提取出文件名部分。
        file_name = os.path.basename(file_path)
        name = os.path.splitext(file_name)[0]  # 新增：不带扩展名
        # Path(file_path).suffix 会获取文件路径对应的文件扩展名部分
        file_type = Path(file_path).suffix.lower().strip(".")

        try:
            with open(file_path, 'rb') as file:
                files = {'file': (file_name, file, 'application/octet-stream')}
                response = self.session.post(upload_url, data=payload, files=files, verify=False)
                logging.info(f"{response}")
                response.raise_for_status()
                data = response.json()
                ffs_id = data.get("data", {}).get("ffsId", "")

                storageForm = ""
                if file_type in ["xls", "xlsx"]:
                    storageForm = self.check_excel_type(file_path)

                return {
                    "ffs_id": ffs_id,
                    "name": name,
                    "type": file_type,
                    "file_name": file_name,
                    "storageForm": storageForm
                }

        except requests.RequestException as e:
            logging.info(f"[错误] 文件上传失败: {e}")
            return {}

if __name__ == "__main__":
    path = r"D:\project\knowledgerestesting_v7 - 副本\input\I\7000\7000服务号.docx"

    client = FileUploadClient()
    result = client.upload_file(file_path=path, biz_type='6')

    logging.info("上传结果：", result)
