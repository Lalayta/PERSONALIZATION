import os
import requests
import tempfile
import logging
from pathlib import Path
from scripts.utils.get_seatable_content import SeaTableClient
from test_upload import login_session, parse_knowledge_id
from scripts.aipublic_interface.file_upload_client import FileUploadClient
from scripts.aipublic_interface.knowledge_cut_client import KnowledgeCutClient

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")

config = {
    "env": "prod",              
    "user_name": "gexinyi0212",  

    # Seatable 配置
    "server_url": "https://seatable.vemic.com",
    "table_name": "知识库数据集",  
    "token": "097362e6dd3218e66555c2a98f25d3a13381f7bd",      
    "file_column": "附件",         

    # 知识库配置
    "kb_id": 61194,
    "max_slice_len": 800,
}

def download_file(url: str, save_dir: Path, name: str) -> Path:
    """下载附件到本地"""
    r = requests.get(url, stream=True)
    r.raise_for_status()
    save_path = save_dir / name
    with open(save_path, "wb") as f:
        for chunk in r.iter_content(chunk_size=8192):
            f.write(chunk)
    return save_path


def upload_and_cut(file_path: Path, sm, uploader, cutter, cfg):
    """上传文件并切片到知识库"""
    logging.info(f"[上传] {file_path}")
    up = uploader.upload_file(str(file_path))
    if not up or not up.get("ffs_id"):
        raise RuntimeError(f"上传失败: {file_path}")
    up["name"] = file_path.stem
    up["storageForm"] = "knowledge"

    cut_resp = cutter.knowledge_cut(
        upload_result=up,
        knowledge_base_id=cfg["kb_id"],
        max_slice_length=cfg["max_slice_len"],
    )
    kid = parse_knowledge_id(cut_resp)
    logging.info(f"[切片OK] {file_path.name} -> knowledgeId={kid}")
    return kid


def main(cfg):
    client = SeaTableClient(api_token=cfg["token"], table_name=cfg["table_name"])
    rows = client.list_rows()

    sm = login_session(cfg["env"], cfg["user_name"])
    uploader = FileUploadClient(env=cfg["env"], session=sm.session)
    cutter = KnowledgeCutClient(env=cfg["env"], session=sm.session)

    results = []
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        for row in rows:
            if cfg["file_column"] in row and row[cfg["file_column"]]:
                for att in row[cfg["file_column"]]:
                    url, name = att["url"], att["name"]
                    logging.info(f"下载 {name} from {url}")
                    local_file = download_file(url, tmpdir, name)
                    try:
                        kid = upload_and_cut(local_file, sm, uploader, cutter, cfg)
                        results.append({"file": name, "knowledgeId": kid})
                    except Exception as e:
                        logging.error(f"[失败] {name}: {e}")
                        results.append({"file": name, "error": str(e)})

    logging.info(f"[完成] 共处理 {len(results)} 个文件")
    for r in results:
        logging.info(r)


if __name__ == "__main__":
    main(config)
