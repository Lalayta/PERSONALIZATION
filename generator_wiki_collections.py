import os
import re
import json
from utils import get_filepath_list
from utils.get_file_content import DocumentReader
from utils.get_excel_content import read_excel_columns
from utils.get_deepseek_api import call_deepseek_api
from utils.get_chatgpt_api import call_chatgpt_api
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook

def generate_wiki_collections_by_deepseek(filepath):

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
                    section_text（段落内容摘要，50字以内）
                    key_entities（关键实体，数组形式，不需要拆分）
                    generated_query_1（第一个生成的问题）
                    generated_query_1_answer (第一个生成的问题的答案)
                    generated_query_2（第二个生成的问题）
                    generated_query_1_answer (第二个生成的问题的答案)
                    generated_query_3、generated_query_4……（若有更多问题，继续按顺序编号生成）
                    不要输出document_path字段
                    参考的输出格式：
                    [
                        {
                            "section_text": "Charles配置功能表及优先级说明",
                            "key_entities": ["Include/Exclude", "ssl proxying settings", "External Proxies", "map remote", "map local", "优先级"],
                            "generated_query_1": "Charles的黑白名单功能如何配置？",
                            "generated_query_1_answer": "通过Include/Exclude设置支持黑白名单功能",
                            "generated_query_2": "中间人SSL拦截的域名优先级是多少？",
                            "generated_query_2_answer": "ssl proxying settings的优先级为1",
                            "generated_query_3": "如何设置流量绕过外部代理？",
                            "generated_query_3_answer": "使用External Proxies的bypass功能可使流量走本地代理"
                        },
                        {
                            "section_text": "流量转发配置及外部代理相关说明",
                            "key_entities": ["map remote", "map local", "External Proxies", "文档链接"],
                            "generated_query_1": "流量转发到外部代理使用什么功能？",
                            "generated_query_1_answer": "使用map remote功能实现流量转发到外部代理",
                            "generated_query_2": "如何将流量转发到本地文件？",
                            "generated_query_2_answer": "通过map local功能可将流量转发到本地文件",
                            "generated_query_3": "External Proxies的配置文档链接是什么？",
                            "generated_query_3_answer": "https://www.charlesproxy.com/documentation/configuration/external-proxies/"
                        }
                    ]
                    字段顺序可以自由排列
                    禁止使用Markdown格式
                    只输出纯JSON内容
                    """
    document_content = DocumentReader().read(filepath)
    print(f"{document_content}")

    user_prompt = f"""
                    请处理以下文档内容并生成测试数据集：{document_content}
                    """

    data = call_deepseek_api(system_prompt=system_prompt,user_prompt=user_prompt)

    return data

def generate_wiki_collections_by_chatgpt(filepath):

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
                    section_text（段落内容摘要，50字以内）
                    key_entities（关键实体，数组形式，不需要拆分）
                    generated_query_1（第一个生成的问题）
                    generated_query_1_answer (第一个生成的问题的答案)
                    generated_query_2（第二个生成的问题）
                    generated_query_1_answer (第二个生成的问题的答案)
                    generated_query_3、generated_query_4……（若有更多问题，继续按顺序编号生成）
                    不要输出document_path字段
                    参考的输出格式：
                    [
                        {
                            "section_text": "Charles配置功能表及优先级说明",
                            "key_entities": ["Include/Exclude", "ssl proxying settings", "External Proxies", "map remote", "map local", "优先级"],
                            "generated_query_1": "Charles的黑白名单功能如何配置？",
                            "generated_query_1_answer": "通过Include/Exclude设置支持黑白名单功能",
                            "generated_query_2": "中间人SSL拦截的域名优先级是多少？",
                            "generated_query_2_answer": "ssl proxying settings的优先级为1",
                            "generated_query_3": "如何设置流量绕过外部代理？",
                            "generated_query_3_answer": "使用External Proxies的bypass功能可使流量走本地代理"
                        },
                        {
                            "section_text": "流量转发配置及外部代理相关说明",
                            "key_entities": ["map remote", "map local", "External Proxies", "文档链接"],
                            "generated_query_1": "流量转发到外部代理使用什么功能？",
                            "generated_query_1_answer": "使用map remote功能实现流量转发到外部代理",
                            "generated_query_2": "如何将流量转发到本地文件？",
                            "generated_query_2_answer": "通过map local功能可将流量转发到本地文件",
                            "generated_query_3": "External Proxies的配置文档链接是什么？",
                            "generated_query_3_answer": "https://www.charlesproxy.com/documentation/configuration/external-proxies/"
                        }
                    ]
                    字段顺序可以自由排列
                    禁止使用Markdown格式
                    只输出纯JSON内容
                    """
    document_content = DocumentReader().read(filepath)
    print(f"{document_content}")

    user_prompt = f"""
                    请处理以下文档内容并生成测试数据集：{document_content}
                    """

    data = call_chatgpt_api(system_prompt=system_prompt,user_prompt=user_prompt)

    return data


