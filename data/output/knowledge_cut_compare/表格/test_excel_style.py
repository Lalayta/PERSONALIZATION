# -*- coding: utf-8 -*-
"""
测试Excel样式的HTML表格展示功能
"""
import pandas as pd
import os
import sys
import json
from dotenv import load_dotenv

# ========== 1. 初始化环境 ==========
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from test_auto_with_html import KnowledgeComparisonTool

def create_mock_dataframes():
    """创建模拟的DataFrame数据"""
    
    # 创建原始DataFrame（模拟源Excel文件）
    original_data = {
        '问题': [
            '如何使用智能客服？',
            '客服系统支持哪些语言？',
            '如何转接人工服务？',
            '系统响应速度如何？',
            '是否支持批量处理？'
        ],
        '答案': [
            '智能客服系统可以自动回答用户问题，支持多种查询方式。',
            '目前支持中文、英文、日文等多种语言，可根据需求扩展。',
            '在对话中输入"转人工"或点击转接按钮即可转至人工客服。',
            '系统平均响应时间小于1秒，保证实时交互体验。',
            '支持批量处理用户询问，可同时处理多个对话会话。'
        ],
        '分类': ['使用指南', '功能介绍', '操作说明', '性能参数', '功能特性'],
        '优先级': ['高', '中', '高', '中', '低'],
        '状态': ['已发布', '已发布', '已发布', '待审核', '草稿']
    }
    
    original_df = pd.DataFrame(original_data)
    
    # 创建解析后DataFrame（模拟解析后文件，包含content_json列）
    parsed_data = {
        '序号': [1, 2, 3, 4, 5],
        'content_json': [
            json.dumps({
                'content': '智能客服系统使用指南：可以自动回答用户问题，支持多种查询方式，操作简单便捷。',
                'keywords': ['智能客服', '自动回答', '查询'],
                'confidence': 0.95
            }),
            json.dumps({
                'content': '语言支持功能：系统目前支持中文、英文、日文等多种语言，可根据业务需求进行扩展。',
                'keywords': ['语言支持', '中文', '英文', '日文'],
                'confidence': 0.92
            }),
            json.dumps({
                'content': '人工转接操作：用户可在对话中输入"转人工"关键词或点击界面转接按钮转至人工客服。',
                'keywords': ['人工转接', '转人工', '客服'],
                'confidence': 0.88
            }),
            json.dumps({
                'content': '系统性能指标：平均响应时间小于1秒，保证用户获得实时交互体验，性能稳定可靠。',
                'keywords': ['响应时间', '性能', '实时'],
                'confidence': 0.90
            }),
            json.dumps({
                'content': '批量处理能力：系统具备批量处理用户询问的能力，可同时管理多个对话会话，提高服务效率。',
                'keywords': ['批量处理', '多会话', '效率'],
                'confidence': 0.85
            })
        ],
        '处理时间': ['2024-01-01', '2024-01-01', '2024-01-01', '2024-01-01', '2024-01-01'],
        '置信度': [0.95, 0.92, 0.88, 0.90, 0.85]
    }
    
    parsed_df = pd.DataFrame(parsed_data)
    
    return original_df, parsed_df

def test_excel_style_html():
    """测试Excel样式HTML生成功能"""
    tool = KnowledgeComparisonTool()
    
    # 创建模拟数据
    original_df, parsed_df = create_mock_dataframes()
    
    print("原始DataFrame结构:")
    print(f"形状: {original_df.shape}")
    print(f"列名: {list(original_df.columns)}")
    print(original_df.head())
    
    print("\n解析DataFrame结构:")
    print(f"形状: {parsed_df.shape}")
    print(f"列名: {list(parsed_df.columns)}")
    print(parsed_df.head())
    
    # 计算自动评分（基于content_json内容）
    # 先提取content内容用于评分
    original_content = original_df.to_string()
    parsed_content = tool.extract_content_from_parsed_file(parsed_df)
    auto_scores = tool.calculate_automatic_scores(original_content, parsed_content)
    
    print(f"\n自动评分结果:")
    for metric, (score, explanation) in auto_scores.items():
        print(f"  {metric}: {score}分 - {explanation}")
    
    # 生成Excel样式HTML
    html_content = tool.generate_excel_style_html(
        original_df=original_df,
        parsed_df=parsed_df,
        file_name="智能客服知识库对比.xlsx",
        auto_scores=auto_scores,
        current_scores=None
    )
    
    # 保存HTML文件
    html_file_path = os.path.join(os.path.dirname(__file__), "excel_style_comparison.html")
    with open(html_file_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"\nExcel样式HTML文件已生成: {html_file_path}")
    
    # 自动打开浏览器查看
    import webbrowser
    file_url = f"file:///{html_file_path.replace(os.sep, '/')}"
    webbrowser.open(file_url)
    print(f"已自动打开浏览器查看: {file_url}")
    
    return html_file_path

if __name__ == "__main__":
    test_excel_style_html()