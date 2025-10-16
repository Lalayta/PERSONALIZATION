import os
import re
import sys
import json
import pdfplumber
import pandas as pd
from openpyxl import Workbook
from docx import Document
from dotenv import load_dotenv

# ========== 1. 初始化环境 ==========
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from knowledge_test.utils.get_aigc_api import AIGCClient
from knowledge_test.utils.logger import Logger
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

logger = Logger.get_logger('test_cut_analysis')
# 禁止日志冒泡到 root，避免重复打印
logger.propagate = False

def read_excel(file_path: str, mode: int = 0):
    """
    读取 Excel 文件内容
    :param file_path: Excel 文件路径
    :param mode: 0 -> 读取全部内容
                 1 -> 从 content_json 列提取 content 内容
    :return: dict / list / str
    """
    try:
        # 读取Excel
        df = pd.read_excel(file_path, dtype=str)

        if mode == 0:
            # 直接返回完整内容（转为字典列表，方便大模型调用）
            return df.to_dict(orient="records")

        elif mode == 1:
            if "content_json" not in df.columns:
                raise ValueError("Excel 文件缺少 'content_json' 列")

            contents = []
            for raw_json in df["content_json"].dropna():
                try:
                    data = json.loads(raw_json)
                    if "content" in data:
                        contents.append(data["content"])
                except json.JSONDecodeError:
                    continue  # 跳过解析失败的行

            # 返回拼接后的内容
            return "\n\n".join(contents)

        else:
            raise ValueError("mode 参数只能是 0 或 1")

    except Exception as e:
        logger.error(f"读取 Excel 出错: {e}")
        return None

def read_pdf(file_path: str, mode: int = 0):
    """
    读取 PDF 文件内容
    
    :param file_path: PDF 文件路径
    :param mode: 0 -> 读取全文内容（合并为一个字符串）
                 1 -> 按页读取（返回 list，每页一个字符串）
    :return: str 或 list
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"文件未找到: {file_path}")

    try:
        contents = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:  # 可能有些页为空
                    contents.append(text.strip())

        if mode == 0:
            # 合并为一段文本
            return "\n\n".join(contents)
        elif mode == 1:
            # 每页一个元素
            return contents
        else:
            raise ValueError("mode 参数只能是 0 或 1")

    except Exception as e:
        print(f"读取 PDF 出错: {e}")
        return None
    
def read_word(file_path: str, mode: int = 0):
    """
    读取 Word (docx) 文件内容
    
    :param file_path: Word 文件路径
    :param mode: 0 -> 读取全文内容（合并为一个字符串）
                 1 -> 按段落读取（返回 list，每段一个字符串）
    :return: str 或 list
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"文件未找到: {file_path}")

    try:
        doc = Document(file_path)
        contents = []

        for para in doc.paragraphs:
            text = para.text.strip()
            if text:  # 过滤空行
                contents.append(text)

        if mode == 0:
            # 合并成一段
            return "\n\n".join(contents)
        elif mode == 1:
            # 返回段落列表
            return contents
        else:
            raise ValueError("mode 参数只能是 0 或 1")

    except Exception as e:
        print(f"读取 Word 出错: {e}")
        return None

def save_json_to_excel(json_data: dict, excel_path: str):
    """
    将 JSON 数据写入 Excel 文件

    :param json_data: 需要写入的 JSON 数据（dict）
    :param excel_path: 输出的 Excel 文件路径
    """
    wb = Workbook()

    # ========== Sheet 1: evaluation ==========
    ws1 = wb.active
    ws1.title = "evaluation"
    ws1.append(["指标", "分数", "解释"])

    for key, value in json_data.get("evaluation", {}).items():
        ws1.append([key, value.get("score"), value.get("explanation")])

    # ========== Sheet 2: summary ==========
    ws2 = wb.create_sheet("summary")
    ws2.append(["整体质量", json_data.get("summary", {}).get("overall_quality", "")])

    # 优点
    ws2.append([])
    ws2.append(["优点"])
    for strength in json_data.get("summary", {}).get("strengths", []):
        ws2.append([strength])

    # 缺点
    ws2.append([])
    ws2.append(["缺点"])
    for weakness in json_data.get("summary", {}).get("weaknesses", []):
        ws2.append([weakness])

    # 保存文件
    wb.save(excel_path)
    print(f"JSON 已成功写入 Excel: {excel_path}")

