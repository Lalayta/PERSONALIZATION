import requests
import json

url = "http://fosp-gateway.vemic.com/aim_knowledge_server/task_result/f20be36e"

payload = {}
headers = {
  'Content-Type': 'application/json',
  'Open-ID': 'jHnWgXo1Q3QvtMaequ',
  'Developer-Secret': 'i2osUJvk',
  'Service-Code': 'aim_knowledge_server'
}

response = requests.request("GET", url, headers=headers, data=payload)

print(response.text)
