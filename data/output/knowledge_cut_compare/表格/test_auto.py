# -*- coding: utf-8 -*-
import pandas as pd
import os
import sys
import json
import re
from difflib import SequenceMatcher, unified_diff
import jieba
from collections import Counter
import math
from typing import Tuple, List, Dict, Optional
from dotenv import load_dotenv

# ========== 1. 初始化环境 ==========
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from knowledge_test.utils.logger import Logger

# ========== 2. 初始化日志 ==========
logger = Logger.get_logger('knowledge_comparison_auto')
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

    def display_content_comparison(self, original_content: str, parsed_content: str, 
                                 max_display_length: int = 500) -> None:
        """显示原始内容和解析内容的对比"""
        print("\n" + "="*80)
        print("内容对比显示")
        print("="*80)
        
        # 限制显示长度
        orig_display = original_content[:max_display_length] + "..." if len(original_content) > max_display_length else original_content
        parsed_display = parsed_content[:max_display_length] + "..." if len(parsed_content) > max_display_length else parsed_content
        
        print(f"\n【原始内容】(长度: {len(original_content)} 字符)")
        print("-" * 40)
        print(orig_display)
        
        print(f"\n【解析内容】(长度: {len(parsed_content)} 字符)")
        print("-" * 40) 
        print(parsed_display)
        
        # 显示相似度
        similarity = SequenceMatcher(None, original_content, parsed_content).ratio()
        print(f"\n【相似度】: {similarity:.4f} ({similarity*100:.2f}%)")
        
        # 显示差异统计
        orig_chars = set(original_content)
        parsed_chars = set(parsed_content)
        common_chars = orig_chars & parsed_chars
        missing_chars = orig_chars - parsed_chars
        extra_chars = parsed_chars - orig_chars
        
        print(f"【字符统计】")
        print(f"  原始字符数: {len(original_content)}")
        print(f"  解析字符数: {len(parsed_content)}")
        print(f"  共同字符种类: {len(common_chars)}")
        print(f"  缺失字符种类: {len(missing_chars)}")
        print(f"  多余字符种类: {len(extra_chars)}")
        
        if missing_chars:
            missing_sample = list(missing_chars)[:10]
            print(f"  缺失字符示例: {missing_sample}")
        if extra_chars:
            extra_sample = list(extra_chars)[:10]
            print(f"  多余字符示例: {extra_sample}")

    def show_detailed_diff(self, original_content: str, parsed_content: str, max_lines: int = 20) -> None:
        """显示详细的文本差异"""
        print("\n" + "="*80)
        print("详细差异分析")
        print("="*80)
        
        # 按行分割
        orig_lines = original_content.split('\n')
        parsed_lines = parsed_content.split('\n')
        
        # 生成差异
        diff = list(unified_diff(
            orig_lines, parsed_lines, 
            fromfile='原始内容', tofile='解析内容',
            lineterm='', n=3
        ))
        
        if diff:
            print(f"\n【逐行差异对比】(+ 表示解析内容有，- 表示原始内容有，显示前{max_lines}行)")
            print("-" * 60)
            for line in diff[:max_lines]:
                print(line)
            if len(diff) > max_lines:
                print(f"... 还有 {len(diff)-max_lines} 行差异未显示")
        else:
            print("内容完全相同，无差异")

    def calculate_automatic_scores(self, original_content: str, parsed_content: str) -> Dict[str, Tuple[int, str]]:
        """自动计算评分（用于演示和对比）"""
        scores = {}
        
        # CAR分数计算
        if not original_content or not parsed_content:
            scores['car'] = (1, "缺少比较内容")
        else:
            similarity = SequenceMatcher(None, str(original_content), str(parsed_content)).ratio()
            if similarity >= 0.95:
                scores['car'] = (5, f"解析内容与原始内容几乎完全一致，字符还原率极高 (相似度:{similarity:.3f})")
            elif similarity >= 0.90:
                scores['car'] = (4, f"解析内容与原始内容高度相似，存在极少量字符差异 (相似度:{similarity:.3f})")
            elif similarity >= 0.80:
                scores['car'] = (3, f"解析内容与原始内容基本相似，存在少量字符错误 (相似度:{similarity:.3f})")
            elif similarity >= 0.60:
                scores['car'] = (2, f"解析内容与原始内容存在明显差异，存在部分错误 (相似度:{similarity:.3f})")
            else:
                scores['car'] = (1, f"解析内容与原始内容差异较大，存在大量错误 (相似度:{similarity:.3f})")
        
        # 完整性分数计算
        if not parsed_content:
            scores['completeness'] = (1, "无解析内容")
        else:
            content_str = str(parsed_content)
            sentences = re.split(r'[。！？\.\!\?]', content_str)
            valid_sentences = [s for s in sentences if s.strip()]
            
            if len(valid_sentences) == 0:
                scores['completeness'] = (1, "无有效句子内容")
            else:
                # 简化的完整性评估
                avg_sentence_length = sum(len(s) for s in valid_sentences) / len(valid_sentences)
                if avg_sentence_length >= 20:
                    scores['completeness'] = (5, f"句子平均长度合理({avg_sentence_length:.1f}字符)，内容相对完整")
                elif avg_sentence_length >= 15:
                    scores['completeness'] = (4, f"句子平均长度较好({avg_sentence_length:.1f}字符)，大部分内容完整")
                elif avg_sentence_length >= 10:
                    scores['completeness'] = (3, f"句子平均长度一般({avg_sentence_length:.1f}字符)，存在一定不完整")
                elif avg_sentence_length >= 5:
                    scores['completeness'] = (2, f"句子平均长度较短({avg_sentence_length:.1f}字符)，多处不完整")
                else:
                    scores['completeness'] = (1, f"句子平均长度很短({avg_sentence_length:.1f}字符)，普遍不完整")
        
        # 覆盖率分数计算
        if not original_content or not parsed_content:
            scores['coverage'] = (1, "缺少比较内容")
        else:
            orig_words = list(jieba.cut(str(original_content)))
            parsed_words = list(jieba.cut(str(parsed_content)))
            
            orig_counter = Counter(orig_words)
            parsed_counter = Counter(parsed_words)
            
            total_unique_words = len(orig_counter)
            if total_unique_words == 0:
                scores['coverage'] = (1, "原始内容无有效词汇")
            else:
                covered_words = len(set(orig_counter.keys()) & set(parsed_counter.keys()))
                coverage_rate = covered_words / total_unique_words
                
                if coverage_rate >= 0.95:
                    scores['coverage'] = (5, f"词汇覆盖率极高({coverage_rate:.3f})，实现完全覆盖")
                elif coverage_rate >= 0.85:
                    scores['coverage'] = (4, f"词汇覆盖率很好({coverage_rate:.3f})，基本覆盖原文内容")
                elif coverage_rate >= 0.70:
                    scores['coverage'] = (3, f"词汇覆盖率一般({coverage_rate:.3f})，覆盖大部分内容")
                elif coverage_rate >= 0.50:
                    scores['coverage'] = (2, f"词汇覆盖率较低({coverage_rate:.3f})，丢失部分核心内容")
                else:
                    scores['coverage'] = (1, f"词汇覆盖率很低({coverage_rate:.3f})，丢失大部分核心内容")
        
        return scores

    def extract_content_from_parsed_file(self, parsed_df: pd.DataFrame) -> str:
        """从解析文件的content_json列中提取content内容"""
        try:
            print(f"解析文件列名: {list(parsed_df.columns)}")
            print(f"解析文件形状: {parsed_df.shape}")
            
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
            error_count = 0
            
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
                    error_count += 1
                    if error_count <= 3:  # 只打印前3个错误
                        print(f"解析第{idx}行content_json时出错: {e}")
                        if hasattr(row, content_json_col):
                            content_preview = str(row[content_json_col])[:100] + "..." if len(str(row[content_json_col])) > 100 else str(row[content_json_col])
                            print(f"  问题行内容预览: {content_preview}")
                    continue
            
            if error_count > 3:
                print(f"  ... 还有{error_count - 3}个解析错误")
            
            if all_contents:
                combined_content = '\n'.join(all_contents)
                print(f"成功提取了{len(all_contents)}个content片段，总长度: {len(combined_content)} 字符")
                return combined_content
            else:
                print("未找到有效的content内容，使用整个文件内容")
                return parsed_df.to_string()
                
        except Exception as e:
            print(f"提取content内容时出错: {e}")
            return parsed_df.to_string()

    def load_checkout_file(self, checkout_file_path: str) -> Tuple[pd.DataFrame, Dict[str, Tuple[int, str]]]:
        """加载checkout文件并提取现有的人工评分"""
        try:
            checkout_df = pd.read_excel(checkout_file_path)
            print(f"成功加载checkout文件: {os.path.basename(checkout_file_path)}")
            print(f"checkout文件形状: {checkout_df.shape}")
            print(f"checkout文件列名: {list(checkout_df.columns)}")
            
            # 提取现有的人工评分
            current_scores = {}
            
            # 查找相关列
            method_col = None
            metric_col = None
            score_col = None
            explanation_col = None
            
            for col in checkout_df.columns:
                col_str = str(col).lower()
                if '解析' in col_str and '方式' in col_str:
                    method_col = col
                elif '指标' in col_str:
                    metric_col = col
                elif '分数' in col_str:
                    score_col = col
                elif '解释' in col_str:
                    explanation_col = col
            
            if all([method_col, metric_col, score_col, explanation_col]):
                # 查找人工评分行
                human_rows = checkout_df[checkout_df[method_col] == '人工']
                print(f"找到{len(human_rows)}行人工评分数据")
                
                for _, row in human_rows.iterrows():
                    metric = row[metric_col]
                    score = row[score_col]
                    explanation = row[explanation_col]
                    
                    if pd.notna(score) and pd.notna(explanation):
                        try:
                            score_int = int(float(score))
                            current_scores[metric] = (score_int, str(explanation))
                        except (ValueError, TypeError):
                            print(f"无法解析评分: {score}")
                            pass
            
            if current_scores:
                print(f"成功加载现有人工评分: {len(current_scores)}个指标")
                for metric, (score, explanation) in current_scores.items():
                    print(f"  {metric}: {score}分 - {explanation[:50]}...")
            else:
                print("未找到现有人工评分")
                
            return checkout_df, current_scores
            
        except Exception as e:
            print(f"加载checkout文件失败: {e}")
            return pd.DataFrame(), {}

    def save_checkout_file(self, checkout_df: pd.DataFrame, manual_scores: Dict[str, Tuple[int, str]], 
                          checkout_file_path: str) -> None:
        """保存更新后的checkout文件"""
        try:
            # 复制原DataFrame
            updated_df = checkout_df.copy()
            
            # 查找相关列
            method_col = None
            metric_col = None
            score_col = None
            explanation_col = None
            
            for col in checkout_df.columns:
                col_str = str(col).lower()
                if '解析' in col_str and '方式' in col_str:
                    method_col = col
                elif '指标' in col_str:
                    metric_col = col
                elif '分数' in col_str:
                    score_col = col
                elif '解释' in col_str:
                    explanation_col = col
            
            # 如果没有找到必要的列，创建新的结构
            if not all([method_col, metric_col, score_col, explanation_col]):
                print("创建新的checkout文件结构")
                new_data = []
                
                # 保留原有数据并标记为"机器"
                if len(checkout_df) > 0 and len(checkout_df.columns) > 0:
                    for idx, row in checkout_df.iterrows():
                        if len(row) >= 3:
                            new_data.append({
                                '解析方式': '机器',
                                '指标': row.iloc[1] if len(row) > 1 else '',
                                '分数': row.iloc[2] if len(row) > 2 else '',
                                '解释': row.iloc[3] if len(row) > 3 else ''
                            })
                
                # 添加新的评分
                for metric, (score, explanation) in manual_scores.items():
                    new_data.append({
                        '解析方式': '自动',
                        '指标': metric,
                        '分数': score,
                        '解释': explanation
                    })
                
                updated_df = pd.DataFrame(new_data)
                
            else:
                # 更新现有结构
                # 添加或更新自动评分行
                for metric, (score, explanation) in manual_scores.items():
                    # 查找是否已有该指标的自动评分行
                    auto_rows = updated_df[(updated_df[method_col] == '自动') & (updated_df[metric_col] == metric)]
                    
                    if len(auto_rows) > 0:
                        # 更新现有行
                        idx = auto_rows.index[0]
                        updated_df.loc[idx, score_col] = score
                        updated_df.loc[idx, explanation_col] = explanation
                    else:
                        # 添加新行
                        new_row = {
                            method_col: '自动',
                            metric_col: metric,
                            score_col: score,
                            explanation_col: explanation
                        }
                        # 填充其他列的默认值
                        for col in updated_df.columns:
                            if col not in new_row:
                                new_row[col] = ''
                        
                        updated_df = pd.concat([updated_df, pd.DataFrame([new_row])], ignore_index=True)
            
            # 保存文件
            updated_df.to_excel(checkout_file_path, index=False)
            print(f"成功保存checkout文件: {os.path.basename(checkout_file_path)}")
            print("更新后的文件内容:")
            print(updated_df.to_string())
            
        except Exception as e:
            print(f"保存checkout文件失败: {e}")
            import traceback
            traceback.print_exc()

    def process_directory(self, dir_path: str) -> None:
        """自动处理指定目录"""
        if not os.path.exists(dir_path):
            logger.error(f"目录不存在: {dir_path}")
            print(f"目录不存在: {dir_path}")
            return
        
        logger.info(f"开始处理目录: {dir_path}")
        print(f"\n{'='*100}")
        print(f"处理目录: {os.path.basename(dir_path)}")
        print(f"完整路径: {dir_path}")
        print(f"{'='*100}")
        
        # 查找文件
        files = os.listdir(dir_path)
        original_file = None
        checkout_file = None
        parsed_file = None
        
        xlsx_files = [f for f in files if f.endswith('.xlsx')]
        print(f"找到的Excel文件: {xlsx_files}")
        
        for file in xlsx_files:
            if '_checkout.xlsx' in file:
                checkout_file = file
            elif file[0].isdigit():  # 以数字开头的是解析后文件
                parsed_file = file
            else:  # 其他的是原始文件
                original_file = file
        
        print(f"文件分类结果:")
        print(f"  原始文件: {original_file}")
        print(f"  解析文件: {parsed_file}")
        print(f"  checkout文件: {checkout_file}")
        
        # 检查必要文件
        if not parsed_file:
            logger.error(f"目录 {dir_path} 没有找到解析文件（以数字开头的xlsx文件）")
            print("错误: 没有找到解析文件（以数字开头的xlsx文件）")
            return
        
        if not original_file:
            logger.warning(f"目录 {dir_path} 没有找到原始文件，将使用解析文件本身进行比对")
            print("警告: 没有找到原始文件，将使用解析文件本身进行比对")
            original_file = parsed_file
        
        try:
            # 加载文件
            logger.info(f"开始加载文件: 原始文件={original_file}, 解析文件={parsed_file}")
            print("\n加载文件...")
            original_df = pd.read_excel(os.path.join(dir_path, original_file))
            parsed_df = pd.read_excel(os.path.join(dir_path, parsed_file))
            
            logger.info(f"文件加载成功: 原始文件形状={original_df.shape}, 解析文件形状={parsed_df.shape}")
            print(f"  原始文件形状: {original_df.shape}")
            print(f"  解析文件形状: {parsed_df.shape}")
            
            # 如果checkout文件存在，加载它
            checkout_df = pd.DataFrame()
            current_scores = {}
            if checkout_file:
                checkout_df, current_scores = self.load_checkout_file(os.path.join(dir_path, checkout_file))
            else:
                checkout_file = f"{parsed_file.replace('.xlsx', '')}_checkout.xlsx"
                print(f"checkout文件不存在，将创建: {checkout_file}")
            
            # 提取内容
            print("\n提取内容...")
            original_content = original_df.to_string()
            parsed_content = self.extract_content_from_parsed_file(parsed_df)
            
            print(f"内容提取完成:")
            print(f"  原始内容长度: {len(original_content)} 字符")
            print(f"  解析内容长度: {len(parsed_content)} 字符")
            
            # 显示内容对比
            self.display_content_comparison(original_content, parsed_content)
            
            # 显示详细差异
            self.show_detailed_diff(original_content, parsed_content)
            
            # 计算自动评分
            logger.info("开始计算自动评分")
            print("\n计算自动评分...")
            auto_scores = self.calculate_automatic_scores(original_content, parsed_content)
            
            logger.info(f"自动评分完成: {auto_scores}")
            print("\n自动评分结果:")
            for metric, (score, explanation) in auto_scores.items():
                print(f"  {metric}: {score}分 - {explanation}")
            
            # 保存评分结果
            checkout_file_path = os.path.join(dir_path, checkout_file)
            logger.info(f"保存评分结果到: {checkout_file_path}")
            print(f"\n保存评分结果到: {checkout_file}")
            self.save_checkout_file(checkout_df, auto_scores, checkout_file_path)
            
        except Exception as e:
            logger.error(f"处理目录 {dir_path} 时出错: {e}")
            print(f"处理目录时出错: {e}")
            import traceback
            traceback.print_exc()

    def process_all_subdirectories(self, base_path: str) -> None:
        """处理所有子目录"""
        if not os.path.exists(base_path):
            logger.error(f"基础路径不存在: {base_path}")
            print(f"基础路径不存在: {base_path}")
            return
        
        # 获取所有子目录
        subdirs = []
        for item in os.listdir(base_path):
            item_path = os.path.join(base_path, item)
            if os.path.isdir(item_path) and not item.startswith('.'):
                subdirs.append(item)
        
        if not subdirs:
            logger.warning(f"在 {base_path} 下没有找到子目录")
            print(f"在 {base_path} 下没有找到子目录")
            return
        
        logger.info(f"开始批量处理 {len(subdirs)} 个子目录: {subdirs}")
        print(f"开始处理 {len(subdirs)} 个子目录:")
        for i, subdir in enumerate(subdirs, 1):
            print(f"  {i}. {subdir}")
        
        # 处理所有目录
        for i, subdir in enumerate(subdirs, 1):
            logger.info(f"正在处理第 {i}/{len(subdirs)} 个目录: {subdir}")
            print(f"\n{'=' * 60}")
            print(f"正在处理第 {i}/{len(subdirs)} 个目录")
            print(f"{'=' * 60}")
            
            subdir_path = os.path.join(base_path, subdir)
            self.process_directory(subdir_path)
        
        logger.info("所有目录处理完成！")
        print(f"\n{'=' * 60}")
        print("所有目录处理完成！")
        print(f"{'=' * 60}")

def main():
    """主函数"""
    tool = KnowledgeComparisonTool()
    
    # 获取当前脚本所在目录
    current_dir = os.path.dirname(os.path.abspath(__file__))
    
    logger.info(f"知识库内容对比工具启动 - 工作目录: {current_dir}")
    print("知识库内容对比工具 - 自动化版本")
    print("="*100)
    print(f"当前工作目录: {current_dir}")
    
    # 自动处理所有子目录
    tool.process_all_subdirectories(current_dir)
    
    logger.info("程序正常结束")
    print("\n程序结束！")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.warning("程序被用户中断")
        print("\n\n程序被用户中断")
    except Exception as e:
        logger.error(f"程序运行出错: {e}")
        print(f"\n程序运行出错: {e}")
        import traceback
        traceback.print_exc()