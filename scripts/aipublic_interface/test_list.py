import os
import sys
import re
import json
import pandas as pd
from datetime import datetime
import requests
import difflib
import PyPDF2
import docx
import subprocess
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import time
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import pytesseract
from pdf2image import convert_from_path
import tempfile

# 添加路径依赖
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.utils.write_seatable_content import InputSeaTableClient
from scripts.utils.get_aigc_api import AIGCClient
from scripts.aipublic_interface.knowledge_list_client import KnowledgeListClient
from scripts.aipublic_interface.get_session import SessionManager

# 系统提示词（用于 AI 评估）
system_prompt = """
你是一位专业的文档切片质量评估专家，任务是根据以下标准对用户提供的文本切片进行分析，并返回固定格式的JSON结果。

你将从三个维度判断切片质量，请根据每条切片的实际内容，严格做出判断：

1. **语义连贯**
   - 切片内部的句子是否通顺自然、有清晰的逻辑结构
   - 是否存在断裂、不通顺、上下句无关联等现象

2. **语义完整**
   - 切片是否构成一个完整的语义单元
   - 是否缺失必要的上下文（如前置定义、因果说明、主语缺失等）

3. **重叠度合适**
   - 切片是否存在明显冗余（内容重复、前后段重复）
   - 是否存在前文/后文过多引用或切割过碎导致语义重复或缺失

⚠️返回要求：
- 请只返回以下JSON结构（不要输出任何其他内容，如说明、标点、开场白、```json标签），且只能用"是"或"否"回答每个维度：
- 返回示例
{
  "语义连贯": "是",         // 只能是 "是" 或 "否"
  "语义完整": "否",         // 只能是 "是" 或 "否"
  "重叠度合适": "否"        // 只能是 "是" 或 "否"
}
"""


# ======================= 新增函数：语义相似度计算 =======================

def calculate_semantic_similarity(original_text, merged_text):
    """
    计算原始文档与合并后切片内容的语义相似度
    """
    # 使用本地预训练模型
    model_path = "D:\\project\\paraphrase-multilingual-MiniLM-L12-v2"
    model = SentenceTransformer(model_path)

    # 处理长文本
    def process_long_text(text):
        """将长文本分割为段落并获取平均嵌入"""
        if len(text) > 500:  # 如果文本过长，分段处理
            paragraphs = []
            start = 0
            while start < len(text):
                end = min(start + 500, len(text))
                # 尝试在句子边界处分割（如果找到句号，则按句子分割，否则按500字符分割）
                split_point = text.rfind('.', start, end) + 1
                if split_point <= start:
                    split_point = text.rfind('。', start, end) + 1
                if split_point <= start:  # 如果没有找到，则在end处分割
                    split_point = end
                paragraphs.append(text[start:split_point])
                start = split_point
            embeddings = model.encode(paragraphs)
            return np.mean(embeddings, axis=0)
        else:
            return model.encode([text])[0]

    try:
        # 计算文本嵌入
        orig_embedding = process_long_text(original_text)
        merged_embedding = process_long_text(merged_text)

        # 计算余弦相似度
        similarity = cosine_similarity([orig_embedding], [merged_embedding])[0][0]
        return float(similarity)  # 转换为Python float
    except Exception as e:
        print(f"[错误] 计算语义相似度失败: {str(e)}")
        return 0.0  # 返回默认值


# ======================= 文档处理与比较函数修改 =======================

