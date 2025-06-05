import requests
import json
import time
import os
import base64
import sys
from tqdm import tqdm
import random
import uuid
import pandas as pd
from typing import List, Union
from pathlib import Path
from datetime import timedelta

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.ffs import FfsClient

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


if __name__=="__main__":
    """
    filelabel: 通用文档或者结构化文档,generic和structured,当前只支持generic;
    storage: 存储方式,qa和knowledge,问答类型的文档使用qa,其他使用knowledge;
    mode: 模式选择,0代表原生,1代表过视觉大模型;

    mode对不同文件可选项不同:
    docx和doc只支持0
    图片和pptx,ppt,pdf都支持
    """
    
    
    test_delete()
