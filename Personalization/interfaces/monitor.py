# monitor_client.py
import os
import json
import requests
import time
import logging

# -------------------------------
# 日志配置（UTF-8，支持中文）
# -------------------------------
LOG_DIR = "log"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "monitor_client.log")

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

logger = logging.getLogger("MonitorClient")
logger.setLevel(logging.INFO)
logger.addHandler(file_handler)
logger.addHandler(console_handler)


class MonitorClientError(Exception):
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


class MonitorClient:
    def __init__(self, config_path="config.json", disable_proxy=True):
        self.config = load_config(config_path)
        self.base_url = self.config.get("base_url")
        if not self.base_url:
            raise MonitorClientError("配置文件中缺少 base_url")

        self.headers = {"Content-Type": "application/json"}
        self.proxies = {"http": None, "https": None} if disable_proxy else None

    def _get(self, endpoint):
        url = f"{self.base_url}{endpoint}"
        try:
            resp = requests.get(
                url,
                headers=self.headers,
                proxies=self.proxies,
                timeout=5
            )
        except Exception as e:
            raise MonitorClientError(f"网络请求失败: {e}")

        if resp.status_code != 200:
            raise MonitorClientError(f"HTTP {resp.status_code}: {resp.text}")

        try:
            body = resp.json()
        except Exception:
            raise MonitorClientError("响应不是合法 JSON:\n" + resp.text)

        return body

    def monitor(self):
        start_time = time.time()
        try:
            body = self._get("/monitor")
            elapsed_s = time.time() - start_time

            if body.get("msg") != "success!":
                raise MonitorClientError(f"服务异常: msg={body.get('msg')}")

            msg = f"✔ 服务健康: /monitor success! 响应时间: {elapsed_s:.4f} s"
            print(msg)
            logger.info(msg)
            logger.info("响应 body: %s", json.dumps(body, ensure_ascii=False))
            return True

        except MonitorClientError as e:
            elapsed_s = time.time() - start_time
            msg = f"❌ /monitor 调用失败: {e} 响应时间: {elapsed_s:.4f} s"
            print(msg)
            logger.error(msg)
            raise


# -------------------------------
# 使用示例
# -------------------------------
if __name__ == "__main__":
    client = MonitorClient()
    try:
        client.monitor()
    except MonitorClientError:
        pass