def get_results_response(response, model="deepseek"):
    """
    根据模型类型提取 JSON 内容：
    - deepseek: 使用自定义逻辑清洗 <think> 标签和格式问题
    - chatgpt: 从 response['data']['text'] 提取 ```json 包裹的内容
    """
    try:
        if model.lower() == "chatgpt":
            # 针对 ChatGPT 格式结构
            text = response['data']['text']
            json_match = re.search(r'```json\n(.*?)\n```', text, re.DOTALL)
            if not json_match:
                print("未找到 JSON 格式内容。")
                return []

            json_str = json_match.group(1)
            json_str = re.sub(r",\s*([\]}])", r"\1", json_str)  # 安全清理尾逗号

            data = json.loads(json_str)
            if isinstance(data, list):
                data = [item for item in data if isinstance(item, dict)]
            return data

        elif model.lower() == "deepseek":
            # 针对 deepseek 响应结构
            content = response['choices'][0]['message']['content']

            # 1. 清理 <think> 标签
            cleaned_content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)

            # 2. 清理 markdown 包裹
            cleaned_content = re.sub(r"```json|```", "", cleaned_content)

            # 3. 去空白
            json_str = cleaned_content.strip()

            # 4. 找到最后一个 } 作为截断点（避免 trailing 字符）
            last_good_pos = json_str.rfind("}")
            if last_good_pos == -1:
                print("未找到 JSON 对象，返回空数组。")
                return []

            json_str = json_str[:last_good_pos + 1]

            # 5. 安全清除多余逗号
            json_str = re.sub(r",\s*([\]}])", r"\1", json_str)

            # 6. 加载 JSON
            data = json.loads(json_str)

            # 7. 如果是列表，保留字典元素
            if isinstance(data, list):
                data = [item for item in data if isinstance(item, dict)]

            return data

        else:
            raise ValueError(f"未知的模型类型: {model}")

    except Exception as e:
        print(f"[错误] 提取 JSON 时出错: {e}")
        return None

def output_wiki_collections(filepath, output_filepath, data):
    rows = []

    for item in data:
        section_text = item.get("section_text", "")
        key_entities = ",".join(item.get("key_entities", []))  # 列表转字符串

        # 查找所有 generated_query_N 并提取编号
        for key in item:
            if key.startswith("generated_query_") and "_answer" not in key:
                query_value = item[key]
                query_num = key.split("_")[-1]  # 获取编号，例如 "1"、"2"

                # 尝试获取对应答案
                answer_key = f"generated_query_{query_num}_answer"
                answer_value = item.get(answer_key, "")

                row = {
                    "section_text": section_text,
                    "key_entities": key_entities,
                    "generated_query": query_value,
                    "generated_answer": answer_value,
                    "召回内容": "",
                    "filepath": filepath
                }
                rows.append(row)

    df = pd.DataFrame(rows)

    # 将提取到的数据追加写入Excel
    try:
        existing_df = pd.read_excel(output_filepath)
        df = pd.concat([existing_df, df], ignore_index=True)
    except FileNotFoundError:
        # 如果文件不存在，直接新建
        pass

    df.to_excel(output_filepath, index=False)
    print(f"生成内容已经保存到文件：{output_filepath}")


def exist_collections_by_deepseek(filepath):


    system_prompt = """
                    你是一个AI助手，负责验证生成的答案是否存在于给定的召回内容中
                    """
    df = read_excel_columns(filepath,["generated_answer","召回内容"],sheet_name="Sheet1")

    datas = []
    for idx,row in df.iterrows():
        print(f"开始读取第{idx}行数据")
        generated_answer = row['generated_answer']
        recall_content = row['召回内容']
        # print(f"这是第{idx}行的内容，\ngenerated_answer：{generated_answer}\n，recall_content:{recall_content}\n")
        try:
            parsed_recall_content = json.loads(recall_content)
        except json.JSONDecodeError:
            print(f"第 {idx} 行 recall_content 无法解析为 JSON：{recall_content}")
            parsed_recall_content = {}

        json_example = """
        {
            "search_0_match": "是" 或 "否",
            "full_recall_match": "是" 或 "否"
        }
        """

        user_prompt = f"""
                        你是一个AI助手，任务是验证生成的答案是否在召回内容中出现。 

                        任务要求：
                        1. 检查生成的答案是否出现在召回内容的 "search[0]" 部分。
                        2. 如果在 "search[0]" 中未找到，再检查是否出现在整个召回内容中。
                        3. 只要关键词一致或者语义相近，即可视为找到，即使字面表达有所不同。

                        输入：
                        - 生成的答案（generated_answer）：{generated_answer}
                        - 召回内容（recalled_content）：{parsed_recall_content}

                        输出：
                        - search[0] 中是否存在：是/否
                        - 召回内容中是否存在：是/否

                        输出格式（JSON）：
                        {json_example}
                        """

        data = call_deepseek_api(system_prompt=system_prompt,user_prompt=user_prompt)
        output_data = get_results_response(data)
        print(output_data)
        datas.append(output_data)

    return datas


