import os
import json
import requests
import time
import logging

# -------------------------------
# 日志配置（统一风格）
# -------------------------------
LOG_DIR = "log"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "profile_update_client.log")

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

logger = logging.getLogger("ProfileClient")
logger.setLevel(logging.INFO)
logger.addHandler(file_handler)
logger.addHandler(console_handler)


class ProfileClientError(Exception):
    """自定义异常：统一处理错误"""
    pass


def load_config(filename="config.json"):
    script_dir = os.path.dirname(os.path.abspath(__file__))

    # 优先使用 interfaces/config.json（脚本同目录）
    preferred_path = os.path.join(script_dir, filename)
    if os.path.exists(preferred_path):
        print(f"[load_config] 使用 interfaces 下的配置: {preferred_path}")
        return json.load(open(preferred_path, encoding="utf-8"))

    # 退回到 Personalization/config.json
    parent_dir = os.path.dirname(script_dir)
    fallback_path = os.path.join(parent_dir, filename)
    if os.path.exists(fallback_path):
        print(f"[load_config] 使用 Personalization 下的配置: {fallback_path}")
        return json.load(open(fallback_path, encoding="utf-8"))

    raise FileNotFoundError(
        f"未找到 {filename}，尝试路径：\n"
        f" - {preferred_path}\n"
        f" - {fallback_path}"
    )


class ProfileClient:
    def __init__(self, config_path="config.json", disable_proxy=True):
        self.config = load_config(config_path)
        self.base_url = self.config.get("base_url")
        if not self.base_url:
            raise ProfileClientError("配置文件中缺少 base_url")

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
            raise ProfileClientError(
                f"接口失败: code={body.get('code')}, msg={body.get('msg')}"
            )

        return body

    def profile_update(self, uuid, configId, userId, userProfile, userData, test=True):
        """调用 /profile_update 更新画像"""
        payload = {
            "uuid": uuid,
            "configId": configId,
            "userId": userId,
            "userProfile": userProfile,
            "userData": userData,
            "test": test
        }

        
        
        try:
            start_time = time.perf_counter()
            result = self._request("/profile_update", payload)
            elapsed_s = time.perf_counter() - start_time
            data = result.get("data", {})

            msg = (
                f"✔ profile_update 成功 | uuid={uuid} | configId={configId} | "
                f"响应时间={elapsed_s:.4f}s | 状态={data.get('status')} | "
                f"原因={data.get('reason','')}"
            )
            print(msg)
            logger.info(msg)
            logger.info("请求 payload: %s", json.dumps(payload, ensure_ascii=False))
            logger.info("返回 config: %s", json.dumps(data.get("config"), ensure_ascii=False))

            return result

        except ProfileClientError as e:
            elapsed_s = time.time() - start_time
            msg = f"❌ profile_update 失败 | uuid={uuid} | configId={configId} | 响应时间={elapsed_s:.4f}s | 错误={e}"
            print(msg)
            logger.error(msg)
            logger.error("请求 payload: %s", json.dumps(payload, ensure_ascii=False))
            return None


# -------------------------------
# 使用示例
# -------------------------------
if __name__ == "__main__":
    client = ProfileClient()

    user_profile ={'function_summary': '这是一个供买家使用的智能价格比对工具，核心能力是实时分析多平台商品价格数据，应用于帮助买家优化采购成本的业务场景', 'update_method': 'cover', 'update_freq': {'turn_num': 3, 'time_interval': 'daily'}, 'timeliness': 'daily', 'configId': 'functiontest-20251211-ba17fefc', 'custom_profile': {'price_comparison_data': {'description': '存储多平台商品价格比对结果的结构化数据', 'field_type': 'object', 'nested_fields': {'product_name': {'description': '被比对的商品名称', 'field_type': 'string', 'update_method': 'cover', 'update_freq': {'turn_num': 3, 'time_interval': 'daily'}, 'timeliness': 'daily', 'value': '', 'update_time': ''}, 'current_price': {'description': '当前平台的实时价格', 'field_type': 'string', 'update_method': 'cover', 'update_freq': {'turn_num': 3, 'time_interval': 'daily'}, 'timeliness': 'daily', 'value': '', 'update_time': ''}, 'comparison_timestamp': {'description': '价格比对的时间戳', 'field_type': 'string', 'update_method': 'cover', 'update_freq': {'turn_num': 3, 'time_interval': 'daily'}, 'timeliness': 'daily', 'value': '', 'update_time': ''}}}}, 'global_update_time': '', 'global_update_count': 0, 'config_id': 'functiontest-20251211-ba17fefc'}
  

    
    user_data_test = [
  {"text": "目标价格希望控制在¥8500至¥9000之间。"},
  {"text": "希望最低价格不超过¥8800。"},
  {"text": "预算在¥8700至¥8950，希望系统提醒最佳价格。"}
]


    user_data_list = [
  {"text": "请比对京东、天猫和苏宁的最新价格。"},
  {"text": "关注亚马逊和拼多多的实时报价。"},
  {"text": "需要获取所有主流电商平台的价格信息。"}
]



    import uuid

    req_uuid = f"req-{uuid.uuid4()}"
    user_ID = f"test003-{uuid.uuid4()}"
    
    client.profile_update(
        uuid=req_uuid,
        configId="functiontest-20251211-ba17fefc",
        userId=user_ID,
        userProfile=user_profile,
        userData=user_data_test,
        test=True
    )
