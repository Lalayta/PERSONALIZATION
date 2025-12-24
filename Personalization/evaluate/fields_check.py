import json
import logging
import sys
import os
import pandas as pd
import re
import ast

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../")))
from utils.get_aicg_api import AIGCClient  # 调用 AICG 服务

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# ----------------------------------------------------------------------
# 从 Excel 读取参考字段、上传信息、生成字段描述 
# ----------------------------------------------------------------------
def load_config_from_excel(filepath):
    df = pd.read_excel(filepath)

    required_cols = ["refer_base", "refer_recommend", "initialData", "basic_fields"]
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Excel 文件缺少 '{col}' 列")

    ref_base, ref_recommend, init_info, gen = [], [], [], []

    for _, row in df.iterrows():
        try:
            if pd.notna(row["refer_base"]):
                ref_base.append(ast.literal_eval(row["refer_base"]))
            if pd.notna(row["refer_recommend"]):
                ref_recommend.append(ast.literal_eval(row["refer_recommend"]))
            if pd.notna(row["initialData"]):
                init_info.append(ast.literal_eval(row["initialData"]))
            if pd.notna(row["basic_fields"]):
                gen.append(ast.literal_eval(row["basic_fields"]))
        except Exception as e:
            logging.error(f"解析出错: {e}\n原始数据: {row}")

    return ref_base, ref_recommend, init_info, gen

# ----------------------------------------------------------------------
# 构建用户 prompt（是否正确）
# ----------------------------------------------------------------------
def build_user_prompt_from_config_right(init_info, gen_func):
    prompt = f"""
        请作为字段解析准确性评估专家，对以下信息进行分析：

        ## 输入信息
        **源文本/上传信息**：
        {init_info}

        **解析生成的目标字段列表**：
        {gen_func}

        ## 评估任务
        请严格按照以下标准进行评估：

        ### 1. 字段正确性判断标准
        - **正确字段**：字段概念在源文本中有明确提及或合理推断
        - **错误字段**：字段概念在源文本中不存在或含义不匹配

        ### 2. 字段捏造判断标准
        - **捏造字段**：源文本中完全没有任何相关概念提及，也无法合理推断
        - **非捏造字段**：源文本中有相关概念提及，即使没有具体值

        ### 3. 评估要求
        - 每个字段的判断必须有源文本证据支持
        - 证据引用要具体到文本位置或内容
        - 判断原因要清晰明确

        ## 输出格式要求
        请输出严格的JSON格式，包含以下字段

        {{
        "total_fields": 数字,
        "correct_count": 数字,
        "incorrect": [{{"字段":"原因"}}],
        "fabricated_count": 数字,
        "fabricated": [{{"字段":"原因"}}]
        }}
        """
    return prompt.strip()

# ----------------------------------------------------------------------
# 构建用户 prompt（是否召回-基础/推荐/整体字段）
# ----------------------------------------------------------------------
def build_user_prompt_from_config_racall(ref_recommend, gen_func):
    # 修复：转义双引号
    prompt = f"""
        请作为字段召回评估专家（支持语义匹配），对以下信息进行分析：

        ## 输入信息
        - 参考字段：{ref_recommend}
        - 生成字段：{gen_func}

        ### 语义匹配规则
        1. **精确匹配**：字段名完全相同（忽略大小写、空格、下划线）
        2. **同义词匹配**：字段含义相同，使用常见同义词词典
        3. **包含关系**：生成字段包含参考字段的含义（如"contact_information"包含"phone"和"email"）
        4. **缩写匹配**：如"ID"匹配"identifier"

        ### 常见同义词映射表
        - phone/telephone/mobile/contact_number → 电话相关
        - email/email_address/contact_email → 邮箱相关  
        - name/full_name/customer_name → 姓名相关
        - address/location/place → 地址相关
        - date/time/timestamp → 时间相关
        - ID/identifier/code/number → 标识符相关

        ### 评估步骤
        1. 对每个参考字段，在生成字段中查找：
           - 首先尝试精确匹配
           - 如果没有，尝试语义匹配
        2. 判断是否成功召回

        ## 输出格式要求
        ### 输出格式
        ```json
        {{
        "expected_recall_count": 参考字段总数,
        "actual_recall_count": 成功召回的字段数,
        "recall_rate": 召回率,
        "summary": {{
            "exact_matches": 精确匹配数,
            "semantic_matches": 语义匹配数,
            "missed_fields": 未匹配字段列表
        }}
        }}
        ```
    """
    return prompt.strip()