def write_wiki_collections_by_deepseek(file_path):

    sheet_name = 'Sheet1'  # 根据你的文件实际情况修改

    # 读取Excel文件
    try:
        df = pd.read_excel(file_path, sheet_name=sheet_name)

        # 遍历DataFrame的每一行
        for index, row in df.iterrows():
            try:
                # 解析JSON内容
                recall_result = json.loads(row['返回内容'])

                # 提取需要的字段并写入DataFrame
                df.at[index, 'top1准确性'] = recall_result.get('search_0_match', '')
                df.at[index, '召回内容准确性'] = recall_result.get('full_recall_match', '')
            except json.JSONDecodeError as e:
                print(f"JSON解析错误，行 {index} 内容：{row['返回内容']} - 错误信息：{e}")

        # 保存更新后的Excel文件
        output_file = 'updated_' + file_path
        df.to_excel(output_file, index=False)
        print(f"数据处理完成，文件已保存到 {output_file}")
    except FileNotFoundError as e:
        print(f"文件未找到：{e}")
    except Exception as e:
        print(f"发生错误：{e}")


def write_accuracy_to_excel(filepath, sheetname, datas):
    """
    将datas中的准确性结果写入到指定Excel文件的指定sheet中。
    :param filepath: Excel文件路径
    :param sheetname: 工作表名称
    :param datas: 结果列表，每个元素为{"search_0_match": "是/否", "full_recall_match": "是/否"}
    """
    try:
        # 读取原始Excel
        df = pd.read_excel(filepath, sheet_name=sheetname)
        
        # 检查列是否存在，不存在则新建
        if 'top1准确性' not in df.columns:
            df['top1准确性'] = ''
        if '召回内容准确性' not in df.columns:
            df['召回内容准确性'] = ''
        
        # 遍历datas，写入对应行
        for idx, result in enumerate(datas):
            if idx >= len(df):
                break  # 防止datas比表格行数多
            df.at[idx, 'top1准确性'] = result.get('search_0_match', '')
            df.at[idx, '召回内容准确性'] = result.get('full_recall_match', '')
        
        # 保存
        df.to_excel(filepath, sheet_name=sheetname, index=False)
        print(f"写入完成，已保存到 {filepath}")
    except Exception as e:
        print(f"写入Excel时发生错误: {e}")


if __name__ == '__main__':

    output_filepath = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\II\aiTesting\wiki\wiki_query_collection_need.xlsx"
    file_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\II\aiTesting\wiki\wiki_query_collectins.xlsx"
    
    foldpath = input("请输入文件路径：").strip()
    if os.path.isfile(foldpath):
        if foldpath.endswith(".pdf") or foldpath.endswith(".docx") or foldpath.endswith(".doc"):
            print(f"{Path(foldpath)}是一个合规文件，马上生成相关内容")
            response = generate_wiki_collections_by_chatgpt(foldpath)
            data = get_results_response(response,"chatgpt")
            print(f"{data}")
            if not data:
                print("数据为空或解析失败，程序终止！")
                exit(1)
            print("生成内容开始准备写入到文档中")
            output_wiki_collections(foldpath,output_filepath,data)
        print("文件不正确，无法处理，请提供合规的pdf、docx或者doc文件")

    if os.path.isdir(foldpath):
        print("这个是一个文件夹，马上开始")
        filepath_list = get_filepath_list.get_supported_files(foldpath)
        for filepath in filepath_list:
            print(f"查询到文件{Path(filepath)}")
            response = generate_wiki_collections_by_chatgpt(filepath)
            data = get_results_response(response,"chatgpt")
            print(f"{data}")
            if not data:
                print("数据为空或解析失败，程序终止！")
                exit(1)
            print("生成内容开始准备写入到文档中")
            output_wiki_collections(filepath,output_filepath,data)
    else:
        print("文件不正确，无法处理，请提供合规的pdf、docx或者doc文件")

    # 调用deepseek统计找回内容是否准确
    # datas = exist_collections_by_deepseek(file_path)
    # print(datas)
    # write_accuracy_to_excel(file_path, 'Sheet1', datas)
    