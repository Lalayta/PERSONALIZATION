# function_profile generator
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
# 系统提示词（System Prompt）
# ----------------------------------------------------------------------

system_prompt = """
你是一个智能销售平台的功能画像生成器，只能输出结构完全正确的 JSON。

禁止输出：
- 任何解释、推理、说明、分析
- 任何自然语言描述（除 JSON 中的字符串字段外）
- 任何代码块标记
- 任何前后缀文字

必须严格输出 JSON 输出（长度为 10），其中每个元素是一个功能画像对象。

每个功能画像必须包含以下字段，并严格遵守类型要求：

- function_summary：字符串
function_summary 功能描述必须包含三个核心要素:
1. 服务对象 (User/Role), 明确指出了该功能为谁服务或哪个角色服务的(例如: 为"供应商", 为"买家", 为"管理员"等).
2. 核心能力 (Core Capability), 明确描述了该功能的核心动作或服务是什么(例如：“询盘生成服务”、“数据分析能力”、“自动风控”).
3. 业务目标/场景 (Business Goal/Scenario)：明确描述了该功能是为了解决什么问题或应用于什么业务场景.(例如：用于“回复买家询盘”、为了“生成销售报告”、实现了“防止恶意下单”).
   严格按照格式生成：这是一个供xxxxxx使用的xxxx工具/服务，核心能力是xxxxxxx，应用于xxxxxx业务场景/目标

成功样例：该功能为供应商服务，提供询盘生成服务，以便更好地回复买家询盘。
失败样例：该功能提供数据分析能力，以便生成销售报告。（缺少服务对象 (User/Role) 要素）

"""

# ----------------------------------------------------------------------
# 用户提示词（User Prompt）
# ----------------------------------------------------------------------
user_prompt = """
请生成 10 个智能销售平台的功能画像，必须满足以下要求并以纯 JSON 数组输出：

1. function_summary 必须说明：
- 服务对象 (User/Role), 明确指出了该功能为谁服务或哪个角色服务的(例如: 为"供应商", 为"买家", 为"管理员"等).
- 核心能力 (Core Capability), 明确描述了该功能的核心动作或服务是什么(例如：“询盘生成服务”、“数据分析能力”、“自动风控”).
- 业务目标/场景 (Business Goal/Scenario)：明确描述了该功能是为了解决什么问题或应用于什么业务场景.(例如：用于“回复买家询盘”、为了“生成销售报告”、实现了“防止恶意下单”).
   严格按照格式生成：这是一个供xxxxxx使用的xxxx工具/服务，核心能力是xxxxxxx，应用于xxxxxx业务场景/目标


[
  {
    "function_summary": " ",
  }
]

请直接输出 JSON 数组，不要添加任何解释、说明或额外文字。


"""

# ----------------------------------------------------------------------
# 生成功能画像主函数
# ----------------------------------------------------------------------
def generate_function_profiles():
    import re
    client = AIGCClient()
    response = client.call_api(
        model_type="qianwen",
        system_prompt=system_prompt,
        user_prompt=user_prompt
    )

    if response is None:
        logging.error("API调用失败，未生成功能画像")
        return []

    try:
        choices = response.get("choices", [])
        if not choices:
            logging.error("API未返回choices")
            return []

        raw_text = choices[0].get("message", {}).get("content", "")

        # === 核心修复：过滤掉 <think>...</think> 的内容 ===
        clean_text = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()

        # === 提取 JSON 数组（即使前后有解释文字也能提取）===
        json_match = re.search(r"\[.*\]", clean_text, flags=re.DOTALL)
        if not json_match:
            raise ValueError("未找到 JSON 数组内容")

        json_text = json_match.group(0)

        profiles = json.loads(json_text)

        if not isinstance(profiles, list):
            raise ValueError("返回内容不是列表 JSON")

        logging.info("成功生成功能画像")
        return profiles

    except Exception as e:
        logging.error(f"解析API响应失败: {e}\n原始输出: {raw_text}")
        return []



# ----------------------------------------------------------------------
# 保存生成结果到 Excel
# ----------------------------------------------------------------------
def save_profiles_to_excel(profiles, filename_prefix="function_summary"):
    # 保存目录：function_data
    folder = os.path.join(os.path.dirname(__file__), "function_summary/功能5")
    os.makedirs(folder, exist_ok=True)

    # 自动递增序号的文件名
    index = 1
    while True:
        filename = f"{filename_prefix}_{index}.xlsx"
        file_path = os.path.join(folder, filename)
        if not os.path.exists(file_path):
            break
        index += 1

    # 保存为 Excel
    df = pd.DataFrame(profiles)
    df.to_excel(file_path, index=False)

    logging.info(f"结果已保存至: {file_path}")
    print(f"✔ 功能画像已写入 Excel：{file_path}")

    return file_path






# ----------------------------------------------------------------------
# 主入口
# ----------------------------------------------------------------------
if __name__ == "__main__":
    num = 10
    for i in range(num):
        profiles = generate_function_profiles()

        if profiles:
            
            save_profiles_to_excel(profiles)     # 保存为 Excel

        else:
            print("❌ 生成失败")