# ----------------------------------------------------------------------
# 调用 AICG 评估字段召回
# ----------------------------------------------------------------------
def evaluate_recall_via_aicg(ref_recommend, gen_func):
    client = AIGCClient()
    user_prompt = build_user_prompt_from_config_racall(ref_recommend, gen_func)

    response = client.call_api(
        model_type="qianwen",
        system_prompt="你是一名字段召回评估专家，支持语义匹配",
        user_prompt=user_prompt
    )

    if not response:
        logging.error("AIGC 调用失败")
        return None

    return response.get("choices", [{}])[0].get("message", {}).get("content", "").strip()

# ----------------------------------------------------------------------
# 解析召回评估结果
# ----------------------------------------------------------------------
def parse_recall_evaluation_result(raw_text):
    """
    解析评估结果的原始文本，提取JSON格式的统计信息
    输入格式示例：
        ```json
        {
        "expected_recall_count": 参考字段总数,
        "actual_recall_count": 成功召回的字段数,
        "recall_rate": 召回率,
        "summary": {
            "exact_matches": 精确匹配数,
            "semantic_matches": 语义匹配数,
            "missed_fields": 未匹配字段列表
        }
        }
        ```
    """
    try:
        # 清理文本：移除<think>标签和其他可能的干扰内容
        cleaned_text = re.sub(r'<think>.*?</think>', '', raw_text, flags=re.DOTALL).strip()
        
        # 移除可能的代码块标记
        cleaned_text = re.sub(r'```json\s*|\s*```', '', cleaned_text).strip()
        
        # 提取JSON对象
        match = re.search(r'\{.*\}', cleaned_text, re.DOTALL)
        if not match:
            logging.warning(f"未找到 JSON 对象: {raw_text[:200]}")
            return {
                "expected_recall_count": 0,
                "actual_recall_count": 0,
                "recall_rate": 0.0,
                "summary": {
                    "exact_matches": 0,
                    "semantic_matches": 0,
                    "missed_fields": []
                }
            }
        
        json_text = match.group(0)
        result = json.loads(json_text)
        
        # 提取并验证主要字段
        expected_recall_count = int(result.get("expected_recall_count", 0))
        actual_recall_count = int(result.get("actual_recall_count", 0))
        
        # 处理召回率（可能是字符串或数字）
        recall_rate = result.get("recall_rate", 0.0)
        if isinstance(recall_rate, str):
            # 如果是百分比字符串，如 "95.6%"
            if '%' in recall_rate:
                recall_rate = float(recall_rate.replace('%', '')) / 100.0
            else:
                recall_rate = float(recall_rate)
        recall_rate = float(recall_rate)
        
        # 提取summary信息
        summary = result.get("summary", {})
        
        # 处理匹配统计
        exact_matches = int(summary.get("exact_matches", 0))
        semantic_matches = int(summary.get("semantic_matches", 0))
        
        # 处理未匹配字段列表
        missed_fields = summary.get("missed_fields", [])
        if isinstance(missed_fields, str):
            # 如果是逗号分隔的字符串，转换为列表
            missed_fields = [field.strip() for field in missed_fields.split(',') if field.strip()]
        elif not isinstance(missed_fields, list):
            missed_fields = []
        
        # 构建返回结果
        return {
            "expected_recall_count": expected_recall_count,
            "actual_recall_count": actual_recall_count,
            "recall_rate": recall_rate,
            "summary": {
                "exact_matches": exact_matches,
                "semantic_matches": semantic_matches,
                "missed_fields": missed_fields,
                "total_matches": exact_matches + semantic_matches  # 计算总匹配数
            }
        }
        
    except json.JSONDecodeError as e:
        logging.error(f"JSON 解析失败: {e}, 原始内容: {raw_text[:200]}")
        return {
            "expected_recall_count": 0,
            "actual_recall_count": 0,
            "recall_rate": 0.0,
            "summary": {
                "exact_matches": 0,
                "semantic_matches": 0,
                "missed_fields": [],
                "total_matches": 0
            }
        }
    except Exception as e:
        logging.error(f"解析过程中发生错误: {e}")
        return {
            "expected_recall_count": 0,
            "actual_recall_count": 0,
            "recall_rate": 0.0,
            "summary": {
                "exact_matches": 0,
                "semantic_matches": 0,
                "missed_fields": [],
                "total_matches": 0
            }
        }

