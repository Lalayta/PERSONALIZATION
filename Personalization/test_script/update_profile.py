import os
import json
import requests
import time
import logging
from openpyxl import load_workbook
import uuid

USER_PROFILE_COL = "当前画像_JSON"
USER_DATA_COL = "user_data"
RESPONSE_TIME_COL = "响应时间"
RETURN_CONFIG_COL = "更新画像"


# -------------------------------
# 日志配置（保持不变）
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
    pass


# -------------------------------
# 配置加载
# -------------------------------
def load_config(filename="config.json"):
    script_dir = os.path.dirname(os.path.abspath(__file__))

    preferred_path = os.path.join(script_dir, filename)
    if os.path.exists(preferred_path):
        return json.load(open(preferred_path, encoding="utf-8"))

    fallback_path = os.path.join(os.path.dirname(script_dir), filename)
    if os.path.exists(fallback_path):
        return json.load(open(fallback_path, encoding="utf-8"))

    raise FileNotFoundError(f"未找到配置文件 {filename}")


# -------------------------------
# Excel 工具
# -------------------------------
def get_column_index_by_name(ws):
    col_map = {}
    for col in range(1, ws.max_column + 1):
        header = ws.cell(row=1, column=col).value
        if header:
            col_map[str(header).strip()] = col
    return col_map


def load_requests_from_xlsx(
    xlsx_path,
    profile_col="当前画像_JSON",
    data_col="user_data",
    start_row=2
):
    wb = load_workbook(xlsx_path)
    ws = wb.active
    col_map = get_column_index_by_name(ws)

    requests_list = []
    row_mapping = []

    for row in range(start_row, ws.max_row + 1):
        profile_str = ws.cell(row=row, column=col_map[profile_col]).value
        data_str = ws.cell(row=row, column=col_map[data_col]).value

        # ✅ 新增：统一转成字符串 + strip
        profile_str = str(profile_str).strip() if profile_str else ""
        data_str = str(data_str).strip() if data_str else ""

        # ✅ 关键：空字符串直接跳过
        if not profile_str or not data_str:
            continue

        try:
            profile = json.loads(profile_str)
            data = json.loads(data_str)
        except json.JSONDecodeError as e:
            logger.error(
                "JSON 解析失败，行 %s: %s\nprofile=%r\ndata=%r",
                row, e, profile_str[:100], data_str[:100]
            )
            continue

        requests_list.append({
            "user_profile": profile,
            "user_data": data
        })
        row_mapping.append(row)

    return wb, ws, col_map, requests_list, row_mapping



def write_result_to_xlsx(
    ws,
    row,
    col_map,
    response_time,
    config,
    response_time_col=RESPONSE_TIME_COL,
    config_col=RETURN_CONFIG_COL
):
    ws.cell(row=row, column=col_map[response_time_col]).value = round(response_time, 4)
    ws.cell(row=row, column=col_map[config_col]).value = json.dumps(
        config, ensure_ascii=False
    )


# -------------------------------
# Client
# -------------------------------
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

        body = resp.json()
        if body.get("success") != 1 or body.get("code") != 0:
            raise ProfileClientError(
                f"接口失败: code={body.get('code')}, msg={body.get('msg')}"
            )

        return body

    def profile_update(self, uuid, configId, userId, userProfile, userData, test=True):
        payload = {
            "uuid": uuid,
            "configId": configId,
            "userId": userId,
            "userProfile": userProfile,
            "userData": userData,
            "test": test
        }

        start_time = time.perf_counter()
        try:
            result = self._request("/profile_update", payload)
            elapsed = time.perf_counter() - start_time
            data = result.get("data", {})
            
            logger.info(
                "✔ 成功 uuid=%s configId=%s time=%.4fs",
                uuid, configId, elapsed
            )
            print(data)

            return {
                "success": True,
                "elapsed": elapsed,
                "config": data.get("config")
            }
        
        except ProfileClientError as e:
            elapsed = time.perf_counter() - start_time
            logger.error("❌ 失败 uuid=%s error=%s", uuid, e)

            return {
                "success": False,
                "elapsed": elapsed,
                "error": str(e)
            }


# -------------------------------
# 主流程
# -------------------------------
if __name__ == "__main__":
    client = ProfileClient()

    xlsx_path = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_data\data_generator\base_profile\自定义新解析.xlsx"

    # ① 从 Excel 读取 user_profile + user_data
    wb, ws, col_map, requests_list, row_mapping = load_requests_from_xlsx(xlsx_path)

    # ② 批量调用接口 + 写回 Excel
    for idx, req_item in enumerate(requests_list):
        req_uuid = f"req-{uuid.uuid4()}"
        user_ID = f"use001-{uuid.uuid4()}"

        result = client.profile_update(
            uuid=req_uuid,
            configId=req_item["user_profile"].get("config_id"),
            userId=user_ID,
            userProfile=req_item["user_profile"],
            userData=req_item["user_data"],
            test=True
        )

        excel_row = row_mapping[idx]

        if result["success"]:
            write_result_to_xlsx(
                ws,
                excel_row,
                col_map,
                result["elapsed"],
                result["config"],
                response_time_col=RESPONSE_TIME_COL,
                config_col=RETURN_CONFIG_COL
            )
        else:
            write_result_to_xlsx(
                ws,
                excel_row,
                col_map,
                result["elapsed"],
                {"error": result["error"]},
                response_time_col=RESPONSE_TIME_COL,
                config_col=RETURN_CONFIG_COL
            )

    wb.save(xlsx_path)
    print("✅ Excel 已更新完成")
