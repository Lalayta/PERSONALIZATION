#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
验证PDF功能修复效果的测试脚本
"""

import os
import sys
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

def test_pdf_processing():
    """测试PDF处理功能"""
    print("=" * 60)
    print("测试PDF处理功能修复")
    print("=" * 60)
    
    try:
        from complexity_evaluator import extract_pdf_content, HAS_PYMUPDF
        
        print(f"HAS_PYMUPDF状态: {HAS_PYMUPDF}")
        
        # 使用诊断中找到的PDF文件
        test_file = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\output\knowledge_cut_compare\Charles\AIdept-230183748-170425-1707-24\AIdept-230183748-170425-1707-24.pdf"
        
        if not os.path.exists(test_file):
            print(f"[ERROR] 测试文件不存在: {test_file}")
            return
        
        print(f"测试文件: {os.path.basename(test_file)}")
        print("开始处理...")
        
        result = extract_pdf_content(test_file)
        
        print("\n处理结果:")
        print("-" * 40)
        print(f"页数: {result.get('pages', 0)}")
        print(f"文本长度: {len(result.get('text', ''))}")
        print(f"图片数量: {len(result.get('images', []))}")
        
        if 'note' in result:
            print(f"提示信息: {result['note']}")
        else:
            print("提示信息: 使用完整PyMuPDF功能")
        
        # 显示文本内容样例
        text = result.get('text', '')
        if text:
            print("\n文本内容预览:")
            print("-" * 40)
            lines = text.split('\n')[:10]  # 显示前10行
            for i, line in enumerate(lines, 1):
                if line.strip():
                    print(f"{i:2d}: {line[:80]}{'...' if len(line) > 80 else ''}")
        
        # 判断处理是否成功
        if result.get('pages', 0) > 0:
            if HAS_PYMUPDF and 'note' not in result:
                print("\n[SUCCESS] PDF功能完全正常 - 使用PyMuPDF")
            elif HAS_PYMUPDF and result.get('note'):
                print(f"\n[INFO] PDF功能正常 - {result['note']}")
            else:
                print("\n[WARNING] PDF功能使用备选方案")
        else:
            print("\n[ERROR] PDF处理失败")
            
    except Exception as e:
        print(f"[ERROR] 测试失败: {e}")
        import traceback
        traceback.print_exc()

def main():
    print("PDF功能修复验证")
    test_pdf_processing()

if __name__ == '__main__':
    main()