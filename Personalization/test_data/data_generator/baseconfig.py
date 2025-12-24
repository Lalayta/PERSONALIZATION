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
    - 任何自然语言描述（除 JSON 中的字符串字段外） 
    - 任何代码块标记 
    - 任何前后缀文字 
    必须严格输出 JSON 数组（长度为 10），其中每个元素是一个功能画像对象。 
    每个功能画像必须包含以下字段，并严格遵守类型要求： 
    - function_summary：字符串 
    - basic_fields：用于存储用户的基础信息或者核心重要的信息字段，字符串数组（如 ["email","phone"]），禁止输出字符串或对象 
    - recommended_fields：一般为次要或抽象的一些字段，字符串数组（如 ["tone","language"]），禁止输出字符串或对象 
    - update_method：字符串，只能是 "cover" 或 "add" 
    - update_freq：对象，格式固定为： { "turn_num": 整数（如 1、2、3）, "time_interval": "" } 禁止将 update_freq 输出为字符串 
    - timeliness：字符串，只能是:daily/weekly/monthly/quarterly/yearly/no_limit,严禁输出realtime、daily 
    输出必须是合法 JSON，不得出现多余文本，也不得包含注释、非 JSON 内容。 
    生成的输出必须是**严格的 JSON 数组**，每个元素即一个功能画像。确保 JSON 格式正确，不要包含多余文本。 """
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
请基于下面这段 function_summary 生成 1 个功能画像，严格输出 JSON 数组格式（长度为 1）：

function_summary：{summary}

必须满足以下要求并以纯 JSON 数组输出：

1. function_summary 必须一字不差直接使用我给你的这个，不允许二次生成。

2. basic_fields 必须是 3~5 个字符串，例如：["email","phone","department"]

3. recommended_fields 必须是 0~5 个字符串，例如：["tone","language"]

4. update_method 只能是 "cover" 或 "add"

5. update_freq 必须是对象：{{"turn_num": 整数, "time_interval": ""}}

6. timeliness 必须是以下之一：daily/weekly/monthly/quarterly/yearly/no_limit

严格输出如下示例的 JSON 格式：

[
  {{
    "function_summary": "xxx",
    "basic_fields": ["email","phone"],
    "recommended_fields": ["tone","language"],
    "update_method": "cover",
    "update_freq": {{"turn_num": 3, "time_interval": ""}},
    "timeliness": "weekly"
  }}
]
"""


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
    json_match = re.search(r"\[.*\]", clean_text, flags=re.DOTALL)
    if not json_match:
        logging.error(f"未找到 JSON 数组，原始文本:\n{clean_text}")
        return None

    profiles = json.loads(json_match.group(0))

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
def save_profiles_to_excel(profiles, filename_prefix="function_summary"):
    folder = os.path.join(os.path.dirname(__file__), "base_config\功能5")
    os.makedirs(folder, exist_ok=True)

    while True:
        filename = f"{filename_prefix}_baseconfig.xlsx"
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
    import glob

    input_dir = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_data\data_generator\function_summary\功能5"
    excel_files = glob.glob(os.path.join(input_dir, "*.xlsx"))

    if not excel_files:
        print(f"❌ 未找到 Excel 文件，请检查目录: {input_dir}")
        exit(1)

    for excel_path in excel_files:
        print(f"\n📥 正在处理文件：{excel_path}")

        profiles = generate_profiles_from_excel(excel_path, system_prompt)

        # 添加 configId
        import uuid
        for p in profiles:
            p["configId"] = f"functiontest-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}"

        # 输出文件名与输入一致
        base = os.path.splitext(os.path.basename(excel_path))[0]
        save_profiles_to_excel(profiles, filename_prefix=base)

    print("\n🎉 所有文件处理完成！")
