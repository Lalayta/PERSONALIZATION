import os
import re
import logging
import json
import pandas as pd
from scripts.utils import get_filepath_list
from scripts.utils.get_file_content import DocumentReader
from scripts.utils.get_aigc_api import AIGCClient
from scripts.utils.get_excel_content import read_excel_columns
from scripts.utils.get_results_response import get_results_response
from scripts.utils.write_seatable_content import InputSeaTableClient
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import requests
import urllib3
from typing import List, Dict, Union

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

def extract_links_from_doc(doc_content: Union[str, object]) -> List[Dict]:
    """从文档内容中提取所有链接及其上下文"""
    # 处理不同类型的文档内容对象
    if hasattr(doc_content, 'text'):
        content_str = doc_content.text
    elif hasattr(doc_content, 'content'):
        content_str = doc_content.content
    elif isinstance(doc_content, list):
        # 如果返回的是列表，将列表内容合并为字符串
        content_str = " ".join(str(item) for item in doc_content)
    elif isinstance(doc_content, str):
        content_str = doc_content
    else:
        content_str = str(doc_content)

    # 确保content_str是字符串类型
    if not isinstance(content_str, str):
        content_str = str(content_str)

    # HTML文档处理
    if content_str.strip().startswith("<"):
        soup = BeautifulSoup(content_str, 'html.parser')
        links = []

        for a in soup.find_all('a', href=True):
            href = a['href']
            absolute_url = href  # 对于本地文档，不处理base_url

            # 获取链接前后文本作为上下文
            context = ""
            parent = a.parent
            if parent:
                context = parent.get_text(separator=" ", strip=True)

            links.append({
                "anchor_text": a.get_text(strip=True),
                "url": href,
                "absolute_url": absolute_url,
                "context": context,
                "is_relative": not bool(urlparse(href).netloc),
                "element_type": parent.name if parent else "unknown"
            })

        return links

    # Markdown文档处理
    else:
        # 匹配Markdown链接 [text](url)
        pattern = r'\[([^\]]+)\]\(([^)]+)\)'
        links = []

        for match in re.finditer(pattern, content_str):
            anchor_text = match.group(1)
            url = match.group(2)
            absolute_url = url  # 对于本地文档，不处理base_url

            # 获取上下文 - 匹配链接前后各50个字符
            start = max(0, match.start() - 50)
            end = min(len(content_str), match.end() + 50)
            context = content_str[start:end]

            links.append({
                "anchor_text": anchor_text,
                "url": url,
                "absolute_url": absolute_url,
                "context": context,
                "is_relative": not bool(urlparse(url).netloc),
                "element_type": "markdown"
            })

        return links


def generate_link_qa_by_model(link_data: Dict) -> List[Dict]:
    """使用大模型为链接生成QA对（答案只包含URL）"""
    # 修改系统提示词，明确要求答案只包含URL
    system_prompt = """
        你是一个专业的链接内容分析器，请根据提供的链接信息生成高质量的QA对：

        要求：
        1. 问题应该基于链接的上下文和功能
        2. 答案必须只包含完整的URL，不要包含任何其他解释或文本
        3. 对于相对路径，提供解析后的完整URL

        输出格式：
        [
            {
                "question": "问题1",
                "answer": "URL"  // 只包含URL
            },
            {
                "question": "问题2",
                "answer": "URL"  // 只包含URL
            }
        ]

        请确保生成1-2个QA对，每个答案只包含URL。
    """

    user_prompt = f"""
        请为以下链接生成QA对：
        链接文本: {link_data['anchor_text']}
        原始URL: {link_data['url']}
        完整URL: {link_data['absolute_url']}
        上下文: {link_data['context']}
        {'相对路径' if link_data['is_relative'] else '绝对路径'}

        请确保每个答案只包含完整的URL，不要包含任何其他文本。
    """

    client = AIGCClient()
    try:
        response = client.call_api(model_type="chatgpt",
                                   system_prompt=system_prompt,
                                   user_prompt=user_prompt)

        if response is None:
            logging.info(f"[错误] 为链接生成QA时API返回None: {link_data['url']}")
            return []

        # 新的响应解析逻辑 - 直接提取data.text字段
        if 'data' in response and 'text' in response['data']:
            qa_text = response['data']['text']

            # 清理可能的格式问题
            qa_text = qa_text.strip().replace("\\n", "\n")

            # 尝试直接解析JSON
            try:
                qa_pairs = json.loads(qa_text)
                if not isinstance(qa_pairs, list):
                    logging.info(f"[警告] 解析的QA对不是列表类型: {type(qa_pairs)}")
                    return []

                # 验证每个QA对象的结构并清理答案
                valid_qa_pairs = []
                for qa in qa_pairs:
                    if 'question' in qa and 'answer' in qa:
                        # 清理答案：只保留URL
                        answer = qa['answer'].strip()

                        # 尝试提取URL（如果答案中包含其他文本）
                        urls = re.findall(r'https?://[^\s]+', answer)
                        if urls:
                            # 使用找到的第一个URL
                            qa['answer'] = urls[0]
                        else:
                            # 如果找不到URL，使用原始答案（但应该只包含URL）
                            qa['answer'] = answer

                        valid_qa_pairs.append(qa)

                # 为每个QA对添加链接元数据
                for qa in valid_qa_pairs:
                    qa["link_meta"] = link_data

                return valid_qa_pairs

            except json.JSONDecodeError as e:
                logging.info(f"[错误] 解析QA对JSON失败: {str(e)}")
                logging.info(f"[调试] 原始文本内容: {qa_text[:300]}...")
                return []

        else:
            logging.info(f"[错误] 响应中缺少data.text字段: {response}")
            return []

    except Exception as e:
        logging.info(f"[错误] 生成链接QA时发生异常: {str(e)}")
        return []


