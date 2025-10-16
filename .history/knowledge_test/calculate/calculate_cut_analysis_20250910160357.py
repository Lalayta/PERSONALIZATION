import os
import re
import sys
from dotenv import load_dotenv
from typing import List
import pandas as pd

# 1. 加载 .env 文件
load_dotenv()
# 2. 读取 PYTHONPATH 环境变量
python_path = os.getenv("PYTHONPATH")
# 3. 如果路径存在并且没在 sys.path 里，就加进去
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from knowledge_test.utils.logger import Logger
from knowledge_test.utils.get_filepath_list import FilePathUtil
from knowledge_test.utils.get_aigc_api import AIGCClient
from langchain_core.messages import HumanMessage, SystemMessage

logger = Logger.get_logger("calculate_cut_analysis")


def modify_header(file_path: str) -> pd.DataFrame:
    """
    修改第1列表头为 '检查方式' 并返回第一个sheet的DataFrame
    """
    try:
        df = pd.read_excel(file_path, sheet_name=0)

        # 修改第1列表头
        first_col = df.columns[0]
        if first_col != "检查方式":
            df.rename(columns={first_col: "检查方式"}, inplace=True)
            # 覆盖保存
            df.to_excel(file_path, index=False)
            logger.info(f"{file_path} 表头修改成功")

        df["来源文件"] = os.path.basename(file_path)
        return df

    except Exception as e:
        logger.error(f"处理文件 {file_path} 出错：{e}")
        return pd.DataFrame()


def get_checkout_list(file_list: List[str], suffix: str = "_checkout.xlsx") -> List[str]:
    """
    获取所有以 '_checkout.xlsx' 结尾的文件
    """
    return [f for f in file_list if f.endswith(suffix)]

def get_file_complex(file_list: List[str], content: str) -> dict:

    
    output_json = """
                    {
                    "complexity_rating": "C2",         // 最终等级 (C0, C1, C2, C3, C4)
                    "confidence_score": 0.85,          // 你对此评估的置信度 (0-1)
                    "dimensional_breakdown": {
                        "language_readability": "High",  // (Low, Medium, High, Very High)
                        "content_concept": "High",
                        "structure_organization": "Medium",
                        "domain_knowledge": "Very High"
                    },
                    "rationale": "逐步推理说明，需涵盖四个维度的分析逻辑，并解释最终评级原因。"
                    }
                  """
    
    system_promot = """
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
                - 连贯性与一致性
                4. 领域与背景知识依赖度
                - 所需领域知识水平
                - 对上下文/先验知识的依赖程度

                输出要求：
                你必须只输出以下 JSON 格式，不允许出现其他内容：
                {output_json}

                待评估文本：
                {content}
                    """
    llm_qianwen = AIGCClient(
        url= "http://192.168.25.10:32317/v1/chat/completions",
        headers= {"Content-Type": "application/json"},
        model= "/Qwen3-32B-AWQ",
        stream= False,
        max_tokens= 5012,
        frequency_penalty= 0.0,
        presence_penalty= 0.0,
        top_p= 1.0,
        vendor= "qianwen"
    )

    result = llm_qianwen.invoke([
        SystemMessage(content="你是一个聊天机器人"),
        HumanMessage(content="你好，请用JSON格式回答我：今天的心情如何？")
    ])

    return {}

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

if __name__ == "__main__":

    # 输入路径（目录或文件）
    input_path = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\output\knowledge_cut_compare"

    try:
        # 确定输出目录
        if os.path.isdir(input_path):
            output_dir = input_path
        else:
            output_dir = os.path.dirname(input_path)

        output_file = os.path.join(output_dir, "汇总结果.xlsx")

        # 如果汇总文件已存在且不为空，则跳过
        if os.path.exists(output_file):
            try:
                existing_df = pd.read_excel(output_file)
                if not existing_df.empty:
                    logger.info(f"{output_file} 已存在且有数据，跳过汇总生成")
                    checkout_list, all_data = [], []
                else:
                    logger.info(f"{output_file} 已存在但为空，将重新生成")
                    existing_df = None
            except Exception as e:
                logger.warning(f"读取 {output_file} 出错，将重新生成：{e}")
                existing_df = None
        else:
            existing_df = None

        if existing_df is None:  # 只有在不存在或为空时才执行
            if os.path.isdir(input_path):
                excel_file_path = FilePathUtil.get_file_paths(input_path, extensions=[".xlsx"])
            elif os.path.isfile(input_path):
                excel_file_path = [input_path] if input_path.endswith(".xlsx") else []
            else:
                excel_file_path = []
                logger.error(f"输入路径无效: {input_path}")

            checkout_list = get_checkout_list(file_list=excel_file_path)
            logger.info(f"一共获取到了 {len(checkout_list)} 个文件")

            all_data = []
            for file in checkout_list:
                df = modify_header(file)
                if not df.empty:
                    all_data.append(df)

            if all_data:
                final_df = pd.concat(all_data, ignore_index=True)
                final_df.to_excel(output_file, index=False)
                logger.info(f"汇总结果已保存到 {output_file}")
            else:
                logger.warning("没有生成任何汇总结果")
    except Exception as e:
        logger.error(f"处理目录时出错：{e}")

    """对文档进行复杂度分析并保存结果（即使中途报错也能写入已有数据）"""
    all_files = resolve_file_paths(input_path, [".xlsx", ".docx", ".pdf"])
    for file_path in all_files:
        logger(f"{file_path}")