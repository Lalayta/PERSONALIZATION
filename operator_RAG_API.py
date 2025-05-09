'''
Author: xcxhy
Date: 2025-03-27 08:23:07
LastEditors: xcxhy
LastEditTime: 2025-03-27 09:39:11
FilePath: /aim-knowledgebase-2025/test/test_test_api.py
Description: 

Copyright (c) 2025 by xcxhy1@gmail.com, All Rights Reserved. 
'''
import os
import requests
import json
import base64
import uuid
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter

def convert_file_to_base64(path):
    # pic = Image.open(path)
    with open(path, "rb") as f:
        # 读取PDF文件的二进制数据
        pdf_data = f.read()
        # 将二进制数据编码为Base64格式
        base64_data = base64.b64encode(pdf_data)
        # 将Base64数据解码为字符串
        base64_string = base64_data.decode('utf-8')
    return base64_string


url = "http://192.168.25.70:31123"


# 上传文件接口
def test_upload(path):
    filename = Path(path).name
    base_name = os.path.basename(filename)
    name, ext = os.path.splitext(base_name)
    filetype = ext[1:]
    
    file64 = convert_file_to_base64(path)
     
    data = {
                "uuid": str(uuid.uuid4().hex)[:8],
                "fileType": filetype,
                "fileName": name,
                "fileStream": file64,
                }
    
    upload_url = url + "/upload"
    response = requests.post(upload_url, data=json.dumps(data))
    state_code = response.status_code
    if state_code == 200:
        response_content = response.json()
        return response_content["data"]
    else:
        return None


# 清空知识库
def test_delete():
    delete_url = url + "/delete"
    # get请求
    response = requests.get(delete_url)
    state_code = response.status_code
    if state_code == 200:
        print("删除成功")
        return True
    else:
        print("删除失败")
        return False


# 查询接口
def test_query(query, topk):
    query_url = url + "/search"
    
    data = {
        "uuid": str(uuid.uuid4().hex)[:8],
        "query": query,
        "topK": topk
    }
    
    response = requests.post(query_url, data=json.dumps(data))
    state_code = response.status_code
    if state_code == 200:
        response_content = response.json()
        return response_content["data"]
    else:
        return None


# 简单QA接口
def test_generate(query, knowledge_dict):
    generate_url = url + "/generate_answer"
    knowledge_list = knowledge_dict.get("search")
    if knowledge_dict is None:
        return None
    data = {
        "query": query,
        "knowledge": knowledge_list
    }
    
    response = requests.post(generate_url, data=json.dumps(data))
    state_code = response.status_code
    if state_code == 200:
        response_content = response.json()
        return response_content["data"]
    else:
        return None


def get_knowledge(response):
    """提取knowledge_id和knowledge，并用分隔符连接"""
    try:
        entries = []
        for entry in response["search"]:
            knowledge_id = entry.get("knowledge_id", "N/A")
            knowledge = entry.get("knowledge", "N/A").replace('\n', '\n')  # 保留原始换行符
            entries.append(f"{knowledge_id}：{knowledge}")

        # 用分隔符连接所有条目（分隔符上下各加一个换行）
        return '\n\n------------------------------------------------------------------------------\n\n'.join(entries)

    except Exception as e:
        print(f"处理知识内容时出错: {str(e)}")
        return ""


def write_question_collections(knowledge_list, path, sheet):
    """
    将合并后的知识内容写入Excel指定列的空白单元格
    :param knowledge_str: 合并后的字符串
    :param path: Excel文件路径
    :param sheet: 工作表名称
    """
    try:
        wb = load_workbook(path)
        try:
            ws = wb[sheet]
        except KeyError:
            print(f"错误：文件 {path} 中不存在 {sheet} 工作表")
            return False

        # 定位召回内容列
        recall_col = None
        for cell in ws[1]:  # 遍历标题行
            if cell.value == "召回内容":
                recall_col = cell.column
                break

        if not recall_col:
            print("错误：未找到 '召回内容' 列")
            return False

        # 查找首个空白行（从第二行开始）
        target_row = 2
        while ws.cell(row=target_row, column=recall_col).value is not None:
            target_row += 1

        # 写入数据并设置格式
        target_cell = ws.cell(row=target_row, column=recall_col, value=knowledge_list)
        target_cell.alignment = Alignment(wrap_text=True, vertical='top')  # 允许自动换行

        # 调整列宽（根据内容自动适应）
        column_letter = get_column_letter(recall_col)
        ws.column_dimensions[column_letter].width = 100  # 初始宽度

        # 保存文件
        wb.save(path)
        print(f"成功写入：内容已保存到 {path} 的 {target_cell.coordinate} 单元格")
        return True

    except PermissionError:
        print("错误：文件可能正在被其他程序打开，请关闭后重试")
        return False
    except Exception as e:
        print(f"写入Excel时发生未知错误: {str(e)}")
        return False


