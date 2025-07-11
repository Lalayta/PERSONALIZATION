import os
import sys
import json
import logging
import requests
import pandas as pd
from pathlib import Path
from urllib3.exceptions import InsecureRequestWarning
from get_session import SessionManager

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# 禁用 SSL 证书验证警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

class FileUploadClient:
    def __init__(self, env="prod", config_path=None, session=None):
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
        if config_path is None:
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        # 加载整个config文件
        all_config = self.load_config(config_path)

        if env not in all_config:
            raise Exception(f"{env} is not a valid environment")

        self.config = all_config[env]  # ✅ 只取对应环境的配置部分
        self.session = session or requests.Session()
        self.session.headers.update(self.config.get("headers", {}))
        self.session.proxies.update(self.config.get("proxies", {}))
        self.base_url = self.config.get("base_url", "https://aipublic.vemic.com")
        logging.info(self.session)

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

        file_name = os.path.basename(file_path)
        name = os.path.splitext(file_name)[0]
        file_type = Path(file_path).suffix.lower().strip(".")

        try:
            with open(file_path, 'rb') as file:
                files = {'file': (file_name, file, 'application/octet-stream')}
                response = self.session.post(upload_url, data=payload, files=files, verify=False)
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

def main():
    user_name = "cuiwenjie"
    file_path = r"D:\downloads\knowledgerestesting-AIM_PL_zhenli_01\input\II\wiki\知识库评测数据集V2.0\需求文档\【海外线2月】Sourcing AI 用户体验优化+精确匹配场景深入.pdf"

    # 获取登录会话
    session_manager = SessionManager(env="prod")
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
        logging.info("[错误] 获取 SESSION_ID 失败，无法继续上传。")
        return None

    # 设置 Cookie
    session_manager.session.cookies.set("SESSION_ID", session_id)

    # 使用已认证的 session 初始化上传客户端
    uploader = FileUploadClient(env="prod", session=session_manager.session)

    # 执行上传并获取结果
    result = uploader.upload_file(file_path=file_path)
    logging.info(f"[上传结果]: {result}")

    # 返回上传结果供其他模块使用
    return result


if __name__ == "__main__":
    uploaded_file_info = main()