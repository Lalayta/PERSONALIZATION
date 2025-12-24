import json
import logging
import sys
import os
import pandas as pd
from datetime import datetime

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../")))
from utils.get_aicg_api import AIGCClient  # 调用 AICG 服务

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# ----------------------------------------------------------------------
# 从 Excel 读取 参考功能描述、上传信息、生成功能描述 
# ----------------------------------------------------------------------
import ast

def load_config_from_excel(filepath):
    df = pd.read_excel(filepath)

    required_cols = ["refer_function_summary", "initialData", "function_summary"]
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Excel 文件缺少 '{col}' 列")

    ref, init_info, gen = [], [], []

    for _, row in df.iterrows():
        try:
            if pd.notna(row["refer_function_summary"]):
                ref.append(ast.literal_eval(row["refer_function_summary"]))
            if pd.notna(row["initialData"]):
                init_info.append(ast.literal_eval(row["initialData"]))
            if pd.notna(row["function_summary"]):
                gen.append(ast.literal_eval(row["function_summary"]))
        except Exception as e:
            logging.error(f"解析出错: {e}\n原始数据: {row}")

    return ref, init_info, gen




# ----------------------------------------------------------------------
# 构建用户 prompt（是否正确）
# ----------------------------------------------------------------------
def build_user_prompt_from_config_right(ref_func, init_info, gen_func):
    prompt = f"""
        角色设定：
        你是一名产品专家，擅长功能定义校验与产品能力评估。

        任务说明：
        我将提供三部分内容：
        1. 参考功能描述
        2. 上传信息（需求背景或补充说明）
        3. 生成功能描述

        请你基于以上信息，从以下三个角度判断【生成功能描述】是否准确：
        - 功能核心能力
        - 功能业务场景 / 业务目标
        - 功能使用/服务对象

        判断标准：
        合理即可，不要求逐字对齐。

        输入内容：
        【参考功能描述】
        {ref_func}

        【上传信息】
        {init_info}

        【生成功能描述】
        {gen_func}

        输出要求（非常重要）：
        1. 只允许输出合法 JSON，不要输出任何解释性文字
        2. 输出1代表准确，0代表不准确
        3. JSON 结构必须严格如下：

        {{
        "是否准确": "1 / 0 ", 
        "原因": "若为准确可写“无”；否则简要说明存在问题的维度与原因"
        }}
        """
    return prompt.strip()
# ----------------------------------------------------------------------
# 构建用户 prompt（是否完整）
# ----------------------------------------------------------------------
def build_user_prompt_from_config_cover(ref_func, init_info, gen_func):
    prompt = f"""
        角色设定：
        你是一名产品专家，擅长功能定义校验与产品能力评估。

        任务说明：
        我将提供三部分内容：
        1. 参考功能描述
        2. 上传信息（需求背景或补充说明）
        3. 生成功能描述

        请你基于以上信息判断【生成功能描述】是否覆盖参考功能描述的三个关键信息：
        - 功能核心能力
        - 功能业务场景 / 业务目标
        - 功能服务对象

       判断标准：
        合理即可，不要求逐字对齐。

        输入内容：
        【参考功能描述】
        {ref_func}

        【上传信息】
        {init_info}

        【生成功能描述】
        {gen_func}

        输出要求：
        1. 只允许输出合法 JSON，不要输出任何解释性文字
        2. JSON 结构严格如下：
        {{
        "覆盖点数": 3,  # 取值范围 0~3，表示生成描述覆盖的关键信息数量
        "原因": "简要说明未覆盖的维度和原因，如果全部覆盖可写“无”"
        }}

        说明：
        - 根据三个维度统计覆盖点数，例如覆盖核心能力和服务对象但未覆盖业务场景，则覆盖点数为2
        - 原因字段简明说明未覆盖或部分覆盖的维度及原因
        """
    return prompt.strip()
