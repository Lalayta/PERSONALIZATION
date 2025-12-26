import os
import sys
import json
import requests
import pandas as pd
from urllib3.exceptions import InsecureRequestWarning
from dotenv import load_dotenv

# ========== 1. 初始化环境 ==========
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from knowledge_test.utils.logger import Logger
from knowledge_test.interfaces.get_session import SessionManager
from .get_knowledge_list import KnowledgeListBaseClient
from .get_cut_knowledge_detail import KnowledgeListDetailBaseClient

logger = Logger.get_logger("KnowledgeSliceCollector")
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)


# ========== 2. 主类定义 ==========
class KnowledgeSliceCollector:
    """
    获取指定知识库中所有知识的切片信息并导出为表格
    表头：kbID, klID, klName, sliceID, sliceContent
    """

    def __init__(self, env="prod", user_name="chenjialing"):
        self.env = env
        self.user_name = user_name
        self.session_manager = SessionManager(env=env)
        self.session = None
        self.kl_client = None
        self.detail_client = None

    # ---------------- 登录并初始化客户端 ----------------
    def init_session(self):
        session_id = self.session_manager.get_session_id(self.user_name)
        if not session_id:
            logger.error("获取 SESSION_ID 失败，无法继续")
            raise RuntimeError("Session 初始化失败")

        self.session_manager.session.cookies.set("SESSION_ID", session_id)
        self.session = self.session_manager.session

        self.kl_client = KnowledgeListBaseClient(env=self.env, session=self.session)
        self.detail_client = KnowledgeListDetailBaseClient(env=self.env, session=self.session)

        logger.info(f"环境 {self.env} 登录成功，用户：{self.user_name}")

    # ---------------- 获取知识列表 ----------------
    def get_knowledge_items(self, kb_id, page_no=1, page_size=100):
        """获取知识库中所有知识（单页）"""
        result = self.kl_client.get_knowledge_list(KB_ID=kb_id, page_no=page_no, page_size=page_size)
        return KnowledgeListBaseClient.get_completed_items(result)

    # ---------------- 获取知识切片 ----------------
    def get_slice_items(self, kl_id, page_no=1, page_size=100):
        """获取某个知识下的所有切片（单页）"""
        result = self.detail_client.get_slice_list(knowledge_id=kl_id, page_no=page_no, page_size=page_size)
        return KnowledgeListDetailBaseClient.get_completed_items(result)

    # ---------------- 主流程：获取所有切片并导出 ----------------
    def collect_slices(self, kb_id, output_csv=True, preview_rows=10):
        """
        获取指定知识库中所有知识的切片信息，并输出为表格（默认仅打印前10行）
        """
        if not self.session:
            self.init_session()

        logger.info(f"开始获取知识库 {kb_id} 的知识与切片数据...")

        knowledge_items = self.get_knowledge_items(kb_id)
        all_data = []

        for idx, kl in enumerate(knowledge_items, start=1):
            kl_id = kl["id"]
            kl_name = kl["name"]

            logger.info(f"[{idx}/{len(knowledge_items)}] 知识ID={kl_id}（{kl_name}） -> 获取切片中...")
            slices = self.get_slice_items(kl_id)

            for s in slices:
                all_data.append({
                    "kbID": kb_id,
                    "klID": kl_id,
                    "klName": kl_name,
                    "sliceID": s["content_id"],
                    "sliceContent": s["content"]
                })

        df = pd.DataFrame(all_data)
        if df.empty:
            logger.warning("未获取到任何切片数据。")
            return df

        logger.info(f"共获取到 {len(df)} 条切片记录。")

        if output_csv:
            output_path = f"knowledge_{kb_id}_slices.csv"
            df.to_csv(output_path, index=False, encoding="utf-8-sig")
            logger.info(f"结果已保存至文件：{output_path}")

        # ✅ 只打印前 preview_rows 行
        print(f"\n===== 前 {preview_rows} 行结果预览 =====")
        print(df.head(preview_rows).to_string(index=False))

        return df


# ========== 3. 使用示例 ==========
if __name__ == "__main__":
    KB_ID = 62304
    ENV = "prod"
    USER_NAME = "chenjialing"

    collector = KnowledgeSliceCollector(env=ENV, user_name=USER_NAME)
    df = collector.collect_slices(kb_id=KB_ID, output_csv=True, preview_rows=10)
