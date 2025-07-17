import os
import re
import logging
import json
from scripts.utils import get_filepath_list
from scripts.utils.get_file_content import DocumentReader
from scripts.utils.get_aigc_api import AIGCClient
from scripts.utils.get_excel_content import read_excel_columns
from scripts.utils.get_results_response import get_results_response
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook
import requests  # 新增导入
import urllib3  # 新增导入
from typing import List, Dict, Union  # 新增导入
# 不再需要从seatable_api导入Base，因为我们将使用文档2中的完整类
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 从文档2中导入完整的InputSeaTableClient类
from scripts.utils.write_seatable_content import InputSeaTableClient  # 修改这里

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

def generate_wiki_collections_by_model(filepath):
    system_prompt = """
                你是一个专业的知识库测试数据集生成器，请严格按照以下步骤处理用户上传的文档：

                1、文档结构分析
                识别文档标题、章节、图表等元信息，不需要访问链接的内容

                2、核心实体提取
                根据文本本身判断提取多少个核心词，但是要覆盖文本的重点内容。

                3、查询生成规则
                每个段落生成合适数量的问题（不少于2个）
                问题类型包括：
                a) 直接提问（如"如何安装配置Charles代理抓包？"）
                b) 关键词提问（如"Charles激活？"）
                c) 标题提问(如"在家远程办公环境--移动端验收CCProxy配置方法")

                4、输出格式要求
                    严格使用JSON格式输出，每段一个JSON对象
                    包含字段：
                    段落内容摘要（段落内容摘要，50字以内）
                    关键字（关键实体，数组形式，不需要拆分）
                    查询问题_1（第一个生成的问题）
                    标准答案_1 (第一个生成的问题的答案)
                    查询问题_2（第二个生成的问题）
                    标准答案_2 (第二个生成的问题的答案)
                    查询问题_3、查询问题_4……（若有更多问题，继续按顺序编号生成）
                    不要输出document_path字段
                    参考的输出格式：
                    [
                        {
                            "段落内容摘要": "Charles配置功能表及优先级说明",
                            "关键字": ["Include/Exclude", "ssl proxying settings", "External Proxies", "map remote", "map local", "优先级"],
                            "查询问题_1": "Charles的黑白名单功能如何配置？",
                            "标准答案_1": "通过Include/Exclude设置支持黑白名单功能",
                            "查询问题_2": "中间人SSL拦截的域名优先级是多少？",
                            "标准答案_2": "ssl proxying settings的优先级为1",
                            "查询问题_3": "如何设置流量绕过外部代理？",
                            "标准答案_3": "使用External Proxies的bypass功能可使流量走本地代理"
                        },
                        {
                            "段落内容摘要": "流量转发配置及外部代理相关说明",
                            "关键字": ["map remote", "map local", "External Proxies", "文档链接"],
                            "查询问题_1": "流量转发到外部代理使用什么功能？",
                            "标准答案_1": "使用map remote功能实现流量转发到外部代理",
                            "查询问题_2": "如何将流量转发到本地文件？",
                            "标准答案_2": "通过map local功能可将流量转发到本地文件",
                            "查询问题_3": "External Proxies的配置文档链接是什么？",
                            "标准答案_3": "https://www.charlesproxy.com/documentation/configuration/external-proxies/"
                        }
                    ]
                    字段顺序可以自由排列
                    禁止使用Markdown格式
                    只输出纯JSON内容
                    """

    document_content = DocumentReader().read(filepath)
    user_prompt = f"请处理以下文档内容并生成测试数据集：{document_content}"

    client = AIGCClient()
    try:
        response = client.call_api(model_type="chatgpt",
                                   system_prompt=system_prompt,
                                   user_prompt=user_prompt)

        # 添加调试日志
        logging.info("\n=== API响应原始数据 ===")
        logging.info(f"响应类型: {type(response)}")
        if response is not None:
            logging.info(f"响应内容: {json.dumps(response, indent=2, ensure_ascii=False)[:500]}...")
        else:
            logging.info("响应为None")
        logging.info("=====================\n")

        if response is None:
            logging.info("[错误] API调用返回了None响应")
            return None

        return get_results_response(response, "chatgpt")

    except Exception as e:
        logging.info(f"[错误] 生成wiki集合时发生异常: {str(e)}")
        return None


def output_wiki_collections(filepath, output_filepath, data):
    rows = []

    for item in data:
        section_text = item.get("段落内容摘要", "")
        key_entities = ",".join(item.get("关键字", []))

        for key in item:
            if key.startswith("查询问题_") and not key.endswith("答案"):
                query_num = key.split("_")[-1]
                query_value = item[key]
                answer_key = f"标准答案_{query_num}"
                answer_value = item.get(answer_key, "")

                row = {
                    "内容摘要": section_text,
                    "关键词": key_entities,
                    "问题": query_value,
                    "标准答案": answer_value,
                    "文件路径": filepath
                }
                rows.append(row)

    df = pd.DataFrame(rows)

    try:
        existing_df = pd.read_excel(output_filepath)
        df = pd.concat([existing_df, df], ignore_index=True)
    except FileNotFoundError:
        pass

    df.to_excel(output_filepath, index=False)
    logging.info(f"生成内容已保存到文件：{output_filepath}")


# 修改此函数以使用新的SeaTable客户端
# 修改SeaTable写入函数，使用文档2中的类
def output_wiki_collections_to_seatable(filepath, data, seatable_config):
    # 使用文档2中的InputSeaTableClient类
    client = InputSeaTableClient(
        api_token=seatable_config['api_token'],
        table_name=seatable_config['table_name'],
        server_url=seatable_config.get('server_url', 'https://seatable.vemic.com/')
    )

    # 构建行数据
    rows = []
    for item in data:
        section_text = item.get("段落内容摘要", "")
        key_entities = ",".join(item.get("关键字", []))

        for key in item:
            if key.startswith("查询问题_") and not key.endswith("答案"):
                query_num = key.split("_")[-1]
                query_value = item[key]
                answer_key = f"标准答案_{query_num}"
                answer_value = item.get(answer_key, "")

                rows.append({
                    "问题": query_value,
                    "标准答案": answer_value,
                    "关键词": key_entities,
                    "内容摘要": section_text,
                    "文件路径": filepath
                })

    # 使用新客户端的批量写入方法
    if rows:
        try:
            client.append_rows(rows)  # 使用文档2中的批量写入方法
            logging.info(f"✅ 成功写入 {len(rows)} 条数据到SeaTable表 {seatable_config['table_name']}")
        except Exception as e:
            logging.info(f"❌ 写入SeaTable失败: {str(e)}")
    else:
        logging.info("⚠️ 没有需要写入的数据")

# 示例使用方式
# 主程序保持不变
if __name__ == '__main__':
    input_file = r"D:\downloads\knowledgerestesting-AIM_PL_zhenli_01\input\II\wiki\知识库评测数据集V2.0\需求文档\【海外线2月】Sourcing AI 用户体验优化+精确匹配场景深入.pdf"
    seatable_config = {
        'api_token': '14ae3c82ec669afd66ab20d343bf2a6ad7815441',
        'table_name': 'Table_test',
        'server_url': 'https://seatable.vemic.com/'
    }

    if os.path.isfile(input_file) and input_file.endswith((".pdf", ".docx", ".doc")):
        logging.info(f"开始处理：{input_file}")
        data = generate_wiki_collections_by_model(input_file)
        if data:
            output_wiki_collections_to_seatable(input_file, data, seatable_config)
        else:
            logging.info("未生成有效数据，终止。")
    else:
        logging.info("请输入正确的PDF/DOCX/DOC文件路径。")
