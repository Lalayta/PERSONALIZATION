import requests

url = "https://aipublic.vemic.com/file/upload"

payload = {'bizType': '6'}
files=[
  ('file',('【创新线3月】买家背调.pdf',open('/D:/Users/zhuli1001/pyprojects/knowledgetesting/knowledgeGen/input/II/test_upload_pdf/需求文档/【创新线3月】买家背调.pdf','rb'),'application/pdf'))
]
headers = {
  'accept': '*/*',
  'accept-language': 'zh-CN,zh;q=0.9',
  'cache-control': 'no-cache',
  'origin': 'https://aipublic.vemic.com',
  'pragma': 'no-cache',
  'priority': 'u=1, i',
  'referer': 'https://aipublic.vemic.com/knowledge/operate?id=474',
  'sec-ch-ua': '"Google Chrome";v="137", "Chromium";v="137", "Not/A)Brand";v="24"',
  'sec-ch-ua-mobile': '?0',
  'sec-ch-ua-platform': '"Windows"',
  'sec-fetch-dest': 'empty',
  'sec-fetch-mode': 'cors',
  'sec-fetch-site': 'same-origin',
  'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36',
  'x-requested-with': 'XMLHttpRequest',
  'Cookie': 'f_x=5dfcd0ba59a348d49374441ffb07abbb; pid=TkyLjE2OC4xNi42N3wyMDI1MDYxMTE2NDM1MjE1N3wxNTczOTYM; pid2=t; ud=Y2FpeGlhb2Zlbmc6MDAwMC82MTIzLzYxMTg=; ouid=NTA6NDAxMDhiNDc4Y2JkNjAzZTFhZjdjZGIyNGQ1MjgzZjk=; __pd=1itf2i0ohba5; __adroll_fpc=086fc33a54d8562e541b1a4663f77bc6-1749637350453; fvl_id=AE381BD57C5F1DBA18ECF285929AA0B57A9A85A4776228C407CFBC421447E1BD; sensorsdata2015jssdkcross=%7B%22distinct_id%22%3A%22-1_%22%2C%22first_id%22%3A%22Sales_80063992%22%2C%22props%22%3A%7B%22%24latest_traffic_source_type%22%3A%22%E7%9B%B4%E6%8E%A5%E6%B5%81%E9%87%8F%22%2C%22%24latest_search_keyword%22%3A%22%E6%9C%AA%E5%8F%96%E5%88%B0%E5%80%BC_%E7%9B%B4%E6%8E%A5%E6%89%93%E5%BC%80%22%2C%22%24latest_referrer%22%3A%22%22%7D%2C%22%24device_id%22%3A%221975e29041e3eb-053000a9342fd58-26011e51-3686400-1975e29041f1766%22%7D; SESSION_ID=75c493b4-962f-4d4c-8474-48687952a98f; f_x=7e60cc74c89c41018f31eb107a66752b; Cookie_1=value'
}

response = requests.request("POST", url, headers=headers, data=payload, files=files)

print(response.text)
