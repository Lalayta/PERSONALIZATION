from datetime import datetime,timedelta
from typing import List
from pathlib import Path
import requests
import json
import time
import ssl
import os
import asyncio
import aiohttp
import pandas as pd


# 通用头部
headers = {
    'Cookie': 'SESSION_ID=f09521cf-d351-44a7-a9e3-b58537a6e2ed'  # ⚠️ 替换为真实 Cookie
}

headers_cut = {
    'content-type': 'application/json',
    'Cookie': 'SESSION_ID=f09521cf-d351-44a7-a9e3-b58537a6e2ed'
}
POLL_INTERVAL = 2  # 轮询间隔（秒）
MAX_POLL_ATTEMPTS = 30  # 最大轮询次数（例如60秒超时）
TIMEOUT_MINUTES = 10  # 超时时间（分钟）
BATCH_SIZE = 8  # 控制并发数量
session = None # 全局变量

PROXY_URL = "http://192.168.16.110:9090"  # ← 替换成你自己的代理地址

# 定义 ssl_context
ssl_context = ssl.create_default_context()
ssl_context.check_hostname = False
ssl_context.verify_mode = ssl.CERT_NONE

def get_documents(root_path: str, extensions: tuple = ('.pdf', '.docx')) -> List[str]:
    """
    遍历指定目录及其所有子目录，查找指定扩展名的文件（默认 PDF 和 Word）。

    :param root_path: 要遍历的根目录
    :param extensions: 要匹配的文件扩展名元组，默认查找 .pdf 和 .docx
    :return: 所有匹配文件的完整路径列表
    """
    matches = []
    for current_root, _, files in os.walk(root_path):
        for filename in files:
            if filename.lower().endswith(extensions):
                full_path = os.path.join(current_root, filename)
                matches.append(full_path)
    return matches

async def fetch(url):
    connector = aiohttp.TCPConnector(ssl=ssl_context)
    async with aiohttp.ClientSession(connector=connector) as session:
        async with session.get(url, proxy=PROXY_URL) as response:
            text = await response.text()
            print(text)

async def upload_file_get_ffsId(session, filepath):
    url = "https://aipublic.vemic.com/file/upload"
    original_filename = Path(filepath).name
    original_name_without_ext = Path(filepath).stem  # 获取不带扩展名的原始文件名

    try:
        with open(filepath, 'rb') as f:
            data = aiohttp.FormData()
            data.add_field('bizType', '6')
            data.add_field('file', f, filename=original_filename, content_type='application/pdf')

            async with session.post(url, headers=headers, data=data, proxy=PROXY_URL) as response:
                res_json = await response.json()
                print(f"📤 上传结果 {original_filename}：", res_json)
                await asyncio.sleep(POLL_INTERVAL)
                if res_json.get("success") == 1:
                    return {
                        "ffs_id": res_json["data"]["ffsId"],
                        "file_name": original_name_without_ext,  # 使用原始文件名（不带扩展名）
                        "original_filename": original_filename,  # 保存完整原始文件名
                        "file_size": res_json["data"]["fileSize"],
                        "file_path": filepath
                    }
                else:
                    print(f"上传失败 {original_filename}")
                    return None
    except Exception as e:
        print(f"上传文件失败 {original_filename}: {str(e)}")
        return None

async def cut_file_by_ffsId(session, upload_info):
    url = "https://aipublic.vemic.com/knowledge-base/knowledge-cut-batch"
    payload = json.dumps({
        "uploadKnowledgeList": [
            {
                "url": upload_info["ffs_id"],
                "type": 1,
                "knowledgeBaseId": 474,
                "name": upload_info["original_filename"],  # 使用完整原始文件名
                "fileType": "pdf",
                "fileName": upload_info["file_name"],  # 使用不带扩展名的原始文件名
                "storageForm": "knowledge"
            }
        ]
    })

    try:
        print(f"正在对{upload_info['original_filename']}文件进行切片")
        async with session.post(url, headers=headers_cut, data=payload,proxy=PROXY_URL) as response:
            print(PROXY_URL,payload)
            res_json = await response.json()
            print(f"✂️ 切片结果 {upload_info['original_filename']}：", res_json)
            if res_json.get("success") and res_json.get("data"):
                return {
                    "kb_id": res_json["data"][0],
                    "file_info": upload_info
                }
            else:
                print(f"切片失败 {upload_info['original_filename']}")
                return None
    except Exception as e:
        print(f"切片失败 {upload_info['original_filename']}: {str(e)}")
        return None

