import os
import uuid
import requests
import json
from pathlib import Path

def test_upload(path):
    """
    文件上传函数（支持文件夹和文件类型过滤）
    
    参数：
    path - 文件或文件夹路径
    filelabel - 文档标签（generic/structured）
    storage - 存储形式（qa/knowledge）
    mode - 处理模式
    
    返回：
    单个文件：返回上传结果字典
    文件夹：返回成功上传的文件结果列表
    """
    # 允许上传的文件类型
    ALLOWED_EXTENSIONS = {'pdf', 'docx'}

    def process_single_file(file_path):
        """处理单个文件的上传逻辑"""
        try:
            file_path = Path(file_path)
            
            # 验证文件类型
            ext = file_path.suffix.lower()
            if ext not in {'.pdf', '.docx'}:
                print(f"文件 {file_path.name} 类型不支持，已跳过")
                return None

        except Exception as e:
            print(f"处理文件 {file_path.name} 时发生异常：{str(e)}")
            return None

    # 主逻辑
    try:
        target_path = Path(path)
        
        # 路径存在性检查
        if not target_path.exists():
            raise FileNotFoundError(f"路径不存在：{path}")

        # 处理单个文件
        if target_path.is_file():
            if target_path.suffix.lower() in ALLOWED_EXTENSIONS:
                return process_single_file(target_path)
            print(f"文件类型 {target_path.suffix} 不支持")
            return None

        # 处理文件夹
        elif target_path.is_dir():
            success_files = []
            print(f"开始处理目录：{target_path}")

            # 遍历所有文件（包含子目录）
            for file_path in target_path.rglob('*'):
                if file_path.is_file() and file_path.suffix.lower() in ALLOWED_EXTENSIONS:
                    if result := process_single_file(file_path):
                        success_files.append(result)
            
            print(f"目录处理完成，共上传 {len(success_files)} 个文件")
            return success_files

        else:
            print("未知路径类型")
            return None

    except Exception as e:
        print(f"上传过程发生错误：{str(e)}")
        return None
    

if __name__=="__main__":
    """
    filelabel: 通用文档或者结构化文档,generic和structured,当前只支持generic;
    storage: 存储方式,qa和knowledge,问答类型的文档使用qa,其他使用knowledge;
    mode: 模式选择,0代表原生,1代表过视觉大模型;

    mode对不同文件可选项不同:
    docx和doc只支持0
    图片和pptx,ppt,pdf都支持
    """
        
    path = "D:\\Users\\zhuli1001\\pyprojects\\knowledgetesting\\knowledgeGen\\input\II\\aiTesting\\word"

    resultes = test_upload(path)
    print(resultes)
