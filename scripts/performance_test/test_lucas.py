#!/usr/bin/env python
# -*- encoding: utf-8 -*-
'''
@File    :   test_lucas.py
@Time    :   2024/08/30 15:29:17
@Author  :   xcxhy
@Version :   1.0
@Contact :   xuhao0101@focuschina.com
@License :   Copyright (c) 2024 by focustech, All Rights Reserved. 
@Desc    :   None
'''

# here put the import lib

# https://cloud.tencent.com/developer/article/1594240
# 卢卡斯压测
import os
import json
import uuid
import base64
import random
from locust import HttpUser, TaskSet, task 

def file_to_64(path):
    # pic = Image.open(path)
    with open(path, "rb") as f:
        # 读取PDF文件的二进制数据
        pdf_data = f.read()
        # 将二进制数据编码为Base64格式
        base64_data = base64.b64encode(pdf_data)
        # 将Base64数据解码为字符串
        base64_string = base64_data.decode('utf-8')
    return base64_string


def get_random_file_from_directory(directory):
    files = [os.path.join(directory, f) for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f))]
    return random.choice(files)

class Testlocust(TaskSet):
        def on_start(self):
                print("start")
                self.headers = {'Content-Type': 'application/json', 
                'Developer-Secret':'zxYEVKcO',
                'Open-ID':'5RYjW8lsiSwWl1yoX0',
                'Service-Code':'aim-a-productrelease-2024'}
                self.path_dir = "/xuhao/exploit/Document_Interpreter/data/test/3"
                self.files = [os.path.join(self.path_dir, f) for f in os.listdir(self.path_dir) if os.path.isfile(os.path.join(self.path_dir, f))]

        @task(1)
        def baidu_demo(self):
                # r = self.client.get("/", headers=self.headers, verify=False)
                random_file = random.choice(self.files)
                data = {
            "images_list": [{
                "id": str(uuid.uuid1()),
                "filestream": file_to_64(random_file),
                "file_type": "png",
            }]
                        }
                # data = {
                #     "filestream": file_to_64(random_file),
                #     "file_type": "pdf",
                #     "mode": "MODE.RECOGNITION",
                #     "overwrite":  ["USE_LAYOUT=True", "OCR.IMAGE=False", "OCR.TABLE=True", "OCR.TEXT=True", "LANGUAGE=eng+chi"],
                #     "clswrite": []
                # }
                r = self.client.post("http://192.168.25.10:32586/image_ocr", data=json.dumps(data), headers=self.headers)
                print(r.status_code)
                assert r.status_code == 200

class WebsiteUser(HttpUser):
        tasks = [Testlocust]
        min_wait = 1500
        max_wait = 5000
