# -*- coding: utf-8 -*-
import pandas as pd
import os
import sys
import re
from difflib import SequenceMatcher
import jieba
from collections import Counter
import math
from dotenv import load_dotenv

# ========== 1. 初始化环境 ==========
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from knowledge_test.utils.logger import Logger

# ========== 2. 初始化日志 ==========
logger = Logger.get_logger('knowledge_comparison_tool')
# 禁止日志冒泡到 root，避免重复打印
logger.propagate = False

class KnowledgeComparisonTool:
    def __init__(self):
        self.scoring_rules = {
            'car': {
                5: "解析内容无明显错误",
                4: "解析内容有极少量错误",
                3: "解析内容存在少量错误", 
                2: "解析内容存在部分错误",
                1: "解析内容存在大量错误"
            },
            'completeness': {
                5: "全部切片语义完整，无断裂，无跨页截断，上下文不丢失",
                4: "个别切片轻微不完整（不影响理解或检索）",
                3: "存在明显不完整，需要回看上下文才能理解",
                2: "多处不完整，影响信息抓取或问答",
                1: "普遍不完整，难以使用"
            },
            'coverage': {
                5: "实现完全覆盖，页头页脚等内容不纳入统计",
                4: "基本覆盖原文内容，无遗漏重要内容",
                3: "丢失了部分内容，但是结合上下文内容可以答复",
                2: "丢失了部分核心内容，影响内容完整",
                1: "丢失了大部分核心内容"
            }
        }

    def calculate_text_similarity(self, text1, text2):
        """计算两个文本的相似度"""
        if not text1 or not text2:
            return 0.0
        return SequenceMatcher(None, str(text1), str(text2)).ratio()

    def calculate_car_score(self, original_content, parsed_content):
        """计算CAR (Character Accuracy Rate) 分数"""
        if not original_content or not parsed_content:
            return 1, "缺少比较内容"
        
        # 将内容转换为字符串并清理
        orig_str = str(original_content).strip()
        parsed_str = str(parsed_content).strip()
        
        # 计算字符级别相似度
        similarity = self.calculate_text_similarity(orig_str, parsed_str)
        
        if similarity >= 0.95:
            score = 5
            explanation = "解析内容与原始内容几乎完全一致，字符还原率极高"
        elif similarity >= 0.90:
            score = 4
            explanation = f"解析内容与原始内容高度相似（相似度：{similarity:.2f}），存在极少量字符差异"
        elif similarity >= 0.80:
            score = 3
            explanation = f"解析内容与原始内容基本相似（相似度：{similarity:.2f}），存在少量字符错误"
        elif similarity >= 0.60:
            score = 2
            explanation = f"解析内容与原始内容存在明显差异（相似度：{similarity:.2f}），存在部分错误"
        else:
            score = 1
            explanation = f"解析内容与原始内容差异较大（相似度：{similarity:.2f}），存在大量错误"
        
        return score, explanation

    def calculate_completeness_score(self, parsed_content):
        """计算完整性分数"""
        if not parsed_content:
            return 1, "无解析内容"
        
        content_str = str(parsed_content)
        
        # 检查句子完整性
        incomplete_sentences = 0
        sentences = re.split(r'[。！？\.\!\?]', content_str)
        total_sentences = len([s for s in sentences if s.strip()])
        
        # 检查是否有明显的不完整标志
        incomplete_patterns = [
            r'\.\.\.+',  # 省略号
            r'^[。，、；：]',  # 以标点符号开始
            r'[^。！？\.\!\?]$',  # 不以句号结束的长句子
        ]
        
        for sentence in sentences:
            if sentence.strip():
                for pattern in incomplete_patterns:
                    if re.search(pattern, sentence.strip()):
                        incomplete_sentences += 1
                        break
        
        if total_sentences == 0:
            return 1, "无有效句子内容"
        
        completeness_rate = 1 - (incomplete_sentences / total_sentences)
        
        if completeness_rate >= 0.95:
            score = 5
            explanation = "全部切片语义完整，无明显断裂或截断"
        elif completeness_rate >= 0.85:
            score = 4
            explanation = f"绝大部分切片完整（完整率：{completeness_rate:.2f}），个别地方轻微不完整"
        elif completeness_rate >= 0.70:
            score = 3
            explanation = f"大部分切片完整（完整率：{completeness_rate:.2f}），存在明显不完整需要上下文理解"
        elif completeness_rate >= 0.50:
            score = 2
            explanation = f"部分切片完整（完整率：{completeness_rate:.2f}），多处不完整影响信息获取"
        else:
            score = 1
            explanation = f"大部分切片不完整（完整率：{completeness_rate:.2f}），难以正常使用"
        
        return score, explanation

    def calculate_coverage_score(self, original_content, parsed_content):
        """计算覆盖率分数"""
        if not original_content or not parsed_content:
            return 1, "缺少比较内容"
        
        # 分词并统计词频
        orig_words = list(jieba.cut(str(original_content)))
        parsed_words = list(jieba.cut(str(parsed_content)))
        
        orig_counter = Counter(orig_words)
        parsed_counter = Counter(parsed_words)
        
        # 计算词汇覆盖率
        total_unique_words = len(orig_counter)
        covered_words = len(set(orig_counter.keys()) & set(parsed_counter.keys()))
        
        if total_unique_words == 0:
            return 1, "原始内容无有效词汇"
        
        coverage_rate = covered_words / total_unique_words
        
        # 计算重要信息覆盖率（长词汇权重更高）
        important_words = [word for word in orig_counter.keys() if len(word) >= 2]
        covered_important = len(set(important_words) & set(parsed_counter.keys()))
        important_coverage = covered_important / len(important_words) if important_words else 0
        
        final_coverage = (coverage_rate + important_coverage) / 2
        
        if final_coverage >= 0.95:
            score = 5
            explanation = "实现完全覆盖，所有核心内容均被保留"
        elif final_coverage >= 0.85:
            score = 4
            explanation = f"基本覆盖原文内容（覆盖率：{final_coverage:.2f}），无重要内容遗漏"
        elif final_coverage >= 0.70:
            score = 3
            explanation = f"覆盖大部分内容（覆盖率：{final_coverage:.2f}），丢失部分内容但可通过上下文补充"
        elif final_coverage >= 0.50:
            score = 2
            explanation = f"覆盖部分内容（覆盖率：{final_coverage:.2f}），丢失部分核心内容"
        else:
            score = 1
            explanation = f"覆盖率较低（覆盖率：{final_coverage:.2f}），丢失大部分核心内容"
        
        return score, explanation

    def process_directory(self, dir_path):
        """处理指定目录下的文件"""
        if not os.path.exists(dir_path):
            logger.error(f"目录不存在: {dir_path}")
            print(f"目录不存在: {dir_path}")
            return
        
        # 查找文件
        files = os.listdir(dir_path)
        original_file = None
        checkout_file = None
        parsed_file = None
        
        for file in files:
            if file.endswith('.xlsx'):
                # 检查是否以数字开头
                if file[0].isdigit():
                    if '_checkout.xlsx' in file:
                        checkout_file = file
                    else:
                        # 以数字开头但没有checkout的就是解析后的文件
                        parsed_file = file
                else:
                    # 不以数字开头的可能是原始文件
                    original_file = file
        
        # 检查必要文件是否存在
        if not checkout_file:
            logger.warning(f"目录 {dir_path} 没有checkout文件，跳过处理")
            print(f"目录 {dir_path} 没有checkout文件，跳过处理")
            return
        
        if not parsed_file:
            logger.warning(f"目录 {dir_path} 没有解析文件，跳过处理")
            print(f"目录 {dir_path} 没有解析文件，跳过处理")
            return
        
        if not original_file:
            logger.info(f"目录 {dir_path} 没有原始文件，将仅使用解析文件进行比较")
            print(f"目录 {dir_path} 没有原始文件，将仅使用解析文件进行比较")
            original_file = parsed_file
        
        logger.info(f"开始处理目录: {dir_path}")
        logger.info(f"原始文件: {original_file}, 检查文件: {checkout_file}, 解析文件: {parsed_file}")
        print(f"\n处理目录: {dir_path}")
        print(f"原始文件: {original_file}")
        print(f"检查文件: {checkout_file}")
        print(f"解析文件: {parsed_file}")
        
        # 读取文件
        try:
            original_df = pd.read_excel(os.path.join(dir_path, original_file))
            checkout_df = pd.read_excel(os.path.join(dir_path, checkout_file))
            parsed_df = pd.read_excel(os.path.join(dir_path, parsed_file))
            
            # 获取原始内容
            original_content = original_df.to_string()
            
            # 从解析文件的content_json列中获取content内容
            parsed_content = self.extract_content_from_parsed_file(parsed_df)
            
            # 计算分数
            car_score, car_explanation = self.calculate_car_score(original_content, parsed_content)
            completeness_score, completeness_explanation = self.calculate_completeness_score(parsed_content)
            coverage_score, coverage_explanation = self.calculate_coverage_score(original_content, parsed_content)
            
            print(f"计算结果:")
            print(f"CAR分数: {car_score} - {car_explanation}")
            print(f"完整性分数: {completeness_score} - {completeness_explanation}")
            print(f"覆盖率分数: {coverage_score} - {coverage_explanation}")
            
            # 检查是否需要补充人工评分
            needs_update = self.check_if_needs_update(checkout_df)
            
            if needs_update:
                # 创建新的checkout文件结构
                new_checkout_df = self.update_checkout_with_human_scores(checkout_df, car_score, car_explanation, 
                                                                       completeness_score, completeness_explanation, 
                                                                       coverage_score, coverage_explanation)
                
                # 保存更新后的文件
                new_checkout_df.to_excel(os.path.join(dir_path, checkout_file), index=False)
                print(f"已更新文件: {checkout_file}")
            else:
                print(f"文件 {checkout_file} 已包含完整的人工评分，无需更新")
            
        except Exception as e:
            print(f"处理文件时出错: {e}")

    def extract_content_from_parsed_file(self, parsed_df):
        """从解析文件的content_json列中提取content内容"""
        try:
            import json
            
            print(f"解析文件列名: {list(parsed_df.columns)}")
            
            # 查找content_json列
            content_json_col = None
            for col in parsed_df.columns:
                if 'content_json' in str(col).lower():
                    content_json_col = col
                    break
            
            if not content_json_col:
                print("未找到content_json列，使用整个文件内容")
                return parsed_df.to_string()
            
            # 提取所有content内容并合并
            all_contents = []
            for idx, row in parsed_df.iterrows():
                try:
                    content_json_str = row[content_json_col]
                    if pd.notna(content_json_str) and content_json_str:
                        # 解析JSON
                        content_data = json.loads(content_json_str)
                        if isinstance(content_data, dict) and 'content' in content_data:
                            all_contents.append(content_data['content'])
                        elif isinstance(content_data, str):
                            all_contents.append(content_data)
                except Exception as e:
                    print(f"解析第{idx}行content_json时出错: {e}")
                    continue
            
            if all_contents:
                combined_content = '\n'.join(all_contents)
                print(f"成功提取了{len(all_contents)}个content片段")
                return combined_content
            else:
                print("未找到有效的content内容，使用整个文件内容")
                return parsed_df.to_string()
                
        except Exception as e:
            print(f"提取content内容时出错: {e}")
            return parsed_df.to_string()

    def check_if_needs_update(self, checkout_df):
        """检查checkout文件是否需要更新（是否有人工行但数据为空）"""
        try:
            # 查找解析方式列
            analysis_method_col = None
            for col in checkout_df.columns:
                if '解析' in str(col) and '方式' in str(col):
                    analysis_method_col = col
                    break
            
            if not analysis_method_col:
                print("未找到解析方式列，需要创建新结构")
                return True
            
            # 查找人工行
            human_rows = checkout_df[checkout_df[analysis_method_col] == '人工']
            
            if len(human_rows) == 0:
                print("没有找到人工评分行，需要添加")
                return True
            
            # 检查人工行是否有空值
            score_col = None
            explanation_col = None
            for col in checkout_df.columns:
                if '分数' in str(col):
                    score_col = col
                elif '解释' in str(col):
                    explanation_col = col
            
            if score_col and explanation_col:
                for idx, row in human_rows.iterrows():
                    if pd.isna(row[score_col]) or pd.isna(row[explanation_col]) or \
                       str(row[score_col]).strip() == '' or str(row[explanation_col]).strip() == '':
                        print("发现人工评分行有空值，需要补充")
                        return True
            
            print("人工评分已完整，无需更新")
            return False
            
        except Exception as e:
            print(f"检查是否需要更新时出错: {e}")
            return True

    def update_checkout_with_human_scores(self, checkout_df, car_score, car_explanation, 
                                         completeness_score, completeness_explanation, 
                                         coverage_score, coverage_explanation):
        """更新checkout文件的人工评分"""
        
        print(f"原始checkout文件列名: {list(checkout_df.columns)}")
        print(f"原始checkout文件内容:")
        print(checkout_df)
        
        # 查找列名
        analysis_method_col = None
        metric_col = None
        score_col = None
        explanation_col = None
        
        for col in checkout_df.columns:
            if '解析' in str(col) and '方式' in str(col):
                analysis_method_col = col
            elif '指标' in str(col):
                metric_col = col
            elif '分数' in str(col):
                score_col = col
            elif '解释' in str(col):
                explanation_col = col
        
        # 如果没有解析方式列，需要重新构建结构
        if not analysis_method_col:
            return self.create_new_checkout_structure(checkout_df, car_score, car_explanation, 
                                                    completeness_score, completeness_explanation, 
                                                    coverage_score, coverage_explanation)
        
        # 复制原始DataFrame
        updated_df = checkout_df.copy()
        
        # 为没有解析方式标记的行添加"机器"标记（但不修改原有内容）
        for idx, row in updated_df.iterrows():
            if pd.isna(row[analysis_method_col]) or str(row[analysis_method_col]).strip() == '':
                updated_df.loc[idx, analysis_method_col] = '机器'
        
        # 创建人工评分映射
        human_scores = {
            'car': (car_score, car_explanation),
            'completeness': (completeness_score, completeness_explanation),  
            'coverage': (coverage_score, coverage_explanation)
        }
        
        # 查找现有的人工行并更新
        human_rows = updated_df[updated_df[analysis_method_col] == '人工']
        
        if len(human_rows) > 0:
            # 更新现有的人工行
            for idx, row in human_rows.iterrows():
                metric = row[metric_col]
                if metric in human_scores:
                    score, explanation = human_scores[metric]
                    updated_df.loc[idx, score_col] = score
                    updated_df.loc[idx, explanation_col] = explanation
        else:
            # 添加新的人工评分行
            for metric, (score, explanation) in human_scores.items():
                new_row = {
                    analysis_method_col: '人工',
                    metric_col: metric,
                    score_col: score,
                    explanation_col: explanation
                }
                # 填充其他列的默认值
                for col in updated_df.columns:
                    if col not in new_row:
                        new_row[col] = ''
                
                updated_df = pd.concat([updated_df, pd.DataFrame([new_row])], ignore_index=True)
        
        print(f"更新后的checkout文件结构:")
        print(updated_df)
        
        return updated_df

    def create_new_checkout_structure(self, original_df, car_score, car_explanation, 
                                    completeness_score, completeness_explanation, 
                                    coverage_score, coverage_explanation):
        """创建新的checkout文件结构"""
        
        print("创建全新的checkout文件结构")
        
        # 创建新的DataFrame结构
        new_data = []
        
        # 如果原始文件已有数据，完全保留原有内容并标记为"机器"
        if len(original_df) > 0:
            for idx, row in original_df.iterrows():
                # 找到指标列和分数列、解释列
                metric_col = None
                score_col = None
                explanation_col = None
                
                for col in original_df.columns:
                    if '指标' in str(col):
                        metric_col = col
                    elif '分数' in str(col):
                        score_col = col
                    elif '解释' in str(col):
                        explanation_col = col
                
                if metric_col and score_col and explanation_col:
                    # 完全保留原有的分数和解释内容，不做任何修改
                    original_score = row[score_col]
                    original_explanation = row[explanation_col]
                    
                    new_data.append({
                        '解析方式': '机器',
                        '指标': row[metric_col],
                        '分数': original_score,  # 保持原值
                        '解释': original_explanation  # 保持原值
                    })
        else:
            # 如果没有现有数据，创建默认的机器评分结构
            new_data = [
                {'解析方式': '机器', '指标': 'car', '分数': '', '解释': ''},
                {'解析方式': '机器', '指标': 'completeness', '分数': '', '解释': ''},
                {'解析方式': '机器', '指标': 'coverage', '分数': '', '解释': ''}
            ]
        
        # 添加人工评分行
        human_data = [
            {'解析方式': '人工', '指标': 'car', '分数': car_score, '解释': car_explanation},
            {'解析方式': '人工', '指标': 'completeness', '分数': completeness_score, '解释': completeness_explanation},
            {'解析方式': '人工', '指标': 'coverage', '分数': coverage_score, '解释': coverage_explanation}
        ]
        
        # 合并数据
        all_data = new_data + human_data
        
        # 创建新的DataFrame
        new_df = pd.DataFrame(all_data)
        
        print(f"新的checkout文件结构:")
        print(new_df)
        
        return new_df

    def process_all_subdirectories(self, base_path):
        """处理base_path下的所有子目录"""
        if not os.path.exists(base_path):
            print(f"基础路径不存在: {base_path}")
            return
        
        for item in os.listdir(base_path):
            item_path = os.path.join(base_path, item)
            if os.path.isdir(item_path) and not item.startswith('.'):
                self.process_directory(item_path)

def main():
    """主函数"""
    tool = KnowledgeComparisonTool()
    
    # 获取当前脚本所在目录
    current_dir = os.path.dirname(os.path.abspath(__file__))
    
    print(f"开始处理目录: {current_dir}")
    
    # 处理当前目录下的所有子目录
    tool.process_all_subdirectories(current_dir)
    
    print("\n处理完成！")

if __name__ == "__main__":
    main()