def process_document_links(filepath: str) -> List[Dict]:
    """处理文档中的所有链接并生成QA对"""
    # 读取文档内容
    document_content = DocumentReader().read(filepath)

    # 添加调试日志
    logging.info(f"文档内容类型: {type(document_content)}")
    if isinstance(document_content, list):
        logging.info(f"文档内容长度: {len(document_content)}")
        if len(document_content) > 0:
            logging.info(f"第一个元素类型: {type(document_content[0])}")

    # 提取文档中的所有链接
    links = extract_links_from_doc(document_content)

    # 添加调试日志
    if links is None:
        logging.info("没有提取到任何链接")
        return []

    logging.info(f"文档 '{os.path.basename(filepath)}' 中找到 {len(links)} 个链接")

    # 为每个链接生成QA对
    all_qa = []
    for i, link in enumerate(links):
        logging.info(f"处理链接 {i + 1}/{len(links)}: {link['url']} (锚文本: '{link['anchor_text']}')")
        qa_pairs = generate_link_qa_by_model(link)
        all_qa.extend(qa_pairs)
        logging.info(f"  生成了 {len(qa_pairs)} 个QA对")

    return all_qa


def output_link_qa_to_seatable(filepath, data, seatable_config):
    """将链接QA对保存到SeaTable"""
    client = InputSeaTableClient(
        api_token=seatable_config['api_token'],
        table_name=seatable_config['table_name'],
        server_url=seatable_config.get('server_url', 'https://seatable.vemic.com/')
    )

    # 构建行数据
    rows = []
    for qa in data:
        # 确保每个qa都有link_meta字段
        link_meta = qa.get("link_meta", {})
        row = {
            "问题": qa.get("question", ""),
            "标准答案": qa.get("answer", ""),
            "链接文本": link_meta.get("anchor_text", ""),
            "链接地址": link_meta.get("url", ""),
            "完整链接": link_meta.get("absolute_url", ""),
            "上下文": link_meta.get("context", "")[:500] + ("..." if len(link_meta.get("context", "")) > 500 else ""),
            "文件路径": filepath
        }
        rows.append(row)

    # 批量写入SeaTable
    if rows:
        try:
            client.append_rows(rows)
            logging.info(f"✅ 成功写入 {len(rows)} 条链接QA数据到SeaTable表 {seatable_config['table_name']}")
        except Exception as e:
            logging.info(f"❌❌❌❌❌❌❌❌ 写入SeaTable失败: {str(e)}")
    else:
        logging.info("⚠️ 没有需要写入的数据")


# 主程序
if __name__ == '__main__':
    # 配置SeaTable连接
    seatable_config = {
        'api_token': '14ae3c82ec669afd66ab20d343bf2a6ad7815441',
        'table_name': '长链接数据',
        'server_url': 'https://seatable.vemic.com/'
    }

    # 处理单个文件
    input_file = r"D:\downloads\knowledgerestesting-AIM_PL_2025_07\output\url\PDF\url_long.pdf"

    if os.path.isfile(input_file) and input_file.endswith((".pdf", ".docx", ".doc", ".html", ".htm")):
        logging.info(f"开始处理：{input_file}")
        try:
            link_qa_data = process_document_links(input_file)
        except Exception as e:
            logging.info(f"处理文档时发生错误: {str(e)}")
            link_qa_data = []

        if link_qa_data:
            logging.info(f"成功生成 {len(link_qa_data)} 个链接QA对")
            output_link_qa_to_seatable(input_file, link_qa_data, seatable_config)
        else:
            logging.info("未生成有效数据，终止。")
    else:
        logging.info("请输入正确的PDF/DOCX/DOC/HTML文件路径。")