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
import html
import webbrowser
import threading
import time
from http.server import HTTPServer, SimpleHTTPRequestHandler
import urllib.parse

# ========== 1. 初始化环境 ==========
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from knowledge_test.utils.logger import Logger

# ========== 2. 初始化日志 ==========
logger = Logger.get_logger('knowledge_comparison_auto_html')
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

    def extract_dataframe_structure(self, original_df: pd.DataFrame, parsed_df: pd.DataFrame) -> Tuple[Dict, Dict]:
        """提取原始和解析文件的DataFrame结构"""
        original_structure = {
            'columns': list(original_df.columns),
            'data': original_df.head(20).to_dict('records'),  # 限制显示前20行
            'shape': original_df.shape,
            'sample_data': []
        }
        
        parsed_structure = {
            'columns': list(parsed_df.columns),  
            'data': parsed_df.head(20).to_dict('records'),
            'shape': parsed_df.shape,
            'sample_data': []
        }
        
        # 提取解析后的content_json数据结构
        content_json_col = None
        for col in parsed_df.columns:
            if 'content_json' in str(col).lower():
                content_json_col = col
                break
                
        if content_json_col:
            sample_content_data = []
            for idx, row in parsed_df.head(10).iterrows():  # 取前10行样本
                try:
                    content_json_str = row[content_json_col]
                    if pd.notna(content_json_str) and content_json_str:
                        content_data = json.loads(content_json_str)
                        sample_content_data.append({
                            'row_index': idx,
                            'content': content_data.get('content', '') if isinstance(content_data, dict) else str(content_data),
                            'metadata': {k: v for k, v in content_data.items() if k != 'content'} if isinstance(content_data, dict) else {}
                        })
                except Exception as e:
                    sample_content_data.append({
                        'row_index': idx,
                        'content': f"解析错误: {str(e)[:50]}",
                        'metadata': {}
                    })
                    
            parsed_structure['sample_data'] = sample_content_data
            
        return original_structure, parsed_structure

    def generate_excel_style_html(self, original_df: pd.DataFrame, parsed_df: pd.DataFrame, 
                                 file_name: str, auto_scores: Dict[str, Tuple[int, str]],
                                 current_scores: Dict[str, Tuple[int, str]] = None) -> str:
        """生成Excel样式的比对HTML页面"""
        
        # 提取DataFrame结构
        original_structure, parsed_structure = self.extract_dataframe_structure(original_df, parsed_df)
        
        # 计算基本统计信息
        similarity_score = 0.8  # 默认相似度，可以根据实际情况计算
        
        html_template = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Excel表格对比 - {html.escape(file_name)}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
            line-height: 1.4;
        }}
        .container {{
            max-width: 1600px;
            margin: 0 auto;
            background: white;
            border-radius: 10px;
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
            padding: 30px;
        }}
        .header {{
            text-align: center;
            margin-bottom: 30px;
            padding-bottom: 20px;
            border-bottom: 3px solid #4CAF50;
        }}
        .header h1 {{
            color: #2c3e50;
            margin-bottom: 10px;
        }}
        .stats-section {{
            background: #e8f5e8;
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 30px;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
        }}
        .stat-card {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px;
            border-radius: 8px;
            text-align: center;
        }}
        .stat-card h3 {{
            margin: 0 0 10px 0;
            font-size: 0.9em;
        }}
        .stat-card .value {{
            font-size: 1.2em;
            font-weight: bold;
        }}
        .tables-container {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 30px;
            margin-bottom: 30px;
        }}
        .table-section {{
            border: 2px solid #ddd;
            border-radius: 10px;
            overflow: hidden;
        }}
        .table-header {{
            padding: 15px;
            font-weight: bold;
            text-align: center;
            font-size: 16px;
        }}
        .original-header {{
            background: linear-gradient(135deg, #3498db 0%, #2980b9 100%);
            color: white;
        }}
        .parsed-header {{
            background: linear-gradient(135deg, #e74c3c 0%, #c0392b 100%);
            color: white;
        }}
        .excel-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 12px;
            background: white;
        }}
        .excel-table th {{
            background: #f8f9fa;
            border: 1px solid #dee2e6;
            padding: 8px;
            text-align: left;
            font-weight: bold;
            position: sticky;
            top: 0;
            z-index: 10;
        }}
        .excel-table td {{
            border: 1px solid #dee2e6;
            padding: 6px 8px;
            vertical-align: top;
            max-width: 200px;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }}
        .excel-table td:hover {{
            background-color: #fff3cd;
            white-space: normal;
            word-wrap: break-word;
        }}
        .table-container {{
            max-height: 500px;
            overflow: auto;
            border-top: 1px solid #ddd;
        }}
        .content-preview {{
            max-height: 400px;
            overflow-y: auto;
            background: #f8f9fa;
            border-radius: 5px;
            padding: 15px;
            margin-top: 20px;
        }}
        .content-item {{
            border: 1px solid #e9ecef;
            border-radius: 5px;
            padding: 10px;
            margin-bottom: 10px;
            background: white;
        }}
        .content-item .row-info {{
            color: #6c757d;
            font-size: 0.8em;
            margin-bottom: 5px;
        }}
        .content-item .content-text {{
            line-height: 1.5;
        }}
        .scoring-section {{
            background: #f8f9fa;
            padding: 30px;
            border-radius: 10px;
            margin-top: 30px;
        }}
        .scoring-section h2 {{
            color: #2c3e50;
            margin-bottom: 25px;
            text-align: center;
        }}
        .metric-row {{
            display: grid;
            grid-template-columns: 200px 1fr 300px;
            gap: 20px;
            margin-bottom: 20px;
            align-items: center;
            padding: 15px;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .metric-label {{
            font-weight: bold;
            color: #34495e;
        }}
        .metric-description {{
            font-size: 0.9em;
            color: #666;
        }}
        .scoring-controls {{
            display: flex;
            flex-direction: column;
            gap: 10px;
        }}
        .score-buttons {{
            display: flex;
            gap: 5px;
        }}
        .score-btn {{
            padding: 8px 12px;
            border: 2px solid #ddd;
            background: white;
            border-radius: 5px;
            cursor: pointer;
            transition: all 0.3s;
            font-weight: bold;
        }}
        .score-btn:hover {{
            background: #f0f0f0;
        }}
        .score-btn.active {{
            background: #4CAF50;
            color: white;
            border-color: #4CAF50;
        }}
        .score-explanation {{
            width: 100%;
            padding: 8px;
            border: 1px solid #ddd;
            border-radius: 4px;
            resize: vertical;
            min-height: 40px;
            font-size: 0.9em;
        }}
        .auto-score-display {{
            background: #e3f2fd;
            padding: 10px;
            border-radius: 5px;
            margin-top: 10px;
            border-left: 4px solid #2196F3;
        }}
        .auto-score-display .label {{
            font-weight: bold;
            color: #1976D2;
        }}
        .auto-score-display .value {{
            color: #0277BD;
        }}
        .submit-section {{
            text-align: center;
            margin-top: 30px;
            padding-top: 20px;
            border-top: 2px solid #ddd;
        }}
        .submit-btn {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px 40px;
            border: none;
            border-radius: 8px;
            font-size: 16px;
            font-weight: bold;
            cursor: pointer;
            transition: all 0.3s;
        }}
        .submit-btn:hover {{
            transform: translateY(-2px);
            box-shadow: 0 6px 12px rgba(0,0,0,0.2);
        }}
        .success-message {{
            background: #d4edda;
            color: #155724;
            padding: 15px;
            border-radius: 5px;
            margin-top: 20px;
            display: none;
        }}
        .error-message {{
            background: #f8d7da;
            color: #721c24;
            padding: 15px;
            border-radius: 5px;
            margin-top: 20px;
            display: none;
        }}
        @media (max-width: 1200px) {{
            .tables-container {{
                grid-template-columns: 1fr;
            }}
            .metric-row {{
                grid-template-columns: 1fr;
                text-align: center;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>Excel表格结构对比分析</h1>
            <p>文件: <strong>{html.escape(file_name)}</strong></p>
        </div>
        
        <div class="stats-section">
            <h3>表格统计信息</h3>
            <div class="stats-grid">
                <div class="stat-card">
                    <h3>原始表格行数</h3>
                    <div class="value">{original_structure['shape'][0]}</div>
                </div>
                <div class="stat-card">
                    <h3>原始表格列数</h3>
                    <div class="value">{original_structure['shape'][1]}</div>
                </div>
                <div class="stat-card">
                    <h3>解析表格行数</h3>
                    <div class="value">{parsed_structure['shape'][0]}</div>
                </div>
                <div class="stat-card">
                    <h3>解析表格列数</h3>
                    <div class="value">{parsed_structure['shape'][1]}</div>
                </div>
                <div class="stat-card">
                    <h3>解析内容条数</h3>
                    <div class="value">{len(parsed_structure['sample_data'])}</div>
                </div>
            </div>
        </div>
        
        <div class="tables-container">
            <!-- 原始表格 -->
            <div class="table-section">
                <div class="table-header original-header">原始Excel表格结构</div>
                <div class="table-container">
                    <table class="excel-table">
                        <thead>
                            <tr>
"""

        # 生成原始表格的表头
        for col in original_structure['columns']:
            html_template += f'                                <th>{html.escape(str(col))}</th>\n'
        
        html_template += """
                            </tr>
                        </thead>
                        <tbody>
"""

        # 生成原始表格的数据行
        for row_data in original_structure['data']:
            html_template += "                            <tr>\n"
            for col in original_structure['columns']:
                cell_value = str(row_data.get(col, ''))
                # 限制单元格显示长度
                display_value = cell_value[:100] + '...' if len(cell_value) > 100 else cell_value
                html_template += f'                                <td title="{html.escape(cell_value)}">{html.escape(display_value)}</td>\n'
            html_template += "                            </tr>\n"
        
        html_template += """
                        </tbody>
                    </table>
                </div>
            </div>
            
            <!-- 解析后表格 -->
            <div class="table-section">
                <div class="table-header parsed-header">解析后Excel表格结构</div>
                <div class="table-container">
                    <table class="excel-table">
                        <thead>
                            <tr>
"""

        # 生成解析表格的表头
        for col in parsed_structure['columns']:
            html_template += f'                                <th>{html.escape(str(col))}</th>\n'
        
        html_template += """
                            </tr>
                        </thead>
                        <tbody>
"""

        # 生成解析表格的数据行
        for row_data in parsed_structure['data']:
            html_template += "                            <tr>\n"
            for col in parsed_structure['columns']:
                cell_value = str(row_data.get(col, ''))
                # 对content_json列特殊处理
                if 'content_json' in str(col).lower() and len(cell_value) > 50:
                    display_value = cell_value[:50] + '...'
                else:
                    display_value = cell_value[:100] + '...' if len(cell_value) > 100 else cell_value
                html_template += f'                                <td title="{html.escape(cell_value)}">{html.escape(display_value)}</td>\n'
            html_template += "                            </tr>\n"
        
        html_template += """
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
        
        <!-- 解析内容预览 -->
        <div class="table-section">
            <div class="table-header parsed-header">解析后内容预览</div>
            <div class="content-preview">
"""

        # 添加解析内容预览
        for item in parsed_structure['sample_data'][:10]:  # 只显示前10条
            html_template += f"""
                <div class="content-item">
                    <div class="row-info">第 {item['row_index'] + 1} 行数据</div>
                    <div class="content-text">{html.escape(str(item['content'])[:500])}{"..." if len(str(item['content'])) > 500 else ""}</div>
                </div>
"""
        
        html_template += """
            </div>
        </div>
        
        <div class="scoring-section">
            <h2>人工评分系统</h2>
            <form id="scoring-form">
                <input type="hidden" id="filename" value="{html.escape(file_name)}">
"""

        # 添加评分指标
        for metric, rules in self.scoring_rules.items():
            current_score, current_explanation = current_scores.get(metric, (0, "")) if current_scores else (0, "")
            auto_score, auto_explanation = auto_scores.get(metric, (0, ""))
            
            metric_names = {
                'car': 'CAR (字符还原率)',
                'completeness': '完整性',
                'coverage': '覆盖率'
            }
            
            html_template += f"""
                <div class="metric-row">
                    <div class="metric-label">{metric_names.get(metric, metric)}</div>
                    <div class="metric-description">
                        <strong>评分标准:</strong><br>
"""
            
            for score, desc in rules.items():
                html_template += f"                        {score}分: {desc}<br>\n"
            
            html_template += f"""
                    </div>
                    <div class="scoring-controls">
                        <div class="score-buttons">
"""
            
            for score in range(1, 6):
                active_class = "active" if current_score == score else ""
                html_template += f'                            <button type="button" class="score-btn {active_class}" data-metric="{metric}" data-score="{score}" onclick="selectScore(\'{metric}\', {score})">{score}</button>\n'
            
            html_template += f"""
                        </div>
                        <textarea class="score-explanation" id="explanation-{metric}" placeholder="请输入评分解释...">{html.escape(current_explanation)}</textarea>
                        <div class="auto-score-display">
                            <span class="label">自动评分:</span>
                            <span class="value">{auto_score}分 - {html.escape(auto_explanation[:100])}{"..." if len(auto_explanation) > 100 else ""}</span>
                        </div>
                    </div>
                </div>
"""
        
        html_template += """
            </form>
            
            <div class="submit-section">
                <button class="submit-btn" onclick="submitScores()">保存评分结果</button>
                <div id="success-message" class="success-message"></div>
                <div id="error-message" class="error-message"></div>
            </div>
        </div>
    </div>

    <script>
        let selectedScores = {};
        
        function selectScore(metric, score) {
            // 清除该指标的所有按钮的激活状态
            const buttons = document.querySelectorAll(`[data-metric="${metric}"]`);
            buttons.forEach(btn => btn.classList.remove('active'));
            
            // 激活选中的按钮
            const selectedBtn = document.querySelector(`[data-metric="${metric}"][data-score="${score}"]`);
            selectedBtn.classList.add('active');
            
            // 记录选择
            selectedScores[metric] = score;
        }
        
        function submitScores() {
            const filename = document.getElementById('filename').value;
            const results = {};
            
            // 收集所有评分和解释
            ['car', 'completeness', 'coverage'].forEach(metric => {
                const score = selectedScores[metric] || 0;
                const explanation = document.getElementById(`explanation-${metric}`).value.trim();
                
                if (score > 0 && explanation) {
                    results[metric] = {
                        score: score,
                        explanation: explanation
                    };
                }
            });
            
            if (Object.keys(results).length === 0) {
                showError('请至少完成一个指标的评分并填写解释！');
                return;
            }
            
            // 构建保存URL
            const params = new URLSearchParams();
            params.append('filename', filename);
            params.append('scores', JSON.stringify(results));
            
            // 发送到服务器保存
            fetch('/save_scores?' + params.toString(), {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(results)
            })
            .then(response => response.text())
            .then(data => {
                if (data.includes('成功')) {
                    showSuccess('评分已保存成功！');
                } else {
                    showError('保存失败: ' + data);
                }
            })
            .catch(error => {
                showError('保存失败: ' + error.message);
            });
        }
        
        function showSuccess(message) {
            const successDiv = document.getElementById('success-message');
            const errorDiv = document.getElementById('error-message');
            
            successDiv.textContent = message;
            successDiv.style.display = 'block';
            errorDiv.style.display = 'none';
            
            setTimeout(() => {
                successDiv.style.display = 'none';
            }, 5000);
        }
        
        function showError(message) {
            const successDiv = document.getElementById('success-message');
            const errorDiv = document.getElementById('error-message');
            
            errorDiv.textContent = message;
            errorDiv.style.display = 'block';
            successDiv.style.display = 'none';
        }
        
        // 页面加载完成后初始化已有的评分
        document.addEventListener('DOMContentLoaded', function() {
            // 如果有当前评分，设置按钮状态
"""
        
        if current_scores:
            for metric, (score, explanation) in current_scores.items():
                html_template += f"""
            selectScore('{metric}', {score});
"""
        
        html_template += """
        });
    </script>
</body>
</html>
"""
        
        return html_template

    def generate_comparison_html(self, original_content: str, parsed_content: str, 
                                file_name: str, auto_scores: Dict[str, Tuple[int, str]], 
                                current_scores: Dict[str, Tuple[int, str]] = None) -> str:
        """生成比对的HTML页面"""
        
        # 计算相似度和统计信息
        similarity = SequenceMatcher(None, original_content, parsed_content).ratio()
        
        # 生成差异统计
        orig_chars = set(original_content)
        parsed_chars = set(parsed_content)
        common_chars = orig_chars & parsed_chars
        missing_chars = orig_chars - parsed_chars
        extra_chars = parsed_chars - orig_chars
        
        # HTML模板
        html_template = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>知识库内容对比 - {html.escape(file_name)}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
            line-height: 1.6;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            background: white;
            border-radius: 10px;
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
            padding: 30px;
        }}
        .header {{
            text-align: center;
            margin-bottom: 30px;
            padding-bottom: 20px;
            border-bottom: 3px solid #4CAF50;
        }}
        .header h1 {{
            color: #2c3e50;
            margin-bottom: 10px;
        }}
        .file-info {{
            background: #e8f5e8;
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 30px;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-bottom: 30px;
        }}
        .stat-card {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px;
            border-radius: 8px;
            text-align: center;
        }}
        .stat-card h3 {{
            margin: 0 0 10px 0;
            font-size: 0.9em;
        }}
        .stat-card .value {{
            font-size: 1.2em;
            font-weight: bold;
        }}
        .comparison-container {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
            margin-bottom: 30px;
        }}
        .content-panel {{
            border: 2px solid #ddd;
            border-radius: 8px;
            overflow: hidden;
        }}
        .panel-header {{
            padding: 15px;
            font-weight: bold;
            text-align: center;
        }}
        .original-header {{
            background: #3498db;
            color: white;
        }}
        .parsed-header {{
            background: #e74c3c;
            color: white;
        }}
        .panel-content {{
            padding: 20px;
            height: 400px;
            overflow-y: auto;
            background: #fafafa;
            white-space: pre-wrap;
            font-family: 'Courier New', monospace;
            font-size: 12px;
            line-height: 1.4;
            border-top: 1px solid #ddd;
        }}
        .scoring-section {{
            background: #f8f9fa;
            padding: 30px;
            border-radius: 10px;
            margin-top: 30px;
        }}
        .scoring-section h2 {{
            color: #2c3e50;
            margin-bottom: 25px;
            text-align: center;
        }}
        .metric-row {{
            display: grid;
            grid-template-columns: 200px 1fr 300px;
            gap: 20px;
            margin-bottom: 20px;
            align-items: center;
            padding: 15px;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .metric-label {{
            font-weight: bold;
            color: #34495e;
        }}
        .metric-description {{
            font-size: 0.9em;
            color: #666;
        }}
        .scoring-controls {{
            display: flex;
            flex-direction: column;
            gap: 10px;
        }}
        .score-buttons {{
            display: flex;
            gap: 5px;
        }}
        .score-btn {{
            padding: 8px 12px;
            border: 2px solid #ddd;
            background: white;
            border-radius: 5px;
            cursor: pointer;
            transition: all 0.3s;
            font-weight: bold;
        }}
        .score-btn:hover {{
            background: #f0f0f0;
        }}
        .score-btn.active {{
            background: #4CAF50;
            color: white;
            border-color: #4CAF50;
        }}
        .score-explanation {{
            width: 100%;
            padding: 8px;
            border: 1px solid #ddd;
            border-radius: 4px;
            resize: vertical;
            min-height: 40px;
            font-size: 0.9em;
        }}
        .auto-score-display {{
            background: #e3f2fd;
            padding: 10px;
            border-radius: 5px;
            margin-top: 10px;
            border-left: 4px solid #2196F3;
        }}
        .auto-score-display .label {{
            font-weight: bold;
            color: #1976D2;
        }}
        .auto-score-display .value {{
            color: #0277BD;
        }}
        .submit-section {{
            text-align: center;
            margin-top: 30px;
            padding-top: 20px;
            border-top: 2px solid #ddd;
        }}
        .submit-btn {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px 40px;
            border: none;
            border-radius: 8px;
            font-size: 16px;
            font-weight: bold;
            cursor: pointer;
            transition: all 0.3s;
        }}
        .submit-btn:hover {{
            transform: translateY(-2px);
            box-shadow: 0 6px 12px rgba(0,0,0,0.2);
        }}
        .success-message {{
            background: #d4edda;
            color: #155724;
            padding: 15px;
            border-radius: 5px;
            margin-top: 20px;
            display: none;
        }}
        .error-message {{
            background: #f8d7da;
            color: #721c24;
            padding: 15px;
            border-radius: 5px;
            margin-top: 20px;
            display: none;
        }}
        @media (max-width: 768px) {{
            .comparison-container {{
                grid-template-columns: 1fr;
            }}
            .metric-row {{
                grid-template-columns: 1fr;
                text-align: center;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>知识库内容对比分析</h1>
            <p>文件: <strong>{html.escape(file_name)}</strong></p>
        </div>
        
        <div class="file-info">
            <h3>文件统计信息</h3>
            <div class="stats-grid">
                <div class="stat-card">
                    <h3>相似度</h3>
                    <div class="value">{similarity*100:.2f}%</div>
                </div>
                <div class="stat-card">
                    <h3>原始内容长度</h3>
                    <div class="value">{len(original_content):,} 字符</div>
                </div>
                <div class="stat-card">
                    <h3>解析内容长度</h3>
                    <div class="value">{len(parsed_content):,} 字符</div>
                </div>
                <div class="stat-card">
                    <h3>共同字符种类</h3>
                    <div class="value">{len(common_chars)}</div>
                </div>
                <div class="stat-card">
                    <h3>缺失字符种类</h3>
                    <div class="value">{len(missing_chars)}</div>
                </div>
                <div class="stat-card">
                    <h3>多余字符种类</h3>
                    <div class="value">{len(extra_chars)}</div>
                </div>
            </div>
        </div>
        
        <div class="comparison-container">
            <div class="content-panel">
                <div class="panel-header original-header">原始内容</div>
                <div class="panel-content" id="original-content">{html.escape(original_content[:5000])}{"..." if len(original_content) > 5000 else ""}</div>
            </div>
            <div class="content-panel">
                <div class="panel-header parsed-header">解析内容</div>
                <div class="panel-content" id="parsed-content">{html.escape(parsed_content[:5000])}{"..." if len(parsed_content) > 5000 else ""}</div>
            </div>
        </div>
        
        <div class="scoring-section">
            <h2>人工评分系统</h2>
            <form id="scoring-form">
                <input type="hidden" id="filename" value="{html.escape(file_name)}">
"""

        # 添加评分指标
        for metric, rules in self.scoring_rules.items():
            current_score, current_explanation = current_scores.get(metric, (0, "")) if current_scores else (0, "")
            auto_score, auto_explanation = auto_scores.get(metric, (0, ""))
            
            metric_names = {
                'car': 'CAR (字符还原率)',
                'completeness': '完整性',
                'coverage': '覆盖率'
            }
            
            html_template += f"""
                <div class="metric-row">
                    <div class="metric-label">{metric_names.get(metric, metric)}</div>
                    <div class="metric-description">
                        <strong>评分标准:</strong><br>
"""
            
            for score, desc in rules.items():
                html_template += f"                        {score}分: {desc}<br>\n"
            
            html_template += f"""
                    </div>
                    <div class="scoring-controls">
                        <div class="score-buttons">
"""
            
            for score in range(1, 6):
                active_class = "active" if current_score == score else ""
                html_template += f'                            <button type="button" class="score-btn {active_class}" data-metric="{metric}" data-score="{score}" onclick="selectScore(\'{metric}\', {score})">{score}</button>\n'
            
            html_template += f"""
                        </div>
                        <textarea class="score-explanation" id="explanation-{metric}" placeholder="请输入评分解释...">{html.escape(current_explanation)}</textarea>
                        <div class="auto-score-display">
                            <span class="label">自动评分:</span>
                            <span class="value">{auto_score}分 - {html.escape(auto_explanation[:100])}{"..." if len(auto_explanation) > 100 else ""}</span>
                        </div>
                    </div>
                </div>
"""
        
        html_template += """
            </form>
            
            <div class="submit-section">
                <button class="submit-btn" onclick="submitScores()">保存评分结果</button>
                <div id="success-message" class="success-message"></div>
                <div id="error-message" class="error-message"></div>
            </div>
        </div>
    </div>

    <script>
        let selectedScores = {};
        
        function selectScore(metric, score) {
            // 清除该指标的所有按钮的激活状态
            const buttons = document.querySelectorAll(`[data-metric="${metric}"]`);
            buttons.forEach(btn => btn.classList.remove('active'));
            
            // 激活选中的按钮
            const selectedBtn = document.querySelector(`[data-metric="${metric}"][data-score="${score}"]`);
            selectedBtn.classList.add('active');
            
            // 记录选择
            selectedScores[metric] = score;
        }
        
        function submitScores() {
            const filename = document.getElementById('filename').value;
            const results = {};
            
            // 收集所有评分和解释
            ['car', 'completeness', 'coverage'].forEach(metric => {
                const score = selectedScores[metric] || 0;
                const explanation = document.getElementById(`explanation-${metric}`).value.trim();
                
                if (score > 0 && explanation) {
                    results[metric] = {
                        score: score,
                        explanation: explanation
                    };
                }
            });
            
            if (Object.keys(results).length === 0) {
                showError('请至少完成一个指标的评分并填写解释！');
                return;
            }
            
            // 构建保存URL
            const params = new URLSearchParams();
            params.append('filename', filename);
            params.append('scores', JSON.stringify(results));
            
            // 发送到服务器保存
            fetch('/save_scores?' + params.toString(), {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(results)
            })
            .then(response => response.text())
            .then(data => {
                if (data.includes('成功')) {
                    showSuccess('评分已保存成功！');
                } else {
                    showError('保存失败: ' + data);
                }
            })
            .catch(error => {
                showError('保存失败: ' + error.message);
            });
        }
        
        function showSuccess(message) {
            const successDiv = document.getElementById('success-message');
            const errorDiv = document.getElementById('error-message');
            
            successDiv.textContent = message;
            successDiv.style.display = 'block';
            errorDiv.style.display = 'none';
            
            setTimeout(() => {
                successDiv.style.display = 'none';
            }, 5000);
        }
        
        function showError(message) {
            const successDiv = document.getElementById('success-message');
            const errorDiv = document.getElementById('error-message');
            
            errorDiv.textContent = message;
            errorDiv.style.display = 'block';
            successDiv.style.display = 'none';
        }
        
        // 页面加载完成后初始化已有的评分
        document.addEventListener('DOMContentLoaded', function() {
            // 如果有当前评分，设置按钮状态
"""
        
        if current_scores:
            for metric, (score, explanation) in current_scores.items():
                html_template += f"""
            selectScore('{metric}', {score});
"""
        
        html_template += """
        });
    </script>
</body>
</html>
"""
        
        return html_template

    def create_html_server(self, html_content: str, checkout_file_path: str, 
                          checkout_df: pd.DataFrame, port: int = 8000) -> HTTPServer:
        """创建HTML服务器用于处理评分保存"""
        
        class ComparisonHandler(SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                self.html_content = html_content
                self.checkout_file_path = checkout_file_path
                self.checkout_df = checkout_df
                self.tool = KnowledgeComparisonTool()
                super().__init__(*args, **kwargs)
            
            def do_GET(self):
                if self.path == '/':
                    self.send_response(200)
                    self.send_header('Content-type', 'text/html; charset=utf-8')
                    self.end_headers()
                    self.wfile.write(self.html_content.encode('utf-8'))
                elif self.path.startswith('/save_scores'):
                    self.do_POST()
                else:
                    super().do_GET()
            
            def do_POST(self):
                if self.path.startswith('/save_scores'):
                    try:
                        # 解析查询参数
                        query_start = self.path.find('?')
                        if query_start != -1:
                            query_string = self.path[query_start + 1:]
                            params = urllib.parse.parse_qs(query_string)
                            filename = params.get('filename', [''])[0]
                            scores_json = params.get('scores', ['{}'])[0]
                            scores_data = json.loads(scores_json)
                            
                            # 转换格式以匹配现有的保存函数
                            manual_scores = {}
                            for metric, data in scores_data.items():
                                manual_scores[metric] = (int(data['score']), data['explanation'])
                            
                            # 保存评分
                            self.tool.save_checkout_file(self.checkout_df, manual_scores, self.checkout_file_path)
                            
                            # 返回成功响应
                            self.send_response(200)
                            self.send_header('Content-type', 'text/plain; charset=utf-8')
                            self.end_headers()
                            self.wfile.write('评分保存成功！'.encode('utf-8'))
                        else:
                            raise ValueError("缺少必要的参数")
                            
                    except Exception as e:
                        logger.error(f"保存评分时出错: {e}")
                        self.send_response(500)
                        self.send_header('Content-type', 'text/plain; charset=utf-8')
                        self.end_headers()
                        self.wfile.write(f'保存失败: {str(e)}'.encode('utf-8'))
                else:
                    super().do_POST()
        
        # 创建服务器
        server = HTTPServer(('localhost', port), ComparisonHandler)
        return server

    def launch_html_comparison(self, original_df: pd.DataFrame, parsed_df: pd.DataFrame, 
                              file_name: str, auto_scores: Dict[str, Tuple[int, str]],
                              checkout_file_path: str, checkout_df: pd.DataFrame,
                              current_scores: Dict[str, Tuple[int, str]] = None) -> None:
        """启动HTML比对界面"""
        
        logger.info(f"准备启动HTML比对界面: {file_name}")
        print(f"\n启动HTML比对界面...")
        
        try:
            # 生成Excel样式HTML内容
            html_content = self.generate_excel_style_html(
                original_df, parsed_df, file_name, 
                auto_scores, current_scores
            )
            
            # 查找可用端口
            port = 8000
            max_attempts = 10
            server = None
            
            for attempt in range(max_attempts):
                try:
                    server = self.create_html_server(html_content, checkout_file_path, checkout_df, port)
                    break
                except OSError:
                    port += 1
                    if attempt == max_attempts - 1:
                        raise Exception(f"无法在端口 {port-max_attempts} 到 {port} 之间找到可用端口")
            
            if not server:
                raise Exception("无法创建HTTP服务器")
            
            # 启动服务器线程
            server_thread = threading.Thread(target=server.serve_forever, daemon=True)
            server_thread.start()
            
            url = f"http://localhost:{port}"
            logger.info(f"HTML服务器启动成功: {url}")
            print(f"HTML服务器已启动: {url}")
            print("正在打开浏览器...")
            
            # 打开浏览器
            webbrowser.open(url)
            
            print("\n=" * 80)
            print("HTML比对界面已打开！")
            print("在浏览器中完成评分后，评分结果会自动保存到checkout文件中。")
            print("按 Ctrl+C 可以关闭服务器并继续处理下一个文件...")
            print("=" * 80)
            
            # 等待用户完成评分
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                logger.info("用户中断HTML服务器")
                print("\n服务器已关闭，继续处理...")
            finally:
                server.shutdown()
                server.server_close()
                
        except Exception as e:
            logger.error(f"启动HTML比对界面失败: {e}")
            print(f"启动HTML比对界面失败: {e}")
            raise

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
                        '解析方式': '人工',
                        '指标': metric,
                        '分数': score,
                        '解释': explanation
                    })
                
                updated_df = pd.DataFrame(new_data)
                
            else:
                # 更新现有结构
                # 添加或更新人工评分行
                for metric, (score, explanation) in manual_scores.items():
                    # 查找是否已有该指标的人工评分行
                    human_rows = updated_df[(updated_df[method_col] == '人工') & (updated_df[metric_col] == metric)]
                    
                    if len(human_rows) > 0:
                        # 更新现有行
                        idx = human_rows.index[0]
                        updated_df.loc[idx, score_col] = score
                        updated_df.loc[idx, explanation_col] = explanation
                    else:
                        # 添加新行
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
            
            # 保存自动评分结果
            checkout_file_path = os.path.join(dir_path, checkout_file)
            logger.info(f"保存自动评分结果到: {checkout_file_path}")
            print(f"\n保存自动评分结果到: {checkout_file}")
            self.save_checkout_file(checkout_df, auto_scores, checkout_file_path)
            
            # 询问用户是否启动HTML人工比对界面
            print(f"\n{'='*80}")
            print("自动评分完成！")
            print("是否启动HTML人工比对界面进行详细评分？")
            print("y/Y - 启动HTML界面")
            print("n/N - 跳过人工评分，继续下一个文件")
            print("q/Q - 退出程序")
            print("="*80)
            
            try:
                choice = input("请选择 (y/n/q): ").strip().lower()
                
                if choice in ['q', 'quit']:
                    logger.info("用户选择退出程序")
                    print("程序退出")
                    return
                elif choice in ['y', 'yes']:
                    logger.info("启动HTML人工比对界面")
                    print("启动HTML人工比对界面...")
                    
                    # 重新加载checkout文件以获取最新的评分数据
                    checkout_df, current_scores = self.load_checkout_file(checkout_file_path)
                    
                    # 启动HTML比对界面
                    self.launch_html_comparison(
                        original_df, parsed_df, 
                        os.path.basename(parsed_file),
                        auto_scores, checkout_file_path, checkout_df, current_scores
                    )
                else:
                    logger.info("用户选择跳过HTML界面")
                    print("跳过HTML界面，继续处理...")
                    
            except (EOFError, KeyboardInterrupt):
                logger.warning("用户中断输入，跳过HTML界面")
                print("\n跳过HTML界面，继续处理...")
            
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
            print(f"正在处理第 {i}/{len(subdirs)} 个目录: {subdir}")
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
    print("知识库内容对比工具 - 带HTML界面的自动化版本")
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