# ----------------------------------------------------------------------
# 批量处理 Excel（召回评估版本）- 修改部分
# ----------------------------------------------------------------------
def process_excel_and_evaluate_recall(excel_path):
    """
    处理Excel文件，进行字段召回评估，结果写回原文件
    """
    try:
        df = pd.read_excel(excel_path)
    except Exception as e:
        logging.error(f"读取Excel文件失败: {e}")
        return
    
    # 检查必要的列 - 更灵活的处理
    if "refer_recommend" not in df.columns:
        logging.warning(f"Excel文件缺少 'refer_recommend' 列，跳过此文件: {excel_path}")
        return
    
    if "basic_fields" not in df.columns:
        logging.warning(f"Excel文件缺少 'basic_fields' 列，跳过此文件: {excel_path}")
        return
    
    # 准备存储结果的列表
    expected_recall_list = []
    actual_recall_list = []
    recall_rate_list = []
    exact_matches_list = []
    semantic_matches_list = []
    total_matches_list = []
    missed_fields_list = []
    raw_result_list = []
    
    for idx, row in df.iterrows():
        try:
            # 获取数据
            ref_base_str = row["refer_recommend"]
            gen_func_str = row["basic_fields"]
            
            # 尝试解析字符串为Python对象
            try:
                ref_base = ast.literal_eval(ref_base_str) if isinstance(ref_base_str, str) else ref_base_str
                gen_func = ast.literal_eval(gen_func_str) if isinstance(gen_func_str, str) else gen_func_str
            except:
                # 如果解析失败，直接使用原始值
                ref_base = ref_base_str
                gen_func = gen_func_str
            
            logging.info(f"正在评估第 {idx+1} 条数据...")
            
            # 评估召回
            raw_result = evaluate_recall_via_aicg(ref_base, gen_func)
            raw_result_list.append(raw_result)
            
            if raw_result:
                # 解析召回评估结果
                recall_result = parse_recall_evaluation_result(raw_result)
                
                # 提取数据
                expected_recall_list.append(recall_result["expected_recall_count"])
                actual_recall_list.append(recall_result["actual_recall_count"])
                recall_rate_list.append(recall_result["recall_rate"])
                exact_matches_list.append(recall_result["summary"]["exact_matches"])
                semantic_matches_list.append(recall_result["summary"]["semantic_matches"])
                total_matches_list.append(recall_result["summary"]["total_matches"])
                missed_fields_list.append(json.dumps(recall_result["summary"]["missed_fields"], ensure_ascii=False))
                
                # 修复：使用正确的日志格式
                logging.info("第 {} 条评估结果: 期望召回={}, 实际召回={}, 召回率={:.2%}".format(
                    idx+1,
                    recall_result['expected_recall_count'],
                    recall_result['actual_recall_count'],
                    recall_result['recall_rate']
                ))
            else:
                logging.warning(f"第 {idx+1} 条AIGC调用返回为空")
                # 添加空值
                expected_recall_list.append("")
                actual_recall_list.append("")
                recall_rate_list.append("")
                exact_matches_list.append("")
                semantic_matches_list.append("")
                total_matches_list.append("")
                missed_fields_list.append("")
                
        except Exception as e:
            logging.error(f"第 {idx+1} 条数据处理失败: {str(e)[:200]}")
            # 添加空值
            expected_recall_list.append("")
            actual_recall_list.append("")
            recall_rate_list.append("")
            exact_matches_list.append("")
            semantic_matches_list.append("")
            total_matches_list.append("")
            missed_fields_list.append("")
            raw_result_list.append("")
    
    # 将结果添加到DataFrame - 写回原文件
    df["期望召回推荐字段数"] = expected_recall_list
    df["实际召回推荐字段数"] = actual_recall_list
    df["推荐字段召回率"] = recall_rate_list
    df["推荐字段精确匹配数"] = exact_matches_list
    df["推荐字段语义匹配数"] = semantic_matches_list
    df["推荐字段总匹配数"] = total_matches_list
    df["推荐字段未匹配字段"] = missed_fields_list
 
    
    # 保存结果到原文件（覆盖）
    df.to_excel(excel_path, index=False)
    logging.info(f"召回评估结果已写回原文件: {excel_path}")
    
    # 计算汇总统计
    calculate_summary_statistics(df)

