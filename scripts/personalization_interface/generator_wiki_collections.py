import os
import json
import pandas as pd
from pathlib import Path
from utils.get_file_content import DocumentReader
from utils.get_aigc_api import AIGCClient
from utils.get_results_response import get_results_response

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
    response = client.call_api(model_type="chatgpt", system_prompt=system_prompt, user_prompt=user_prompt)

    return get_results_response(response, "chatgpt")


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
                    "段落内容摘要": section_text,
                    "关键字": key_entities,
                    "查询问题": query_value,
                    "答案": answer_value,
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
    print(f"生成内容已保存到文件：{output_filepath}")


# 示例使用方式
if __name__ == '__main__':
    input_file = r"你的文档路径.pdf"  # 替换为你的实际文件路径
    output_file = r"输出结果路径.xlsx"  # 替换为你希望保存的Excel路径

    if os.path.isfile(input_file) and input_file.endswith((".pdf", ".docx", ".doc")):
        print(f"开始处理：{input_file}")
        data = generate_wiki_collections_by_model(input_file)
        if data:
            output_wiki_collections(input_file, output_file, data)
        else:
            print("未生成有效数据，终止。")
    else:
        print("请输入正确的PDF/DOCX/DOC文件路径。")
