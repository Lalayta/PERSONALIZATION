import os
import sys
import re
import json
import pandas as pd
from datetime import datetime
import requests

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.get_aigc_api import AIGCClient
from knowledge_list_client import KnowledgeListClient
from get_session import SessionManager

system_prompt = """
你是一位专业的文档切片质量评估专家，任务是根据以下标准对用户提供的文本切片进行分析，并返回固定格式的JSON结果。

你将从三个维度判断切片质量，请根据每条切片的实际内容，严格做出判断：

1. **语义连贯**
   - 切片内部的句子是否通顺自然、有清晰的逻辑结构
   - 是否存在断裂、不通顺、上下句无关联等现象

2. **语义完整**
   - 切片是否构成一个完整的语义单元
   - 是否缺失必要的上下文（如前置定义、因果说明、主语缺失等）

3. **重叠度合适**
   - 切片是否存在明显冗余（内容重复、前后段重复）
   - 是否存在前文/后文过多引用或切割过碎导致语义重复或缺失

⚠️返回要求：
- 请只返回以下JSON结构（不要输出任何其他内容，如说明、标点、开场白、<think>标签），且只能用“是”或“否”回答每个维度：
- 返回示例
{
  "语义连贯": "是",         // 只能是 "是" 或 "否"
  "语义完整": "否",         // 只能是 "是" 或 "否"
  "重叠度合适": "否"        // 只能是 "是" 或 "否"

"""

def extract_slice_contents(slice_data: list) -> list:
    return [item.get("content", "") for item in slice_data]

def evaluate_slices(contents: list) -> list:
    aigc_client = AIGCClient()
    evaluated_results = []

    for idx, content in enumerate(contents, 1):
        user_prompt = f"""
                    请基于以下文本切片内容，严格判断“语义连贯”、“语义完整”、“重叠度合适”三个指标，每项只能是“是”或“否”。

                    只返回严格符合如下格式的JSON，不要有任何其他内容：

                    {{
                    "语义连贯": "是" 或 "否",
                    "语义完整": "是" 或 "否",
                    "重叠度合适": "是" 或 "否"
                    }}

                    文本切片内容：
                    \"\"\"{content}\"\"\"
                    """
        print(f"[Info] 正在评估第 {idx} 条切片...")

        response = aigc_client.call_api(
            model_type="qianwen",
            system_prompt=system_prompt,
            user_prompt=user_prompt
        )

        if not response or "choices" not in response:
            print(f"[警告] 第 {idx} 条切片评估失败，接口无有效返回")
            result = {
                "content": json.dumps(content, ensure_ascii=False),
                "语义连贯": None,
                "语义完整": None,
                "重叠度合适": None
            }
        else:
            try:
                answer_text = response['choices'][0]['message']['content']
                print(f"\n[Debug] 原始返回内容第 {idx} 条:\n{answer_text}\n")

                answer_text = answer_text.replace("“", '"').replace("”", '"').replace("：", ':')
                json_candidates = re.findall(r"\{[\s\S]*?\}", answer_text)
                result_dict = {}

                for candidate in json_candidates:
                    try:
                        result_dict = json.loads(candidate)
                        break
                    except json.JSONDecodeError:
                        continue

                if not result_dict:
                    raise ValueError("无法提取有效JSON")

            except Exception as e:
                print(f"[错误] 第 {idx} 条切片JSON解析失败: {e}")
                result_dict = {
                    "语义连贯": None,
                    "语义完整": None,
                    "重叠度合适": None
                }

            result = {
                "content": json.dumps(content, ensure_ascii=False),
                "语义连贯": result_dict.get("语义连贯"),
                "语义完整": result_dict.get("语义完整"),
                "重叠度合适": result_dict.get("重叠度合适"),
            }

        evaluated_results.append(result)

    return evaluated_results

def export_to_excel(evaluated_results: list, output_dir: str):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    now_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"slice_evaluation_{now_str}.xlsx"
    output_path = os.path.join(output_dir, filename)

    df = pd.DataFrame(evaluated_results)
    df.to_excel(output_path, index=False)

    print(f"[完成] 评估结果已保存到 {output_path}")

if __name__ == "__main__":
    env = "prod"
    user_name = "liuguolian"
    knowledge_base_id = 43005

    session = requests.Session()
    session_manager = SessionManager(env=env)
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
        print("[错误] 无法获取 SESSION_ID，终止测试")
        exit(1)

    session.headers["Cookie"] = f"SESSION_ID={session_id}"
    client = KnowledgeListClient(env=env, session=session)

    result = client.list_knowledge(knowledge_base_id=knowledge_base_id)
    slice_data = result.get("data", {}).get("items", [])
    contents = extract_slice_contents(slice_data)

    if not contents:
        print("[警告] 未提取到任何切片内容，请检查接口返回结果")
    else:
        evaluated_results = evaluate_slices(contents)
        export_to_excel(evaluated_results, output_dir=r"D:\\project\\knowledgerestesting_v7\\output\\IIII")