# ----------------------------------------------------------------------
# 计算汇总统计信息 - 修改部分
# ----------------------------------------------------------------------
def calculate_summary_statistics(df):
    """
    计算汇总统计信息
    """
    try:
        # 筛选出有效的数据
        valid_recall_rates = []
        valid_counts = []
        
        for rate in df["推荐字段召回率"]:
            if isinstance(rate, (int, float)):
                valid_recall_rates.append(rate)
            elif isinstance(rate, str) and rate.replace('.', '', 1).isdigit():
                valid_recall_rates.append(float(rate))
        
        for count in df["实际召回推荐字段数"]:
            if isinstance(count, (int, float)):
                valid_counts.append(count)
            elif isinstance(count, str) and count.isdigit():
                valid_counts.append(int(count))
        
        if valid_recall_rates:
            avg_recall_rate = sum(valid_recall_rates) / len(valid_recall_rates)
            max_recall_rate = max(valid_recall_rates)
            min_recall_rate = min(valid_recall_rates)
            
            avg_recall_count = sum(valid_counts) / len(valid_counts) if valid_counts else 0
            
            logging.info("\n" + "="*50)
            logging.info("召回评估汇总统计:")
            logging.info("="*50)
            logging.info(f"平均召回率: {avg_recall_rate:.2%}")
            logging.info(f"最高召回率: {max_recall_rate:.2%}")
            logging.info(f"最低召回率: {min_recall_rate:.2%}")
            logging.info(f"平均实际召回字段数: {avg_recall_count:.2f}")
            logging.info(f"总评估条数: {len(df)}")
            logging.info(f"有效评估条数: {len(valid_recall_rates)}")
            logging.info("="*50)
    except Exception as e:
        logging.error(f"计算汇总统计时出错: {e}")

# ----------------------------------------------------------------------
# 主入口 - 修改部分
# ----------------------------------------------------------------------
if __name__ == "__main__":
    folder = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\result\结构化"
    
    for filename in os.listdir(folder):
        if filename.endswith(".xlsx") and not filename.startswith("~$"):
            excel_path = os.path.join(folder, filename)
            logging.info(f"处理文件：{excel_path}")
            
            try:
                # 进行召回评估
                process_excel_and_evaluate_recall(excel_path)
                logging.info(f"✔ 召回评估完成，结果已写回原文件：{excel_path}")
            except Exception as e:
                logging.error(f"处理文件 {filename} 时发生异常: {e}")