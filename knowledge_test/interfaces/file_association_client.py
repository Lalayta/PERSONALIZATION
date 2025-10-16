import json
import logging
import mimetypes
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from seatable_api import Base

from knowledge_test.utils.get_aigc_api import AIGCClient
from knowledge_test.utils.get_seatable_content import SeaTableClient
from knowledge_test.utils.write_seatable_content import InputSeaTableClient
from knowledge_test.interfaces.knowledge_chat_client import KnowledgeChatClient
from knowledge_test.utils.get_results_response import ResponseParser
from knowledge_test.data_processs.generator_wiki_collections import generate_wiki_collections_by_model
from knowledge_test.data_processs.generator_table_QA_mul import generate_table_data_QA_by_model,output_table_data_QA_to_seatable



logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


class FileAssociationClient:
    """上传文件到知识库并批量关联/评估 QA 表"""

    def __init__(self,
                 kb_table: str,
                 qa_table: str,
                 kb_token: str,
                 qa_token: str,
                 kb_server: str = "https://seatable.vemic.com",
                 qa_server: str = "https://seatable.vemic.com",
                 kb_id: int = None,
                 session=None,
                 auto_gen_qa: bool = True,
                 # qa_count: int = 2,
                 prompt: str = "请基于知识库回答用户问题 /no_think",
                 system_prompt: str = "你是质量监督员…",
                 qa_path_col: str = "文件路径",
                 qa_question_col: str = "问题",
                 link_col: str = "关联索引号"):

        # -------- 基础属性 --------
        self.kb_id = kb_id
        self.prompt = prompt
        self.system_prompt = system_prompt
        self.session = session  # 可为 None
        self.qa_path_col = qa_path_col
        self.qa_question_col = qa_question_col
        self.link_col = link_col
        self.auto_gen_qa = auto_gen_qa
        # self.qa_count    = qa_count
        self.qa_token = qa_token
        self.kb_token = kb_token

        # -------- KB Base --------
        self.kb_base = Base(kb_token, kb_server)
        self.kb_base.auth()
        self.kb_table = kb_table
        self.kb_cli = SeaTableClient(kb_token, kb_table, kb_server)

        # -------- QA Base --------
        self.qa_base = Base(qa_token, qa_server)
        self.qa_base.auth()
        self.qa_table = qa_table
        self.qa_cli = SeaTableClient(qa_token, qa_table, qa_server)
        self.writer = InputSeaTableClient(qa_token, qa_table, server_url=qa_server)
        

    @staticmethod
    def _stem_from_attach(cell: Any) -> str:
        """从附件列或路径字符串中提取文件名 stem"""
        if not cell:
            return ""
        try:
            if isinstance(cell, list):
                record = cell[0]
            elif isinstance(cell, str):
                record = json.loads(cell)[0] if cell.strip().startswith("[") else json.loads(cell)
            else:
                record = cell
            return Path(record.get("name", "")).stem
        except Exception:
            return Path(str(cell)).stem

    def _file_exists(self, stem: str) -> Optional[str]:
        for r in self.kb_base.list_rows(self.kb_table):
            if self._stem_from_attach(r.get("附件")) == stem:
                return r["_id"]
        return None

    def _upload_file(self, path: Path) -> Dict[str, str]:
        return self.kb_base.upload_local_file(str(path), file_type="file")

    def _append_row(self, path: Path, info: Dict[str, str]) -> str:
        EXT2TYPE = {".pdf":"PDF",".doc": "Word",".docx": "Word",".xls":"Excel",".xlsx":"Excel",
                    ".ppt":"PPT",".pptx":"PPT",".csv":"Excel",".txt":"Text",".md":"Text",
                    ".png":"Image",".jpg":"Image",".jpeg":"Image"}
        doc_type = EXT2TYPE.get(path.suffix.lower(), "Document")

        attachment = [{
            "name": path.name,
            "url":  info["url"],
            "size": path.stat().st_size,
            "type": mimetypes.guess_type(path.name)[0] or "application/octet-stream",
        }]

        row_data = {
            "索引号":  f"DOC-{len(self.kb_base.list_rows(self.kb_table))+1:04d}",
            "文档类型": doc_type,
            "附件": attachment,
            "文件名称": path.name,
            "文件大小": f"{path.stat().st_size/1024:.2f} KB",
            "上传时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "状态": "已上传",
            "使用场景": ["知识库"],
            "文档来源": "上传",
            "标签": path.stem,
        }
        return self.kb_base.append_row(self.kb_table, row_data)

    def upload_if_needed(self, file_path: str) -> str:
        p = Path(file_path)
        if not p.exists():
            raise FileNotFoundError(p)
        self.current_file_path = str(p) 
        stem = p.stem
        row_id = self._file_exists(stem)
        if row_id:
            logger.info(f"[提示] {stem} 已存在知识库表")
            return row_id
        logger.info(f"[上传] {p.name}")
        info = self._upload_file(p)
        row_id = self._append_row(p, info)
        logger.info("[成功] 上传并新增行")

        if self.auto_gen_qa:
            self._generate_qa_to_table(str(p))

        
        return row_id

    # 关联 
    def _ensure_result_cols(self):
        self.writer.ensure_columns_exist({
            self.link_col: "text",
            "生成答案": "long-text",
            "top1准确性2": "number",
            "召回内容准确性2": "number",
            "生成正确2": "number",
        })

    def _gen_answer(self, question: str) -> str:
        try:
            chat_cli = KnowledgeChatClient(env="prod", session=self.session)
            res = chat_cli.chat(query=question, 
                                prompt=self.prompt, 
                                knowledge_base_id=self.kb_id,
                                recall_count=5)
            return res.get("data", {}).get("result", "")
        except Exception as e:
            logger.error(f"生成答案失败: {e}")
            return ""

    def _judge_accuracy(self, std_answer: str, gen_answer: str) -> Dict[str, int]:
        client = AIGCClient()
        data = client.call_api(model_type="qianwen",
                               system_prompt=self.system_prompt,
                               user_prompt=self._build_judge_prompt(std_answer, gen_answer))
        result = ResponseParser.parse_response(data, model="qianwen")[0]
        return {
            "top1准确性2": 1 if result.get("search_0_match") == "是" else 0,
            "召回内容准确性2": 1 if result.get("full_recall_match") == "是" else 0,
            "生成正确2": 1 if result.get("search_0_match") == "是" and result.get("full_recall_match") == "是" else 0,
        }

    @staticmethod
    def _build_judge_prompt(std: str, gen: str) -> str:
        return (
            "【标准答案】" + std + "\n" +
            "【生成答案】" + gen + "\n" +
            "请输出 JSON: {\"search_0_match\":\"是/否\", \"full_recall_match\":\"是/否\"} /no_think"
        )

    def link_and_return_questions(self, kb_row_id: str) -> List[str]:
        qa_df = pd.DataFrame(self.qa_cli.list_rows())
        if self.qa_path_col not in qa_df.columns:
            raise ValueError(f"QA 表缺少列 {self.qa_path_col}")
        qa_df["file_stem"] = qa_df[self.qa_path_col].astype(str).apply(lambda p: Path(p).stem)

        kb_row = next((r for r in self.kb_cli.list_rows()
                   if r["_id"] == kb_row_id), None)
        if kb_row is None:
            logger.error(f"[终止] 未找到 _id={kb_row_id} 对应行，可能上传失败或被过滤")
            return []
     
        stem = self._stem_from_attach(kb_row.get("附件"))

        if self.qa_question_col not in qa_df.columns:
            raise ValueError(f"QA 表缺少列 {self.qa_question_col}")

        matched = qa_df[qa_df["file_stem"] == stem]

        if matched.empty and self.auto_gen_qa:
            logger.info("[自动生成] 当前行无 QA，开始生成…")
            added = self._generate_qa_to_table(self.current_file_path)  
            if added:
                time.sleep(2)                      
                qa_df = pd.DataFrame(self.qa_cli.list_rows(refresh=True)) 
                qa_df["file_stem"] = qa_df[self.qa_path_col].astype(str).apply(lambda p: Path(p).stem)
                matched = qa_df[qa_df["file_stem"] == stem]

        # 重新拉 QA 表，更新 matched
        qa_df = pd.DataFrame(self.qa_cli.list_rows())
        qa_df["file_stem"] = qa_df[self.qa_path_col].astype(str).apply(lambda p: Path(p).stem) 
        matched = qa_df[qa_df["file_stem"] == stem]

        if matched.empty:
            logger.info("[提示] 未找到或生成对应问题")
            return []

        self._ensure_result_cols()
        updates: List[Dict[str, Any]] = []
        questions: List[str] = []

        for _, qa_row in matched.iterrows():
            question = str(qa_row[self.qa_question_col]).strip()
            std_ans  = str(qa_row.get("标准答案", "")).strip()

            # 生成答案
            gen_ans = self._gen_answer(question)

            # 评估
            judge = self._judge_accuracy(std_ans, gen_ans)

            updates.append({
                "row_id": qa_row["_id"],
                "row": {
                    self.link_col: kb_row.get("索引号", kb_row_id),
                    "生成答案": gen_ans,
                    **judge         
                }
            })

            questions.append(question)

        if updates:
            self.writer.batch_update_rows(updates)
            logger.info(f"[批量] 已写回 {len(updates)} 行")

        return questions



    def _generate_qa_to_table(self, file_path: str):
        # raw = generate_wiki_collections_by_model(file_path)

        ext = Path(file_path).suffix.lower()

        # Excel 特殊处理 
        if ext in {".xls", ".xlsx"}:
            data = generate_table_data_QA_by_model(file_path)
            if not data:
                logger.warning("Excel QA 生成失败")
                return

            # 截取 config 指定条数
            # data = data[: self.qa_count]

            seatable_cfg = {
                "api_token": self.qa_token,
                "table_name": self.qa_table,
                "server_url": self.qa_base.server_url
            }
            output_table_data_QA_to_seatable(file_path, data, seatable_cfg)
            logger.info(f"[生成] Excel 已写入 {len(data)} 条 QA")
            return

        # PDF/Word 
        try:
            raw = generate_wiki_collections_by_model(file_path)
        except Exception as e:
            logger.warning(f"QA 生成失败: {e}")
            return


        if not raw:
            logger.warning("自动生成 QA 失败")
            return []

        rows, collected = [], 0
        for item in raw:
            for i in range(1, 99):
                q_key, a_key = f"查询问题_{i}", f"标准答案_{i}"
                if q_key not in item or a_key not in item:
                    break
                rows.append({
                    "问题": item[q_key],
                    "标准答案": item[a_key],
                    # "关键词": ",".join(item.get("关键字", [])),
                    # "内容摘要": item.get("段落内容摘要", ""),
                    "文件路径": file_path
                })
                collected += 1
                # if collected >= self.qa_count:
                #    break
            # if collected >= self.qa_count:
              #   break

        if rows:
            self.writer.ensure_columns_exist({
                "问题": "text", 
                "标准答案": "long-text",
                # "关键词": "text", 
                # "内容摘要": "text", 
                "文件路径": "text"})
            self.writer.append_rows(rows)
            logger.info(f"[生成] 已写入 {len(rows)} 条 QA")
