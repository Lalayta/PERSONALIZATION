import os
import re
import json
import logging
import requests
import pandas as pd
from datetime import datetime
from knowledge_test.utils.get_aigc_api import AIGCClient
logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

"""
【脚本作用】
-------------------------------------------------
本脚本用于对知识库生成的回答进行【自动化准确性验证】。

核心思想：
- 使用一个“判题模型”（AIGC）来充当严格的评审员
- 将【用户问题 + 标准答案 + 生成答案】输入给模型
- 要求模型仅输出：
    - 1：生成答案满足标准答案要求
    - 0：生成答案不满足标准答案要求
- 将验证结果直接写回原始测试文件

【主要功能】
-------------------------------------------------
1. 支持输入路径为：
   - 单个 CSV / Excel 文件
   - 一个文件夹（仅遍历当前层，不递归子目录）
2. 自动识别 question / query 列作为问题列
3. 支持一个问题对应【多个标准答案列】
4. 只要生成答案命中任意一个标准答案，即判定通过
5. 验证结果写入新列：verify_result（1 / 0）

【典型使用场景】
-------------------------------------------------
- RAG / 大模型生成结果自动验收
- 批量 QA 回归测试
- 人工评测前的自动初筛
- Prompt / 模型版本对比评估

【注意事项】
-------------------------------------------------
- 本脚本会【覆盖写回原文件】，运行前请备份数据
- 判分结果依赖大模型输出，适合“近似正确性”评估
"""