async def get_knowledge_list(session, cut_info):
    """
    主函数：封装轮询逻辑，最多等待 TIMEOUT_MINUTES 分钟。
    """
    start_time = datetime.now()
    deadline = start_time + timedelta(minutes=TIMEOUT_MINUTES)
    target_id = cut_info["kb_id"]
    file_name = cut_info["file_info"]["original_filename"]  # 使用完整原始文件名

    print(f"🚀 开始轮询任务：{target_id}, 文件名：{file_name}")
    
    while datetime.now() < deadline:
        try:
            url = "https://aipublic.vemic.com/knowledge-base/knowledge-list?knowledgeBaseId=474&pageNo=1&pageSize=20"
            
            async with session.get(url, headers=headers, proxy=PROXY_URL) as response:
                res_json = await response.json()

                process_status = None
                process_status_text = None
                for item in res_json["data"]["items"]:
                    if item["id"] == target_id:
                        process_status = item["processStatus"]
                        process_status_text = item["processStatusText"]
                        break

                print(f"📚 正在轮询知识接口，状态为{process_status_text}，文件名：{file_name}")

                current_time = datetime.now()
                elapsed = (current_time - start_time).total_seconds()

                if process_status == 20:
                    print(f"✅ 任务完成 {file_name} 总耗时: {elapsed:.1f} 秒")
                    return {
                        "file_path": cut_info["file_info"]["file_path"],
                        "file_size": cut_info["file_info"]["file_size"],
                        "knowledge_cut_time": elapsed
                    }
                elif process_status == 10:
                    await asyncio.sleep(POLL_INTERVAL)
                else:
                    print(f"❌ 任务失败 {file_name}")
                    return None

        except Exception as e:
            print(f"❌ 获取任务状态出错 {file_name}: {str(e)}")
            return None

async def process_files_batched(filepaths):
    files = get_documents(filepaths)
    print(f"共找到{len(files)}个文档，开始处理...")

    results = []
    total_batches = (len(files) + BATCH_SIZE - 1) // BATCH_SIZE  # 计算总批次数

    async with aiohttp.ClientSession() as session:
        for batch_num in range(total_batches):
            batch_start = batch_num * BATCH_SIZE
            batch_end = min(batch_start + BATCH_SIZE, len(files))
            batch_files = files[batch_start:batch_end]
            
            print(f"\n=== 开始处理第 {batch_num + 1}/{total_batches} 批，共 {len(batch_files)} 个文件 ===")
            
            # 第一阶段：上传当前批次的所有文件
            print(f"\n--- 第一阶段：上传文件 ---")
            upload_tasks = []
            for path in batch_files:
                upload_tasks.append(asyncio.create_task(upload_file_get_ffsId(session, path)))
            
            upload_results = []
            for task in asyncio.as_completed(upload_tasks):
                result = await task
                if result:
                    upload_results.append(result)
                    print(f"成功上传 {len(upload_results)}/{len(batch_files)} 个文件")
            
            if not upload_results:
                print(f"第 {batch_num + 1} 批上传全部失败，跳过后续处理")
                continue
                
            print(f"第一阶段完成，成功上传 {len(upload_results)} 个文件")

            # 第二阶段：对当前批次的所有文件进行切片
            print(f"\n--- 第二阶段：切片处理 ---")
            cut_tasks = []
            for upload_info in upload_results:
                cut_tasks.append(asyncio.create_task(cut_file_by_ffsId(session, upload_info)))
            
            cut_results = []
            for task in asyncio.as_completed(cut_tasks):
                result = await task
                if result:
                    cut_results.append(result)
                    print(f"成功切片 {len(cut_results)}/{len(upload_results)} 个文件")
            
            if not cut_results:
                print(f"第 {batch_num + 1} 批切片全部失败，跳过后续处理")
                continue
                
            print(f"第二阶段完成，成功切片 {len(cut_results)} 个文件")

            # 第三阶段：对当前批次的所有文件进行轮询
            print(f"\n--- 第三阶段：轮询处理 ---")
            list_tasks = []
            for cut_info in cut_results:
                list_tasks.append(asyncio.create_task(get_knowledge_list(session, cut_info)))
            
            batch_results = []
            for task in asyncio.as_completed(list_tasks):
                result = await task
                if result:
                    batch_results.append(result)
                    print(f"成功完成 {len(batch_results)}/{len(cut_results)} 个文件的处理")
            
            results.extend(batch_results)
            print(f"第 {batch_num + 1} 批处理完成，成功处理 {len(batch_results)} 个文件")

    # 写入Excel
    df = pd.DataFrame(results)
    print("\n=== 处理结果 ===")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\切片质量\线上接口\\"
    new_filename = Path(output_path).stem + f'_并发{BATCH_SIZE}切片结果__{timestamp}.xlsx'
    new_filepath = str(Path(output_path).parent / new_filename)
    df.to_excel(new_filepath, index=False)
    print(f"✅ 已写入 Excel 文件,文件名称为{new_filepath}")
    return results

def main():
    folder_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\input\II\wiki\知识库评测数据集V2.0\需求文档"
    asyncio.run(process_files_batched(folder_path))

if __name__ == "__main__":
    main()
