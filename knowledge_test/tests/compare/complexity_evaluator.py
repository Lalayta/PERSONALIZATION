#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文档复杂度人工评估工具
支持PDF、Word、Excel文件的原始内容展示和复杂度评级
"""

import os
import re
import sys
import json
from datetime import datetime
from typing import List
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify, send_file
import pandas as pd
import docx
import PyPDF2
import openpyxl
from docx.shared import Inches
import base64
from io import BytesIO
import logging

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
    logger.info("PyMuPDF已加载，PDF功能完整")
except ImportError:
    HAS_PYMUPDF = False
    logger.info("PyMuPDF未安装，PDF功能将使用基础模式")

# 加载环境变量和依赖模块
try:
    load_dotenv()
    python_path = os.getenv("PYTHONPATH")
    if python_path and python_path not in sys.path:
        sys.path.insert(0, python_path)
    
    from knowledge_test.utils.get_filepath_list import FilePathUtil
    HAS_FILEPATH_UTIL = True
    logger.info("成功导入 FilePathUtil")
except ImportError as e:
    HAS_FILEPATH_UTIL = False
    logger.warning(f"无法导入 FilePathUtil: {e}，将使用备用方法")

app = Flask(__name__)

# 全局变量
current_file_index = 0
all_files = []
evaluation_results = []

# 复杂度等级定义
COMPLEXITY_LEVELS = {
    'C0': '基础级：结构简单，语言直白，概念单一。如通知、简单说明。',
    'C1': '标准级：结构清晰，语言规范，涉及有限的专业概念。如SOP、基础手册。', 
    'C2': '专业级：结构明确但内容深入，包含大量专业术语和概念，需要领域知识。如技术白皮书、法律条款。',
    'C3': '复杂级：结构可能嵌套或非标准，语言高度精炼或抽象，包含多重逻辑关系和推理。如学术论文、金融模型报告。',
    'C4': '专家级：结构极其复杂或特异，语言充满歧义和隐喻，需要极高的背景知识和逻辑推理能力。如前沿科研、抽象哲学论述。'
}

def resolve_file_paths(input_path: str, extensions: List[str]) -> List[str]:
    """
    根据输入路径解析文件列表，使用knowledge_test项目的方法
    只保留.pdf、.docx 和不以数字开头的.xlsx文件
    """
    if HAS_FILEPATH_UTIL:
        # 使用项目自带的FilePathUtil
        files = []
        if os.path.isdir(input_path):
            files = FilePathUtil.get_file_paths(input_path, extensions=extensions)
        elif os.path.isfile(input_path):
            files = [input_path] if any(input_path.endswith(ext) for ext in extensions) else []

        # 应用项目的过滤规则
        filtered_files = []
        for f in files:
            fname = os.path.basename(f)
            if f.endswith((".pdf", ".docx")):
                filtered_files.append(f)
            elif f.endswith(".xlsx") and not re.match(r"^\d", fname):  # 不是数字开头的xlsx
                filtered_files.append(f)

        return filtered_files
    else:
        # 备用方法：简单的文件遍历
        files = []
        if os.path.isfile(input_path):
            if any(input_path.lower().endswith(ext) for ext in extensions):
                files.append(input_path)
        elif os.path.isdir(input_path):
            for root, dirs, filenames in os.walk(input_path):
                for filename in filenames:
                    if any(filename.lower().endswith(ext) for ext in extensions):
                        files.append(os.path.join(root, filename))
        
        # 应用相同的过滤规则
        filtered_files = []
        for f in files:
            fname = os.path.basename(f)
            if f.endswith((".pdf", ".docx")):
                filtered_files.append(f)
            elif f.endswith(".xlsx") and not re.match(r"^\d", fname):
                filtered_files.append(f)
        
        return sorted(filtered_files)

def extract_pdf_content(file_path):
    """提取PDF内容，包括文本和图片"""
    if not HAS_PYMUPDF:
        # 尝试使用PyPDF2作为备选方案
        try:
            import PyPDF2
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                text_content = ""
                for page_num, page in enumerate(pdf_reader.pages):
                    page_text = page.extract_text()
                    if page_text.strip():
                        text_content += f"\n=== 第 {page_num + 1} 页 ===\n{page_text}\n"
                
                return {
                    'text': text_content if text_content.strip() else '此PDF文件无法提取文本内容',
                    'images': [],
                    'pages': len(pdf_reader.pages),
                    'note': '使用基础PDF处理模式（无图片提取）。安装PyMuPDF可获得完整功能。'
                }
        except Exception as e:
            return {
                'text': f'PDF文件处理失败：{str(e)}\n\n建议安装PyMuPDF以获得更好的PDF支持：pip install PyMuPDF',
                'images': [],
                'pages': 0,
                'note': '基础PDF处理模式失败'
            }
    
    try:
        doc = fitz.open(file_path)
        content = {
            'text': '',
            'images': [],
            'pages': len(doc)
        }
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            
            # 提取文本
            text = page.get_text()
            if text.strip():
                content['text'] += f"\n=== 第 {page_num + 1} 页 ===\n{text}\n"
            
            # 提取图片
            image_list = page.get_images()
            for img_index, img in enumerate(image_list):
                try:
                    xref = img[0]
                    pix = fitz.Pixmap(doc, xref)
                    if pix.n - pix.alpha < 4:  # GRAY or RGB
                        img_data = pix.tobytes("png")
                        img_base64 = base64.b64encode(img_data).decode()
                        content['images'].append({
                            'page': page_num + 1,
                            'index': img_index,
                            'data': f"data:image/png;base64,{img_base64}"
                        })
                    pix = None
                except Exception as e:
                    logger.warning(f"提取PDF图片失败 {file_path} 页{page_num+1} 图{img_index}: {e}")
        
        doc.close()
        return content
    except Exception as e:
        logger.error(f"提取PDF内容失败 {file_path}: {e}")
        return {'text': f'PDF文件读取失败: {str(e)}', 'images': [], 'pages': 0}

def extract_docx_content(file_path):
    """提取Word文档内容"""
    try:
        doc = docx.Document(file_path)
        content = {
            'text': '',
            'images': [],
            'tables': []
        }
        
        # 提取段落
        for para in doc.paragraphs:
            if para.text.strip():
                content['text'] += para.text + '\n'
        
        # 提取表格
        for table_index, table in enumerate(doc.tables):
            table_data = []
            for row in table.rows:
                row_data = [cell.text.strip() for cell in row.cells]
                table_data.append(row_data)
            content['tables'].append({
                'index': table_index,
                'data': table_data
            })
        
        # 提取图片（简化处理）
        for rel in doc.part.rels.values():
            if "image" in rel.target_ref:
                try:
                    image_part = rel.target_part
                    img_data = image_part.blob
                    img_base64 = base64.b64encode(img_data).decode()
                    # 根据文件扩展名确定MIME类型
                    if rel.target_ref.endswith('.png'):
                        mime_type = 'image/png'
                    elif rel.target_ref.endswith('.jpg') or rel.target_ref.endswith('.jpeg'):
                        mime_type = 'image/jpeg'
                    else:
                        mime_type = 'image/png'
                    
                    content['images'].append({
                        'name': rel.target_ref,
                        'data': f"data:{mime_type};base64,{img_base64}"
                    })
                except Exception as e:
                    logger.warning(f"提取Word图片失败 {file_path}: {e}")
        
        return content
    except Exception as e:
        logger.error(f"提取Word内容失败 {file_path}: {e}")
        return {'text': f'Word文件读取失败: {str(e)}', 'images': [], 'tables': []}

def extract_excel_content(file_path):
    """提取Excel内容"""
    try:
        wb = openpyxl.load_workbook(file_path, data_only=True)
        content = {
            'sheets': []
        }
        
        for sheet_name in wb.sheetnames:
            sheet = wb[sheet_name]
            sheet_data = []
            
            # 获取有数据的区域
            if sheet.max_row > 0 and sheet.max_column > 0:
                for row in sheet.iter_rows(min_row=1, max_row=min(sheet.max_row, 100), 
                                         min_col=1, max_col=min(sheet.max_column, 20), 
                                         values_only=True):
                    # 转换None为空字符串，其他值转为字符串
                    row_data = [str(cell) if cell is not None else '' for cell in row]
                    sheet_data.append(row_data)
            
            content['sheets'].append({
                'name': sheet_name,
                'data': sheet_data,
                'max_row': sheet.max_row,
                'max_col': sheet.max_column
            })
        
        wb.close()
        return content
    except Exception as e:
        logger.error(f"提取Excel内容失败 {file_path}: {e}")
        return {'sheets': [{'name': 'Error', 'data': [[f'Excel文件读取失败: {str(e)}']]}]}

@app.route('/')
def index():
    """主页面"""
    global current_file_index, all_files
    
    if not all_files:
        return render_template('setup.html')
    
    if current_file_index >= len(all_files):
        return render_template('complete.html', total=len(all_files))
    
    current_file = all_files[current_file_index]
    file_ext = os.path.splitext(current_file)[1].lower()
    
    # 根据文件类型提取内容
    if file_ext == '.pdf':
        content = extract_pdf_content(current_file)
        file_type = 'pdf'
    elif file_ext == '.docx':
        content = extract_docx_content(current_file)
        file_type = 'docx'
    elif file_ext in ['.xlsx', '.xls']:
        content = extract_excel_content(current_file)
        file_type = 'excel'
    else:
        content = {'text': '不支持的文件格式'}
        file_type = 'unknown'
    
    return render_template('evaluate.html', 
                         file_path=current_file,
                         file_index=current_file_index + 1,
                         total_files=len(all_files),
                         content=content,
                         file_type=file_type,
                         complexity_levels=COMPLEXITY_LEVELS,
                         is_last_file=(current_file_index == len(all_files) - 1))

@app.route('/setup', methods=['POST'])
def setup():
    """设置文件路径"""
    global all_files, current_file_index, evaluation_results
    
    input_path = request.form.get('input_path', '').strip()
    if not input_path or not os.path.exists(input_path):
        return jsonify({'error': '路径不存在'}), 400
    
    all_files = resolve_file_paths(input_path, ['.xlsx', '.docx', '.pdf'])
    if not all_files:
        return jsonify({'error': '在指定路径下未找到支持的文件'}), 400
    
    current_file_index = 0
    evaluation_results = []
    
    return jsonify({'success': True, 'total_files': len(all_files)})

@app.route('/evaluate', methods=['POST'])
def evaluate():
    """保存评估结果并移至下一个文件"""
    global current_file_index, evaluation_results
    
    data = request.get_json()
    
    if current_file_index >= len(all_files):
        return jsonify({'error': '没有更多文件'}), 400
    
    # 保存当前文件的评估结果
    result = {
        'file_path': all_files[current_file_index],
        'complexity_level': data.get('complexity_level'),
        'remarks': data.get('remarks', ''),
        'evaluator': data.get('evaluator', ''),
        'evaluation_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    
    evaluation_results.append(result)
    current_file_index += 1
    
    # 检查是否完成所有文件
    is_complete = current_file_index >= len(all_files)
    
    return jsonify({
        'success': True,
        'is_complete': is_complete,
        'next_file_index': current_file_index,
        'total_files': len(all_files)
    })

@app.route('/export')
def export():
    """导出结果到Excel"""
    global evaluation_results
    
    if not evaluation_results:
        return jsonify({'error': '没有评估数据可导出'}), 400
    
    # 创建DataFrame
    df = pd.DataFrame(evaluation_results)
    
    # 生成文件名
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f'complexity_evaluation_{timestamp}.xlsx'
    filepath = os.path.join(os.getcwd(), filename)
    
    # 导出Excel
    with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='复杂度评估结果', index=False)
        
        # 调整列宽
        worksheet = writer.sheets['复杂度评估结果']
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            worksheet.column_dimensions[column_letter].width = adjusted_width
    
    return send_file(filepath, as_attachment=True, download_name=filename)

@app.route('/reset')
def reset():
    """重置评估"""
    global current_file_index, all_files, evaluation_results
    current_file_index = 0
    all_files = []
    evaluation_results = []
    return jsonify({'success': True})

if __name__ == '__main__':
    # 创建模板目录
    template_dir = os.path.join(os.path.dirname(__file__), 'templates')
    if not os.path.exists(template_dir):
        os.makedirs(template_dir)
    
    app.run(debug=True, host='127.0.0.1', port=5000)