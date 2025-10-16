#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PDF处理问题诊断脚本
"""

import os
import sys
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

def check_pdf_libraries():
    """检查PDF相关库的安装状态"""
    print("=" * 50)
    print("检查PDF处理库")
    print("=" * 50)
    
    # 检查PyMuPDF
    try:
        import fitz
        print("[OK] PyMuPDF (fitz) - 可以导入")
        print(f"    版本: {fitz.__version__ if hasattr(fitz, '__version__') else '未知'}")
        has_pymupdf = True
    except ImportError as e:
        print(f"[FAIL] PyMuPDF (fitz) - 导入失败: {e}")
        has_pymupdf = False
    
    # 检查PyPDF2
    try:
        import PyPDF2
        print("[OK] PyPDF2 - 可以导入")
        print(f"    版本: {PyPDF2.__version__ if hasattr(PyPDF2, '__version__') else '未知'}")
        has_pypdf2 = True
    except ImportError as e:
        print(f"[FAIL] PyPDF2 - 导入失败: {e}")
        has_pypdf2 = False
    
    return has_pymupdf, has_pypdf2

def find_pdf_files():
    """查找测试目录中的PDF文件"""
    print("\n" + "=" * 50)
    print("查找PDF文件")
    print("=" * 50)
    
    test_dir = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\output\knowledge_cut_compare"
    
    if not os.path.exists(test_dir):
        print(f"[ERROR] 测试目录不存在: {test_dir}")
        return []
    
    pdf_files = []
    for root, dirs, files in os.walk(test_dir):
        for file in files:
            if file.lower().endswith('.pdf'):
                pdf_path = os.path.join(root, file)
                pdf_files.append(pdf_path)
    
    print(f"找到 {len(pdf_files)} 个PDF文件:")
    for i, pdf_file in enumerate(pdf_files[:5]):  # 只显示前5个
        print(f"  {i+1}. {os.path.basename(pdf_file)}")
        print(f"     路径: {pdf_file}")
    
    if len(pdf_files) > 5:
        print(f"  ... 还有 {len(pdf_files) - 5} 个文件")
    
    return pdf_files

def test_pdf_extraction(pdf_files, has_pymupdf, has_pypdf2):
    """测试PDF内容提取"""
    if not pdf_files:
        print("\n[INFO] 没有PDF文件可测试")
        return
    
    print("\n" + "=" * 50)
    print("测试PDF内容提取")
    print("=" * 50)
    
    # 选择第一个PDF文件进行测试
    test_file = pdf_files[0]
    print(f"测试文件: {os.path.basename(test_file)}")
    
    # 测试PyMuPDF
    if has_pymupdf:
        print("\n--- 测试PyMuPDF ---")
        try:
            import fitz
            doc = fitz.open(test_file)
            print(f"[OK] 文件打开成功，共 {len(doc)} 页")
            
            # 提取第一页文本
            if len(doc) > 0:
                page = doc[0]
                text = page.get_text()[:200]  # 只显示前200字符
                print(f"[OK] 第1页文本预览: {repr(text)}")
            
            doc.close()
        except Exception as e:
            print(f"[FAIL] PyMuPDF测试失败: {e}")
    
    # 测试PyPDF2
    if has_pypdf2:
        print("\n--- 测试PyPDF2 ---")
        try:
            import PyPDF2
            with open(test_file, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                print(f"[OK] 文件打开成功，共 {len(pdf_reader.pages)} 页")
                
                # 提取第一页文本
                if len(pdf_reader.pages) > 0:
                    page = pdf_reader.pages[0]
                    text = page.extract_text()[:200]  # 只显示前200字符
                    print(f"[OK] 第1页文本预览: {repr(text)}")
                    
        except Exception as e:
            print(f"[FAIL] PyPDF2测试失败: {e}")

def test_app_pdf_function():
    """测试应用中的PDF处理函数"""
    print("\n" + "=" * 50)
    print("测试应用PDF处理函数")
    print("=" * 50)
    
    try:
        from complexity_evaluator import extract_pdf_content, HAS_PYMUPDF
        
        print(f"HAS_PYMUPDF 状态: {HAS_PYMUPDF}")
        
        # 找一个PDF文件测试
        pdf_files = find_pdf_files()
        if pdf_files:
            test_file = pdf_files[0]
            print(f"测试文件: {os.path.basename(test_file)}")
            
            # 调用应用的PDF处理函数
            result = extract_pdf_content(test_file)
            print(f"处理结果:")
            print(f"  - 页数: {result.get('pages', 0)}")
            print(f"  - 文本长度: {len(result.get('text', ''))}")
            print(f"  - 图片数量: {len(result.get('images', []))}")
            if 'note' in result:
                print(f"  - 提示信息: {result['note']}")
            
            # 显示文本内容预览
            text_preview = result.get('text', '')[:300]
            print(f"  - 文本预览: {repr(text_preview)}")
            
        else:
            print("[INFO] 没有PDF文件可测试")
            
    except Exception as e:
        print(f"[ERROR] 测试应用PDF函数失败: {e}")
        import traceback
        traceback.print_exc()

def main():
    """主函数"""
    print("PDF处理问题诊断")
    print("=" * 50)
    
    # 检查库
    has_pymupdf, has_pypdf2 = check_pdf_libraries()
    
    # 查找PDF文件
    pdf_files = find_pdf_files()
    
    # 测试PDF提取
    test_pdf_extraction(pdf_files, has_pymupdf, has_pypdf2)
    
    # 测试应用函数
    test_app_pdf_function()
    
    print("\n" + "=" * 50)
    print("诊断总结")
    print("=" * 50)
    
    if not has_pymupdf and not has_pypdf2:
        print("[CRITICAL] 两个PDF库都无法使用！")
        print("建议: pip install PyMuPDF")
    elif not has_pymupdf and has_pypdf2:
        print("[WARNING] PyMuPDF未安装，但PyPDF2可用")
        print("建议: pip install PyMuPDF 以获得更好的PDF支持")
    elif has_pymupdf:
        print("[OK] PDF处理功能正常")
    
    if not pdf_files:
        print("[INFO] 测试目录中没有PDF文件")

if __name__ == '__main__':
    main()