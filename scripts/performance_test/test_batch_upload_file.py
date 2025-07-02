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
import asyncio
import aiohttp
import random
import pandas as pd
from typing import List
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
TIMEOUT_MINUTES = 10  # 超时时间（分钟）
BATCH_SIZE = 20  # 控制并发数量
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

async def get_task_result(session,idx,upload_info):
    """
    主函数：封装轮询逻辑，最多等待 TIMEOUT_MINUTES 分钟。
    状态变为 completed 且 success=1 时返回 data，否则返回 None。
    """
    path = upload_info["path"]
    task_id = upload_info["task_id"]
    file_size = get_size_file(path)
    task_result_url = f"{url}/task_result/{task_id}"
    start_time = datetime.now()
    deadline = start_time + timedelta(minutes=TIMEOUT_MINUTES)

    print(f"🚀 开始轮询任务：{task_id}")

    # async with sem: # 控制并发

    while datetime.now() < deadline:
        try:

            async with session.get(task_result_url) as response:
                result_data = await response.json()

                print(f"[{idx}]获取结果成功：{result_data}")

                if response.status != 200:
                    print(f"请求失败，状态码: {response.status_code}")
                    return None

                status = result_data.get("status", "unknown")
                current_time = datetime.now()
                elapsed = (current_time - start_time).total_seconds()

                # print(f"[{current_time.strftime('%H:%M:%S')}] 状态: {status}，已耗时 {elapsed:.1f} 秒")

                if status == "completed":
                    if result_data.get("success") == 1:
                        print(f"✅ 任务完成，这个是第{idx}个文件，总耗时: {elapsed:.1f} 秒,文件大小：{file_size}")
                        return {
                                    "task_id": task_id,
                                    "path": path,
                                    "size_kb": file_size,
                                    "time_sec": elapsed
                                }
                    else:
                        print(f"❌ 任务失败（虽然状态是 completed），信息: {result_data.get('data')}")
                        return None
                elif status == "failed":
                    print(f"❌ 任务失败，信息: {result_data.get('data')}")
                    return None
                elif status == "processing":
                    await asyncio.sleep(POLL_INTERVAL)  # ✅ 正确：非阻塞
                else:
                    print(f"⚠️ 非预期状态: {status}，中止轮询")
                    return None

        except Exception as e:
            print(f"❌ 获取任务状态出错: {str(e)}")
            return None
        
    print(f"⏰ 超时 {TIMEOUT_MINUTES} 分钟未完成，中止轮询")
    return {
                "task_id": task_id,
                "path": path,
                "size_kb": file_size,
                "time_sec": "超过10分钟"
            }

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

def get_documents(root_path:str,extensions:tuple = ('.pdf','.docx'))->List[str]:
    """
    遍历指定目录及其所有子目录，查找指定扩展名的文件（默认 PDF 和 Word）。
    
    :param root_path: 要遍历的根目录
    :param extensions: 要匹配的文件扩展名元组，默认查找 .pdf 和 .docx
    :return: 所有匹配文件的完整路径列表
    """
    matches = []
    for current_root,_,files in os.walk(root_path):
        for filename in files:
            if filename.lower().endswith(extensions):
                full_path = os.path.join(current_root,filename)
                matches.append(full_path)
    return matches
    
async def run_upload_tasks(filepaths):

    files = get_documents(filepaths)
    print(f"共找到{len(files)}个文档，开始上传...")

    sem = asyncio.Semaphore(6)  # 限制并发为 6

    # start = time.time()
    async with aiohttp.ClientSession() as session:
        # 第一步：上传，收集ffs_id
        upload_tasks = [
            get_upload(session,idx,path,sem)
            for idx,path in enumerate(files)
        ]

        upload_results = await asyncio.gather(*upload_tasks)
        upload_results = [info for info in upload_results if info] #去除失败

        # 第二步，获取结果
        result_tasks = [
            get_task_result(session,idx,upload_result,sem)
            for idx,upload_result in enumerate(upload_results)
        ]

        results = await asyncio.gather(*result_tasks)
    # 写入 Excel
    df = pd.DataFrame([res for res in results if res])  # 去除 None
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    df.to_excel(f"上传结果_{timestamp}.xlsx", index=False)
    print("✅ 已写入 Excel 文件")    
    # print(f"\n上传完成，耗时：{time.time()-start:.2f}秒")
    return results# 如需要保存结果，可写入日志或文件

