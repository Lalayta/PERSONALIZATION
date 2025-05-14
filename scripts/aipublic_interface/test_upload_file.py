import os
import json
import requests
from urllib3.exceptions import InsecureRequestWarning

requests.packages.urllib3.disable_warnings(InsecureRequestWarning)





import requests
import json

url = "https://ai.test.com/knowledge-base/knowledge-cut"

payload = json.dumps({
  "url": "QAeKyUoPueKF",
  "type": 1,
  "maxSliceLength": 10,
  "readMethod": 0,
  "knowledgeBaseId": 415,
  "name": "wiki_query_collections_deepseek",
  "fileType": "xlsx",
  "fileName": "wiki_query_collections_deepseek.xlsx",
  "storageForm": "knowledge"
})
headers = {
  'Content-Type': 'application/json',
  'Cookie': 'f_x=7e60cc74c89c41018f31e07a66752b; SESSION_ID=5a548634-d261-44dc-b1ee-91b2aa16df'
}

response = requests.request("POST", url, headers=headers, data=payload)

print(response.text)



# 代理配置
proxies = {
    "http": "http://111.111.111.11:24099",
    "https": "http://111.111.111.11:24099"  # 注意https也用http协议头
}

def get_ffsId(file_path) -> str:
    # upload接口
    url = "https://ai.test.com/file/upload"

    payload = {'bizType': '6'}

    headers = {
        'Cookie': 'f_x=7e60cc74c89c41018f31e07a66752b; SESSION_ID=5a548634-d261-44dc-b1ee-91b2aa16df'
    }

    # 确保文件存在
    if os.path.exists(file_path):
        # 构建上传文件的参数
        with open(file_path, 'rb') as file:
            files = {
                'file': (os.path.basename(file_path), file, 'application/pdf')
            }

            # 发送请求，添加proxies参数
            response = requests.request(
                "POST",
                url,
                headers=headers,
                data=payload,
                files=files,
                verify=False,
                proxies=proxies  # 这里加上代理
            )

            try:
                # 尝试解析json
                data = response.json()
                print("Response Data：", data)
            except ValueError as e:
                print("Json 解析失败：", e)
                data = {}
            # 将JSON字符串解析为字典
            ffs_id = data.get("data", {}).get("ffsId")
    else:
        print(f"文件 {file_path} 不存在，请检查路径！")

    return ffs_id

if __name__ == "__main__":
    file_path = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\II\智能客服\ai_chat_testing.pdf"
    get_ffsId(file_path=file_path)