"""
测试正确的参数格式
"""
import requests
import json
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

print("=" * 80)
print("测试参数格式对比")
print("=" * 80)

# 测试 1：使用错误的参数（max_tokens）
print("\n【测试 1】使用错误的参数名：max_tokens")
print("-" * 80)
wrong_payload = {
    "model": "gpt-4.1",
    "channel": "OpenAI",
    "max_tokens": 20,  # ❌ 错误的命名
    "temperature": 0,
    "messages": [{"role": "user", "content": "你好"}],
    "session": "test-123"
}

print(f"请求体: {json.dumps(wrong_payload, indent=2, ensure_ascii=False)}")
try:
    response = requests.post(
        URL,
        headers=HEADERS,
        json=wrong_payload,
        proxies={"http": None, "https": None},  # 禁用代理
        timeout=30
    )
    print(f"状态码: {response.status_code}")
    if response.status_code == 200:
        print(f"✓ 成功！响应: {response.text[:200]}")
    else:
        print(f"✗ 失败！响应: {response.text[:500]}")
except Exception as e:
    print(f"✗ 错误: {type(e).__name__}: {e}")

# 测试 2：使用正确的参数（maxTokens）
print("\n【测试 2】使用正确的参数名：maxTokens")
print("-" * 80)
correct_payload = {
    "model": "gpt-4.1",
    "channel": "OpenAI",
    "maxTokens": 20,  # ✓ 正确的驼峰命名
    "temperature": 0,
    "messages": [{"role": "user", "content": "你好"}],
    "session": "test-123"
}

print(f"请求体: {json.dumps(correct_payload, indent=2, ensure_ascii=False)}")
try:
    response = requests.post(
        URL,
        headers=HEADERS,
        json=correct_payload,
        proxies={"http": None, "https": None},  # 禁用代理
        timeout=30
    )
    print(f"状态码: {response.status_code}")
    if response.status_code == 200:
        print(f"✓ 成功！")
        data = response.json()
        print(f"响应数据: {json.dumps(data, indent=2, ensure_ascii=False)}")
    else:
        print(f"✗ 失败！响应: {response.text[:500]}")
except Exception as e:
    print(f"✗ 错误: {type(e).__name__}: {e}")

# 测试 3：测试 gpt-4o 模型是否存在
print("\n【测试 3】测试 gpt-4o 模型")
print("-" * 80)
gpt4o_payload = {
    "model": "gpt-4o",  # 测试这个模型
    "channel": "OpenAI",
    "maxTokens": 20,
    "temperature": 0,
    "messages": [{"role": "user", "content": "你好"}],
    "session": "test-123"
}

print(f"请求体: {json.dumps(gpt4o_payload, indent=2, ensure_ascii=False)}")
try:
    response = requests.post(
        URL,
        headers=HEADERS,
        json=gpt4o_payload,
        proxies={"http": None, "https": None},
        timeout=30
    )
    print(f"状态码: {response.status_code}")
    if response.status_code == 200:
        print(f"✓ gpt-4o 模型存在且可用！")
        print(f"响应: {response.text[:200]}")
    else:
        print(f"✗ gpt-4o 模型可能不存在")
        print(f"响应: {response.text[:500]}")
except Exception as e:
    print(f"✗ 错误: {type(e).__name__}: {e}")

print("\n" + "=" * 80)
print("【结论】")
print("=" * 80)
print("""
如果测试 1 失败而测试 2 成功，说明：
  → 参数命名必须使用 maxTokens（驼峰），而不是 max_tokens（下划线）

如果测试 3 失败，说明：
  → gpt-4o 模型不存在或不可用，应该使用 gpt-4.1
""")
