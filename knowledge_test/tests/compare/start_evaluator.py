#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文档复杂度评估工具启动脚本
"""

import os
import sys
import webbrowser
import time
from threading import Timer

def open_browser():
    """延迟打开浏览器"""
    webbrowser.open('http://127.0.0.1:5000')

def install_pymupdf():
    """尝试安装PyMuPDF"""
    try:
        import subprocess
        print("\n[INFO] 正在尝试安装PyMuPDF以获得完整PDF功能...")
        result = subprocess.run([sys.executable, '-m', 'pip', 'install', 'PyMuPDF'], 
                              capture_output=True, text=True, timeout=120)
        if result.returncode == 0:
            print("[OK] PyMuPDF安装成功!")
            return True
        else:
            print(f"[WARNING] PyMuPDF安装失败: {result.stderr}")
            return False
    except Exception as e:
        print(f"[WARNING] 无法自动安装PyMuPDF: {e}")
        return False

def check_dependencies():
    """检查依赖库"""
    print("检查依赖库...")
    
    # 必需依赖
    required_deps = {
        'flask': 'Flask',
        'pandas': 'pandas', 
        'docx': 'python-docx',
        'PyPDF2': 'PyPDF2',
        'openpyxl': 'openpyxl',
        'dotenv': 'python-dotenv'
    }
    
    missing_required = []
    for module, package in required_deps.items():
        try:
            __import__(module)
            print(f"[OK] {package}")
        except ImportError:
            print(f"[FAIL] {package}")
            missing_required.append(package)
    
    if missing_required:
        print(f"\n[ERROR] 缺少必需依赖: {', '.join(missing_required)}")
        print("请运行: pip install -r requirements.txt")
        return False
    
    # 可选依赖 - PyMuPDF
    try:
        import fitz
        print("[OK] PyMuPDF - PDF功能完整")
    except ImportError:
        print("[OPTIONAL] PyMuPDF - PDF功能将受限")
        
        # 询问是否安装
        try:
            answer = input("\n是否尝试安装PyMuPDF以获得完整PDF功能? (y/N): ").lower().strip()
            if answer in ['y', 'yes']:
                if install_pymupdf():
                    print("[OK] 重新启动程序以应用更改")
                else:
                    print("[INFO] 将继续使用受限的PDF功能")
                    time.sleep(2)
            else:
                print("[INFO] 将继续使用受限的PDF功能")
        except KeyboardInterrupt:
            print("\n[INFO] 跳过PyMuPDF安装")
    
    return True

def check_environment():
    """检查环境配置"""
    print("\n检查环境配置...")
    
    # 检查.env文件
    env_file = os.path.join(os.path.dirname(__file__), '.env')
    if os.path.exists(env_file):
        print("[OK] .env文件存在")
    else:
        print("[WARNING] .env文件不存在，将创建默认配置")
        try:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            with open(env_file, 'w', encoding='utf-8') as f:
                f.write(f"PYTHONPATH={current_dir}\n")
            print(f"[OK] 已创建.env文件: {env_file}")
        except Exception as e:
            print(f"[WARNING] 无法创建.env文件: {e}")
    
    # 检查模板目录
    template_dir = os.path.join(os.path.dirname(__file__), 'templates')
    if os.path.exists(template_dir):
        print("[OK] 模板目录存在")
        
        # 检查必要的模板文件
        required_templates = ['base.html', 'setup.html', 'evaluate.html', 'complete.html']
        missing_templates = []
        for template in required_templates:
            template_path = os.path.join(template_dir, template)
            if not os.path.exists(template_path):
                missing_templates.append(template)
        
        if missing_templates:
            print(f"[ERROR] 缺少模板文件: {', '.join(missing_templates)}")
            return False
        else:
            print("[OK] 所有模板文件存在")
    else:
        print("[ERROR] 模板目录不存在")
        return False
    
    return True

def main():
    """主函数"""
    print("=" * 60)
    print("文档复杂度评估工具")
    print("=" * 60)
    print("启动中...")
    
    # 检查依赖
    if not check_dependencies():
        input("\n按任意键退出...")
        sys.exit(1)
    
    # 检查环境
    if not check_environment():
        input("\n按任意键退出...")
        sys.exit(1)
    
    print("\n[OK] 环境检查完成")
    
    # 尝试导入主应用
    try:
        from complexity_evaluator import app, HAS_FILEPATH_UTIL
        
        if HAS_FILEPATH_UTIL:
            print("[OK] 已集成knowledge_test项目的FilePathUtil")
        else:
            print("[INFO] 使用备用文件扫描方法")
            
    except ImportError as e:
        print(f"[ERROR] 无法导入主应用: {e}")
        input("\n按任意键退出...")
        sys.exit(1)
    
    print("\n启动Web服务器...")
    print("访问地址: http://127.0.0.1:5000")
    print("按 Ctrl+C 停止服务器")
    print("=" * 60)
    
    # 延迟3秒后打开浏览器
    Timer(3.0, open_browser).start()
    
    # 启动Flask应用
    try:
        app.run(debug=False, host='127.0.0.1', port=5000)
    except KeyboardInterrupt:
        print("\n\n[INFO] 服务器已停止")
    except Exception as e:
        print(f"\n[ERROR] 服务器启动失败: {e}")
        input("按任意键退出...")

if __name__ == '__main__':
    main()