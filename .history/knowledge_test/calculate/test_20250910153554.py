import os
import re
import sys
import json
from typing import List
import pandas as pd
from pathlib import Path
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from knowledge_test.utils.logger import Logger
from knowledge_test.utils.get_filepath_list import FilePathUtil
from knowledge_test.utils.get_aigc_api import AIGCClient
from knowledge_test.utils.get_file_content import DocumentReader
from langchain_core.messages import HumanMessage, SystemMessage

# 初始化日志
logger = Logger.get_logger("calculate_cut_analysis")



def resolve_file_paths(input_path: str, extensions: List[str]) -> List[str]:
    """根据输入路径解析文件列表，只保留.pdf、.docx 和不以数字开头的.xlsx"""
    files = []
    if os.path.isdir(input_path):
        files = FilePathUtil.get_file_paths(input_path, extensions=extensions)
    elif os.path.isfile(input_path):
        files = [input_path] if any(input_path.endswith(ext) for ext in extensions) else []

    filtered_files = []
    for f in files:
        fname = os.path.basename(f)
        if f.endswith((".pdf", ".docx")):
            filtered_files.append(f)
        elif f.endswith(".xlsx") and not re.match(r"^\d", fname):  # 不是数字开头
            filtered_files.append(f)

    return filtered_files


def modify_header(file_path: str, inplace: bool = False) -> pd.DataFrame:
    """修改 Excel 第1列表头为 '检查方式'"""
    try:
        df = pd.read_excel(file_path, sheet_name=0)
        first_col = df.columns[0]
        if first_col != "检查方式":
            df.rename(columns={first_col: "检查方式"}, inplace=True)
            if inplace:
                df.to_excel(file_path, index=False)
                logger.info(f"{file_path} 表头修改并覆盖成功")
        df["来源文件"] = os.path.basename(file_path)
        return df
    except Exception as e:
        logger.error(f"处理文件 {file_path} 出错：{e}")
        return pd.DataFrame()


def get_checkout_list(file_list: List[str], suffix: str = "_checkout.xlsx") -> List[str]:
    """过滤出指定后缀的文件"""
    return [f for f in file_list if f.endswith(suffix)]


def get_file_content_text(file_path: str) -> str:
    """读取文件内容并转换为纯文本"""
    try:
        reader = DocumentReader()
        return reader.get_text_only(file_path)
    except Exception as e:
        logger.error(f"读取文件 {file_path} 出错：{e}")
        return ""


def get_file_complexity(content: str) -> dict:
    """调用大模型评估文档复杂度"""
    if not content.strip():
        return {}

    output_template = {
        "complexity_rating": "C2",
        "confidence_score": 0.85,
        "dimensional_breakdown": {
            "language_readability": "High",
            "content_concept": "High",
            "structure_organization": "Medium",
            "domain_knowledge": "Very High"
        },
        "rationale": "逐步推理说明，需涵盖四个维度的分析逻辑，并解释最终评级原因。"
    }

    system_prompt = """
                    你是一位专业的文档复杂度分析专家，专门根据多维度指标对文本进行复杂度评估。你需要严格遵循给定的规则和步骤，最终输出唯一合法的 JSON 结果。
                    禁止输出任何解释性文字、额外评论或格式以外的内容。
                    """
    user_prompt = f"""
                    请根据以下规则，评估文本的复杂度等级。

                    复杂度等级定义：
                    - C0 (基础级)：结构简单，语言直白，概念单一。如通知、简单说明。
                    - C1 (标准级)：结构清晰，语言规范，涉及有限的专业概念。如SOP、基础手册。
                    - C2 (专业级)：结构明确但内容深入，包含大量专业术语和概念，需要领域知识。如技术白皮书、法律条款。
                    - C3 (复杂级)：结构可能嵌套或非标准，语言高度精炼或抽象，包含多重逻辑关系和推理。如学术论文、金融模型报告。
                    - C4 (专家级)：结构极其复杂或特异，语言充满歧义和隐喻，需要极高的背景知识和逻辑推理能力。如前沿科研、抽象哲学论述。

                    核心评估维度：
                    1. 语言与可读性
                    - 平均句长
                    - 词汇复杂度（基础 vs 高阶/专业词汇）
                    - 可读性（流畅易读 vs 晦涩难读）
                    2. 内容与概念
                    - 专业术语密度
                    - 核心概念数量及关联复杂度
                    - 抽象度（操作性 vs 理论性）
                    3. 结构与组织
                    - 结构层次（浅显 vs 层层嵌套）
                    - 非连续性（是否频繁被表格/列表/引用打断）
                    - 表格中是否存在大量合并单元格的情况
                    - 连贯性与一致性
                    4. 领域与背景知识依赖度
                    - 所需领域知识水平
                    - 对上下文/先验知识的依赖程度

                    输出要求：
                    你必须只输出以下 JSON 格式，不允许出现其他内容：
                    {json.dumps(output_template, ensure_ascii=False, indent=2)}

                    待评估文本：
                    {content}
                        """

    llm_qianwen = AIGCClient(
        url="http://192.168.25.10:32317/v1/chat/completions",
        headers={"Content-Type": "application/json"},
        model="/Qwen3-32B-AWQ",
        stream=False,
        max_tokens=5012,
        vendor="qianwen"
    )

    try:
        result = llm_qianwen.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ])
        return result
    except Exception as e:
        logger.error(f"复杂度评估出错：{e}")
        return {}


