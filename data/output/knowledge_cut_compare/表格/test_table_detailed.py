# -*- coding: utf-8 -*-
"""
详细测试表格化HTML生成功能
"""
import os
import sys
from dotenv import load_dotenv

# ========== 1. 初始化环境 ==========
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from test_auto_with_html import KnowledgeComparisonTool

def test_detailed_table_generation():
    """测试详细的表格生成功能"""
    tool = KnowledgeComparisonTool()
    
    # 模拟更复杂的数据
    original_content = """
第一章 产品介绍
我们的智能客服系统是一款基于人工智能的客户服务解决方案。
该系统采用最先进的自然语言处理技术，能够理解和回应客户的各种询问。

第二章 核心功能
1. 自动问答：系统可以自动回答常见问题。
2. 人工转接：复杂问题可以转接给人工客服。
3. 情感分析：系统能够分析客户的情感状态。
4. 多语言支持：支持中文、英文等多种语言。

第三章 技术特点
- 深度学习模型：基于Transformer架构的预训练模型。
- 知识图谱：构建了完整的行业知识图谱。
- 实时响应：平均响应时间小于1秒。
- 高可用性：系统可用性达到99.9%以上。
"""
    
    parsed_content = """
产品介绍章节
智能客服系统是基于AI的客户服务解决方案。
系统采用先进的NLP技术，理解和回应客户询问。

核心功能模块
1. 自动问答功能：回答常见问题
2. 人工转接：复杂问题转人工处理
3. 情感分析：分析客户情感
4. 多语言：支持中英文等语言

技术特点说明
- 深度学习：基于Transformer的预训练模型
- 知识图谱：行业知识图谱
- 实时响应：响应时间<1秒
- 高可用：可用性>99.9%
"""
    
    # 计算自动评分
    auto_scores = tool.calculate_automatic_scores(original_content, parsed_content)
    
    # 生成HTML
    html_content = tool.generate_comparison_html(
        original_content=original_content,
        parsed_content=parsed_content,
        file_name="智能客服系统文档.xlsx",
        auto_scores=auto_scores,
        current_scores=None
    )
    
    # 保存HTML文件以便查看
    html_file_path = os.path.join(os.path.dirname(__file__), "detailed_comparison.html")
    with open(html_file_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"详细HTML文件已生成: {html_file_path}")
    print("自动评分结果:")
    for metric, (score, explanation) in auto_scores.items():
        print(f"  {metric}: {score}分 - {explanation}")
    
    # 打开HTML文件查看效果
    import webbrowser
    file_url = f"file:///{html_file_path.replace(os.sep, '/')}"
    webbrowser.open(file_url)
    print(f"已自动打开浏览器查看效果: {file_url}")
    
    return html_file_path

if __name__ == "__main__":
    test_detailed_table_generation()