import os
import sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from knowledge_test.interfaces.get_session import SessionManager
from knowledge_test.interfaces.file_association_client import FileAssociationClient
from knowledge_test.utils.logger import Logger

logger = Logger.get_logger("test_association")


def main(cfg):

    sm = SessionManager(env=cfg["env"])
    sid = sm.get_session_id(cfg["user_name"])
    sm.session.cookies.set("SESSION_ID", sid)

    fac = FileAssociationClient(
        kb_table = cfg["kb_table"],
        qa_table = cfg["qa_table"],
        kb_token = cfg["kb_token"],
        qa_token = cfg["qa_token"],
        kb_server= cfg.get("kb_server"),
        qa_server= cfg.get("qa_server"),
        kb_id    = cfg["kb_id"],
        prompt   = cfg["prompt"],
        system_prompt = cfg["system_prompt"],
        qa_path_col = cfg["qa_path_col"],
        qa_question_col = cfg["qa_question_col"],
        link_col = cfg["link_col"],
        session  = sm.session,
    )

    kb_row_id = fac.upload_if_needed(cfg["file_path"])
    qs = fac.link_and_return_questions(kb_row_id)
    if qs:
        print("\n命中的 QA 问题:")
        for q in qs:
            print(" -", q)
    else:
        print("[提示] 未找到对应问题，可后续补生成。")


if __name__ == "__main__":
    config = {
        "env": "prod",
        "user_name": "gexinyi0212",

        "kb_table": "知识库数据集",
        "qa_table": "大数据量表格",
        "kb_token": "097362e6dd3218e66555c2a98f25d3a13381f7bd",
        "qa_token": "14ae3c82ec669afd66ab20d343bf2a6ad7815441",
        "kb_server": "https://seatable.vemic.com",
        "qa_server": "https://seatable.vemic.com",

        # 回答
        "kb_id": 61074,
        "prompt": "请根据知识库回答用户问题 /no_think",
        "system_prompt": "你是质量监督员，返回 JSON 形式准确率判断 /no_think",

        # QA 表列定义
        "qa_question_col": "问题",
        "qa_path_col": "文件路径",
        "link_col": "关联索引号",

        # 本地文件
        # "file_path": r"output/表格/多主题表格数据_20250626_150007.xlsx",
        # "file_path": r"C:\Users\gexinyi0212\Desktop\knowledgerestesting\knowledgerestesting-master\output\焦点服务号\6000\6000.xlsx",
        "file_path": r"C:\Users\gexinyi0212\Desktop\knowledgerestesting\knowledgerestesting-master\output\url\PDF\url_test.pdf",

        "prompt": """
        请按照下面的步骤顺序，一步一步来给出的答案
        1. 信息抽取：这一步要求从用户问题中抽取出实体和意图信息
        2. 知识ID内容选择：在这一步，需要从提供的参考知识信息中找到能够回答用户问题的一个或者多个知识片段。
        3. 实体概念确认：这一步需要确认步骤1抽取的实体信息是否出现在步骤2选择的知识ID内容中，如果字面值不一样，则代表实体信息不一致，不要根据参考知识信息来判断问题实体与知识ID实体是否一致，返回'是'或者'否', 并给出原因
        4. 答案总结生成：如果步骤3中实体概念不一致，告诉用户你无法回答他的问题；如果步骤3实体概念一致，则需要根据步骤2选择的知识ID内容，结合步骤1抽取的实体和意图信息，生成最终的答案，如果步骤2中选择了多个与用户问题相关知识ID内容，请综合多个知识ID内容来回答用户的问题
        步骤1-3是你的思考过程，不需要输出到回答中,你只需要输出步骤4中答案总结后面的内容
        参考知识信息如下：{knowledge_str}
        用户问题: {query}
        你的回答:/no_think""",
        "system_prompt": "你是质量监督员，返回 JSON 形式准确率判断 /no_think",


        "auto_gen_qa": True,         # 新文档时是否自动生成 QA
        # "qa_count": 6,               # 生成几条 Q&A
    }
    Path(config["file_path"]).parent.mkdir(parents=True, exist_ok=True)
    main(config)