# -*- coding: utf-8 -*-
"""
测试content重构功能 - 将content_json中的content按照源文件格式重新组织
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

def create_advanced_mock_dataframes():
    """创建更复杂的模拟数据，测试content解析能力"""
    
    # 创建原始DataFrame（模拟源Excel文件）
    original_data = {
        '问题': [
            '如何重置密码？',
            '忘记用户名怎么办？',
            '账户被锁定如何解锁？',
            '如何绑定手机号？',
            '如何修改个人信息？'
        ],
        '解决方案': [
            '点击登录页面的"忘记密码"链接，输入注册邮箱，按照邮件提示重置密码。',
            '联系客服提供身份证号码和注册手机号，客服会帮助找回用户名。',
            '连续输错密码3次会锁定账户，等待30分钟后自动解锁或联系客服。',
            '登录后进入个人设置，点击手机号绑定，输入手机号并验证验证码。',
            '进入个人中心，点击编辑资料，修改姓名、邮箱等信息后保存。'
        ],
        '分类': ['账户安全', '账户管理', '账户安全', '个人设置', '个人设置'],
        '难度': ['简单', '中等', '中等', '简单', '简单'],
        '状态': ['已解决', '已解决', '已解决', '待更新', '已解决']
    }
    
    original_df = pd.DataFrame(original_data)
    
    # 创建解析后DataFrame，content中包含结构化的信息
    parsed_data = {
        '序号': [1, 2, 3, 4, 5],
        'content_json': [
            json.dumps({
                'content': '问题：密码重置操作；解决方案：通过登录页面忘记密码链接，输入邮箱地址，根据邮件指引完成密码重置流程；分类：账户安全类问题；难度：操作简单；状态：问题已完全解决',
                'keywords': ['密码', '重置', '邮箱'],
                'confidence': 0.95
            }),
            json.dumps({
                'content': '问题：用户名遗忘处理。解决方案：用户需联系客服支持，提供个人身份证件和注册时手机号码，客服验证后协助找回用户名信息。分类：账户管理。难度：中等复杂度。状态：已解决',
                'keywords': ['用户名', '找回', '客服'],
                'confidence': 0.88
            }),
            json.dumps({
                'content': '账户锁定问题：当用户连续3次输入错误密码时系统自动锁定账户。解决方法：等待30分钟系统自动解锁，或直接联系客服人员处理。问题分类：账户安全。操作难度：中等。处理状态：已解决',
                'keywords': ['锁定', '密码错误', '解锁'],
                'confidence': 0.92
            }),
            json.dumps({
                'content': '手机号绑定：用户登录系统后，访问个人设置页面，选择手机号绑定功能，输入手机号码并完成短信验证码验证即可完成绑定。归属分类：个人设置。难度级别：简单。当前状态：待更新',
                'keywords': ['手机号', '绑定', '验证码'],
                'confidence': 0.87
            }),
            json.dumps({
                'content': '个人信息修改步骤：登录进入个人中心页面，点击编辑资料按钮，可修改包括姓名、邮箱地址等个人信息，修改完成后点击保存按钮。问题类型：个人设置。操作难度：简单。解决状态：已解决',
                'keywords': ['个人信息', '修改', '编辑'],
                'confidence': 0.90
            })
        ],
        '处理时间': ['2024-01-15', '2024-01-16', '2024-01-17', '2024-01-18', '2024-01-19'],
        '置信度': [0.95, 0.88, 0.92, 0.87, 0.90]
    }
    
    parsed_df = pd.DataFrame(parsed_data)
    
    return original_df, parsed_df

def test_content_restructure():
    """测试content重构功能"""
    tool = KnowledgeComparisonTool()
    
    # 创建模拟数据
    original_df, parsed_df = create_advanced_mock_dataframes()
    
    print("=" * 80)
    print("原始DataFrame:")
    print("=" * 80)
    print(f"形状: {original_df.shape}")
    print(f"列名: {list(original_df.columns)}")
    print(original_df)
    
    print("\n" + "=" * 80)
    print("解析DataFrame:")
    print("=" * 80)
    print(f"形状: {parsed_df.shape}")
    print(f"列名: {list(parsed_df.columns)}")
    print(parsed_df)
    
    print("\n" + "=" * 80)
    print("测试content重构...")
    print("=" * 80)
    
    # 提取并重构content
    restructured_df = tool.extract_content_as_structured_data(parsed_df, original_df)
    
    print("重构后的DataFrame:")
    print(f"形状: {restructured_df.shape}")
    print(f"列名: {list(restructured_df.columns)}")
    print(restructured_df)
    
    # 计算自动评分
    original_content = original_df.to_string()
    parsed_content = tool.extract_content_from_parsed_file(parsed_df)
    auto_scores = tool.calculate_automatic_scores(original_content, parsed_content)
    
    print(f"\n自动评分结果:")
    for metric, (score, explanation) in auto_scores.items():
        print(f"  {metric}: {score}分 - {explanation}")
    
    # 生成HTML比对页面
    print("\n生成HTML比对页面...")
    html_content = tool.generate_excel_style_html(
        original_df=original_df,
        parsed_df=parsed_df,
        file_name="content重构测试.xlsx",
        auto_scores=auto_scores,
        current_scores=None
    )
    
    # 保存HTML文件
    html_file_path = os.path.join(os.path.dirname(__file__), "content_restructure_comparison.html")
    with open(html_file_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"HTML比对文件已生成: {html_file_path}")
    
    # 自动打开浏览器查看
    import webbrowser
    file_url = f"file:///{html_file_path.replace(os.sep, '/')}"
    webbrowser.open(file_url)
    print(f"已自动打开浏览器查看: {file_url}")
    
    return html_file_path

if __name__ == "__main__":
    test_content_restructure()