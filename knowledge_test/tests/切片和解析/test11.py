import os
import re
import shutil
from pathlib import Path

def extract_common_name(filename):
    """
    从文件名中提取共同标识部分
    PDF文件名格式: 【创新线3月】买家背调.pdf → 提取"创新线3月_买家背调"
    Excel文件名格式: 54464__创新线3月_买家背调.xlsx → 提取"创新线3月_买家背调"
    """
    # 处理PDF文件名
    if filename.endswith('.pdf'):
        match = re.search(r'【(.*?)】(.*?)\.pdf', filename)
        if match:
            return f"{match.group(1)}_{match.group(2)}"
    
    # 处理Excel文件名
    elif filename.endswith(('.xlsx', '.xls')):
        # 匹配数字+下划线+内容+扩展名的模式
        match = re.search(r'\d+_*(.*?)(\.xlsx|\.xls)$', filename)
        if match:
            return match.group(1)
    
    return None

def organize_files(dir_a, dir_b, output_base_dir):
    """
    整理文件到对应目录
    :param dir_a: PDF文件目录
    :param dir_b: Excel文件目录
    :param output_base_dir: 输出基础目录
    """
    # 确保输出目录存在
    Path(output_base_dir).mkdir(exist_ok=True)
    
    # 获取所有文件并提取共同名称
    pdf_files = {}
    excel_files = {}
    
    # 处理PDF文件
    for filename in os.listdir(dir_a):
        if filename.endswith('.pdf'):
            common_name = extract_common_name(filename)
            if common_name:
                pdf_files[common_name] = os.path.join(dir_a, filename)
    
    # 处理Excel文件
    for filename in os.listdir(dir_b):
        if filename.endswith(('.xlsx', '.xls')):
            common_name = extract_common_name(filename)
            if common_name:
                excel_files[common_name] = os.path.join(dir_b, filename)
    
    # 创建目录并复制文件
    for common_name in set(list(pdf_files.keys()) + list(excel_files.keys())):
        # 创建目标目录
        target_dir = os.path.join(output_base_dir, common_name)
        os.makedirs(target_dir, exist_ok=True)
        
        # 复制PDF文件
        if common_name in pdf_files:
            pdf_src = pdf_files[common_name]
            pdf_dst = os.path.join(target_dir, os.path.basename(pdf_src))
            shutil.copy2(pdf_src, pdf_dst)
            print(f"已复制PDF文件: {pdf_src} -> {pdf_dst}")
        
        # 复制Excel文件
        if common_name in excel_files:
            excel_src = excel_files[common_name]
            excel_dst = os.path.join(target_dir, os.path.basename(excel_src))
            shutil.copy2(excel_src, excel_dst)
            print(f"已复制Excel文件: {excel_src} -> {excel_dst}")

if __name__ == "__main__":
    # 配置目录路径
    dir_a = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\input\wiki平台\需求文档"
    dir_b = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\output\knowledge_cut"
    output_base_dir = r"C:\Users\zhuli1001\Desktop\test1"
    
    # 检查目录是否存在
    if not os.path.isdir(dir_a):
        print(f"错误: 目录A '{dir_a}' 不存在")
    elif not os.path.isdir(dir_b):
        print(f"错误: 目录B '{dir_b}' 不存在")
    else:
        organize_files(dir_a, dir_b, output_base_dir)
        print("文件整理完成!")


# pdf_dir = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\input\wiki平台\需求文档"          # 第一个目录，存放 docx
# excel_dir = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\output\knowledge_cut" # 第二个目录，存放 excel
# output_dir = r"C:\Users\zhuli1001\Desktop\test1"