def compare_original_with_slices(original_text: str, slice_data: list) -> dict:
    """比较原始文档与合并后的切片内容"""
    # 合并所有切片内容
    merged_content = "".join([item.get("content", "") for item in slice_data])
    merged_text = extract_pure_text(merged_content)

    # 计算字符级相似度
    char_similarity = difflib.SequenceMatcher(None, original_text, merged_text).ratio()

    # 计算语义相似度
    semantic_similarity = calculate_semantic_similarity(original_text, merged_text)

    # 创建SequenceMatcher对象
    matcher = difflib.SequenceMatcher(None, original_text, merged_text)

    # 检测内容缺失
    missing_text = ""
    if len(original_text) > len(merged_text):
        # 寻找缺失的部分
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == 'delete':
                missing_text += original_text[i1:i2]

    # 检测内容错误
    errors = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'replace':
            original_segment = original_text[i1:i2]
            merged_segment = merged_text[j1:j2]
            errors.append({
                "position": i1,
                "original": original_segment,
                "merged": merged_segment
            })

    # 创建标记缺失后的参考内容
    marked_missing_content = original_text
    if missing_text:
        # 用HTML标记高亮缺失部分
        marked_missing_content = re.sub(
            re.escape(missing_text),
            f'<span style="background-color: #ffcccc; font-weight: bold;">{missing_text}</span>',
            marked_missing_content
        )

    # 创建标记错误后的合并内容
    marked_merged_content = merged_content
    for error in errors:
        # 用HTML标记高亮错误部分
        marked_merged_content = re.sub(
            re.escape(error["merged"]),
            f'<span style="background-color: #ffcc00; font-weight: bold;">{error["merged"]}</span>',
            marked_merged_content
        )

    return {
        "char_similarity": float(char_similarity),  # 转换为Python float
        "semantic_similarity": float(semantic_similarity),  # 转换为Python float
        "original_length": len(original_text),
        "merged_length": len(merged_text),
        "missing_text": missing_text[:500] + ("..." if len(missing_text) > 500 else ""),
        "error_count": len(errors),
        "errors": json.dumps(errors) if errors else "",  # 只保存前3个错误示例
        "original_content": original_text,  # 参考文档完整内容
        "merged_content": merged_content,  # 切分合并后内容
        "marked_missing_content": marked_missing_content,  # 标记缺失后的参考内容
        "marked_errors_content": marked_merged_content  # 标记错误后的合并内容
    }


def extract_pure_text(text: str) -> str:
    """提取纯文本内容：只保留中文、英文和数字，完全去除所有标点符号、空格和特殊字符"""
    # 保留中文、英文、数字
    cleaned_text = re.sub(r'[^\u4e00-\u9fa5a-zA-Z0-9]', '', text)
    return cleaned_text.lower()


def read_reference_document(file_path: str) -> str:
    """读取原始文档内容并提取纯文本"""
    if not os.path.exists(file_path):
        print(f"[错误] 文件不存在: {file_path}")
        return ""

    file_ext = os.path.splitext(file_path)[1].lower()

    if file_ext == '.pdf':
        return extract_text_from_pdf(file_path)
    elif file_ext == '.docx':
        return extract_text_from_docx(file_path)
    elif file_ext == '.doc':
        return extract_text_from_doc(file_path)
    else:
        # 尝试使用文本文件读取
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            return extract_pure_text(content)
        except Exception:
            return ""


def extract_text_from_pdf(file_path: str) -> str:
    """从PDF文件中提取文本内容，支持图片型PDF"""
    try:
        # 先尝试标准文本提取
        contents = []
        with open(file_path, 'rb') as pdf_file:
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            for page in pdf_reader.pages:
                text = page.extract_text()
                if text:
                    contents.append(text)

        full_text = "".join(contents)

        # 如果文本提取失败或内容过少，尝试OCR
        if len(full_text) < 100:  # 假设有效文档至少100字符
            print("[警告] 文本提取可能失败，尝试OCR...")
            return extract_text_from_image_pdf(file_path)

        return extract_pure_text(full_text)
    except Exception as e:
        print(f"[PDF错误] 处理失败: {str(e)}")
        # 尝试OCR作为后备方案
        return extract_text_from_image_pdf(file_path)

def extract_text_from_docx(file_path: str) -> str:
    """从DOCX文件中提取文本内容，然后提取纯文本"""
    try:
        doc = docx.Document(file_path)
        text = "".join(para.text for para in doc.paragraphs if para.text.strip())
        return extract_pure_text(text)
    except Exception:
        return ""

def extract_text_from_doc(file_path: str) -> str:
    """从DOC文件中提取文本内容，然后提取纯文本"""
    try:
        result = subprocess.run(
            ['antiword', file_path],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='ignore'
        )
        if result.returncode == 0:
            return extract_pure_text(result.stdout)
        return ""
    except Exception:
        return ""