def write_question(response_contect, path, sheet):
    """
    将知识列表内容合并写入Excel指定列的空白单元格
    :param response_contect: 需要写入的内容列表
    :param path: Excel文件路径
    :return:
    """
    try:
        # 加载工作簿和工作表
        wb = load_workbook(path)
        try:
            ws = wb[sheet]
        except KeyError:
            print(f"错误：文件 {path} 中不存在 {sheet} 工作表")
            return False
    except FileNotFoundError:
        print(f"错误：文件 {path} 未找到！")
        return False

    # 定位召回内容列
    recall_col = None
    for cell in ws[1]:  # 遍历标题行
        if cell.value == "生成答案":
            recall_col = cell.column
            break

    if not recall_col:
        print("错误：未找到 '生成答案' 列")
        return False

    merged_content = response_contect["answer"]
    # print(merged_content)

    # 查找首个空白行（从第二行开始检查）
    target_row = 2  # 从数据区开始
    while ws.cell(row=target_row, column=recall_col).value is not None:
        target_row += 1

    # 写入数据并设置格式
    target_cell = ws.cell(row=target_row, column=recall_col, value=merged_content)
    target_cell.alignment = Alignment(wrap_text=True, vertical='top')

    # 自动调整列宽（可选）
    column_letter = get_column_letter(recall_col)
    ws.column_dimensions[column_letter].width = 50  # 设置初始列宽

    print(merged_content)

    try:
        wb.save(path)
        print(f"成功写入：内容已保存到 {path} 的 {target_cell.coordinate} 单元格")
        return True
    except PermissionError:
        print("错误：文件可能正在被其他程序打开，请关闭后重试")
        return False

def read_questions_from_excel(file_path,sheet):
    """读取指定Excel文件中6000工作表的'问题'列"""
    try:
        # 加载工作簿
        wb = load_workbook(file_path)
        # 获取6000工作表
        try:
            ws = wb[sheet]
        except KeyError:
            print(f"错误：文件 {file_path} 中不存在 [7000] 工作表")
            return []
    except FileNotFoundError:
        print(f"错误：文件 {file_path} 未找到！")
        return []

    # 定位问题列
    question_col = None
    for cell in ws[1]:  # 遍历标题行
        if cell.value == "问题":
            question_col = cell.column_letter
            break

    if not question_col:
        print("错误：未找到 '问题' 列")
        return []

    # 收集所有问题（跳过标题行）
    questions = []
    for row in ws.iter_rows(min_row=2, max_col=ws.max_column, values_only=True):
        question = row[ord(question_col.lower()) - ord('a')]  # 根据列字母转换为索引
        if question and isinstance(question, str):
            questions.append(question.strip())

    return questions


def batch_query_test(file_path,output_path,sheet):
    """     
    批量处理问题查询并将结果写入Excel文件
    
    Args:
        file_path (str): 输入Excel文件路径
        output_path (str): 输出Excel文件路径
        sheet (str): 工作表名称
        
    Raises:
        FileNotFoundError: 当输入文件不存在时抛出
        Exception: 处理过程中的其他错误
    """
    questions = read_questions_from_excel(file_path,sheet)
    if not questions:
        return

    # 遍历问题执行查询
    for idx, question in enumerate(questions, 1):
        print(f"\n正在处理第 {idx}/{len(questions)} 个问题：{question}")
        try:
            response = test_query(question, topk=5)  # 调用API接口
            if response:
                print(f"查询成功，返回 {len(response.get('search', []))} 条结果")
                
                knowledge_list = get_knowledge(response)
                print(knowledge_list)
                write_question_collections(knowledge_list,output_path,sheet)
            else:
                print("查询失败")
        except Exception as e:
            print(f"接口调用异常：{str(e)}")


