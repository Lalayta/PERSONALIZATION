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
logger = Logger.get_logger('knowledge_comparison_interactive')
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
                                 max_display_length: int = 1000) -> None:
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

    def show_detailed_diff(self, original_content: str, parsed_content: str) -> None:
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
            print("\n【逐行差异对比】(+ 表示解析内容有，- 表示原始内容有)")
            print("-" * 60)
            for line in diff[:50]:  # 限制显示行数
                print(line)
            if len(diff) > 50:
                print(f"... 还有 {len(diff)-50} 行差异未显示")
        else:
            print("内容完全相同，无差异")

    def manual_comparison_interface(self, original_content: str, parsed_content: str,
                                  current_scores: Dict[str, Tuple[int, str]] = None) -> Dict[str, Tuple[int, str]]:
        """人工比对界面"""
        print("\n" + "="*80)
        print("人工比对评分界面")
        print("="*80)
        
        # 显示当前评分
        if current_scores:
            print("\n【当前评分】:")
            for metric, (score, explanation) in current_scores.items():
                print(f"  {metric}: {score}分 - {explanation}")
        
        print("\n请根据以下标准进行人工评分:")
        
        # 显示评分标准
        for metric, standards in self.scoring_rules.items():
            print(f"\n【{metric}评分标准】:")
            for score, description in standards.items():
                print(f"  {score}分: {description}")
        
        # 收集人工评分
        manual_scores = {}
        
        for metric in ['car', 'completeness', 'coverage']:
            print(f"\n{'='*50}")
            print(f"正在评分: {metric}")
            print(f"{'='*50}")
            
            # 显示该指标的评分标准
            print("评分标准:")
            for score, description in self.scoring_rules[metric].items():
                print(f"  {score}分: {description}")
            
            while True:
                try:
                    print(f"\n请为 {metric} 指标打分 (1-5分，或输入 's' 查看内容对比，'d' 查看详细差异):")
                    user_input = input().strip()
                    
                    if user_input.lower() == 's':
                        self.display_content_comparison(original_content, parsed_content)
                        continue
                    elif user_input.lower() == 'd':
                        self.show_detailed_diff(original_content, parsed_content)
                        continue
                    
                    score = int(user_input)
                    if 1 <= score <= 5:
                        explanation = input(f"请输入 {metric} ({score}分) 的详细说明: ").strip()
                        if not explanation:
                            explanation = self.scoring_rules[metric].get(score, f"{metric}评分: {score}分")
                        
                        manual_scores[metric] = (score, explanation)
                        print(f"已保存 {metric}: {score}分 - {explanation}")
                        break
                    else:
                        print("请输入1-5之间的分数")
                        
                except ValueError:
                    print("输入无效，请输入数字1-5，或 's' 查看对比，'d' 查看差异")
                except KeyboardInterrupt:
                    print("\n评分被中断")
                    return current_scores if current_scores else {}
        
        return manual_scores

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
                    # 打印问题行的内容用于调试
                    if idx < 3:  # 只打印前几行避免输出过多
                        print(f"问题行内容: {row[content_json_col][:200]}...")
                    continue
            
            if all_contents:
                combined_content = '\n'.join(all_contents)
                print(f"成功提取了{len(all_contents)}个content片段")
                print(f"合并内容长度: {len(combined_content)} 字符")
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
            print(f"成功加载checkout文件: {checkout_file_path}")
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
                for _, row in human_rows.iterrows():
                    metric = row[metric_col]
                    score = row[score_col]
                    explanation = row[explanation_col]
                    
                    if pd.notna(score) and pd.notna(explanation):
                        try:
                            score_int = int(float(score))
                            current_scores[metric] = (score_int, str(explanation))
                        except (ValueError, TypeError):
                            pass
            
            if current_scores:
                print(f"找到现有人工评分: {current_scores}")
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
                        if len(row) >= 3:  # 确保有足够的列
                            new_data.append({
                                '解析方式': '机器',
                                '指标': row.iloc[1] if len(row) > 1 else '',
                                '分数': row.iloc[2] if len(row) > 2 else '',
                                '解释': row.iloc[3] if len(row) > 3 else ''
                            })
                
                # 添加人工评分
                for metric, (score, explanation) in manual_scores.items():
                    new_data.append({
                        '解析方式': '人工',
                        '指标': metric,
                        '分数': score,
                        '解释': explanation
                    })
                
                updated_df = pd.DataFrame(new_data)
                
            else:
                # 更新现有结构
                # 首先更新现有的人工评分行
                human_rows = updated_df[updated_df[method_col] == '人工']
                
                for idx, row in human_rows.iterrows():
                    metric = row[metric_col]
                    if metric in manual_scores:
                        score, explanation = manual_scores[metric]
                        updated_df.loc[idx, score_col] = score
                        updated_df.loc[idx, explanation_col] = explanation
                
                # 添加缺失的人工评分行
                existing_human_metrics = set(human_rows[metric_col].tolist())
                for metric, (score, explanation) in manual_scores.items():
                    if metric not in existing_human_metrics:
                        new_row = {
                            method_col: '人工',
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
            print(f"成功保存checkout文件: {checkout_file_path}")
            print(f"更新后的文件内容:")
            print(updated_df)
            
        except Exception as e:
            print(f"保存checkout文件失败: {e}")

    def process_directory_interactive(self, dir_path: str) -> None:
        """交互式处理指定目录"""
        if not os.path.exists(dir_path):
            logger.error(f"目录不存在: {dir_path}")
            print(f"目录不存在: {dir_path}")
            return
        
        logger.info(f"开始交互式处理目录: {dir_path}")
        print(f"\n{'='*80}")
        print(f"处理目录: {dir_path}")
        print(f"{'='*80}")
        
        # 查找文件
        files = os.listdir(dir_path)
        original_file = None
        checkout_file = None
        parsed_file = None
        
        for file in files:
            if file.endswith('.xlsx'):
                if '_checkout.xlsx' in file:
                    checkout_file = file
                elif file[0].isdigit():  # 以数字开头的是解析后文件
                    parsed_file = file
                else:  # 其他的是原始文件
                    original_file = file
        
        print(f"找到的文件:")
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
            print("\n加载文件...")
            original_df = pd.read_excel(os.path.join(dir_path, original_file))
            parsed_df = pd.read_excel(os.path.join(dir_path, parsed_file))
            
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
            
            print(f"\n内容提取完成:")
            print(f"  原始内容长度: {len(original_content)} 字符")
            print(f"  解析内容长度: {len(parsed_content)} 字符")
            
            # 显示内容对比
            self.display_content_comparison(original_content, parsed_content)
            
            # 询问是否进行人工评分
            print(f"\n{'='*80}")
            while True:
                choice = input("请选择操作:\n1. 进行人工评分\n2. 查看详细差异\n3. 跳过此目录\n请输入选择 (1/2/3): ").strip()
                
                if choice == '1':
                    # 进行人工评分
                    logger.info(f"开始人工评分: {dir_path}")
                    manual_scores = self.manual_comparison_interface(original_content, parsed_content, current_scores)
                    
                    if manual_scores:
                        # 保存评分结果
                        checkout_file_path = os.path.join(dir_path, checkout_file)
                        logger.info(f"保存人工评分结果: {manual_scores}")
                        self.save_checkout_file(checkout_df, manual_scores, checkout_file_path)
                        print(f"\n人工评分已保存到: {checkout_file}")
                    break
                    
                elif choice == '2':
                    # 显示详细差异
                    self.show_detailed_diff(original_content, parsed_content)
                    continue
                    
                elif choice == '3':
                    print("跳过此目录")
                    break
                    
                else:
                    print("无效选择，请输入1、2或3")
            
        except Exception as e:
            logger.error(f"处理目录 {dir_path} 时出错: {e}")
            print(f"处理目录时出错: {e}")
            import traceback
            traceback.print_exc()

    def process_all_subdirectories_interactive(self, base_path: str) -> None:
        """交互式处理所有子目录"""
        if not os.path.exists(base_path):
            print(f"基础路径不存在: {base_path}")
            return
        
        # 获取所有子目录
        subdirs = []
        for item in os.listdir(base_path):
            item_path = os.path.join(base_path, item)
            if os.path.isdir(item_path) and not item.startswith('.'):
                subdirs.append(item)
        
        if not subdirs:
            print(f"在 {base_path} 下没有找到子目录")
            return
        
        print(f"找到 {len(subdirs)} 个子目录:")
        for i, subdir in enumerate(subdirs, 1):
            print(f"  {i}. {subdir}")
        
        while True:
            print(f"\n{'='*80}")
            choice = input("请选择操作:\n1. 处理所有目录\n2. 选择特定目录\n3. 退出\n请输入选择 (1/2/3): ").strip()
            
            if choice == '1':
                # 处理所有目录
                for subdir in subdirs:
                    subdir_path = os.path.join(base_path, subdir)
                    self.process_directory_interactive(subdir_path)
                break
                
            elif choice == '2':
                # 选择特定目录
                while True:
                    try:
                        print("\n可用目录:")
                        for i, subdir in enumerate(subdirs, 1):
                            print(f"  {i}. {subdir}")
                        
                        dir_choice = input(f"请输入目录编号 (1-{len(subdirs)}) 或 'b' 返回上级菜单: ").strip()
                        
                        if dir_choice.lower() == 'b':
                            break
                        
                        dir_idx = int(dir_choice) - 1
                        if 0 <= dir_idx < len(subdirs):
                            selected_dir = subdirs[dir_idx]
                            subdir_path = os.path.join(base_path, selected_dir)
                            self.process_directory_interactive(subdir_path)
                        else:
                            print(f"请输入1-{len(subdirs)}之间的数字")
                            
                    except ValueError:
                        print("输入无效，请输入数字")
                    except KeyboardInterrupt:
                        print("\n操作被中断")
                        return
                        
            elif choice == '3':
                print("退出程序")
                break
                
            else:
                print("无效选择，请输入1、2或3")

def main():
    """主函数"""
    tool = KnowledgeComparisonTool()
    
    # 获取当前脚本所在目录
    current_dir = os.path.dirname(os.path.abspath(__file__))
    
    print("知识库内容对比工具")
    print("="*80)
    print(f"当前工作目录: {current_dir}")
    
    # 启动交互式处理
    tool.process_all_subdirectories_interactive(current_dir)
    
    print("\n程序结束！")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n程序被用户中断")
    except Exception as e:
        print(f"\n程序运行出错: {e}")
        import traceback
        traceback.print_exc()