def process_checkout_files(input_path: str, output_file: str) -> None:
    """处理 checkout 文件并汇总"""
    excel_files = resolve_file_paths(input_path, [".xlsx"])
    checkout_list = get_checkout_list(excel_files)
    logger.info(f"发现 {len(checkout_list)} 个 checkout 文件")

    all_data = []
    for file in checkout_list:
        df = modify_header(file, inplace=False)
        if not df.empty:
            all_data.append(df)

    if all_data:
        final_df = pd.concat(all_data, ignore_index=True)
        final_df.to_excel(output_file, index=False)
        logger.info(f"汇总结果已保存到 {output_file}")
    else:
        logger.warning("没有生成任何汇总结果")


def process_complexity_analysis(input_path: str, output_file: str) -> None:
    """对文档进行复杂度分析并保存结果（即使中途报错也能写入已有数据）"""
    all_files = resolve_file_paths(input_path, [".xlsx", ".docx", ".pdf"])
    results = []

    try:
        for file in all_files:
            content = get_file_content_text(file)
            result = get_file_complexity(content)
            if result:
                results.append({
                    "file": os.path.basename(file),
                    "analysis": result
                })
    except Exception as e:
        logger.error(f"分析过程中发生错误：{e}")
    finally:
        # 无论成功或失败，都写入已有数据
        if results:
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            logger.info(f"复杂度分析结果已保存到 {output_file}（中途异常时写入部分结果）")
        else:
            logger.warning("没有生成任何复杂度分析结果")

def append_complexity_to_excel(excel_file: str, output_file: str, input_path: str) -> None:
    """在汇总表格中追加复杂度列（支持pdf/docx/非数字开头xlsx）"""
    try:
        df = pd.read_excel(excel_file)
        complexities = []

        for _, row in df.iterrows():
            source_file = row.get("来源文件")
            if not source_file:
                complexities.append("")
                continue

            # 如果是 checkout.xlsx，尝试匹配对应原始文件
            if source_file.endswith("_checkout.xlsx"):
                file_path = os.path.join(input_path, source_file.replace("_checkout.xlsx", ""))
            else:
                file_path = os.path.join(input_path, source_file)

            if not os.path.exists(file_path):
                complexities.append("")
                continue

            content = get_file_content_text(file_path)
            result = get_file_complexity(content)
            if result:
                complexities.append(result.get("complexity_rating", ""))
            else:
                complexities.append("")

        df["复杂度"] = complexities
        df.to_excel(output_file, index=False)
        logger.info(f"已将复杂度结果追加保存到 {output_file}")
    except Exception as e:
        logger.error(f"处理文件 {excel_file} 出错：{e}")

if __name__ == "__main__":
    input_path = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\output\knowledge_cut_compare"
    output_dir = input_path if os.path.isdir(input_path) else os.path.dirname(input_path)

    checkout_file = os.path.join(output_dir, "汇总结果.xlsx")
    complexity_file = os.path.join(output_dir, "复杂度分析结果.json")

    process_checkout_files(input_path, checkout_file)
    process_complexity_analysis(input_path, complexity_file)

    # 在汇总表格中追加复杂度列（考虑 pdf/docx/非数字开头 xlsx）
    append_complexity_to_excel(checkout_file, os.path.join(output_dir, "汇总结果_带复杂度.xlsx"), input_path)
