#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简单测试脚本，验证应用是否能正常启动
"""

import os
import sys
import tempfile
from datetime import datetime

def test_dependencies():
    """测试依赖库是否正确安装"""
    print("测试依赖库...")
    
    required_modules = [
        'flask',
        'pandas', 
        'docx',
        'PyPDF2',
        'openpyxl',
        'dotenv'
    ]
    
    optional_modules = [
        'fitz'  # PyMuPDF - PDF高级功能
    ]
    
    missing_modules = []
    
    for module in required_modules:
        try:
            __import__(module)
            print(f"[OK] {module}")
        except ImportError:
            print(f"[FAIL] {module}")
            missing_modules.append(module)
    
    # 检查可选模块
    print("\n检查可选模块...")
    for module in optional_modules:
        try:
            __import__(module)
            print(f"[OK] {module}")
        except ImportError:
            print(f"[OPTIONAL] {module} - PDF高级功能将不可用")
    
    if missing_modules:
        print(f"\n缺少必需模块: {', '.join(missing_modules)}")
        print("请运行: pip install -r requirements.txt")
        return False
    
    print("所有必需依赖库检查通过！")
    return True

def test_file_functions():
    """测试文件处理函数"""
    print("\n测试文件处理函数...")
    
    try:
        from complexity_evaluator import resolve_file_paths
        
        # 测试resolve_file_paths函数
        current_dir = os.path.dirname(__file__)
        files = resolve_file_paths(current_dir, ['.py', '.md'])
        
        print(f"[OK] resolve_file_paths 找到 {len(files)} 个文件")
        
        # 显示找到的文件（前5个）
        for i, file in enumerate(files[:5]):
            print(f"  - {os.path.basename(file)}")
            
        return True
        
    except Exception as e:
        print(f"[FAIL] 文件处理函数测试失败: {e}")
        return False

def test_flask_app():
    """测试Flask应用基本功能"""
    print("\n测试Flask应用...")
    
    try:
        from complexity_evaluator import app
        
        # 测试应用配置
        print("[OK] Flask应用导入成功")
        
        # 创建测试客户端
        with app.test_client() as client:
            # 测试主页（应该跳转到设置页面）
            response = client.get('/')
            print(f"[OK] 主页响应状态: {response.status_code}")
            
            # 测试重置接口
            response = client.get('/reset')
            print(f"[OK] 重置接口响应状态: {response.status_code}")
            
        return True
        
    except Exception as e:
        print(f"[FAIL] Flask应用测试失败: {e}")
        return False

def test_template_files():
    """检查模板文件是否存在"""
    print("\n检查模板文件...")
    
    template_dir = os.path.join(os.path.dirname(__file__), 'templates')
    required_templates = [
        'base.html',
        'setup.html', 
        'evaluate.html',
        'complete.html'
    ]
    
    missing_templates = []
    
    for template in required_templates:
        template_path = os.path.join(template_dir, template)
        if os.path.exists(template_path):
            print(f"[OK] {template}")
        else:
            print(f"[FAIL] {template}")
            missing_templates.append(template)
    
    if missing_templates:
        print(f"\n缺少模板文件: {', '.join(missing_templates)}")
        return False
    
    print("所有模板文件检查通过！")
    return True

def main():
    """主测试函数"""
    print("=" * 50)
    print("文档复杂度评估工具 - 测试脚本")
    print("=" * 50)
    
    tests = [
        ("依赖库检查", test_dependencies),
        ("模板文件检查", test_template_files),
        ("文件处理函数", test_file_functions),
        ("Flask应用", test_flask_app)
    ]
    
    passed = 0
    total = len(tests)
    
    for name, test_func in tests:
        print(f"\n--- {name} ---")
        try:
            if test_func():
                passed += 1
            else:
                print(f"[FAIL] {name} 测试失败")
        except Exception as e:
            print(f"[ERROR] {name} 测试出错: {e}")
    
    print("\n" + "=" * 50)
    print(f"测试结果: {passed}/{total} 项通过")
    
    if passed == total:
        print("[SUCCESS] 所有测试通过！可以启动应用了。")
        print("\n启动命令:")
        print("python start_evaluator.py")
    else:
        print("[WARNING] 部分测试失败，请检查配置和依赖。")
    
    print("=" * 50)

if __name__ == '__main__':
    main()