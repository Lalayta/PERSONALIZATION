"""
测试绕过代理直接访问
"""
import requests
import json
import sys
import io
import os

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

payload = {
    "model": "gpt-4.1",
    "max_tokens": 100,
    "messages": [{"role": "user", "content": "你好"}],
    "session": "test-123"
}

print("=" * 80)
print("测试绕过代理直接访问")
print("=" * 80)

# 方法 1：通过环境变量禁用代理
print("\n【方法 1】设置环境变量禁用代理")
print("-" * 80)
session1 = requests.Session()
session1.trust_env = False  # 不使用环境变量中的代理设置

try:
    print("发送请求（不使用代理）...")
    response = session1.post(URL, headers=HEADERS, json=payload, timeout=30)
    print(f"✓ 成功！状态码: {response.status_code}")
    print(f"响应前500字符: {response.text[:500]}")
except Exception as e:
    print(f"✗ 失败: {type(e).__name__}: {e}")

# 方法 2：显式设置代理为空
print("\n【方法 2】显式设置代理为空")
print("-" * 80)
try:
    print("发送请求（显式禁用代理）...")
    response = requests.post(
        URL,
        headers=HEADERS,
        json=payload,
        proxies={"http": None, "https": None},  # 显式禁用代理
        timeout=30
    )
    print(f"✓ 成功！状态码: {response.status_code}")
    if response.status_code == 200:
        print(f"✓✓ API 调用成功！")
        print(f"响应数据: {json.dumps(response.json(), indent=2, ensure_ascii=False)[:500]}")
    else:
        print(f"响应内容: {response.text[:500]}")
except Exception as e:
    print(f"✗ 失败: {type(e).__name__}: {e}")

# 方法 3：修改原脚本建议
print("\n" + "=" * 80)
print("【修改建议】")
print("=" * 80)
print("""
如果上述测试成功，请修改原脚本 get_aigc_api.py:

在 _generate 方法中，将第 87 行：
    response = requests.post(self.url, headers=self.headers, json=payload, timeout=60)

修改为：
    response = requests.post(
        self.url,
        headers=self.headers,
        json=payload,
        proxies={"http": None, "https": None},  # 禁用代理
        timeout=60
    )

这样就可以绕过不稳定的代理服务器。
""")
