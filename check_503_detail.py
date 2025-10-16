"""
检查 503 错误的详细内容
"""
import requests
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

URL = "http://fosp-gateway.vemic.com/aigc-direct/api/aigc-server-t2/mix/v1/chat/completion/plus"
HEADERS = {
    "Content-Type": "application/json",
    "Open-ID": "Im14F3LHQa72ool5Od",
    "Developer-Secret": "lRMpLoRP",
    "Service-Code": "aigc-direct",
    "Service-Type": "3",
    "User-Flag": "auto_test_answer_quality"
}

payload = {"model": "gpt-4.1", "messages": [{"role": "user", "content": "hi"}]}

print("发送请求...")
response = requests.post(URL, headers=HEADERS, json=payload, timeout=30)

print(f"状态码: {response.status_code}")
print(f"\n响应头:")
for key, value in response.headers.items():
    print(f"  {key}: {value}")

print(f"\n完整响应内容:")
print("=" * 80)
print(response.text)
print("=" * 80)

# 检查是否包含 DNS 错误
if "ERR_DNS_FAIL" in response.text:
    print("\n✗ 确认：这是 DNS 解析失败错误")
    print("问题：代理服务器无法解析域名")
elif "ERR_CONNECT_FAIL" in response.text:
    print("\n✗ 确认：这是连接失败错误")
elif "503" in str(response.status_code):
    print("\n✗ 这是 503 服务不可用错误")
