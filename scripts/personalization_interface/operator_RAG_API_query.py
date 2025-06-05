import requests
import json
import time
import os
import base64
from utils.ffs import FfsClient
from tqdm import tqdm
import random
import uuid
import pandas as pd
from typing import List, Union
from pathlib import Path
from datetime import timedelta
from utils.get_excel_content import read_excel_columns
from scripts.utils.get_recall_transform_similarity_tfidf import SemanticChecker

url = "http://192.168.25.70:31347"

FFS_IP = os.environ.get('FFS_IP', '192.168.50.217:8088,192.168.50.218:8088,192.168.50.220:8088,192.168.50.221:8088,192.168.50.222:8088,192.168.50.223:8088,')
FFS_IP_P = os.environ.get('FFS_IP_P', '10.110.15.13:8090,')

ip_pools_p = [ip.strip() for ip in FFS_IP_P.split(",") if ip.strip()]
ffs_serve_p = FfsClient(host=random.choice(ip_pools_p),port='', database="focus_ai",
                    table="ai_file", username="aim", password="BcfQ6fuE8DMw")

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

def test_upload(path, filelabel, storage, mode):
    number = success = 0
    # 检查路径是否为文件夹
    if os.path.isdir(path):
        # 遍历文件夹中的所有文件
        for idx, filename in enumerate(os.listdir(path)):
            success += 1
            file_path = os.path.join(path, filename)
            if filename.endswith(('.docx', '.pdf')):  # 检查文件扩展名

                #统计接口上传消耗时间
                start_time = time.time()
                print(f"正在处理第{idx}，文件名为{file_path}")
                results = upload_file(file_path, filelabel, storage, mode)
                end_time = time.time()

                # 计算并格式化耗时
                duration = timedelta(seconds=end_time - start_time)
                hours, remainder = divmod(duration.seconds, 3600)
                minutes, seconds = divmod(remainder, 60)
                time_str = f"{hours:02d}时{minutes:02d}分{seconds:02d}.{duration.microseconds//1000:03d}秒"

                print("===================================")
                print(f"{results}")

                if results == None:
                    print(f"{filename}上传失败")
                elif results["upload"] == True:
                    print(f"{filename} 上传成功,本次耗时{time_str}")
                    number += 1
                else:
                    print(f"{filename} 上传失败")
                print("===================================")
        print(f"一共有{success}个文件，成功了{number}个文件，上传文件失败了{success-number}个\n")

    elif os.path.isfile(path) and path.endswith(('.docx', '.pdf')):
        # 如果是文件且是Word或PDF文件，直接上传
        #统计接口上传消耗时间
        start_time = time.time()
        results = upload_file(path, filelabel, storage, mode)
        end_time = time.time()

        # 计算并格式化耗时
        duration = timedelta(seconds=end_time - start_time)
        hours, remainder = divmod(duration.seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        time_str = f"{hours:02d}时{minutes:02d}分{seconds:02d}.{duration.microseconds//1000:03d}秒"

        if results == None:
            print(f"{path}上传失败")        
        if results["upload"] == True:
            print(f"{path} 上传成功,本次耗时{time_str}")
        else:
            print(f"{path} 上传失败")

def upload_file(file_path, filelabel, storage, mode):
    filename = Path(file_path).name
    base_name = os.path.basename(filename)
    name, ext = os.path.splitext(base_name)  # 将文档名和类型分开
    filetype = ext[1:]  # 将文档名和类型分开
    file64 = convert_file_to_base64(file_path)

    uuid_ = str(uuid.uuid4().hex)[:8]
    ffs_key = str(uuid.uuid4().hex)[:8]
    filename = name
    print(ffs_serve_p.write_base64(ffs_key, file64))

    data = {
        "uuid": uuid_,
        "fileType": filetype,
        "fileName": filename,
        "ffsKey": ffs_key,
        "fileLabel": filelabel,
        "storageForm": storage,
        "mode": mode,
    }

    upload_url = url + "/upload_test"

    response = requests.post(upload_url, data=json.dumps(data))
    state_code = response.status_code
    if state_code == 200:
        response_content = response.json()
        return response_content["data"]
    else:
        return None

def test_delete():
    upload_url = url + "/delete_test"
    # get请求
    response = requests.get(upload_url)
    state_code = response.status_code
    if state_code == 200:
        print("删除成功")
        return True
    else:
        print("删除失败")
        return False

def test_query(query, topk):
    query_url = url + "/search_test"
    


    data = {
        "query": query,
        "topK": topk,
        "uuid": str(uuid.uuid4().hex)[:8],
    }
    response = requests.post(query_url, data=json.dumps(data))
    state_code = response.status_code
    if state_code == 200:
        response_content = response.json()
        return response_content["data"]
    else:
        return None

def test_generate(query, knowledge_dict, system=None, prompt=None, temperature=None):
    
    generate_url = url + "/generate_test"
    knowledge_list = knowledge_dict.get("search")
    if knowledge_dict is None:
        return None
    data = {
        "query": query,
        "knowledge": knowledge_list,
    }
    
    if system:
        data["system"] = system
    if prompt:
        data["prompt"] = prompt
    if temperature:
        data["temperature"] = temperature
    
    response = requests.post(generate_url, data=json.dumps(data))
    state_code = response.status_code
    if state_code == 200:
        response_content = response.json()
        return response_content["data"]
    else:
        return None

def write_excel_columns(input_excel_path: str, write_columns_name: str, contents: List[str]):
    df = pd.read_excel(input_excel_path)
    
    # 2. 确保有 '召回内容' 这一列
    if write_columns_name not in df.columns:
        df[write_columns_name] = ""
    
    for idx, content in enumerate(contents):
        if idx < len(df):
            df.at[idx, write_columns_name] = content  # 修正为 at
        else:
            break

    df.to_excel(input_excel_path, index=False)
    print(f"写入完成，已经保存到 {input_excel_path}")

def write_match_results_to_excel(
    input_excel_path: str,
    results: List[dict],
    top1_column: str = "top1准确性",
    recall_column: str = "召回内容准确性"
):
    # 读取 Excel
    df = pd.read_excel(input_excel_path)

    # 确保这两列存在
    if top1_column not in df.columns:
        df[top1_column] = ""
    if recall_column not in df.columns:
        df[recall_column] = ""

    for idx, result in enumerate(results):
        if idx >= len(df):
            break
        top1_value = result.get("search[0]_match", {})
        recall_value = result.get("any_match", {})
        df.at[idx, top1_column] = str(top1_value)
        df.at[idx, recall_column] = str(recall_value)

    # 保存写入结果
    df.to_excel(input_excel_path, index=False)
    print(f"写入完成，已保存至：{input_excel_path}")

def safe_test_query(question, top_k=5):
    """安全调用 test_query，异常自动处理"""
    try:
        recall_content = test_query(question, top_k)
        return json.dumps(recall_content, ensure_ascii=False)
    except Exception as e:
        print(f"查询出错: {question}，错误信息: {e}")
        return json.dumps({"error": str(e)}, ensure_ascii=False)
    
def get_recall(file_path):
    df = read_excel_columns(file_path=file_path, columns=["generated_query"], sheet_name="Sheet1")

    questions = df["generated_query"].tolist()

    all_recalls = []

    for question in tqdm(questions, desc="处理召回中"):
        recall = safe_test_query(question)
        all_recalls.append(recall)
        time.sleep(0.1)  # 小睡一下，防止打爆接口

    write_excel_columns(file_path, "召回内容", all_recalls)

if __name__=="__main__":
    """
    filelabel: 通用文档或者结构化文档,generic和structured,当前只支持generic;
    storage: 存储方式,qa和knowledge,问答类型的文档使用qa,其他使用knowledge;
    mode: 模式选择,0代表原生,1代表过视觉大模型;

    mode对不同文件可选项不同:
    docx和doc只支持0
    图片和pptx,ppt,pdf都支持
    """
    
    file_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\II\aiTesting\wiki\wiki_query_collection_need.xlsx"

    path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\input\II\wiki\知识库评测数据集V2.0\需求文档"# 买家邮件自动化发送测试方法总结.pdf
    filelabel = "generic"
    storage = "knowledge"
    mode = "0"
    # test_delete()
    # test_upload(path, filelabel, storage, mode)
    # res = test_query("图片支持批量下载吗？?", 5)
    # print(res)
    # print(test_generate("邮箱是？", res))
    # get_recall(file_path)
    # 多列
    results = []
    checker = SemanticChecker()
    df = read_excel_columns(file_path=file_path, sheet_name="Sheet1", columns=["generated_answer","召回内容"])
    for index,row in df.iterrows():
        print(f"开始读取第{index}行的数据")
        generated_answers = row['generated_answer']
        recall_content = row['召回内容']
        
        try:
            parsed_recall_content = json.loads(recall_content)
        except json.JSONDecodeError:
            print(f"第 {index} 行 recall_content 无法解析为 JSON：{recall_content}")
            parsed_recall_content = {}
        
        result = checker.check_content(generated_answers,parsed_recall_content)
        print(f"正在写入第{index}行的数据")
        results.append(result)
        
    # write_match_results_to_excel(file_path,results)# 将结果写入到文档中