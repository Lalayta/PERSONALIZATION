# knowledge_cut_client.py

import os
import sys
import logging
import json

import requests
from urllib3.exceptions import InsecureRequestWarning
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

# 导入 SessionManager 和 FileUploadClient
from scripts.aipublic_interface.get_session import SessionManager
from scripts.aipublic_interface.file_upload_client import FileUploadClient

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# 禁用 SSL 证书验证警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)


class KnowledgeCutClient:
    def __init__(self, env: str = "prod", config_path: str = None, session=None):
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
        if config_path is None:
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        # 加载配置
        all_config = self.load_config(config_path)
        if env not in all_config:
            raise ValueError(f"[错误] 配置文件中不存在环境标识 '{env}'，请检查 config 文件")
        self.config = all_config[env]

        # 创建或复用会话
        self.session = session or requests.Session()
        self.session.headers.update(self.config.get("headers", {}))
        self.session.proxies.update(self.config.get("proxies", {}))
        self.base_url = self.config.get("base_url", "https://aipublic.vemic.com")

    @staticmethod
    def load_config(config_path: str) -> dict:
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logging.info(f"[错误] 加载配置文件失败: {e}")
            return {}

    def knowledge_cut(self, upload_result: dict, knowledge_base_id: int = 415, max_slice_length: int = 10) -> dict:
        """调用知识切片接口"""
        cut_url = f"{self.base_url}/knowledge-base/knowledge-cut"

        if not upload_result or 'ffs_id' not in upload_result:
            logging.info("[错误] 上传信息无效，无法进行知识切割")
            return {}

        payload = {
            "url": upload_result["ffs_id"],
            "type": 1,
            "maxSliceLength": max_slice_length,
            "readMethod": 0,
            "knowledgeBaseId": knowledge_base_id,
            "name": upload_result["name"],
            "fileType": upload_result["type"],
            "fileName": upload_result["file_name"],
            "storageForm": upload_result.get("storageForm", "knowledge")
        }

        try:
            response = self.session.post(cut_url, json=payload, verify=False)
            response.raise_for_status()
            data = response.json()
            logging.info(f"[成功] 知识切割成功: {upload_result['file_name']} -> {data}")
            return data
        except requests.RequestException as e:
            logging.info(f"[错误] 知识切割失败: {e}")
            return {}

def main():
    user_name = "cuiwenjie"
    kl_id = 405
    file_path = r"D:\downloads\knowledgerestesting-AIM_PL_2025_07\output\url\PDF\url_long.pdf"

    # 获取登录会话
    session_manager = SessionManager(env="prod")
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
        logging.info("[错误] 获取 SESSION_ID 失败，无法继续上传。")
        return

    # 设置 Cookie
    session_manager.session.cookies.set("SESSION_ID", session_id)

    # 使用已认证的 session 初始化上传客户端
    uploader = FileUploadClient(env="prod", session=session_manager.session)

    # 执行上传并获取结果
    upload_result = uploader.upload_file(file_path=file_path)
    logging.info(f"[上传结果]: {upload_result}")

    if not upload_result or not upload_result.get("ffs_id"):
        logging.info("[错误] 上传失败，终止切割流程。")
        return

    # 初始化知识切片客户端，并使用相同的 session
    cutter = KnowledgeCutClient(env="prod", session=session_manager.session)

    # 执行知识切片
    cutter.knowledge_cut(upload_result=upload_result,knowledge_base_id=kl_id)

if __name__ == "__main__":
    main()