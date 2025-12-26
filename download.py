import requests
import sys
import os
from datetime import datetime

def download_latest_files(api_url="http://localhost:8000/api/files/download/source-batch",
                          output_dir="downloads",
                          filename_prefix="all_files",
                          retries=10):
   
    # 请求数据
    payload = {
        "filters": {},
        "options": {
            "only_latest": True,
            "include_metadata": True
        }
    }
    headers = {
        "Content-Type": "application/json"
    }
     # 创建下载目录
    os.makedirs(output_dir, exist_ok=True)

    # 生成文件名（带时间戳）\\\\
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = os.path.join(output_dir, f"{filename_prefix}_{timestamp}.zip")
    for attempt in range(1, retries + 1):
        try:
            print(f"🚀 开始第 {attempt} 次下载请求: {api_url}")
            response = requests.post(api_url, json=payload, headers=headers, stream=True, timeout=60)

            # 检查状态
            if response.status_code == 200:
                total_length = response.headers.get('content-length')

                with open(output_path, 'wb') as f:
                    if total_length is None:
                        f.write(response.content)
                    else:
                        dl = 0
                        total_length = int(total_length)
                        for chunk in response.iter_content(chunk_size=8192):
                            if chunk:
                                f.write(chunk)
                                dl += len(chunk)
                                done = int(50 * dl / total_length)
                                sys.stdout.write(f"\r📦 下载进度: [{'=' * done}{' ' * (50 - done)}] {dl/1024/1024:.2f} MB")
                                sys.stdout.flush()
                print(f"\n✅ 下载完成：{output_path}")
                return output_path
            else:
                print(f"⚠️ 下载失败（状态码 {response.status_code}）：{response.text}")

        except Exception as e:
            print(f"❌ 第 {attempt} 次请求出错：{e}")

        print("⏳ 正在重试...\n")

    print("❌ 所有尝试均失败，请检查服务器或网络。")
    return None


if __name__ == "__main__":
    file_path = download_latest_files()
    if file_path:
        print(f"✅ 文件已保存到：{file_path}")
    else:
        print("❌ 下载失败。")
