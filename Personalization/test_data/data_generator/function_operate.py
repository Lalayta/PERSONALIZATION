import json
import logging
import sys
import os
import pandas as pd
from datetime import datetime

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))
from utils.get_aicg_api import AIGCClient  # 调用 AICG 服务

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# ----------------------------------------------------------------------
# 从 Excel 读取 config 列
# ----------------------------------------------------------------------
import ast

def load_config_from_excel(filepath):
    df = pd.read_excel(filepath)
    if "config" not in df.columns:
        raise ValueError("Excel 文件缺少 'config' 列")
    
    configs = []
    for val in df["config"].dropna():
        try:
            # 使用 ast.literal_eval 安全解析单引号字典字符串
            config_json = ast.literal_eval(val)
            configs.append(config_json)
        except Exception as e:
            logging.error(f"解析 config 出错: {e}\n原始数据: {val}")
    return configs



# ----------------------------------------------------------------------
# 构建用户 prompt
# ----------------------------------------------------------------------
def build_user_prompt_from_config(config):
    function_summary = config.get("function_summary", "")
    basic_fields = config.get("basic_fields", [])
    recommended_fields = config.get("recommended_fields", [])

    config_for_prompt = {
        "function_summary": function_summary,
        "basic_fields": basic_fields,
        "recommended_fields": recommended_fields
    }

    # 直接拼接 JSON，避免 str.format() 或 f-string 解析 {}
    prompt = (
        """
你是一个产品功能操作日志生成助手。根据给定的功能配置，生成结构化的英文操作日志信息。要求如下：

1. 每条日志仅包含三个字段：`action`（操作）、`operator`（使用人员）、`content`（操作描述）。
2. `content` 中需要体现功能定位、核心能力和典型使用场景，同时说明操作目的。
3. 如果功能使用中涉及用户提供的基本信息或可选偏好信息（如联系方式、部门信息、邮件语气偏好等），请自然明显明确地在 `content` 中体现，但不要使用列表形式。
4. 输出格式为 JSON list，每条日志用独立对象表示。

功能配置：
"""
        + json.dumps(config_for_prompt, ensure_ascii=False)
        + """


示例输出：
[
  {
    "action": "Activate Feature",
    "operator": "Sales Representative",
    "content": "Turn on the intelligent email assistant to prepare for handling client emails, improve communication efficiency, ensure emails are professional and timely, while the system references existing client information to generate more accurate content."
  },
  {
    "action": "Update Client Information",
    "operator": "Sales Representative",
    "content": "Update the client's contact details and department information to ensure the system generates accurate email content. You can also provide preferences for email tone to create replies that better match personal style."
  },
  {
    "action": "Generate Email Reply",
    "operator": "Sales Representative",
    "content": "Generate a personalized email draft based on client information, saving time on manual writing while maintaining professional and targeted content."
  },
  {
    "action": "Edit Email Content",
    "operator": "Sales Representative",
    "content": "Refine and personalize the system-generated email draft to ensure the final email meets business requirements while retaining personal style."
  }
]


请根据给定的功能配置生成完整的操作日志。
"""
    )

    return prompt



# ----------------------------------------------------------------------
# 调用 AICG 生成自然描述
# ----------------------------------------------------------------------
def generate_description_via_aicg(config):
    client = AIGCClient()
    user_prompt = build_user_prompt_from_config(config)

    response = client.call_api(
        model_type="qianwen",
        system_prompt="你是一个英文功能操作日志信息生成器，输出结构化自然语言描述",
        user_prompt=user_prompt
    )

    if not response:
        logging.error("AICG 调用失败")
        return None

    # 获取生成内容
    raw_text = response.get("choices", [{}])[0].get("message", {}).get("content", "")
    return raw_text.strip()


# ----------------------------------------------------------------------
# 批量处理 Excel
# ----------------------------------------------------------------------
def process_excel_and_generate_descriptions(excel_path, output_path):
    configs = load_config_from_excel(excel_path)
    results = []

    for config in configs:
        logging.info(f"正在生成：{config.get('function_summary', '')}")
        description = generate_description_via_aicg(config)
        if description:
            results.append({
                "refer_base": config.get("basic_fields", ""),
                "refer_recommend": config.get("recommended_fields", ""),
                "refer_function_summary": config.get("function_summary", ""),
                "initialData": description
            })
        else:
            logging.error(f"生成失败：{config.get('function_summary', '')}")

    # 保存结果到 Excel
    df = pd.DataFrame(results)
    df.to_excel(output_path, index=False)
    logging.info(f"生成结果已保存到：{output_path}")
    print(f"✔ 生成结果已保存到：{output_path}")


# ----------------------------------------------------------------------
# 主入口
# ----------------------------------------------------------------------
if __name__ == "__main__":
    folder = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\结构化-en-明确"
    output_folder = os.path.join(folder, "generated_descriptions")
    os.makedirs(output_folder, exist_ok=True)

    for filename in os.listdir(folder):
        if filename.endswith(".xlsx"):
            excel_path = os.path.join(folder, filename)
            logging.info(f"处理文件：{excel_path}")

            output_file = os.path.join(output_folder, f"{os.path.splitext(filename)[0]}_descriptions.xlsx")
            process_excel_and_generate_descriptions(excel_path, output_file)