if __name__ == "__main__":

    or_file_path = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\output\knowledge_cut_compare\表格\数据标注方法_表格数据\数据标注方法_表格数据.xlsx"
    cut_file_path = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\output\knowledge_cut_compare\表格\数据标注方法_表格数据\54974_数据标注方法_表格数据.xlsx"
    output_file_path = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\output\knowledge_cut_compare\表格\数据标注方法_表格数据\54974_数据标注方法_表格数据_checkout.xlsx"
    base_file_content = read_excel(file_path= or_file_path, mode= 0)
    cut_file_content = read_excel(file_path= cut_file_path, mode= 1)
    # print(f"{base_file_content}")

    system_prompt=  """
                    你是一个专业比对文本的工程师，请严格按照下面的json格式帮我返回内容
                    {
                    "evaluation": {
                        "car": {
                        "score": 0.92,
                        "explanation": "切片文本与原始文本在字符级上大部分匹配，但存在少量符号和空格差异。"
                        },
                        "completeness": {
                        "score": 0.85,
                        "explanation": "大部分切片句子以句号或问号结尾，但有少数句子被截断。"
                        },
                        "coverage": {
                        "score": 0.88,
                        "explanation": "切片基本覆盖了原始文本的主要内容，但遗漏了部分表格数据。"
                        }
                    },
                    "summary": {
                        "overall_quality": "良好",
                        "strengths": ["切片覆盖率高", "字符匹配度较好"],
                        "weaknesses": ["部分切片不完整", "格式内容有遗漏"]
                    }
                    }
                    """
    user_prompt= f"""
                    请根据提供的“原始文本”和“切片文本”，从以下三个维度进行评估，并严格输出 JSON 格式结果：  

                    1. 字符准确率（car）：  
                    - 定义：切片文本与原始文本在字符级别的匹配程度。  
                    - 输出：0~1 之间的小数，保留两位小数。  

                    2. 切片完整性（completeness）：  
                    - 定义：切片是否为完整的语义单元（例如句子或段落没有被截断）。  
                    - 输出：0~1 之间的小数，保留两位小数。  

                    3. 覆盖率（coverage）：  
                    - 定义：切片是否覆盖了原始文本中的主要信息点。  
                    - 输出：0~1 之间的小数，保留两位小数。  

                    请严格按照json格式帮我输出内容：  
                    下面是输入内容：  
                    原始文本：  
                    {base_file_content}
                    切片文本:
                    {cut_file_content}
                 """

    chatgpt_client = AIGCClient(
        url= "http://fosp-gateway.vemic.com/aigc-direct/api/aigc-server-t2/mix/v1/chat/completion/plus",
        headers= {
                "Content-Type": "application/json",
                "Open-ID": "hrIjaJ495biYds56jT",
                "Developer-Secret": "sxnEM90Q",
                "Service-Code": "aigc-direct",
                "Service-Type": "3",
                "User-Flag": "auto_test_answer_quality"
                },

        default_params={
            "channel": "OpenAI",
            "model": "gpt-4.1",
            "maxTokens": 10000,
        },
        vendor="chatgpt",
        )
    
    result = chatgpt_client.invoke([
        SystemMessage(content= system_prompt),
        HumanMessage(content=  user_prompt)
    ])
    logger.info(f"{result}")
    # logger.info(result.content())
    # 先转成 dict
    # 1. 取出字符串
    if isinstance(result, AIMessage):
        raw_content = result.content
    else:
        raw_content = str(result)  # 容错，确保是字符串

    # 2. 如果是纯 JSON 字符串，直接解析
    try:
        parsed_content = json.loads(raw_content)
    except json.JSONDecodeError:
        # 如果 content 不是严格 JSON，可以尝试修复
        print("解析失败，原始内容：", raw_content)
        parsed_content = {}

    # 方式 1：存成 JSON 格式字符串
    msg1 = AIMessage(content=json.dumps(parsed_content, ensure_ascii=False, indent=2))
    msg1_json = msg1.content
    json_loads = json.loads(msg1_json)
    save_json_to_excel(json_data= json_loads, excel_path= output_file_path)


