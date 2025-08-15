import logging
from typing import Dict, Any
from pathlib import Path
from scripts.aipublic_interface.file_query_client import FileQueryClient
from scripts.aipublic_interface.get_session import SessionManager
from scripts.utils.get_seatable_content import SeaTableClient
from scripts.utils.write_seatable_content import InputSeaTableClient

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')


def main(cfg: Dict[str, Any]):
    sm = SessionManager(env=cfg["env"])
    sid = sm.get_session_id(cfg["user_name"])
    sm.session.cookies.set("SESSION_ID", sid)

    # 初始化
    fq = FileQueryClient(
        env       = cfg["env"],
        table_name= cfg["table_name"],
        token     = cfg["token"],
        server_url= cfg.get("server_url"),
        session   = sm.session,
    )

    # 筛选符合条件的行id
    res = fq.list_files(
        doc_type = cfg.get("doc_type"),
        scenario = cfg.get("scenario"),
        tags     = cfg.get("tags"),
        page_size= 10000,   # 一次性获取所有行
    )
    matched_ids = {row["_id"] for row in res["items"]}
    logging.info(f"符合条件 {len(matched_ids)} 行")

    # SeaTable 写回，标记 1 / 0
    writer = InputSeaTableClient(cfg["token"], cfg["table_name"], server_url=cfg.get("server_url"))
    writer.ensure_columns_exist({"筛选结果": "number"})

    base_reader = SeaTableClient(api_token=cfg["token"], table_name=cfg["table_name"], server_url=cfg.get("server_url"))
    all_rows = base_reader.list_rows()

    for row in all_rows:
        flag = 1 if row["_id"] in matched_ids else 0
        writer.update_row(row["_id"], {"筛选结果": flag})

    logging.info("[完成] 已写入列 ‘筛选结果’")

    # 下载符合条件附件至本地目录
    out_dir = Path(cfg["download_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    for row in res["items"]:
        print(f"[DEBUG] row_id={row['_id']} 附件字段原值 ->", row.get("附件"))
        fq.download_from_row(row, out_dir)

    logging.info(f"[下载阶段完成] 所有符合条件附件已保存到 {out_dir}")

if __name__ == "__main__":
    config = {
        "env": "prod",
        "user_name": "gexinyi0212",
        "table_name": "知识库数据集",
        "token": "097362e6dd3218e66555c2a98f25d3a13381f7bd",
        "server_url": "https://seatable.vemic.com/",
        "doc_type": "PDF",
        "scenario": 0,
        "tags": ["8000"],
        "download_dir": r"C:\Users\gexinyi0212\Desktop\knowledgerestesting-AIM_PL_2025_07\output\知识库数据集",
    }
    main(config)

