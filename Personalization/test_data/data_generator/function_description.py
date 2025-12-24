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
    # 取 function_summary、basic_fields、recommended_fields
    function_summary = config.get("function_summary", "")
    basic_fields = config.get("basic_fields", [])
    recommended_fields = config.get("recommended_fields", [])

    # 构造功能配置 JSON 用于 prompt
    config_for_prompt = {
        "function_summary": function_summary,
        "basic_fields": basic_fields,
        "recommended_fields": recommended_fields
    }

    prompt = f"""
你是一个产品功能说明生成助手。请根据以下功能配置，生成一段自然、口语化的英语功能描述。要求如下：
1. 描述使用/服务人员、功能定位、核心能力、使用场景。
2. 说明功能在使用时需要的一些基本信息，以及可选的偏好信息，但不要以列表形式列出。
3. 描述要连贯、口语化，适合销售代表或普通用户阅读。
4. 保持完整性，让读者能理解功能用途和使用方法。

功能配置：
{json.dumps(config_for_prompt, ensure_ascii=False)}

输出示例风格：
This is an intelligent email response assistant designed for sales representatives. Its main purpose is to help salespeople automatically generate appropriate and personalized replies when communicating with clients via email, making interactions faster and more professional. Whether it’s responding to inquiries, following up with clients, or handling routine business correspondence, this feature can improve work efficiency while ensuring the quality of emails.

During use, the system references some basic information, such as the salesperson’s email address, phone number, and department. This information helps determine the specific business context, enabling the system to generate more accurate responses. Additionally, providing preference information—such as whether the email tone should be formal or casual, or which language to use—is optional but can make the generated emails better aligned with personal style and actual needs.

In short, basic information ensures the functionality works, while preference information helps produce more personalized email replies that closely match real business scenarios.
"""

    return prompt.strip()


# ----------------------------------------------------------------------
# 调用 AICG 生成自然描述
# ----------------------------------------------------------------------
def generate_description_via_aicg(config):
    client = AIGCClient()
    user_prompt = build_user_prompt_from_config(config)

    response = client.call_api(
        model_type="qianwen",
        system_prompt="你是一个英文功能画像生成器，输出自然语言描述",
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
    folder = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\非结构化-en-明确"
    output_folder = os.path.join(folder, "generated_descriptions")
    os.makedirs(output_folder, exist_ok=True)

    for filename in os.listdir(folder):
        if filename.endswith(".xlsx"):
            excel_path = os.path.join(folder, filename)
            logging.info(f"处理文件：{excel_path}")

            output_file = os.path.join(output_folder, f"{os.path.splitext(filename)[0]}_descriptions.xlsx")
            process_excel_and_generate_descriptions(excel_path, output_file)
