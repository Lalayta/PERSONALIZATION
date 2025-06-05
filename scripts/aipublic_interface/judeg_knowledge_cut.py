# -*- coding: utf-8 -*-
from typing import List,Dict,Any
from pathlib import Path
import pandas as pd
import datetime
import platform
import logging
import json
import sys
import re
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))
from scripts.utils.get_seatable_content import SeaTableClient
from scripts.utils.get_results_response import get_results_response
from scripts.utils.get_aigc_api import AIGCClient


# 设置日志
logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# =======================
# 1. 定义不连贯判断函数
# =======================

def judge_knowledge_cut(content: str) -> dict:
    """
    调用 AIGC 判断语义是否连贯，返回 JSON 格式结构
    """
    model = "qianwen"

    json_example = """
    {
        "是否准确":"是",
        "是否准确":"否，'有问题原始语句': "
    }  
    """

    system_prompt = "你是一个专门的内容审核员"
    user_prompt = f"""请将文本{content}中的换行符、特殊字符等无关内容清除后，
                    判断整段话是否语义连贯、逻辑通顺。
                    针对表格内容，只要单元格的内容是一个明确的短句或者词语，则为正常内容。
                    针对文本内容只要返回的内容语句通顺则为正常内容
                    针对网址内容，可以是缩写，也可以不携带前面的域名
                    如果文本内容或者是表格是有一些换行符这种也算正常现象
                    针对工具相关的操作流程，例如：Breakpoint Settings（断点设置） Breakpoint Settings 和 Enable/Disable Breakpoints 配合使用。在 Enable Breakpoints 的状态下，可以通过 Breakpoint Settings 配置 Charles 的断点模式。Breakpoint Settings 的视图如下图所示。这种语句的判断就是正确的
                    如果有不连贯的内容，或者这段内容是否重复出现了，请帮我返回否，并且帮我提供不连贯的语句原始内容。请严格按照JSON格式输出。
                    输出示例：{json_example}/no_think
                    """
    client = AIGCClient()
    try:
        data = client.call_api(model_type=model, system_prompt=system_prompt, user_prompt=user_prompt)
        # logging.info(f"调用大模型{model}成功，返回内容是{data}")
        result = get_results_response(data, model)
        logging.info(f"大模型{model}获取的响应结果为{result}")
        if result == None:
            data = client.call_api(model_type=model, system_prompt=system_prompt, user_prompt=user_prompt)
            # logging.info(f"调用大模型{model}成功，返回内容是{data}")
            result = get_results_response(data, model)
            logging.info(f"大模型{model}重试后获取的响应结果为{result}")
        if result == None or "[错误]" in str(result):
            result = [{"是否准确": "否，"}]
        return result
    except Exception as e:
        logging.error(f"AIGC API 调用失败: {e}")
        return {"是否准确": "异常", "错误": str(e)}

def split_sentences(text: str) -> List[str]:
    """按中文标点拆句"""
    return [s.strip() for s in re.split(r'[。！？\n]', text) if s.strip()]

def check_coherence(value_text: str) -> List[dict]:
    """检查语义连贯性，逐句判断并收集结果"""
    # results = []
    logging.info(f"开始判断content内容是否连贯,{value_text}")
    result = judge_knowledge_cut(value_text)
    
    # results.append(result)
    logging.info(f"这个是检查语义连贯性的内容，results的内容为：{result}")
    return result

def get_seatable_columns(table: str,column_values):
    # 用户输入部分
    token = 'abf6181cdc30967b96033ccad7bcaac0f63af997'
    # 可选自定义 server_url
    client = SeaTableClient(api_token=token, table_name=table)

    #获取指定列内容
    multi_col_data = client.get_column_values(column_values)
    return multi_col_data

# ======================
# 提取 JSON 中的内容字段
# ======================
def extract_content_list_from_json(json_input) -> List[str]:
    """
    从 JSON 字符串或字典中提取所有 content 字段内容，返回内容列表。
    """
    try:
        if isinstance(json_input, str):
            obj = json.loads(json_input)
        elif isinstance(json_input, dict):
            obj = json_input
        else:
            raise ValueError(f"不支持的输入类型: {type(json_input)}")

        items = obj.get("data", {}).get("items", [])
        contents = []

        for item in items:
            content = item.get("content", "")
            if content:
                contents.append(content)

        return contents

    except Exception as e:
        print(f"解析出错: {e}")
        return []


# def process_record(content: str) -> Dict[str, Any]:
#     """
#     对单条 content 判断是否连贯
#     """
#     if not content or not isinstance(content, str):
#         return {"召回内容": content, "内容是否连贯": "否"}

#     sentences = split_sentences(content)
#     try:
#         for s in sentences:
#             if not judge_knowledge_cut(s):
#                 return {"召回内容": content, "内容是否连贯": "否"}
#         return {"召回内容": content, "内容是否连贯": "是"}
#     except Exception as e:
#         logging.warning(f"判断出错：{e}")
#         return {"召回内容": content, "内容是否连贯": "否"}


def get_task_result(output_file: str) -> Path:
    """
    主入口函数：传入 JSON 字符串，处理并保存 Excel 文件
    """
    recall_contents = get_seatable_columns(
        table="Table6",
        column_values=["召回内容"]
    )

    df = pd.DataFrame(recall_contents)
    logging.info(f"读取数据行数：{len(df)}")

    all_results = []

    for idx,row in df.iterrows():
        logging.info(f"开始处理第{idx}行数据")
        json_str = row["召回内容"]  # 获取指定列的字符串

        final_result = {"是否准确": "是"}  # 默认是

        if "{}" in str(json_str):
            final_result = {"是否准确": "否"}
            continue

        contents = extract_content_list_from_json(json_str)
        logging.info(f"提取contents内容完成")

        for content in contents:
            result_list = check_coherence(content)
            answer = "是"
            # 确保取出字典并进行判断
            for item in result_list:
                print(type(item))
                print(item)
                value = item.get('是否准确','')
                if '，' in value:
                    answer,detail = value.split('，',1)
                    print(answer,detail)
                    if answer == "否":
                        final_result = result_list[0]
            if(answer == "否"):
                break
            print(f"判断结果为：{final_result}")
        all_results.append({"召回内容": json_str, "判断结果": final_result})
        print(f"第{idx}行内容判断完成")
    save_output_to_excel(records=all_results,output_dir=output_file,filename_prefix="知识管理平台")
    logging.info("调用结束，保存到excel文档，执行完毕！")

def save_output_to_excel(
    records: List[Dict[str, Any]],
    output_dir: str,
    filename_prefix: str = "输出结果",
    open_after: bool = False
) -> Path:
    df = pd.DataFrame(records)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    file_path = output_path / f"{filename_prefix}_{timestamp}.xlsx"
    df.to_excel(file_path, index=False)
    logging.info(f"结果已保存至：{file_path}")

    if open_after:
        try:
            if platform.system() == "Windows":
                os.startfile(file_path)
            elif platform.system() == "Darwin":
                os.system(f"open {file_path}")
            else:
                os.system(f"xdg-open {file_path}")
        except Exception as e:
            logging.warning(f"无法自动打开文件：{e}")

    return file_path
# =======================
# 3. 执行入口
# =======================
if __name__ == "__main__":
    output_file = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\切片质量"

    all_results = get_task_result(output_file)

    print(f"✅ 已处理完毕，结果已写入：{output_file}")
