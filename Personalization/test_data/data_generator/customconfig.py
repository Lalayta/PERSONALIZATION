import json
import logging
import sys
import os
import pandas as pd
from datetime import datetime
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

from utils.get_aicg_api import AIGCClient  # 调用 AIGC 服务

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')


# ----------------------------------------------------------------------
# 从 Excel 读取 function_summary 列
# ----------------------------------------------------------------------
system_prompt = """
你是一个功能画像生成器，只能输出结构完全正确的 JSON。
禁止输出：
- 任何解释、推理、说明、分析
- 任何自然语言描述（除 JSON 中字段本身外）
- 任何代码块标记
- 任何前后缀文字

输出必须是严格合法 JSON 数组（长度 = 1 或 10），其中每个元素为一个 CustomConfiguration 对象。

CustomConfiguration 结构如下：

{
  "function_summary": "字符串",
  "custom_profile": {
      "字段名1": {
          "description": "字符串",
          "field_type": "string | int | float | bool | object",(当"nested_fields"不为None时,"field_type"的类型必须为object)
          "update_method": "cover" | "add" | None,（当 "update_method"为None，则会从父字段或顶层配置中继承）
          "update_freq": {"turn_num": 整数, "time_interval": ""} | None,（当 "update_freq"为None，则会从父字段或顶层配置中继承）
          "timeliness": "weekly" | "monthly" | "quarterly" | "yearly" | "no_limit" | None,（当 ""timeliness""为None，则会从父字段或顶层配置中继承）
          "nested_fields": { ... } | None
      },
  },
  "update_method": "cover" | "add",
  "update_freq": {"turn_num": 整数, "time_interval": ""},
  "timeliness": "weekly" | "monthly" | "quarterly" | "yearly" | "no_limit"
}

要求：
- custom_profile 包含1-3 个字段
- 若custom_profile中当某一字段有子字段时，其field_type的值必须为object
- nested_fields 若存在，层级 ≤ 2 层
- 所有字段均必须输出，不能缺失
- 输出必须是严格 JSON，不得有多余文本
"""

# ----------------------------------------------------------------------
# 从 Excel 读取 function_summary 列
# ----------------------------------------------------------------------
def load_function_summary_from_excel(filepath):
    df = pd.read_excel(filepath)
    if "function_summary" not in df.columns:
        raise ValueError("Excel 文件缺少 'function_summary' 列")
    summaries = df["function_summary"].dropna().tolist()
    return summaries


# ----------------------------------------------------------------------
# 构造 user_prompt，用单条 function_summary 填入模板
# ----------------------------------------------------------------------
def build_user_prompt(summary):
    return f"""
请基于下面这段 function_summary 生成 1 个 CustomConfiguration（JSON 数组，仅 1 个元素）：

function_summary：{summary}

必须严格输出如下示例的结构：

[
  {{
    "function_summary": "...",
    "custom_profile": {{
      "字段1": {{
        "description": "字段描述",
        "field_type": "string|int|object",(当"nested_fields"不为None时,"field_type"的类型必须为object)
        "update_method": "cover" 或 "add" 或 None,（当该值为None时，则会从父字段或顶层配置中继承）
        "update_freq": {{"turn_num": 2, "time_interval": ""}} 或 None,（当该值为None时，则会从父字段或顶层配置中继承）
        "timeliness": "daily | weekly" | "monthly" | "quarterly" | "yearly" | "no_limit" | None,（当该值为None时，则会从父字段或顶层配置中继承）
        "nested_fields": {{
            "子字段1": {{
                "description": "...",
                "field_type": "string",(当"nested_fields"不为None时,"field_type"的类型必须为object)
                "update_method": None,（当该值为None时，则会从父字段或顶层配置中继承）
                "update_freq": None,（当该值为None时，则会从父字段或顶层配置中继承）
                "timeliness": None,（当该值为None时，则会从父字段或顶层配置中继承）
                "nested_fields": None
            }}
        }} 或 None
      }}
    }},
    "update_method": "cover" 或 "add",
    "update_freq": {{"turn_num": 3, "time_interval": ""}},
    "timeliness": "daily | weekly" | "monthly" | "quarterly" | "yearly" | "no_limit" ,
  }}
]
请注意："custom_profile"中当某一字段有子字段时，其"field_type"的值必须为object
"""

