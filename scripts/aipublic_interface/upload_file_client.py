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

from pathlib import Path
import uuid
import json
import requests
import time
import base64
import pickle
import random
import pandas as pd
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))
from scripts.utils.ffs import FfsClient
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
TIMEOUT_MINUTES = 10  # 超时时间（分钟）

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

def get_test_upload(path):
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
        # print(ffs_serve_official.write_base64(ffs_key, file64))
        # print(ffs_serve_p.write_base64(ffs_key, file64))

        # 构造请求数据
        data = {
            "uuid": uuid_,
            "fileType": filetype,
            "fileName": filename,
            "fileStream": file64,
        }

        # 调用/upload接口
        upload_url = f"{url}/test_upload"
        response = requests.post(upload_url, data=json.dumps(data), headers={"Content-Type": "application/json"})
        state_code = response.status_code

        if state_code != 200:
            print(f"Upload request failed with status code {state_code}")
            return None

        response_content = response.json()
        if response_content.get("success") != 1 or "data" not in response_content:
            print(f"Upload request failed: {response_content}")
            return None
        with open(r"/input/test/parsing.json", "w", encoding='utf-8') as f:
            f.write(json.dumps(response_content, indent=4, ensure_ascii=False))
        # 获取task_id
        task_id = response_content["data"].get("task_id")
        if not task_id:
            print("No task_id found in response")
            return None
        return task_id
    except Exception as e:
        print(f"Error in get_upload: {str(e)}")
        return None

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

def get_task_result(task_id,path):
    """
    主函数：封装轮询逻辑，最多等待 TIMEOUT_MINUTES 分钟。
    状态变为 completed 且 success=1 时返回 data，否则返回 None。
    """
    file_size = get_size_file(path)
    file_list = [] # 添加输出内容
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
                    print(f"✅ 任务完成，总耗时: {elapsed:.1f} 秒,文件大小：{file_size}")
                    return file_size,elapsed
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

def get_size_file(file_path):
    """
    获取指定文件的大小，并且以字节返回
    参数：
        file_path(str):文件的路径

    返回：
        dict: 包含字节数（bytes）、KB 和 MB 的文件大小
    """
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"文件路径不存在：{file_path}")
    
    size_bytes = os.path.getsize(file_path)
    return round(size_bytes/1024,2)

def get_documents(root_path):
    """
    遍历指定目录及其所有子目录，查找 Word 和 PDF 文件。
    返回找到的文件路径列表。
    """
    matches = []
    for root,dirs,files in os.walk(root_path):
        for file in files:
            if file.lower().endswith(('.pdf','.docx')):
                full_path = os.path.join(root,file)
                matches.append(full_path)
    return matches

def betch_upload():
    return None


def main():

    filelabel = "generic"
    storage = "knowledge"
    mode = "1"
    file_list = []    

    # 调用get_documents示例
    root_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\input\II\test_upload"
    out_path = r"/output/切片质量/第二次\\"
    files = get_documents(root_path)
    print(f"一共找到{len(files)}个文件：")
    for idx, file in enumerate(files):
        print(f"当前正在上传第{idx}个文件{file}")
        task_id = get_upload(file, filelabel, storage, mode)
        print(f"Task ID: {task_id}")
        file_size,elapsed = get_task_result(task_id,file)
        file_list.append({
            "文件大小KB":file_size,
            "消耗时间":elapsed,
            "文件路径":file
        })
    
    # path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\input\II\智能客服\pdf\ai_chat_testing_copy1.pdf"
    # filelabel = "generic"
    # storage = "knowledge"
    # mode = "1"
    # file_list = []
    # task_id = get_upload(path, filelabel, storage, mode)
    # print(f"Task ID: {task_id}")
    # file_size,elapsed = get_task_result(task_id,path)
    # file_list.append({
    #     "文件大小KB":file_size,
    #     "消耗时间":elapsed,
    #     "文件路径":path
    # })

    # 转换为DataFrame
    df = pd.DataFrame(file_list)

    # 构造新的文件名，加入时间戳
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    new_filename = Path(out_path).stem + f'_checked_{timestamp}.xlsx'
    new_filepath = str(Path(out_path).parent / new_filename)

    # 写入到Excel
    df.to_excel(new_filepath,index=False)
    print("文件写入成功")

def main():
    file_path = r"/input/test/ai_chat_testing_copy1.pdf"

    get_test_upload(file_path)

if __name__=="__main__":
    main()
