import os
import json
import requests
import time
import logging

# -------------------------------
# 日志配置（UTF-8，支持中文）
# -------------------------------
LOG_DIR = r"C:\Users\chenjialing\model\chenjialing\Personalization\interfaces\log"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "profile_initialize_client.log")

file_handler = logging.FileHandler(LOG_FILE, encoding='utf-8')
file_handler.setLevel(logging.INFO)
formatter = logging.Formatter(
    "%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
file_handler.setFormatter(formatter)

console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(formatter)

logger = logging.getLogger("ProfileInitializeClient")
logger.setLevel(logging.INFO)
logger.addHandler(file_handler)
logger.addHandler(console_handler)


class ProfileClientError(Exception):
    """自定义异常：用于所有 profile 客户端相关的错误"""
    pass


def load_config(path="config.json"):
    # 自动定位到项目根目录
    base_dir = os.path.dirname(os.path.dirname(__file__))  
    full_path = os.path.join(base_dir, path)

    if not os.path.exists(full_path):
        raise FileNotFoundError(f"配置文件未找到: {full_path}")

    with open(full_path, "r", encoding="utf-8") as f:
        return json.load(f)


class ProfileClient:
    def __init__(self, config_path="config.json", disable_proxy=True):
        self.config = load_config(config_path)
        self.base_url = self.config.get("base_url")
        if not self.base_url:
            raise ProfileClientError("配置文件中缺少 base_url 字段")

        self.headers = {"Content-Type": "application/json"}
        self.proxies = {"http": None, "https": None} if disable_proxy else None

    def _request(self, endpoint, payload):
        url = f"{self.base_url}{endpoint}"
        try:
            resp = requests.post(
                url,
                json=payload,
                headers=self.headers,
                proxies=self.proxies,
                timeout=10
            )
        except Exception as e:
            raise ProfileClientError(f"网络请求失败: {e}")

        if resp.status_code != 200:
            raise ProfileClientError(f"HTTP {resp.status_code}: {resp.text}")

        try:
            body = resp.json()
        except Exception:
            raise ProfileClientError(f"响应不是合法 JSON:\n{resp.text}")

        if body.get("success") != 1 or body.get("code") != 0:
            raise ProfileClientError(f"接口错误: code={body.get('code')}, msg={body.get('msg')}")

        return body

    def profile_initialize(self, uuid, configId, userId, functionProfile, test=True):
        """调用 /profile_initialize 接口"""
        payload = {
            "uuid": uuid,
            "configId": configId,
            "userId": userId,
            "functionProfile": functionProfile,
            "test": test
        }

        start_time = time.perf_counter()
        try:
            result = self._request("/profile_initialize", payload)
            elapsed_s = time.perf_counter() - start_time
            data = result.get("data", {})
            print(result)
            if result.get("success", {}) ==1 :
                print(result.get("msg", {}))
                msg = (
                    f"✔ profile_initialize 成功 | uuid={uuid} | configId={configId} | userId={userId} | "
                    f"响应时间={elapsed_s:.4f}s |  "
                )
            else :
                msg = (
                    f"✔ profile_initialize 失败 | uuid={uuid} | configId={configId} | "
                    f"响应时间={elapsed_s:.4f}s |  "
                )
            #print(msg)
            logger.info(msg)
            #logger.info("请求 payload: %s", json.dumps(payload, ensure_ascii=False))
            #logger.info("返回 config: %s", json.dumps(data.get("config"), ensure_ascii=False))
            print("\n=== 响应结果 ===")
            #print(json.dumps(data.get("config"), indent=2, ensure_ascii=False))
            print(data)

            return result

        except ProfileClientError as e:
            elapsed_s = time.perf_counter() - start_time
            msg = f"❌ profile_initialize 失败 | uuid={uuid} | configId={configId} | 响应时间={elapsed_s:.4f}s | 错误={e}"
            print(msg)
            logger.error(msg)
            logger.error("请求 payload: %s", json.dumps(payload, ensure_ascii=False))
            return None


# -------------------------------
# 使用示例
# -------------------------------
if __name__ == "__main__":
    client = ProfileClient()

    function_profile = {
        "function_summary": "这是一个为供应商提供生成询盘的询盘生成器",
        "basic_fields": ["email", "phone", "department", "location", "position"],
        "recommended_fields": ["tone", "length", "language", "style"],
        "update_method": "add",
        "update_freq": {"turn_num": 3, "time_interval": ""},
        "timeliness": "hourly"
    }
    custom_initial_data = {
    "function_summary": "这是一个为供应商提供的询盘生成服务，用于根据买家需求快速生成专业的询盘回复邮件，提升沟通效率和客户满意度",
    "custom_profile":{
        "supplier_info": {
            "description": "供应商基础信息",
            "field_type": "object",
            "nested_fields": {
                "company_name": {
                "description": "公司名称",
                "field_type": "string",
                "update_method": "cover"
                    },
                "contact_person": {
                "description": "联系人姓名",
                "field_type": "string",
                "update_method": "cover"
                    },
                "department": {
                "description": "所属部门",
                "field_type": "string",
                "update_method": "cover",
                "update_freq": {"turn_num": 7, "time_interval": "1 day"},
                "timeliness": "weekly",
                    }
                }
        },
        "inquiry_preferences": {
            "description": "询盘生成偏好设置",
            "field_type": "object",
            "nested_fields": {
                "tone": {
                "description": "语气风格（正式/友好/专业/简洁）",
                "field_type": "string",
                "update_method": "cover"
                    },
                "length": {
                "description": "内容长度偏好（简短/中等/详细）",
                "field_type": "string",
                "update_method": "cover"
                },
                "language": {
                "description": "语言偏好（中文/英文/双语）",
                "field_type": "string"
                },
                "formality": {
                "description": "正式程度（高/中/低）",
                "field_type": "string"
                }
            }
        }
    },
    "update_method": "add",
    "update_freq": {"turn_num": 3, "time_interval": ""},
    "timeliness": "weekly"
}
    client.profile_initialize(
        uuid="req-20251205-001",
        configId="functest1205-1",
        userId="user_123456",
        functionProfile=custom_initial_data,
        test=True
    )
