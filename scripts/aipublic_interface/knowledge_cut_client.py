import os
import ssl
import json
import requests
from scripts.aipublic_interface.file_upload_client import FileUploadClient  # 确保路径正确
from urllib3.exceptions import InsecureRequestWarning

# 禁用 SSL 证书验证警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)



class KnowledgeCutClient:
    def __init__(self, config_path=None, session = None):
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
        if config_path is None:
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        # 先加载配置
        self.config = self.load_config(config_path)
        
        # 创建或复用 session
        self.session = session or requests.Session()

        # 设置默认 headers（添加 Content-Type）
        default_headers = self.config.get("headers", {})
        default_headers["Content-Type"] = "application/json"
        self.session.headers.update(default_headers)

        self.base_url = self.config.get("base_url", "https://aipublic.vemic.com")

    @staticmethod
    def load_config(config_path) -> dict:
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"[错误] 配置文件不存在: {config_path}")
            return {}
        except json.JSONDecodeError as e:
            print(f"[错误] 配置文件格式错误: {e}")
            return {}

    def knowledge_cut(self, upload_result: dict, knowledge_base_id: int = 415, max_slice_length: int = 10) -> dict:
        """调用 knowledge-cut 接口"""
        cut_url = f"{self.base_url}/knowledge-base/knowledge-cut"

        if not upload_result or 'ffs_id' not in upload_result:
            print("[错误] 上传信息无效，无法进行知识切割")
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
            "storageForm": upload_result.get("storageForm", "knowledge")# 如果没有值，则返回knowledge
        }

        try:
            response = self.session.post(cut_url, json=payload)
            response.raise_for_status()
            data = response.json()
            print(f"[成功] 知识切割成功: {upload_result['file_name']} -> {data}")
            return data
        except requests.RequestException as e:
            print(f"[错误] 知识切割失败: {e}")
            return {}


if __name__ == "__main__":
    # 初始化上传客户端
    upload_client = {'ffs_id': 'bYKyoAejlqiF', 'name': 'ai_chat_testing', 'type': 'xlsx', 'file_name': 'ai_chat_testing.xlsx', 'storageForm': 'knowledge'}
    # 复用fileuploadclient接口的http会话，共享hearders，代理等
    cut_client = KnowledgeCutClient()

    # 上传文件路径
    file_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\input\I\6000\6000_1.xlsx"

    # 执行上传
    # upload_result = upload_client.upload_file(file_path)
    # print(f"{upload_result}")

    # if not upload_result or not upload_result.get("ffs_id"):
    #     print("[错误] 上传失败，终止切割流程。")
    # else:
        # 调用知识切割，传入上传返回的字典
    cut_client.knowledge_cut(upload_client)