def extract_text_from_image_pdf(file_path: str) -> str:
    """使用OCR从图片型PDF中提取文本"""
    try:
        # 创建临时目录保存转换后的图片
        with tempfile.TemporaryDirectory() as temp_dir:
            # 将PDF转换为图片
            images = convert_from_path(file_path, output_folder=temp_dir)

            # 处理每页图片
            full_text = ""
            for i, image in enumerate(images):
                # 使用OCR识别图片中的文本
                text = pytesseract.image_to_string(image, lang='chi_sim+eng')
                full_text += text + "\n"

            return extract_pure_text(full_text)
    except Exception as e:
        print(f"[OCR错误] 处理图片型PDF失败: {str(e)}")
        return ""

def check_ocr_dependencies():
    """检查OCR依赖是否安装"""
    try:
        # 检查Tesseract是否安装
        pytesseract.get_tesseract_version()
        return True
    except pytesseract.TesseractNotFoundError:
        print("[严重错误] Tesseract OCR未安装，无法处理图片型PDF")
        print("请从 https://github.com/UB-Mannheim/tesseract/wiki 下载并安装Tesseract")
        return False

def upload_comparison_to_seatable(comparison_result: dict, file_path: str):
    """将原始文档与切片合并内容的比较结果上传到SeaTable"""
    # 配置 SeaTable 连接参数
    api_token = '14ae3c82ec669afd66ab20d343bf2a6ad7815441'
    table_name = '文档完整性评估结果'
    server_url = 'https://seatable.vemic.com/'

    # 初始化客户端
    client = InputSeaTableClient(api_token=api_token, table_name=table_name, server_url=server_url)

    # 确保表存在并创建所需列
    expected_columns = {
        "文件路径": "text",  # 新增文件路径列
        "参考文档完整内容": "long-text",  # 新增参考文档完整内容
        "切分合并后内容": "long-text",  # 新增切分合并后内容
        "标记缺失后的参考内容": "long-text",  # 新增标记缺失后的参考内容
        "标记错误后的合并内容": "long-text",  # 新增标记错误后的合并内容
        "字符相似度": "number",
        "语义相似度": "number",
        "原始文档长度": "number",
        "合并内容长度": "number",
        "缺失内容摘要": "long-text",
        "错误数量": "number",
        "错误示例": "long-text"
    }
    client.ensure_columns_exist(expected_columns)

    # 准备要插入的行数据
    row_data = {
        "文件路径": file_path,  # 新增文件路径
        "参考文档完整内容": comparison_result["original_content"],  # 新增参考文档完整内容
        "切分合并后内容": comparison_result["merged_content"],  # 新增切分合并后内容
        "标记缺失后的参考内容": comparison_result["marked_missing_content"],  # 新增标记缺失后的参考内容
        "标记错误后的合并内容": comparison_result["marked_errors_content"],  # 新增标记错误后的合并内容
        "字符相似度": comparison_result["char_similarity"],
        "语义相似度": comparison_result["semantic_similarity"],
        "原始文档长度": comparison_result["original_length"],
        "合并内容长度": comparison_result["merged_length"],
        "缺失内容摘要": comparison_result["missing_text"],
        "错误数量": comparison_result["error_count"],
        "错误示例": comparison_result["errors"]
    }

    # 插入行
    client.append_rows([row_data])
    print(f"[完成] 成功上传文档完整性评估结果到 SeaTable 表 [{table_name}]")

# ======================= 原有函数保持不变 =======================