# ----------------------------------------------------------------------
# 构建用户 prompt（是否捏造）
# ----------------------------------------------------------------------
def build_user_prompt_from_config_faith( init_info, gen_func):
    prompt = f"""
        角色设定：
        你是一个严格的内容忠实度评估专家。你的任务是判断“生成文本”是否完全忠实于“参考文本”，并输出结构化结果。
        输入内容：

        【参考文本】
        {init_info}

        【生成文本】
        {gen_func}

       ## 核心标准
        - **输出 1 (忠实)**：生成文本中的所有主张均可得到参考文本的**直接支持**或**合理推断**，且无任何冲突或扭曲。
        - **输出 0 (不忠实)**：生成文本中存在**任何一项**以下情况：
        - **幻觉**：添加了参考文本中完全未提及且无法推断的关键信息。
        - **矛盾**：与参考文本中的明确信息直接相反。
        - **扭曲**：改变了原意（如将“可能”改为“一定”，或颠倒因果关系）。

        ### 评估步骤
        1. 逐条提取生成文本中的关键事实和主张。
        2. 在参考文本中为每条主张寻找确切依据。
        3. 对于无直接依据的主张，严格判断其是否为参考信息的合理逻辑延伸。
        4. 识别所有不忠实的问题点（如果有）。


        输出要求：
        1. 只允许输出合法 JSON，不要输出任何解释性文字
        2. JSON 结构严格如下：
        {{
        “verdict”: 1 或 0,
        “reason”: “如果verdict为1，简要说明‘所有信息均得到支持’。如果verdict为0，明确指出不忠实的部分，格式为：‘[不忠实类型]：具体描述。涉及生成文本内容：“…”’。例如：‘幻觉：添加了未提及的细节。涉及生成文本内容：“该产品将于明年发布”。’”
        }}
        """
    return prompt.strip()


# ----------------------------------------------------------------------
# 调用 AICG 评估生成的功能描述描述
# ----------------------------------------------------------------------
def evaluate_description_via_aicg(ref_func, init_info, gen_func):
    client = AIGCClient()
    user_prompt = build_user_prompt_from_config_faith(init_info, gen_func)

    response = client.call_api(
        model_type="qianwen",
        system_prompt="你是一名严格的内容忠实度评估专家。",
        user_prompt=user_prompt
    )

    if not response:
        logging.error("AIGC 调用失败")
        return None

    return response.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
# ----------------------------------------------------------------------
# 解析大模型 JSON
# ----------------------------------------------------------------------
import json
import re
import json
import re
import logging

def parse_evaluation_result(raw_text):
    """
    解析大模型返回的文本，按以下步骤处理：
    1. 去掉 <think>...</think> 标签及内部文字
    2. 去掉 JSON 外部多余空字符
    3. 用 json.loads 解析
    """
    try:
        # 1. 去掉 <think> ... </think> 标签及内部文字
        cleaned_text = re.sub(r'<think>.*?</think>', '', raw_text, flags=re.DOTALL)

        # 2. 去掉前后多余空字符
        cleaned_text = cleaned_text.strip()

        # 3. 找到第一个 { ... } JSON 对象
        match = re.search(r'\{.*\}', cleaned_text, re.DOTALL)
        if not match:
            raise ValueError("未找到 JSON 对象")

        json_text = match.group(0)

        # 4. 解析 JSON
        result = json.loads(json_text)
        return result.get("verdict", ""), result.get("reason", "")
    
    except Exception as e:
        logging.error(f"JSON 解析失败: {e}, 原始内容: {raw_text}")
        return "解析失败", raw_text



# ----------------------------------------------------------------------
# 批量处理 Excel
# ----------------------------------------------------------------------
def process_excel_and_evaluate_inplace(excel_path):
    df = pd.read_excel(excel_path)

    accuracy_list = []
    reason_list = []

    for _, row in df.iterrows():
        ref_func = row["refer_function_summary"]
        init_info = row["initialData"]
        gen_func = row["function_summary"]

        logging.info("正在评估一条功能描述...")
        raw_result = evaluate_description_via_aicg(ref_func, init_info, gen_func)

        if raw_result:
            accuracy, reason = parse_evaluation_result(raw_result)
        else:
            accuracy, reason = "调用失败", "模型未返回结果"

        accuracy_list.append(accuracy)
        reason_list.append(reason)

    # 新增两列
    df["是否捏造"] = accuracy_list
    df["判断原因"] = reason_list

    df.to_excel(excel_path, index=False)
    logging.info(f"评估结果已写回 Excel：{excel_path}")



# ----------------------------------------------------------------------
# 主入口（直接覆盖原文件）
# ----------------------------------------------------------------------
if __name__ == "__main__":
    folder = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\result\结构化"

    for filename in os.listdir(folder):
        if filename.endswith(".xlsx"):
            excel_path = os.path.join(folder, filename)
            logging.info(f"处理文件：{excel_path}")

            try:
                # 调用批量评估函数，直接写回原 Excel 文件
                process_excel_and_evaluate_inplace(excel_path)
                logging.info(f"✔ 评估结果已写回原文件：{excel_path}")
            except Exception as e:
                logging.error(f"处理文件 {filename} 时发生异常: {e}")
