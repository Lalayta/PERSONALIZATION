"""
AIGC API 503 错误诊断脚本
帮助定位问题根源
"""
import requests
import json
from datetime import datetime
import sys
import io

# 设置输出编码为 UTF-8
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

print("=" * 80)
print("AIGC API 503 错误诊断工具")
print("=" * 80)

# API 配置
URL = "http://fosp-gateway.vemic.com/aigc-direct/api/aigc-server-t2/mix/v1/chat/completion/plus"
HEADERS = {
    "Content-Type": "application/json",
    "Open-ID": "Im14F3LHQa72ool5Od",
    "Developer-Secret": "lRMpLoRP",
    "Service-Code": "aigc-direct",
    "Service-Type": "3",
    "User-Flag": "auto_test_answer_quality"
}

# 测试 1：检查基础网络连接
print("\n【测试 1/5】检查基础网络连接")
print("-" * 80)
try:
    base_url = "http://fosp-gateway.vemic.com"
    print(f"尝试连接: {base_url}")
    response = requests.get(base_url, timeout=10)
    print(f"✓ 网络连接成功")
    print(f"  状态码: {response.status_code}")
    print(f"  响应头: {dict(response.headers)}")
    if response.text:
        print(f"  响应内容前200字符: {response.text[:200]}")
except requests.exceptions.ConnectionError as e:
    print(f"✗ 连接失败: {e}")
    print(f"  可能原因: 需要 VPN 或内网访问")
except requests.exceptions.Timeout:
    print(f"✗ 连接超时")
except Exception as e:
    print(f"✗ 其他错误: {type(e).__name__}: {e}")

# 测试 2：尝试最简单的 POST 请求
print("\n【测试 2/5】测试最简单的 POST 请求（空 body）")
print("-" * 80)
try:
    print(f"请求 URL: {URL}")
    print(f"请求方法: POST")
    print(f"请求体: {{}}")
    response = requests.post(URL, headers=HEADERS, json={}, timeout=10)
    print(f"响应状态码: {response.status_code}")
    print(f"响应内容: {response.text[:500]}")
except requests.exceptions.HTTPError as e:
    print(f"✗ HTTP 错误: {e}")
    if e.response:
        print(f"  响应状态码: {e.response.status_code}")
        print(f"  响应内容: {e.response.text[:500]}")
except Exception as e:
    print(f"✗ 错误: {type(e).__name__}: {e}")

# 测试 3：测试最小化有效 payload
print("\n【测试 3/5】测试最小化有效 payload")
print("-" * 80)
minimal_payload = {
    "model": "gpt-4.1",
    "messages": [{"role": "user", "content": "hi"}]
}
try:
    print(f"请求体: {json.dumps(minimal_payload, indent=2, ensure_ascii=False)}")
    response = requests.post(URL, headers=HEADERS, json=minimal_payload, timeout=30)
    print(f"响应状态码: {response.status_code}")

    if response.status_code == 200:
        print(f"✓ 请求成功！")
        print(f"响应数据: {json.dumps(response.json(), indent=2, ensure_ascii=False)[:500]}")
    else:
        print(f"✗ 请求失败")
        print(f"响应内容: {response.text[:500]}")

except requests.exceptions.HTTPError as e:
    print(f"✗ HTTP 错误: {e}")
    if e.response:
        print(f"  响应状态码: {e.response.status_code}")
        print(f"  响应头: {dict(e.response.headers)}")
        print(f"  响应内容: {e.response.text[:500]}")
except Exception as e:
    print(f"✗ 错误: {type(e).__name__}: {e}")

