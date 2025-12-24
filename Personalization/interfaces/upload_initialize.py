
import json
import requests
import os
import time
import logging

# -------------------------------
# 日志配置
# -------------------------------
LOG_DIR = r"C:\Users\chenjialing\model\chenjialing\Personalization\interfaces\log"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "upload_initialize.log")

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

logger = logging.getLogger("UploadInitializeClient")
logger.setLevel(logging.INFO)
logger.addHandler(file_handler)
logger.addHandler(console_handler)


class UploadInitializeError(Exception):
    """自定义异常，用于处理接口请求或响应错误"""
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




class UploadInitializeClient:
    def __init__(self, config_path="config.json", disable_proxy=True):
        cfg = load_config(config_path)
        self.base_url = cfg.get("base_url")
        if not self.base_url:
            raise ValueError("配置文件中缺少 base_url")

        self.headers = {"Content-Type": "application/json"}
        self.proxies = {"http": None, "https": None} if disable_proxy else None

    def _check_response(self, resp):
        """解析并校验接口响应"""
        if resp.status_code != 200:
            raise UploadInitializeError(f"HTTP {resp.status_code}: {resp.text}")

        try:
            body = resp.json()
        except Exception:
            raise UploadInitializeError(f"响应不是合法 JSON:\n{resp.text}")

        success = body.get("success")
        code = body.get("code")
        msg = body.get("msg", "")
        data = body.get("data")

        if success != 1 or code != 0:
            raise UploadInitializeError(f"接口失败: code={code}, msg={msg}")

        if data is None:
            raise UploadInitializeError("响应缺少 data 字段")

        return body

    def upload_initialize(self, uuid, configId, initialData, test=False):
        print("进入 upload_initialize")
        """调用 /upload_initialize 接口"""
        url = f"{self.base_url}/upload_initialize"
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
            print(parsed)
            if parsed['data'].get('status') == True :
                msg = (
                    f"✔ 上传初始化成功 | uuid={uuid} | configId={configId} | "
                    f"响应时间={elapsed_s:.4f}s | 状态={parsed['data'].get('status')} | "
                )
                logger.info(msg)
            else :
                msg = f"❌ 上传初始化失败 | uuid={uuid} | configId={configId} | 响应时间={elapsed_s:.4f}s | 原因：{parsed['data'].get('reason')}"
                logger.info(msg)
            return parsed,elapsed_s

        except UploadInitializeError as e:
            elapsed_s = time.time() - start_time
            msg = f"❌ 上传初始化失败 | uuid={uuid} | configId={configId} | 响应时间={elapsed_s:.4f}s | 错误={e}"
            print(msg)
            logger.error(msg)
            return None
        except Exception as e:
            elapsed_s = time.time() - start_time
            msg = f"❌ 请求异常 | uuid={uuid} | configId={configId} | 响应时间={elapsed_s:.4f}s | 异常={e}"
            print(msg)
            logger.error(msg)
            return None


# -------------------------------
# 使用示例
# -------------------------------
if __name__ == "__main__":
    client = UploadInitializeClient(config_path="config.json")

    base_initial_data = {
    "function_summary": "这是一个供供应商和平台运营人员使用的买家评价情感分析工具，核心能力是基于文本分析技术将买家评价情感限定识别为正向或负向（sentiment_label，值仅为'好评'或'差评'）并进行统计汇总，应用于快速判断商品与服务整体口碑、发现负面问题以及辅助运营改进的业务场景/目标",
    "basic_fields": ["review_text", "product_id", "user_id"],
    "recommended_fields": ["sentiment_label"],
    "update_method": "cover",
    "update_freq": {"turn_num": 1, "time_interval": "24h"},
    "timeliness": "daily"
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
    

    client.upload_initialize(
        uuid="req-20251127-001",
        configId="inquiry_generator_v",
        initialData=base_initial_data,
        test=True
    )
