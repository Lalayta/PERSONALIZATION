'''
Author: xcxhy
Date: 2025-04-28 03:04:58
LastEditors: xcxhy
LastEditTime: 2025-06-03 03:36:16
FilePath: /aim-knowledgebase-2025/test/test_async.py
Description: 

Copyright (c) 2025 by xcxhy1@gmail.com, All Rights Reserved. 
'''
import os
import re
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pathlib import Path
import uuid
import json
import requests
import time
import base64
import pickle
import random
from utils.ffs import FfsClient
from datetime import datetime,timedelta

# url = "http://0.0.0.0:8080"
# # P版
# url = "http://192.168.25.10:32585"
# # 正式版
url = "http://192.168.25.10:32320"

FFS_IP = os.environ.get('FFS_IP', '192.168.50.217:8088,192.168.50.218:8088,192.168.50.220:8088,192.168.50.221:8088,192.168.50.222:8088,192.168.50.223:8088,')
FFS_IP_P = os.environ.get('FFS_IP_P', '10.110.15.13:8090,')

ip_pools_p = [ip.strip() for ip in FFS_IP_P.split(",") if ip.strip()]
ffs_serve_p = FfsClient(host=random.choice(ip_pools_p),port='', database="focus_ai",
                    table="ai_file", username="aim", password="BcfQ6fuE8DMw")

ip_pools_official = [ip.strip() for ip in FFS_IP.split(",") if ip.strip()]
ffs_serve_official = FfsClient(host=random.choice(ip_pools_official),port='', database="focus_ai",
                    table="ai_file", username="aim", password="Pmu3KTVHBfxU")


POLL_INTERVAL = 2  # 轮询间隔（秒）
MAX_POLL_ATTEMPTS = 30  # 最大轮询次数（例如60秒超时）
TIMEOUT_MINUTES = 3  # 超时时间（分钟）

# 读取json文件
def read_json(path): 
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data

def convert_file_to_base64(path):
    # pic = Image.open(path)
    with open(path, "rb") as f:
        # 读取PDF文件的二进制数据
        pdf_data = f.read()
        # 将二进制数据编码为Base64格式
        base64_data = base64.b64encode(pdf_data)
        # # 将Base64数据解码为字符串
        base64_string = base64_data.decode('utf-8')
    return base64_string

def get_upload(path, filelabel, storage, mode):
    """
    上传文件到FastAPI异步接口，并轮询获取结果
    参数：
        path: 文件路径
        filelabel: 文件标签
        storage: 存储形式
        mode: 模式
    返回：
        成功时返回data字段内容，失败返回None
    """
    try:
        # 处理文件名和类型
        filename = Path(path).name
        base_name = os.path.basename(filename)
        name, ext = os.path.splitext(base_name)
        filetype = ext[1:]
        file64 = convert_file_to_base64(path)

        # 生成UUID和FFS Key
        uuid_ = str(uuid.uuid4().hex)[:8]
        ffs_key = str(uuid.uuid4().hex)[:8]
        filetype = filetype
        filename = name
        # 假设的ffs_serve_official接口调用（保持原逻辑）
        # 请确保此函数可用，或替换为实际逻辑
        print(ffs_serve_official.write_base64(ffs_key, file64))
        # print(ffs_serve_p.write_base64(ffs_key, file64))

        # 构造请求数据
        data = {
            "uuid": uuid_,
            "fileType": filetype,
            "fileName": filename,
            "ffsKey": ffs_key,
            "fileLabel": filelabel,
            "storageForm": storage,
            "mode": mode,
            "maxSlicelen": 2000,
            "slicePrompt": "按章节切分，保留标题层级",
            "knowQuest": True,
            "keywordExtract": True,
            "test": False
        }

        # 调用/upload接口
        upload_url = f"{url}/upload"
        response = requests.post(upload_url, data=json.dumps(data), headers={"Content-Type": "application/json"})
        state_code = response.status_code

        if state_code != 200:
            print(f"Upload request failed with status code {state_code}")
            return None

        response_content = response.json()
        print(response_content)
        if response_content.get("success") != 1 or "data" not in response_content:
            print(f"Upload request failed: {response_content}")
            return None

        # 获取task_id
        task_id = response_content["data"].get("task_id")
        if not task_id:
            print("No task_id found in response")
            return None
        return task_id
    except Exception as e:
        print(f"Error in get_upload: {str(e)}")
        return None

def get_task_result(task_id):
    """
    主函数：封装轮询逻辑，最多等待 TIMEOUT_MINUTES 分钟。
    状态变为 completed 且 success=1 时返回 data，否则返回 None。
    """
    task_result_url = f"{url}/task_result/{task_id}"
    start_time = datetime.now()
    deadline = start_time + timedelta(minutes=TIMEOUT_MINUTES)

    print(f"🚀 开始轮询任务：{task_id}")

    while datetime.now() < deadline:
        try:
            response = requests.get(task_result_url)
            if response.status_code != 200:
                print(f"请求失败，状态码: {response.status_code}")
                return None

            result = response.json()
            status = result.get("status", "unknown")
            current_time = datetime.now()
            elapsed = (current_time - start_time).total_seconds()

            print(f"[{current_time.strftime('%H:%M:%S')}] 状态: {status}，已耗时 {elapsed:.1f} 秒")

            if status == "completed":
                if result.get("success") == 1:
                    print(f"✅ 任务完成，总耗时: {elapsed:.1f} 秒")
                    return result.get("data")
                else:
                    print(f"❌ 任务失败（虽然状态是 completed），信息: {result.get('data')}")
                    return None
            elif status == "failed":
                print(f"❌ 任务失败，信息: {result.get('data')}")
                return None
            elif status == "processing":
                time.sleep(POLL_INTERVAL)
            else:
                print(f"⚠️ 非预期状态: {status}，中止轮询")
                return None

        except Exception as e:
            print(f"❌ 获取任务状态出错: {str(e)}")
            return None

    print(f"⏰ 超时 {TIMEOUT_MINUTES} 分钟未完成，中止轮询")
    return None    


