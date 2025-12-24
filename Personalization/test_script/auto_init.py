import json
import requests
import os
import time
import logging
import pandas as pd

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
    pass


def load_config(filename="config.json"):
    script_dir = os.path.dirname(os.path.abspath(__file__))
    preferred_path = os.path.join(script_dir, filename)
    if os.path.exists(preferred_path):
        return json.load(open(preferred_path, encoding="utf-8"))
    parent_dir = os.path.dirname(script_dir)
    fallback_path = os.path.join(parent_dir, filename)
    if os.path.exists(fallback_path):
        return json.load(open(fallback_path, encoding="utf-8"))
    raise FileNotFoundError(f"未找到 {filename}")


class PersonalizationClient:
    def __init__(self, config_path="config.json", disable_proxy=True):
        cfg = load_config(config_path)
        self.base_url = cfg.get("base_url")
        if not self.base_url:
            raise ValueError("config.json 中缺少 base_url")
        self.headers = {"Content-Type": "application/json"}
        self.proxies = {"http": None, "https": None} if disable_proxy else None

    def _check_response(self, resp):
        if resp.status_code != 200:
            raise PersonalizationError(f"HTTP {resp.status_code}: {resp.text}")
        body = resp.json()
        if body.get("success") != 1 or body.get("code") != 0:
            raise PersonalizationError(f"接口失败: {body.get('code')}, {body.get('msg')}")
        data = body.get("data")
        if not data or not data.get("status", False):
            reason = data.get("reason", "未知原因") if data else "无 data"
            raise PersonalizationError(f"自动初始化失败: {reason}")
        return body

    def auto_initialize(self, uuid, configId, initialData, test=True):
        url = f"{self.base_url}/auto_initialize"
        payload = {"uuid": uuid, "configId": configId, "initialData": initialData, "test": test}
        start_time = time.perf_counter()
        try:
            resp = requests.post(url, json=payload, headers=self.headers, proxies=self.proxies)
            elapsed_s = time.perf_counter() - start_time
            parsed = self._check_response(resp)
            return {
                "uuid": uuid,
                "config": parsed["data"].get("config"),
                "elapsed_time_s": elapsed_s
            }
        except Exception as e:
            elapsed_s = time.perf_counter() - start_time
            return {"uuid": uuid, "config": None, "elapsed_time_s": elapsed_s, "error": str(e)}


def batch_initialize_xlsx(input_file="batch_data.xlsx", configId="inquiry_generator_v1"):
    if not os.path.exists(input_file):
        raise FileNotFoundError(f"{input_file} 不存在")

    df = pd.read_excel(input_file)
    import uuid as uuid_lib  # 用于生成随机 uuid

    # 确保 Excel 包含 initialData 列
    if "initialData" not in df.columns:
        raise ValueError("Excel 文件必须包含 'initialData' 列")

    client = PersonalizationClient()

    # 遍历每一行
    results = []
    for idx, row in df.iterrows():
        # 随机生成 uuid
        random_uuid = str(uuid_lib.uuid4())
        initialData = row["initialData"]
        result = client.auto_initialize(uuid=random_uuid, configId=configId, initialData=initialData, test=True)
        results.append(result)
        # 控制台输出每一次请求结果
        if result.get("config") is not None:
            print(f"✔ 成功 | uuid={result['uuid']} | 响应时间={result['elapsed_time_s']:.4f}s")
        else:
            print(f"❌ 失败 | uuid={result['uuid']} | 响应时间={result['elapsed_time_s']:.4f}s | 错误={result.get('error')}")

        # 将结果写回 DataFrame

    # 将结果写回 DataFrame
    df["uuid"] = [r.get("uuid") for r in results]  # 新增随机生成的 uuid
    df["config"] = [r.get("config") for r in results]
    df["elapsed_time_s"] = [r.get("elapsed_time_s") for r in results]
    df["error"] = [r.get("error") if "error" in r else "" for r in results]


    # 写回 Excel
    output_file = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\结构化-en-明确\结构化-en-明确_result.xlsx"
    df.to_excel(output_file, index=False)
    print(f"✅ 批量初始化完成，结果已写回 {output_file}")


if __name__ == "__main__":
    batch_initialize_xlsx(r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\结构化-en-明确\结构化-en-明确.xlsx")