def extract_json_array(text):
    import re, json

    # 1. 去掉 <think>…</think>
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)

    # 2. 去掉前后多余字符，只保留第一个 JSON 数组
    # 非贪婪模式匹配数组
    match = re.search(r"\[\s*\{.*?\}\s*\]", text, flags=re.S)
    if not match:
        raise ValueError("未找到 JSON 数组")

    json_str = match.group(0)

    # 3. 修正某些模型 "最后多一个逗号" 的情况
    json_str = re.sub(r",\s*]", "]", json_str)

    # 4. 尝试解析 JSON
    try:
        return json.loads(json_str)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON 解析失败: {e}\n解析文本:\n{json_str}")


# ----------------------------------------------------------------------
# 调用 AICG：根据 function_summary 生成对应 profile
# ----------------------------------------------------------------------
def generate_profile_via_aicg(summary, system_prompt):
    import re
    client = AIGCClient()

    user_prompt = build_user_prompt(summary)

    response = client.call_api(
        model_type="qianwen",
        system_prompt=system_prompt,
        user_prompt=user_prompt
    )

    if response is None:
        logging.error("AICG 调用失败")
        return None

    raw_text = response.get("choices", [{}])[0].get("message", {}).get("content", "")

    # 清理模型输出中的 <think>
    clean_text = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()

    # 抽取 JSON 数组
    try:
        profiles = extract_json_array(clean_text)
    except Exception as e:
        logging.error(f"解析 JSON 失败：{e}")
        logging.error(f"原始文本:\n{clean_text}")
        return None


    if not isinstance(profiles, list) or len(profiles) == 0:
        logging.error(f"JSON 解析失败，原始文本:\n{clean_text}")
        return None

    return profiles[0]  # 只会返回一个 profile


# ----------------------------------------------------------------------
# 批量生成：从 Excel 读取 → AICG → profiles
# ----------------------------------------------------------------------
def generate_profiles_from_excel(excel_path, system_prompt):
    summaries = load_function_summary_from_excel(excel_path)

    all_profiles = []

    for summary in summaries:
        logging.info(f"正在生成：{summary}")

        profile = generate_profile_via_aicg(summary, system_prompt)
        if profile:
            all_profiles.append(profile)
        else:
            logging.error(f"生成失败：{summary}")

    logging.info("全部 function_summary 已处理完毕")
    return all_profiles


# ----------------------------------------------------------------------
# 保存结果为 Excel
# ----------------------------------------------------------------------
def save_profiles_to_excel(profiles, filename_prefix):
    folder = os.path.join(os.path.dirname(__file__), "custom_config\功能3")

    os.makedirs(folder, exist_ok=True)

    
    while True:
        filename = f"{filename_prefix}_customconfig.xlsx"
        file_path = os.path.join(folder, filename)
        if not os.path.exists(file_path):
            break
    

    df = pd.DataFrame(profiles)
    df.to_excel(file_path, index=False)

    logging.info(f"结果已保存至: {file_path}")
    print(f"✔ 功能画像已写入 Excel：{file_path}")

    return file_path


# ----------------------------------------------------------------------
# 打印 API 使用示例
# ----------------------------------------------------------------------
def print_api_examples(profiles):
    print("\n================= 可直接用于接口的示例（前 3 个） =================\n")
    for i, p in enumerate(profiles[:3], 1):
        print(f"示例 {i}：")
        print(f"""
                client.upload_initialize(
                uuid="req-auto-{i:03d}",
                initialData={json.dumps(p, ensure_ascii=False, indent=2)},
                test=True
                )
        """)
    print("================================================================\n")


# ----------------------------------------------------------------------
# 主入口
# ----------------------------------------------------------------------
if __name__ == "__main__":
    folder = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_data\data_generator\function_summary\功能3"

    for filename in os.listdir(folder):
        if filename.endswith(".xlsx"):
            excel_path = os.path.join(folder, filename)
            logging.info(f"处理文件：{excel_path}")

            profiles = generate_profiles_from_excel(excel_path, system_prompt)

            import uuid
            for p in profiles:
                p["configId"] = f"functiontest-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}"

            # 以输入文件名作为输出前缀
            prefix = os.path.splitext(filename)[0]
            save_profiles_to_excel(profiles, filename_prefix=prefix)

            print_api_examples(profiles)