# def get_task_result(task_id):
#     try:
#         # 轮询/task_result/{task_id}接口
#         task_result_url = f"{url}/task_result/{task_id}"
#         attempts = 0

#         while attempts < MAX_POLL_ATTEMPTS:
#             task_response = requests.get(task_result_url)
#             if task_response.status_code != 200:
#                 print(f"Task result request failed with status code {task_response.status_code}")
#                 return None

#             task_result = task_response.json()
#             status = task_result.get("status")
#             print(f"Task {task_id} status: {status}")
#             if status == "completed":
#                 if task_result.get("success") == 1:
#                     print(f"Task {task_id} completed successfully")
#                     return task_result["data"]  # 返回data字段，与原逻辑一致
#                 else:
#                     print(f"Task {task_id} failed: {task_result['data']}")
#                     return None
#             elif status == "failed":
#                 print(f"Task {task_id} failed: {task_result['data']}")
#                 return None
#             elif status == "processing":
#                 print(f"Task {task_id} still {status}, attempt {attempts + 1}")
#                 # return "processing"
#             else:
#                 print(f"Unknown task status for {task_id}: {status}")
#                 return None

#             # 等待后继续轮询
#             time.sleep(POLL_INTERVAL)
#             attempts += 1

#     except Exception as e:
#         print(f"Error in get_upload: {str(e)}")
#         return None


def get_text_embedding(text_list):
    
    embedding_url = url + "/embedding"
    
    data = {
        "uuid": str(uuid.uuid4().hex)[:8],
        "contentList": text_list,
    }
    
    response = requests.post(embedding_url, data=json.dumps(data))
    state_code = response.status_code
    if state_code == 200:
        response_content = response.json()
        return response_content["data"]
    else:
        return None

def get_pre_search():
    
    pre_url = url + "/pre_search"
    data = {
        "uuid": str(uuid.uuid4().hex)[:8],
        "query": "你是谁？",
    }
    
    response = requests.post(pre_url, data=json.dumps(data))
    state_code = response.status_code
    if state_code == 200:
        response_content = response.json()
        return response_content["data"]
    else:
        return None

def get_post_search(knowledge_dict=None):
    
    post_url = url + "/post_search"
    data = {
        "uuid": str(uuid.uuid4().hex)[:8],
        "query": "客户转化率怎么计算",
        "topK": 10,
        "priority": ["内部规则库"],
        "knowledgeDict": {"1": knowledge_dict}
    }
    
    response = requests.post(post_url, data=json.dumps(data))
    state_code = response.status_code
    if state_code == 200:
        response_content = response.json()
        return response_content["data"]
    else:
        return None
    
def get_generate_answer(query, knowledge_list):
    
    generate_url = url + "/generate"
    data = {
        "uuid": "12312",
        "query": query,
        "knowledgeList": knowledge_list,
        
    }
    
    response = requests.post(generate_url, data=json.dumps(data))
    state_code = response.status_code
    if state_code == 200:
        response_content = response.json()
        return response_content["data"]
    else:
        return None


def write_ffs(task_id):
    content = ffs_serve_p.read(task_id)
    base64 = base64.b64decode(content)
    
    with open(f"/xuhao/exploit/aim-knowledgebase-2025/test/{task_id}.pdf", "wb") as f:
        f.write(base64)
        
    return 

def read_ffs(ffs_key_list):
    knowledge_list = []
    for ffs_key in ffs_key_list:
        content = ffs_serve_official.read(ffs_key)
        content_list = json.loads(content)
        knowledge_list.append(content_list)
    return knowledge_list 


if __name__=="__main__":
    path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\input\II\智能客服\pdf\ai_chat_testing_copy1.pdf"
    filelabel = "generic"
    storage = "knowledge"
    mode = "1"
    # get_pre_search()
    # read_ffs(["07b32b27kno","1ae9bb7ekno"])
    # task_id = get_upload(path, filelabel, storage, mode)
    # print(f"Task ID: {task_id}")
    # # task_id = "491be8cc"
    # data = get_task_result(task_id)
    # print(data)

    
    ffs_key_list = ['948fd2b7']
    read_ffs(ffs_key_list)
    
    # # write_ffs(task_id)
    # knowledge_list = read_json("/xuhao/exploit/aim-knowledgebase-2025/test/test_output.json")
    # for item in knowledge_list:
    #     item["knowledgeId"] = str(uuid.uuid4().hex)[:8]
    # # print(get_pre_search())
    # print(get_post_search(knowledge_list))
    
    
    # text_list = ["邮箱是？"*1000, "你是谁？"*1000, "你叫什么名字？"*1000] * 50
    # embedding_list = get_text_embedding(text_list)
    
    # query = "国际线25-01需求⽅案?"
    
    # print(get_generate_answer(query, []))