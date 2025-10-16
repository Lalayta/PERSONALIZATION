"""
ConnectionResetError 诊断脚本
分析连接被重置的原因
"""
import requests
import json
from datetime import datetime
import sys
import io
import time

# 设置输出编码为 UTF-8
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

print("=" * 80)
print("ConnectionResetError 诊断工具")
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

# 测试 1：禁用连接池，每次创建新连接
print("\n【测试 1/6】禁用连接池（每次新建连接）")
print("-" * 80)
session = requests.Session()
session.mount('http://', requests.adapters.HTTPAdapter(pool_connections=1, pool_maxsize=1))

payload = {
    "model": "gpt-4.1",
    "max_tokens": 100,
    "messages": [{"role": "user", "content": "hi"}],
    "session": "test-001"
}

try:
    print(f"请求 URL: {URL}")
    print(f"请求体: {json.dumps(payload, ensure_ascii=False)}")
    response = session.post(URL, headers=HEADERS, json=payload, timeout=30)
    print(f"✓ 成功！状态码: {response.status_code}")
    print(f"响应前200字符: {response.text[:200]}")
except ConnectionResetError as e:
    print(f"✗ ConnectionResetError: {e}")
except requests.exceptions.ConnectionError as e:
    print(f"✗ ConnectionError: {e}")
except Exception as e:
    print(f"✗ 其他错误: {type(e).__name__}: {e}")

# 测试 2：禁用 Keep-Alive
print("\n【测试 2/6】禁用 Keep-Alive")
print("-" * 80)
headers_no_keepalive = HEADERS.copy()
headers_no_keepalive['Connection'] = 'close'

try:
    print(f"额外请求头: Connection: close")
    response = requests.post(URL, headers=headers_no_keepalive, json=payload, timeout=30)
    print(f"✓ 成功！状态码: {response.status_code}")
    print(f"响应前200字符: {response.text[:200]}")
except ConnectionResetError as e:
    print(f"✗ ConnectionResetError: {e}")
except requests.exceptions.ConnectionError as e:
    print(f"✗ ConnectionError: {e}")
except Exception as e:
    print(f"✗ 其他错误: {type(e).__name__}: {e}")

# 测试 3：增加超时时间
print("\n【测试 3/6】增加超时时间（120秒）")
print("-" * 80)
try:
    print(f"超时设置: 120 秒")
    response = requests.post(URL, headers=HEADERS, json=payload, timeout=120)
    print(f"✓ 成功！状态码: {response.status_code}")
    print(f"响应前200字符: {response.text[:200]}")
except ConnectionResetError as e:
    print(f"✗ ConnectionResetError: {e}")
except requests.exceptions.Timeout:
    print(f"✗ 请求超时（120秒）")
except Exception as e:
    print(f"✗ 其他错误: {type(e).__name__}: {e}")

# 测试 4：测试极简请求（排除参数问题）
print("\n【测试 4/6】极简请求（最少参数）")
print("-" * 80)
minimal_payload = {
    "model": "gpt-4",
    "messages": [{"role": "user", "content": "hi"}]
}

try:
    print(f"请求体: {json.dumps(minimal_payload, ensure_ascii=False)}")
    response = requests.post(URL, headers=HEADERS, json=minimal_payload, timeout=30)
    print(f"✓ 成功！状态码: {response.status_code}")
    print(f"响应前200字符: {response.text[:200]}")
except ConnectionResetError as e:
    print(f"✗ ConnectionResetError: {e}")
except Exception as e:
    print(f"✗ 其他错误: {type(e).__name__}: {e}")

# 测试 5：测试认证头（逐个去掉，看哪个导致问题）
print("\n【测试 5/6】测试不同的认证头组合")
print("-" * 80)

header_tests = [
    ("完整请求头", HEADERS),
    ("去掉 User-Flag", {k: v for k, v in HEADERS.items() if k != "User-Flag"}),
    ("去掉 Service-Type", {k: v for k, v in HEADERS.items() if k != "Service-Type"}),
    ("只保留必需头", {
        "Content-Type": "application/json",
        "Open-ID": HEADERS["Open-ID"],
        "Developer-Secret": HEADERS["Developer-Secret"]
    })
]

for name, test_headers in header_tests:
    print(f"\n  测试: {name}")
    print(f"  请求头: {json.dumps(test_headers, ensure_ascii=False)}")
    try:
        response = requests.post(URL, headers=test_headers, json=minimal_payload, timeout=20)
        print(f"  ✓ 成功！状态码: {response.status_code}")
    except ConnectionResetError as e:
        print(f"  ✗ ConnectionResetError")
    except Exception as e:
        print(f"  ✗ {type(e).__name__}")
    time.sleep(1)  # 避免请求过快

# 测试 6：测试是否能建立基础连接
print("\n【测试 6/6】测试基础 TCP 连接")
print("-" * 80)
try:
    import socket
    from urllib.parse import urlparse

    parsed = urlparse(URL)
    host = parsed.hostname
    port = parsed.port or 80

    print(f"尝试连接: {host}:{port}")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(10)

    # 尝试连接
    sock.connect((host, port))
    print(f"✓ TCP 连接建立成功")

    # 发送简单的 HTTP 请求
    http_request = f"GET / HTTP/1.1\r\nHost: {host}\r\n\r\n"
    sock.send(http_request.encode())

    # 尝试接收响应
    response = sock.recv(1024)
    print(f"✓ 收到响应: {len(response)} 字节")
    print(f"响应前100字符: {response[:100]}")

    sock.close()

except socket.gaierror as e:
    print(f"✗ DNS 解析失败: {e}")
except socket.timeout:
    print(f"✗ 连接超时")
except ConnectionResetError as e:
    print(f"✗ 连接被重置: {e}")
except Exception as e:
    print(f"✗ 错误: {type(e).__name__}: {e}")

# 总结
print("\n" + "=" * 80)
print("【诊断分析】")
print("=" * 80)
print("""
ConnectionResetError 通常由以下原因造成：

1. 如果测试 1-5 都失败：
   → 服务器主动拒绝连接（认证失败、权限不足）
   → 检查 Open-ID 和 Developer-Secret 是否有效
   → 检查 Service-Code 是否正确

2. 如果测试 6 失败：
   → DNS 解析问题或网络不可达
   → 需要 VPN 或内网访问

3. 如果测试 2 成功，其他失败：
   → Keep-Alive 配置问题
   → 建议在代码中添加 Connection: close 头

4. 如果所有测试都失败：
   → 服务器可能正在维护
   → 网络环境不稳定
   → 联系 API 提供方确认服务状态

5. 如果有些成功，有些失败：
   → 某些参数组合有问题
   → 注意成功和失败的差异

特别注意：
- 如果之前是 DNS 错误，现在是 ConnectionReset，说明：
  1. DNS 问题已解决（可能连上 VPN 了）
  2. 现在是新的问题：服务器拒绝连接或认证失败
""")

print("\n请将测试结果发送给 API 提供方，帮助定位问题。")