def batch_generator_test(input_path,output_path,sheet):
    # 生成问题
    questions = read_questions_from_excel(input_path,sheet)
    if not questions:
        return

    # 遍历问题执行查询
    all_response = [] # 收集所有结果
    for idx, question in enumerate(questions, 1):
        print(f"\n正在处理第 {idx}/{len(questions)} 个问题：{question}")
        try:
            response = test_query(question, topk=5)
            res = test_generate(question, response)  # 调用API接口
            if res:
                print(f"查询成功，返回 {len(res.get('answer', []))} 条结果")
                all_response.append(res)
            else:
                print("查询失败")
                all_response.append(None) # 站空位
        except Exception as e:
            print(f"接口调用异常：{str(e)}")
            all_response.append(None)

    if all_response:
        write_all_questions(all_response,output_path,sheet)


def write_all_questions(all_response,output_path,sheet):
    """批量写入优化版"""
    try:
        wb = load_workbook(path)
        try:
            ws = wb[sheet]
        except KeyError:
            print(f"错误：文件 {path} 中不存在 {sheet} 工作表")
            return False
    except FileNotFoundError:
        print(f"错误：文件 {path} 未找到！")
        return False

    # 定位召回内容列
    recall_col = None
    for cell in ws[1]:  # 遍历标题行
        if cell.value == "生成答案":
            recall_col = cell.column
            break

    if not recall_col:
        print("错误：未找到 '生成答案' 列")
        return False

    # 找到最后一个非空行（优化关键点）
    last_row = 1
    for row in range(ws.max_row, 0, -1):  # 反向快速定位
        if ws.cell(row=row, column=recall_col).value is not None:
            last_row = row
            break

    # 批量写入
    start_row = last_row + 1
    for idx, res in enumerate(response_list, start=start_row):
        if not res:
            continue
            
        # 提取答案内容
        merged_content = res.get("answer", "") if isinstance(res, dict) else str(res)
        
        # 写入单元格
        cell = ws.cell(row=idx, column=recall_col, value=merged_content)
        cell.alignment = Alignment(wrap_text=True, vertical='top')

    # 调整列宽（只需执行一次）
    column_letter = get_column_letter(recall_col)
    ws.column_dimensions[column_letter].width = 50

    # 统一保存（核心优化）
    try:
        wb.save(path)
        print(f"成功批量写入 {len(response_list)} 条数据到 {sheet} 工作表")
        return True
    except PermissionError:
        print("错误：文件可能正在被其他程序打开，请关闭后重试")
        return False


def upload_folder(folder_path):
    """
    批量调用上传接口
    """
    word_files = []
    for root, dirs, files in os.walk(folder_path):
        for file in files:
            file_path = os.path.join(root, file)
            print(file_path)
            status = test_upload(file_path)
            print(status)

if __name__ == "__main__":  
    # print()
    # test_delete() # 清空或重置知识库
    upload_path = "D:\\Users\\zhuli1001\\pyprojects\\knowledgetesting\\knowledgeGen\\output\\II\\aiTesting\\pdf\\ai_chat_testing_copy10.pdf"
    fold_path = "D:\\Users\\zhuli1001\\pyprojects\\knowledgetesting\\knowledgeGen\\input\\II\\aiTesting\\split_word"
    input_path = "D:\\Users\\zhuli1001\\pyprojects\\knowledgetesting\\knowledgeGen\\input\\II\\aiTesting\\pdf\\knowledage_ai_customer_service.xlsx"
    output_path = "D:\\Users\\zhuli1001\\pyprojects\\knowledgetesting\\knowledgeGen\\output\\II\\aiTesting\\pdf\\knowledage_ai_customer_service_sync.xlsx"
    

    # 文件夹内容上传
    # upload_folder(fold_path)

    # 单个文件上传
    # status = test_upload(upload_path)
    # print(status)

    # 召回相关的知识
    res = test_query("供应商星级在哪里？", 6)
    print(res)
    # knowledge_list = get_knowledge(res)
    # write_knowledge(knowledge_list,"D:\\Users\\zhuli1001\\pyprojects\\knowledgetesting\\knowledgeGen\\input\\6000\\6000_1.xlsx")

    # print(test_generate("供应商星级在哪里？", res))

    # 召回答案,并写入到输出文件的召回答案列
    # batch_query_test(input_path,output_path,"Sheet1")

    # 生成答案,并写入到输出文件的生成答案列
    # batch_generator_test(input_path,output_path,"Sheet3")