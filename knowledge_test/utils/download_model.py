from huggingface_hub import snapshot_download
import os

def download_bge_small_zh():
    model_id = "BAAI/bge-small-zh"
    local_dir = r"C:\Users\chenjialing\model\bge-small-zh"

    print(f"📥 开始下载模型：{model_id}")
    print(f"📂 保存路径：{local_dir}")

    # 强制使用镜像
    os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

    try:
        snapshot_download(
            repo_id=model_id,
            local_dir=local_dir,
            local_dir_use_symlinks=False
        )
        print("✅ 下载完成！")
    except Exception as e:
        print(f"❌ 下载失败：{e}")

if __name__ == "__main__":
    download_bge_small_zh()
