#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试文件过滤功能
验证数字开头的xlsx文件是否被正确过滤
"""

import os
import sys
import tempfile
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

# 导入优化后的函数
from complexity_evaluator import resolve_file_paths

def create_test_files():
    """创建测试文件"""
    test_dir = tempfile.mkdtemp()
    print(f"创建测试目录: {test_dir}")
    
    # 创建测试文件列表
    test_files = [
        "report.pdf",           # 应该包含
        "document.docx",        # 应该包含
        "data.xlsx",           # 应该包含
        "123report.xlsx",      # 应该被过滤
        "456_data.xlsx",       # 应该被过滤
        "789summary.xlsx",     # 应该被过滤
        "normal_file.xlsx",    # 应该包含
        "test123.xlsx",        # 应该包含（不是数字开头）
        "output.txt"           # 应该被过滤（不支持的格式）
    ]
    
    # 创建空文件
    for filename in test_files:
        filepath = os.path.join(test_dir, filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write("测试内容")
    
    return test_dir, test_files

def test_filtering():
    """测试文件过滤功能"""
    print("=" * 50)
    print("测试文件过滤功能")
    print("=" * 50)
    
    # 创建测试文件
    test_dir, all_files = create_test_files()
    
    print(f"\n创建的测试文件:")
    for f in all_files:
        print(f"  - {f}")
    
    # 测试文件过滤
    print(f"\n使用 resolve_file_paths 扫描...")
    filtered_files = resolve_file_paths(test_dir, [".xlsx", ".docx", ".pdf"])
    
    print(f"\n过滤后的文件:")
    for f in filtered_files:
        print(f"  - {os.path.basename(f)}")
    
    # 预期结果
    expected_files = [
        "data.xlsx",
        "document.docx", 
        "normal_file.xlsx",
        "report.pdf",
        "test123.xlsx"
    ]
    
    print(f"\n预期结果:")
    for f in expected_files:
        print(f"  - {f}")
    
    # 验证结果
    actual_basenames = [os.path.basename(f) for f in filtered_files]
    actual_basenames.sort()
    expected_files.sort()
    
    print(f"\n验证结果:")
    if actual_basenames == expected_files:
        print("[SUCCESS] 文件过滤功能正常工作！")
        print(f"✓ 正确过滤了数字开头的xlsx文件")
        print(f"✓ 保留了pdf、docx和正常的xlsx文件")
        print(f"✓ 过滤了不支持的文件格式")
    else:
        print("[FAIL] 文件过滤功能有问题")
        print(f"实际结果: {actual_basenames}")
        print(f"预期结果: {expected_files}")
        
        # 详细对比
        missing = set(expected_files) - set(actual_basenames)
        extra = set(actual_basenames) - set(expected_files)
        
        if missing:
            print(f"缺少文件: {missing}")
        if extra:
            print(f"多余文件: {extra}")
    
    # 清理测试目录
    import shutil
    shutil.rmtree(test_dir)
    print(f"\n清理测试目录: {test_dir}")

if __name__ == '__main__':
    try:
        test_filtering()
    except Exception as e:
        print(f"测试出错: {e}")
        import traceback
        traceback.print_exc()