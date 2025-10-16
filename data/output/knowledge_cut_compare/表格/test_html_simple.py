# -*- coding: utf-8 -*-
"""
简单测试HTML生成功能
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

def test_html_generation():
    """测试HTML生成功能"""
    tool = KnowledgeComparisonTool()
    
    # 模拟数据
    original_content = """
这是原始文档内容的示例。
包含多个段落和重要信息。
数据来源于真实的知识库文档。
具有完整的语义结构和逻辑关系。
"""
    
    parsed_content = """
这是解析文档内容的示例。
包含多个段落和重要信息。
数据来源于真实的知识库文档处理后的结果。
具有完整的语义结构。
"""
    
    # 计算自动评分
    auto_scores = tool.calculate_automatic_scores(original_content, parsed_content)
    
    # 生成HTML
    html_content = tool.generate_comparison_html(
        original_content=original_content,
        parsed_content=parsed_content,
        file_name="测试文档.xlsx",
        auto_scores=auto_scores,
        current_scores=None
    )
    
    # 保存HTML文件以便查看
    html_file_path = os.path.join(os.path.dirname(__file__), "test_comparison.html")
    with open(html_file_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"HTML文件已生成: {html_file_path}")
    print("自动评分结果:")
    for metric, (score, explanation) in auto_scores.items():
        print(f"  {metric}: {score}分 - {explanation}")
    
    return html_file_path

if __name__ == "__main__":
    test_html_generation()