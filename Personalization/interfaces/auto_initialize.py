import json
import requests
import os
import time
import logging

# -------------------------------
# 日志配置（UTF-8，支持中文）
# -------------------------------
LOG_DIR = "log"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "auto_initialize_client.log")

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

logger = logging.getLogger("PersonalizationClient")
logger.setLevel(logging.INFO)
logger.addHandler(file_handler)
logger.addHandler(console_handler)


class PersonalizationError(Exception):
    """自定义异常类，用于处理画像初始化的错误"""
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


class PersonalizationClient:
    def __init__(self, config_path="config.json", disable_proxy=True):
        cfg = load_config(config_path)
        self.base_url = cfg.get("base_url")
        if not self.base_url:
            raise ValueError("配置文件 config.json 中缺少 base_url")

        self.headers = {"Content-Type": "application/json"}
        self.proxies = {"http": None, "https": None} if disable_proxy else None

    def _check_response(self, resp):
        if resp.status_code != 200:
            raise PersonalizationError(f"HTTP {resp.status_code}: {resp.text}")

        try:
            body = resp.json()
        except Exception:
            raise PersonalizationError("响应不是合法 JSON:\n" + resp.text)

        success = body.get("success")
        code = body.get("code")
        msg = body.get("msg", "")
        data = body.get("data")

        if success != 1 or code != 0:
            raise PersonalizationError(f"接口失败: code={code}, msg={msg}")

        if data is None:
            raise PersonalizationError("响应缺少 data 字段")

        if not data.get("status", False):
            reason = data.get("reason", "未知原因")
            raise PersonalizationError(f"自动初始化失败: {reason}")

        return body

    def auto_initialize(self, uuid, configId, initialData, test=True):
        url = f"{self.base_url}/auto_initialize"
        payload = {
            "uuid": uuid,
            "configId": configId,
            "initialData": initialData,
            "test": test
        }

        start_time = time.perf_counter()
        try:
            resp = requests.post(
                url,
                json=payload,
                headers=self.headers,
                proxies=self.proxies
            )
            elapsed_s = time.perf_counter() - start_time
            parsed = self._check_response(resp)

            msg = (
                f"✔ 自动初始化成功 | uuid={uuid} | configId={configId} | "
                f"响应时间={elapsed_s:.4f}s | 状态={parsed['data'].get('status')} | "
                f"原因={parsed['data'].get('reason','')}"
            )
            print(msg)
            logger.info(msg)
            logger.info("请求 payload: %s", json.dumps(payload, ensure_ascii=False))
            logger.info("返回 config: %s", json.dumps(parsed.get("data").get("config"), ensure_ascii=False))

            print("\n=== 初始化后的画像对象 config ===")
            print(json.dumps(parsed.get("data").get("config"), indent=2, ensure_ascii=False))

            return parsed

        except PersonalizationError as e:
            elapsed_s = time.perf_counter() - start_time
            msg = f"❌ 自动初始化失败 | uuid={uuid} | configId={configId} | 响应时间={elapsed_s:.4f}s | 错误={e}"
            print(msg)
            logger.error(msg)
            logger.error("请求 payload: %s", json.dumps(payload, ensure_ascii=False))
            return None
        except Exception as e:
            elapsed_s = time.perf_counter() - start_time
            msg = f"❌ 请求异常 | uuid={uuid} | configId={configId} | 响应时间={elapsed_s:.4f}s | 异常={e}"
            print(msg)
            logger.error(msg)
            logger.error("请求 payload: %s", json.dumps(payload, ensure_ascii=False))
            return None


# -------------------------------
# 使用示例
# -------------------------------
if __name__ == "__main__":
    client = PersonalizationClient(config_path="config.json")

    data = '''这是一个面向销售代表的智能邮件回复助手。它的主要作用是帮销售在和客户邮件沟通时，自动生成合适、个性化的回复内容，让沟通更快、更专业。无论是客户咨询、跟进客户，还是日常商务往来，这个功能都能提升工作效率，同时保证邮件质量。

在使用过程中，系统会参考一些基本信息，比如销售的邮箱、联系电话以及所在部门，这些信息有助于判断具体的业务场景，从而生成更精准的回复。此外，如果能提供一些偏好信息，比如希望邮件的语气偏正式还是轻松友好，或者希望使用的语言，这些信息虽然不是必须的，但能让生成的邮件更符合个人风格和实际需求。

总体来说，基础信息保证功能可用，偏好信息则帮助生成更个性化、贴近实际业务场景的邮件回复。

'''
    client.auto_initialize(
        uuid="req-20251127-002",
        configId="inquiry_generator_v1",
        initialData=data,
        test=True
    )