# 测试 4：测试完整 payload（与原脚本相同）
print("\n【测试 4/5】测试完整 payload（与原脚本相同）")
print("-" * 80)
full_payload = {
    "model": "gpt-4.1",
    "max_tokens": 1000,
    "temperature": 0.7,
    "top_p": 1.0,
    "messages": [
        {"role": "system", "content": "你是一个聊天机器人"},
        {"role": "user", "content": "你好，请用JSON格式回答我：今天的心情如何？"}
    ],
    "session": "123e4567-e89b-12d3-a456-426614174000",
    "channel": "OpenAI",
    "stream": False
}
try:
    print(f"请求体: {json.dumps(full_payload, indent=2, ensure_ascii=False)}")
    print(f"请求头: {json.dumps(HEADERS, indent=2, ensure_ascii=False)}")
    print(f"\n发送时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    response = requests.post(URL, headers=HEADERS, json=full_payload, timeout=30)
    print(f"\n响应状态码: {response.status_code}")
    print(f"响应头: {dict(response.headers)}")

    if response.status_code == 200:
        print(f"✓ 请求成功！")
        data = response.json()
        print(f"响应数据: {json.dumps(data, indent=2, ensure_ascii=False)[:500]}")
    elif response.status_code == 503:
        print(f"✗ 收到 503 错误：服务不可用")
        print(f"响应内容: {response.text}")
    else:
        print(f"⚠ 收到状态码: {response.status_code}")
        print(f"响应内容: {response.text[:500]}")

except requests.exceptions.HTTPError as e:
    print(f"✗ HTTP 错误: {e}")
    if e.response:
        print(f"  响应状态码: {e.response.status_code}")
        print(f"  响应头: {dict(e.response.headers)}")
        print(f"  响应内容完整: {e.response.text}")
except requests.exceptions.Timeout:
    print(f"✗ 请求超时（30秒）")
except Exception as e:
    print(f"✗ 错误: {type(e).__name__}: {e}")

# 测试 5：测试不同的参数组合
print("\n【测试 5/5】测试不同参数组合（排除问题参数）")
print("-" * 80)

test_cases = [
    {
        "name": "去掉 channel 参数",
        "payload": {
            "model": "gpt-4.1",
            "max_tokens": 100,
            "messages": [{"role": "user", "content": "hi"}],
            "session": "test-123"
        }
    },
    {
        "name": "去掉 session 参数",
        "payload": {
            "model": "gpt-4.1",
            "max_tokens": 100,
            "messages": [{"role": "user", "content": "hi"}],
            "channel": "OpenAI"
        }
    },
    {
        "name": "改用 gpt-4 模型",
        "payload": {
            "model": "gpt-4",
            "max_tokens": 100,
            "messages": [{"role": "user", "content": "hi"}],
            "session": "test-123",
            "channel": "OpenAI"
        }
    },
    {
        "name": "改用 gpt-3.5-turbo 模型",
        "payload": {
            "model": "gpt-3.5-turbo",
            "max_tokens": 100,
            "messages": [{"role": "user", "content": "hi"}],
            "session": "test-123",
            "channel": "OpenAI"
        }
    }
]

for i, test_case in enumerate(test_cases, 1):
    print(f"\n  测试 5.{i}: {test_case['name']}")
    print(f"  请求体: {json.dumps(test_case['payload'], ensure_ascii=False)}")

    try:
        response = requests.post(URL, headers=HEADERS, json=test_case['payload'], timeout=20)
        if response.status_code == 200:
            print(f"  ✓ 成功！状态码: {response.status_code}")
        else:
            print(f"  ✗ 失败，状态码: {response.status_code}")
            print(f"  响应: {response.text[:200]}")
    except Exception as e:
        print(f"  ✗ 错误: {type(e).__name__}")

# 总结
print("\n" + "=" * 80)
print("【诊断总结与建议】")
print("=" * 80)
print("""
根据上述测试结果，可能的原因：

1. 如果测试 1 失败：
   → 网络连接问题，需要 VPN 或内网访问

2. 如果测试 1 成功，但测试 2-5 都返回 503：
   → API 服务本身不可用（维护中、宕机、负载过高）
   → 认证信息无效（Open-ID 或 Developer-Secret 错误）
   → Service-Code 配置错误

3. 如果某些测试成功，某些失败：
   → 特定参数有问题（如 channel、model 参数值不支持）
   → 请求体格式问题

4. 如果所有测试都超时：
   → 防火墙拦截
   → 网络不稳定

建议行动：
- 联系 API 提供方确认服务状态
- 确认 Open-ID: Im14F3LHQa72ool5Od 是否有效
- 确认可用的模型列表和参数
- 检查是否需要白名单或 IP 限制
""")