def evaluate_slices(full_data: dict) -> list:
    aigc_client = AIGCClient()
    slice_data = full_data.get("data", {}).get("items", [])
    evaluated_results = []

    for idx, item in enumerate(slice_data, 1):
        content = item.get("content", "")
        raw_item_str = json.dumps(item, ensure_ascii=False)

        user_prompt = f"""
                    请基于以下文本切片内容，严格判断"语义连贯"、"语义完整"、"重叠度合适"三个指标，每项只能是"是"或"否"。

                    只返回严格符合如下格式的JSON，不要有任何其他内容：

                    {{
                    "语义连贯": "是" 或 "否",
                    "语义完整": "是" 或 "否",
                    "重叠度合适": "是" 或 "否"
                    }}

                    文本切片内容：
                    \"\"\"{content}\"\"\""""

        # print(f"[Info] 正在评估第 {idx} 条切片...")

        response = aigc_client.call_api(
            model_type="qianwen",
            system_prompt=system_prompt,
            user_prompt=user_prompt
        )

        if not response or "choices" not in response:
            print(f"[警告] 第 {idx} 条切片评估失败，接口无有效返回")
            result = {
                "raw_slice_item": raw_item_str,
                "content": content,
                "语义连贯": None,
                "语义完整": None,
                "重叠度合适": None
            }
        else:
            try:
                answer_text = response['choices'][0]['message']['content']
                print(f"\n[Debug] 原始返回内容第 {idx} 条:\n{answer_text}\n")

                # 清理特殊字符并提取 JSON
                answer_text = answer_text.replace("“", '"').replace("”", '"').replace("：", ':')
                json_candidates = re.findall(r"\{[\s\S]*?\}", answer_text)
                result_dict = {}

                for candidate in json_candidates:
                    try:
                        result_dict = json.loads(candidate)
                        break
                    except json.JSONDecodeError:
                        continue

                if not result_dict:
                    raise ValueError("无法提取有效JSON")

            except Exception as e:
                print(f"[错误] 第 {idx} 条切片JSON解析失败: {e}")
                result_dict = {
                    "语义连贯": None,
                    "语义完整": None,
                    "重叠度合适": None
                }

            result = {
                "raw_slice_item": raw_item_str,
                "content": content,
                "语义连贯": result_dict.get("语义连贯"),
                "语义完整": result_dict.get("语义完整"),
                "重叠度合适": result_dict.get("重叠度合适"),
            }

        evaluated_results.append(result)

    return evaluated_results


def export_to_excel(evaluated_results: list, output_dir: str):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    now_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"slice_evaluation_{now_str}.xlsx"
    output_path = os.path.join(output_dir, filename)

    df = pd.DataFrame(evaluated_results)
    df = df[["raw_slice_item", "content", "语义连贯", "语义完整", "重叠度合适"]]  # 修改列顺序

    df.to_excel(output_path, index=False)
    print(f"[完成] 评估结果已保存到 {output_path}")


def upload_to_seatable(evaluated_results: list, file_path: str):
    """
    将评估结果批量上传到 SeaTable 表格中。

    :param evaluated_results: 评估后的结果列表
    :param file_path: 原始文件路径（新增）
    """
    # 配置 SeaTable 连接参数
    api_token = '14ae3c82ec669afd66ab20d343bf2a6ad7815441'  # 替换为你的实际 API Token
    table_name = '上传文本切片质量评估'  # 表名可自定义
    server_url = 'https://seatable.vemic.com/'

    # 初始化客户端
    client = InputSeaTableClient(api_token=api_token, table_name=table_name, server_url=server_url)

    # 构造要插入的数据
    rows_data = []
    for idx, result in enumerate(evaluated_results, start=1):
        row = {
            "文件路径": file_path,  # 新增文件路径
            "原始数据": result["raw_slice_item"],
            "内容": result["content"],
            "语义连贯": result["语义连贯"] or "",
            "语义完整": result["语义完整"] or "",
            "重叠度合适": result["重叠度合适"] or ""
        }
        rows_data.append(row)

    # 确保表和列存在，并上传数据
    expected_columns = {
        "文件路径": "text",  # 新增文件路径列
        "原始数据": "long-text",
        "内容": "long-text",
        "语义连贯": "long_text",
        "语义完整": "long_text",
        "重叠度合适": "long_text"
    }

    client.ensure_columns_exist(expected_columns)
    client.append_rows(rows_data)

    print(f"[完成] 成功上传 {len(rows_data)} 条评估结果到 SeaTable 表 [{table_name}]")