async def run_upload_tasks_batched(filepaths):
    files = get_documents(filepaths)

    sem = asyncio.Semaphore(BATCH_SIZE)
    results = []

    async with aiohttp.ClientSession() as session:
        for batch_start in range(0,len(files),BATCH_SIZE):
            batch_files = files[batch_start:batch_start+BATCH_SIZE]
            print(f"\n🚀 正在处理第 {batch_start//BATCH_SIZE + 1} 批，共 {len(batch_files)} 个文件...")
            batch_tasks = [
                handle_upload_and_result(session,idx,path,sem)
                for idx,path in enumerate(batch_files)
            ]
            batch_results = await asyncio.gather(*batch_tasks)
            results.extend(batch_results)

    # 写入Excel
    df = pd.DataFrame([r for r in results if r])
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\切片质量\batch\\"
    new_filename = Path(output_path).stem + f'_并发20切片结果__{timestamp}.xlsx'
    new_filepath = str(Path(output_path).parent / new_filename)
    df.to_excel(new_filepath, index=False)
    print(f"✅ 已写入 Excel 文件,文件名称为{new_filepath}")
    return results    

# 每个文件任务： 上传 + 轮询
async def handle_upload_and_result(session,idx,path,sem):
    async with sem: # 控制上传
        upload_info = await get_upload(session,idx,path)

    if upload_info and upload_info.get("task_id"):
        async with sem: # 控制轮询
            return await get_task_result(session,idx,upload_info)
        
    return None

async def get_upload(session,idx,path):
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
    
    filelabel = "generic"
    storage = "knowledge"
    mode = "1"

    # async with sem: # 控制并发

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
        # response = requests.post(upload_url, data=json.dumps(data), headers={"Content-Type": "application/json"})
        
        async with session.post(
            upload_url, 
            data=json.dumps(data), 
            headers={"Content-Type": "application/json"}
            ) as response:
            state_code = response.status
            # resp_text = await response.text()
            print(f"[{idx}] 上传成功: {os.path.basename(path)} | 状态: {state_code}")
            # return resp_text

            if state_code != 200:
                print(f"Upload request failed with status code {state_code}")
                return None

            # response_content = response.json()
            response_content = await response.json()
            print(f"这个是session的响应内容{response_content}")
            if response_content.get("success") != 1 or "data" not in response_content:
                print(f"Upload request failed: {response_content}")
                return None

            # 获取task_id
            # task_id = response_content["data"].get("task_id")
            task_id = response_content.get("data", {}).get("task_id")
            if not task_id:
                print("No task_id found in response")
                return None
            return {"task_id": task_id, "path": path}
    except Exception as e:
        print(f"Error in get_upload: {str(e)}")
        return None


def main_2():

    filelabel = "generic"
    storage = "knowledge"
    mode = "1"
    file_list = []    

    # 调用get_documents示例
    root_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\input\II\test_upload"
    out_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\切片质量\第二次\\"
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

    df = pd.DataFrame(file_list)

    # 构造新的文件名，加入时间戳
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    new_filename = Path(out_path).stem + f'_checked_{timestamp}.xlsx'
    new_filepath = str(Path(out_path).parent / new_filename)

    # 写入到Excel
    df.to_excel(new_filepath,index=False)
    print("文件写入成功")

def main():
    folder_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\input\II\test_upload_pdf" # 替换为你的目录路径
    asyncio.run(run_upload_tasks_batched(folder_path))

if __name__=="__main__":
    main()
    # folder_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\input\II\test_upload" # 替换为你的目录路径
    # list = get_documents(folder_path)
    # print(list)
