import os
import sys
import json
import logging
from typing import List, Optional, Dict, Any
from pathlib import Path
import ast
import requests
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter
from urllib3.exceptions import InsecureRequestWarning
import pandas as pd

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
if root_dir not in sys.path:
    sys.path.append(root_dir)

from scripts.utils.get_seatable_content import SeaTableClient 

requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

CONFIG_PATH_DEFAULT = os.path.join(root_dir, "config", "aipublic_config.json")

logger = logging.getLogger(__name__)


class FileQueryClient:
    def __init__(self,
                 env: str = "prod",
                 table_name: str = None,
                 token: str = None,
                 server_url: str = None,
                 config_path: Optional[str] = None,
                 session: Optional[requests.Session] = None):
        # Config
        cfg_path = config_path or CONFIG_PATH_DEFAULT
        env_cfg = self._load_config(cfg_path).get(env, {})

        self.table_name = table_name or env_cfg.get("seatable_table_name")
        self.token = token or env_cfg.get("seatable_token")
        self.server_url = server_url or env_cfg.get("seatable_server_url", "https://seatable.vemic.com/")
        if not (self.table_name and self.token):
            raise ValueError("缺少 table_name 或 seatable_token")

        self.session = session or requests.Session()

        self.session.headers.update(env_cfg.get("headers", {}))
        self.session.proxies.update(env_cfg.get("proxies", {}))
        self._enhance_session(self.session)
        self.session.trust_env = False   # 忽略 HTTP(S)_PROXY / ALL_PROXY 环境变量
        self.session.proxies.clear()     # 清掉 Session 里所有的代理

        self.st_client = SeaTableClient(api_token=self.token,
                                        table_name=self.table_name,
                                        server_url=self.server_url)

    def list_files(self,
                   doc_type: Optional[str] = None,
                   scenario: Optional[str] = None,
                   tags: Optional[List[str]] = None,
                   page_num: int = 1,
                   page_size: int = 20) -> Dict[str, Any]:
        rows = self.st_client.list_rows()
        logger.info(f"从 SeaTable 取回 {len(rows)} 行")

        df = pd.DataFrame(rows)
        if doc_type and "文档类型" in df.columns:
            df = df[df["文档类型"] == doc_type]
        if scenario and "使用场景" in df.columns:
            df = df[df["使用场景"] == scenario]
        if tags and "标签" in df.columns:
            tag_set = set(tags)
            df = df[df["标签"].apply(lambda v: bool(tag_set & set(str(v).split(","))))]
        logger.info(f"筛选后剩余 {len(df)} 行")

        total = len(df)
        start = (page_num - 1) * page_size
        end = start + page_size
        page_items = df.iloc[start:end].to_dict(orient="records")
        return {"total": int(total), "items": page_items}

    def get_file(self, row_id: str) -> Dict[str, Any]:
        for row in self.st_client.list_rows():
            if row.get("_id") == row_id:
                return row
        return {}

    def download_from_row(self, row: Dict[str, Any], save_dir: Path) -> Optional[Path]:
        attach = self._first_attachment(row.get("附件"))
        if not attach:
            return None

        url = attach.get("url") or attach.get("download_url") or attach.get("path")
        filename = attach.get("name") or f"{row.get('_id')}.bin"
        if not url:
            return None

        save_dir.mkdir(parents=True, exist_ok=True)
        file_path = save_dir / filename
        try:
            resp = self.session.get(url, 
                                    stream=True, 
                                    verify=False,
                                    proxies={},
                                    cookies=self.session.cookies)
            resp.raise_for_status()
            with open(file_path, "wb") as fp:
                for chunk in resp.iter_content(chunk_size=8192):
                    fp.write(chunk)
            logging.info(f"[下载完成] {file_path}")
            return file_path
        except Exception as e:
            logging.error(f"[下载失败] {e}")
            return None

    @staticmethod
    def _first_attachment(cell):
        if isinstance(cell, list):
            return cell[0]
        if isinstance(cell, str):
            try:
                # JSON
                data = json.loads(cell)
            except json.JSONDecodeError:
                try:
                    # 解析单引号 dict
                    data = ast.literal_eval(cell)
                except Exception:
                    return None
            return data[0] if isinstance(data, list) else data
        return None

    @staticmethod
    def _enhance_session(sess: requests.Session):
        sess.verify = False
        retry = Retry(total=3, backoff_factor=1,
                      status_forcelist=[429, 500, 502, 503, 504],
                      allowed_methods=["GET", "POST"])
        adapter = HTTPAdapter(max_retries=retry)
        sess.mount("http://", adapter)
        sess.mount("https://", adapter)

    @staticmethod
    def _load_config(path: str) -> Dict[str, Any]:
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return {}