def verify_generated_answers_local(input_path, output_columns):
    """
    验证本地文件或文件夹中的表格文件：
    对比 standard_answer 与 生成答案 判断生成内容准确性
    """

    # === ❌ 删除：不再需要输出文件夹 ===

    # ✅ 判断是单个文件或文件夹（且不遍历子文件夹）
    if os.path.isfile(input_path):
        files = [input_path]
    elif os.path.isdir(input_path):
        files = [
            os.path.join(input_path, f)
            for f in os.listdir(input_path)
            if os.path.isfile(os.path.join(input_path, f))
            and f.lower().endswith((".csv", ".xlsx", ".xls"))
        ]
    else:
        raise ValueError("输入路径必须是文件或文件夹！")

    logging.info(f"检测到 {len(files)} 个文件（不含子文件夹）")

    # 定义调用模型接口的函数
    def verify_segment(query: str, generated: str, reference: str) -> dict:

        system_prompt = """
        你是一个严格且不可妥协的生成答案检查助手。
        禁止输出任何思考过程、解释、示例、分析或额外信息（禁止输出 <think> 或类似内容）。

        你的任务：根据提供的“用户问题、标准答案、生成内容”，判断生成内容是否满足标准答案的正确性要求。

        验证标准（全部满足才输出 1，否则输出 0）：
        1. 生成内容必须包含标准答案中的核心关键点（含义一致即可，不要求逐字匹配）。
        2. 生成内容中出现的关键内容必须与标准答案含义相似，不得歪曲或遗漏重要事实。
        3. 生成内容不得包含事实性错误，不得添加与标准答案矛盾的信息。
        4. 生成的内容必须回答了用户问题

        输出格式（严格）：
        只能输出一个字符：“1” 或 “0”，不得添加任何其他内容、空格或换行。

        """

        user_prompt = f"""
        请严格按照下面格式和规则判断（只输出1或0）：

        【用户问题】
        {query}

        【标准答案】
        {reference}

        【生成内容】
        {generated}

        
        仅返回单个字符：1（通过） 或 0（不通过）。不要解释或添加其他任何字符。
        """
        client = AIGCClient()

        def parse_binary(content: str):
            """稳健解析：去除 <think> 标签，优先匹配单独一行的 '1' 或 '0'"""
            if not content:
                return None
            txt = content.strip()
            txt = re.sub(r"</?think>", "", txt, flags=re.IGNORECASE).strip()

            if txt == "1" or txt == "0":
                return int(txt)

            for line in txt.splitlines():
                if line.strip() == "1":
                    return 1
                if line.strip() == "0":
                    return 0

            m = re.search(r'(?<!\d)(1|0)(?!\d)', txt)
            if m:
                return int(m.group(1))

            return None

        try:
            response = client.call_api(model_type="qianwen", system_prompt=system_prompt, user_prompt=user_prompt)
            content = ""
            if isinstance(response, dict) and "choices" in response and len(response["choices"]) > 0:
                content = response["choices"][0].get("message", {}).get("content", "")
            logging.info(f"[调试] 模型原始输出: {str(content)[:500]}")

            parsed = parse_binary(content)
            if parsed is not None:
                return parsed

            logging.info("[调试] 首轮解析失败，进行一次严格重试")
            user_prompt2 = f"只返回一个字符：1 或 0。不要解释。现在判断：\n问题：{query}\n标准答案：{reference}\n生成内容：{generated}\n只输出1或0。"
            response2 = client.call_api(model_type="qianwen", system_prompt=system_prompt, user_prompt=user_prompt2)
            content2 = ""
            if isinstance(response2, dict) and "choices" in response2 and len(response2["choices"]) > 0:
                content2 = response2["choices"][0].get("message", {}).get("content", "")
            logging.info(f"[调试] 模型重试输出: {str(content2)[:500]}")

            parsed2 = parse_binary(content2)
            if parsed2 is not None:
                return parsed2

            logging.warning(f"无法解析模型输出（两次尝试均失败）")
            return "解析失败"

        except Exception as e:
            logging.error(f"API调用异常: {e}")
            return "解析失败"

    # 遍历文件
    for file_path in files:
        
            # 读取文件
            if file_path.lower().endswith(".csv"):
                try:
                    df = pd.read_csv(file_path, encoding="utf-8")
                except UnicodeDecodeError:
                    df = pd.read_csv(file_path, encoding="gbk")
            else:
                df = pd.read_excel(file_path, engine='openpyxl')

            logging.info(f"处理文件: {file_path} (共 {len(df)} 行)")

            
            # 允许 question 或 query
            question_col = None
            if "question" in df.columns:
                question_col = "question"
            elif "query" in df.columns:
                question_col = "query"
            else:
                logging.warning(f"文件 {file_path} 缺少必要列: question/query，跳过。")
                continue

            if "生成答案" not in df.columns:
                logging.warning(f"文件 {file_path} 缺少必要列: 生成答案，跳过。")
                continue


            # 对每一行进行验证
            results = []

            # ❌ 删除 failed_rows（已不再使用）

            for idx, row in df.iterrows():

                query = str(row.get(question_col, "")).strip()
                generated = str(row.get("生成答案", "")).strip()

                cols = list(df.columns)

                # question/query 列位置
                q_idx = cols.index(question_col)

                # “生成答案”列（参考列的右边界）
                if "生成答案" not in cols:
                    logging.warning(f"文件 {file_path} 缺少必要列: 生成答案，跳过。")
                    continue

                gen_idx = cols.index("生成答案")

                # 参考答案列：位于 question/query 和 生成答案 之间
                reference_columns = cols[q_idx + 1 : gen_idx]


                references = [
                    str(row[col]).strip()
                    for col in reference_columns
                    if str(row[col]).strip()
                ]

                if not references or not generated or not query:
                    results.append(0)
                    continue

                passed = 0
                for ref in references:
                    result = verify_segment(query, generated, ref)
                    if result == 1:
                        passed = 1
                        break

                results.append(passed)

            df["verify_result"] = results

            # === 直接覆盖写回原文件 ===
            try:
                if file_path.lower().endswith(".csv"):
                    df.to_csv(file_path, index=False, encoding="utf-8-sig")
                else:
                    df.to_excel(file_path, index=False, engine='openpyxl')
                logging.info(f"✅ 已将 verify_result 写回原文件: {file_path}")
            except Exception as e:
                logging.error(f"写回原文件失败: {e}")


if __name__ == "__main__":
    input_path = r""  #输入文件夹
    output_columns = ["question", "生成答案", "verify_result"]  
    verify_generated_answers_local(input_path, output_columns)