if __name__ == "__main__":
    env = "prod"
    user_name = "cuiwenjie"
    knowledge_base_id = 3495 # 知识ID，并非知识库ID
    original_doc_path = r"D:\downloads\knowledgerestesting-AIM_PL_2025_07\output\picture\PDF\pic_test.pdf"  # 原始文档路径

    # 创建支持重试和禁用SSL验证的会话
    session = requests.Session()

    # 禁用SSL验证（仅用于测试环境）
    session.verify = False

    # 添加重试机制
    retry_strategy = Retry(
        total=5,  # 最大重试次数
        status_forcelist=[429, 500, 502, 503, 504],  # 需要重试的状态码
        allowed_methods=["GET", "POST"],  # 重试的HTTP方法
        backoff_factor=1,  # 重试间隔因子
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    # 获取会话ID
    session_manager = SessionManager(env=env)
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
        print("[错误] 无法获取 SESSION_ID，终止测试")
        exit(1)

    session.headers["Cookie"] = f"SESSION_ID={session_id}"
    client = KnowledgeListClient(env=env, session=session)

    # 分页获取所有 items
    all_slice_data = []
    page_no = 1
    page_size = 400
    max_retries = 3  # 最大重试次数
    retry_delay = 2  # 重试延迟（秒）

    while True:
        result = None
        for attempt in range(max_retries):
            try:
                print(f"[Info] 正在获取第 {page_no} 页数据 (尝试 {attempt + 1}/{max_retries})...")
                result = client.list_knowledge(knowledge_base_id=knowledge_base_id, page_no=page_no,
                                               page_size=page_size)
                if result:
                    break  # 成功获取数据，跳出重试循环
            except requests.exceptions.SSLError as e:
                print(f"[SSL错误] 第 {page_no} 页请求失败: {e}")
                if attempt < max_retries - 1:
                    print(f"[Info] {retry_delay}秒后重试...")
                    time.sleep(retry_delay)
            except Exception as e:
                print(f"[请求错误] 第 {page_no} 页请求失败: {e}")
                if attempt < max_retries - 1:
                    print(f"[Info] {retry_delay}秒后重试...")
                    time.sleep(retry_delay)

        if not result:
            print(f"[错误] 第 {page_no} 页请求失败，已达到最大重试次数")
            # 尝试降级处理 - 如果之前已获取部分数据，则继续处理
            if all_slice_data:
                print(f"[警告] 使用已获取的 {len(all_slice_data)} 条数据继续处理")
                break
            else:
                print("[错误] 未获取到任何切片内容，终止测试")
                exit(1)

        items = result.get("data", {}).get("items", [])
        total_item = result.get("data", {}).get("totalItem", 0)
        print(f"[Info] 第 {page_no} 页获取到 {len(items)} 条数据，共 {total_item} 条")

        if not items:
            print(f"[警告] 第 {page_no} 页无数据，停止获取")
            break

        all_slice_data.extend(items)

        # 如果已获取全部数据或达到总条目数
        if len(all_slice_data) >= total_item or total_item == 0:
            print(f"[完成] 已获取全部 {len(all_slice_data)} 条数据")
            break

        page_no += 1

    if not all_slice_data:
        print("[警告] 未提取到任何切片内容，请检查接口返回结果")
        exit(1)

    # 1. 切片质量评估
    evaluated_results = []
    for idx, item in enumerate(all_slice_data, 1):
        # 为每条切片创建独立的完整响应
        single_response = {
            "success": True,
            "code": 0,
            "msg": "",
            "data": {
                "items": [item],
                "totalItem": 1
            }
        }

        print(f"\n[Info] 正在评估第 {idx} 条切片 (ID={item.get('id', 'unknown')}) ...")
        results = evaluate_slices(single_response)
        evaluated_results.extend(results)

    # 上传切片质量评估结果（添加文件路径参数）
    upload_to_seatable(evaluated_results, original_doc_path)

    # 2. 文档完整性比较
    print("\n[Info] 开始文档完整性比较...")

    # 读取原始文档
    print(f"[Info] 正在读取原始文档: {original_doc_path}")
    original_text = read_reference_document(original_doc_path)
    if not original_text:
        print("[错误] 无法读取原始文档内容")
    else:
        print(f"[Info] 原始文档内容长度: {len(original_text)} 字符")

        # 比较原始文档与合并切片
        comparison_result = compare_original_with_slices(original_text, all_slice_data)
        print(f"[Info] 文档完整性比较结果:")
        print(f"  字符相似度: {comparison_result['char_similarity']:.2%}")
        print(f"  语义相似度: {comparison_result['semantic_similarity']:.2%}")
        print(f"  原始文档长度: {comparison_result['original_length']}")
        print(f"  合并内容长度: {comparison_result['merged_length']}")
        print(f"  缺失内容: {comparison_result['missing_text'] or '无'}")
        print(f"  错误数量: {comparison_result['error_count']}")

        # 上传比较结果（添加文件路径参数）
        upload_comparison_to_seatable(comparison_result, original_doc_path)

    print("\n[完成] 所有评估任务已完成")