#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文档复杂度评估工具维护脚本
用于检查和修复常见问题
"""

import os
import sys
import json
import subprocess
from datetime import datetime

def check_file_structure():
    """检查文件结构完整性"""
    print("=" * 50)
    print("检查文件结构...")
    print("=" * 50)
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    # 必需文件
    required_files = {
        'complexity_evaluator.py': '主应用程序',
        'start_evaluator.py': '启动脚本',
        'requirements.txt': '依赖配置',
        '.env': '环境配置'
    }
    
    # 必需目录和文件
    required_structure = {
        'templates/': {
            'base.html': '基础模板',
            'setup.html': '设置页面',
            'evaluate.html': '评估页面',
            'complete.html': '完成页面'
        }
    }
    
    issues = []
    
    # 检查文件
    for filename, desc in required_files.items():
        filepath = os.path.join(base_dir, filename)
        if os.path.exists(filepath):
            print(f"[OK] {filename} - {desc}")
        else:
            print(f"[MISSING] {filename} - {desc}")
            issues.append(f"缺少文件: {filename}")
    
    # 检查目录结构
    for dirname, files in required_structure.items():
        dirpath = os.path.join(base_dir, dirname)
        if os.path.exists(dirpath):
            print(f"[OK] 目录 {dirname}")
            
            for filename, desc in files.items():
                filepath = os.path.join(dirpath, filename)
                if os.path.exists(filepath):
                    print(f"  [OK] {filename} - {desc}")
                else:
                    print(f"  [MISSING] {filename} - {desc}")
                    issues.append(f"缺少文件: {dirname}{filename}")
        else:
            print(f"[MISSING] 目录 {dirname}")
            issues.append(f"缺少目录: {dirname}")
    
    return issues

def check_dependencies():
    """检查Python依赖"""
    print("\n" + "=" * 50)
    print("检查Python依赖...")
    print("=" * 50)
    
    # 读取requirements.txt
    req_file = os.path.join(os.path.dirname(__file__), 'requirements.txt')
    if not os.path.exists(req_file):
        print("[ERROR] requirements.txt 不存在")
        return ["requirements.txt 不存在"]
    
    issues = []
    
    try:
        with open(req_file, 'r', encoding='utf-8') as f:
            requirements = [line.strip() for line in f if line.strip() and not line.startswith('#')]
        
        print(f"找到 {len(requirements)} 个依赖包:")
        
        for req in requirements:
            package = req.split('==')[0].split('>=')[0].split('<=')[0]
            try:
                __import__(package.replace('-', '_'))
                print(f"[OK] {req}")
            except ImportError:
                print(f"[MISSING] {req}")
                issues.append(f"缺少依赖: {req}")
                
    except Exception as e:
        print(f"[ERROR] 读取requirements.txt失败: {e}")
        issues.append(f"读取requirements.txt失败: {e}")
    
    return issues

def check_environment():
    """检查环境配置"""
    print("\n" + "=" * 50)
    print("检查环境配置...")
    print("=" * 50)
    
    issues = []
    
    # 检查.env文件
    env_file = os.path.join(os.path.dirname(__file__), '.env')
    if os.path.exists(env_file):
        print("[OK] .env 文件存在")
        try:
            with open(env_file, 'r', encoding='utf-8') as f:
                env_content = f.read()
                if 'PYTHONPATH' in env_content:
                    print("[OK] PYTHONPATH 已配置")
                else:
                    print("[WARNING] PYTHONPATH 未配置")
                    issues.append("PYTHONPATH 未在.env中配置")
        except Exception as e:
            print(f"[ERROR] 读取.env失败: {e}")
            issues.append(f"读取.env失败: {e}")
    else:
        print("[MISSING] .env 文件不存在")
        issues.append(".env 文件不存在")
    
    # 检查知识库工具
    try:
        from dotenv import load_dotenv
        load_dotenv()
        python_path = os.getenv("PYTHONPATH")
        if python_path and python_path in sys.path:
            print("[OK] PYTHONPATH 环境变量正确")
        else:
            print("[WARNING] PYTHONPATH 环境变量可能有问题")
            issues.append("PYTHONPATH 环境变量配置有问题")
            
        try:
            from knowledge_test.utils.get_filepath_list import FilePathUtil
            print("[OK] FilePathUtil 可以导入")
        except ImportError as e:
            print(f"[WARNING] FilePathUtil 导入失败: {e}")
            issues.append("FilePathUtil 导入失败，将使用备用方法")
            
    except Exception as e:
        print(f"[ERROR] 环境检查失败: {e}")
        issues.append(f"环境检查失败: {e}")
    
    return issues

def auto_fix_issues():
    """尝试自动修复一些常见问题"""
    print("\n" + "=" * 50)
    print("尝试自动修复问题...")
    print("=" * 50)
    
    fixes_applied = []
    
    # 修复.env文件
    env_file = os.path.join(os.path.dirname(__file__), '.env')
    if not os.path.exists(env_file):
        try:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            with open(env_file, 'w', encoding='utf-8') as f:
                f.write(f"PYTHONPATH={current_dir}\n")
            print("[FIXED] 创建了.env文件")
            fixes_applied.append("创建.env文件")
        except Exception as e:
            print(f"[FAIL] 无法创建.env文件: {e}")
    
    # 尝试安装缺失的依赖
    req_file = os.path.join(os.path.dirname(__file__), 'requirements.txt')
    if os.path.exists(req_file):
        try:
            answer = input("\n是否尝试自动安装缺失的依赖? (y/N): ").lower().strip()
            if answer in ['y', 'yes']:
                print("正在安装依赖...")
                result = subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', req_file], 
                                      capture_output=True, text=True, timeout=300)
                if result.returncode == 0:
                    print("[FIXED] 依赖安装成功")
                    fixes_applied.append("安装Python依赖")
                else:
                    print(f"[FAIL] 依赖安装失败: {result.stderr}")
        except Exception as e:
            print(f"[FAIL] 依赖安装出错: {e}")
    
    return fixes_applied

def generate_report():
    """生成维护报告"""
    print("\n" + "=" * 50)
    print("生成维护报告...")
    print("=" * 50)
    
    # 收集所有问题
    file_issues = check_file_structure()
    dep_issues = check_dependencies()  
    env_issues = check_environment()
    
    all_issues = file_issues + dep_issues + env_issues
    
    # 尝试修复
    fixes = auto_fix_issues()
    
    # 生成报告
    report = {
        'timestamp': datetime.now().isoformat(),
        'issues': {
            'file_structure': file_issues,
            'dependencies': dep_issues,
            'environment': env_issues,
            'total_issues': len(all_issues)
        },
        'fixes_applied': fixes,
        'status': 'healthy' if len(all_issues) == 0 else 'needs_attention'
    }
    
    # 保存报告
    report_file = os.path.join(os.path.dirname(__file__), 'maintenance_report.json')
    try:
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f"[OK] 报告已保存到: {report_file}")
    except Exception as e:
        print(f"[ERROR] 无法保存报告: {e}")
    
    # 显示摘要
    print("\n" + "=" * 50)
    print("维护摘要")
    print("=" * 50)
    
    if report['status'] == 'healthy':
        print("[SUCCESS] 系统状态良好，无需修复")
    else:
        print(f"[ATTENTION] 发现 {report['issues']['total_issues']} 个问题")
        
        if file_issues:
            print(f"  - 文件结构问题: {len(file_issues)} 个")
        if dep_issues:
            print(f"  - 依赖问题: {len(dep_issues)} 个")  
        if env_issues:
            print(f"  - 环境配置问题: {len(env_issues)} 个")
    
    if fixes:
        print(f"\n已应用 {len(fixes)} 个修复:")
        for fix in fixes:
            print(f"  - {fix}")
    
    return report

def main():
    """主函数"""
    print("文档复杂度评估工具 - 维护脚本")
    print(f"运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        report = generate_report()
        
        if report['status'] == 'needs_attention' and report['issues']['total_issues'] > len(report.get('fixes_applied', [])):
            print(f"\n仍有未解决的问题，请手动检查:")
            print("1. 确保所有必需文件和目录存在")
            print("2. 运行: pip install -r requirements.txt")
            print("3. 检查.env文件中的PYTHONPATH配置")
            print("4. 确保knowledge_test项目路径正确")
    
    except KeyboardInterrupt:
        print("\n\n维护脚本已取消")
    except Exception as e:
        print(f"\n维护脚本出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    main()