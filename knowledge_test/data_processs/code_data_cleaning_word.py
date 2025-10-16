import os
import logging
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

def set_paragraph_spacing(paragraph, line_spacing=12, space_after=0):
    """
    设置段落行间距和段后间距。
    """
    p = paragraph.paragraph_format
    p.line_spacing = Pt(line_spacing)     # 行间距（固定值）
    p.space_after = Pt(space_after)       # 段后间距为 0

def py_to_docx(py_path, docx_path):
    """
    将单个 .py 文件转换为 .docx 文件，使用 Times New Roman 字体，缩小行间距。
    """
    document = Document()

    # 设置正文样式为 Times New Roman, 10pt
    style = document.styles['Normal']
    font = style.font
    font.name = 'Times New Roman'
    font.size = Pt(10)

    # 添加文件名作为标题
    filename = os.path.basename(py_path)
    heading = document.add_heading(f'Filename: {filename}', level=1)
    set_paragraph_spacing(heading, line_spacing=12, space_after=6)

    # 添加代码内容
    with open(py_path, 'r', encoding='utf-8') as f:
        for line in f:
            paragraph = document.add_paragraph()
            run = paragraph.add_run(line.rstrip('\n'))
            run.font.name = 'Times New Roman'
            run.font.size = Pt(10)
            set_paragraph_spacing(paragraph, line_spacing=20, space_after=0)

    # 确保输出目录存在
    os.makedirs(os.path.dirname(docx_path), exist_ok=True)
    document.save(docx_path)
    logging.info(f"✅ 转换成功：{py_path} → {docx_path}")

def batch_convert_py_to_docx(input_root, output_root):
    """
    批量转换所有 .py 文件到 .docx，保持原始目录结构。
    """
    for dirpath, _, filenames in os.walk(input_root):
        for filename in filenames:
            if filename.endswith(".py"):
                py_path = os.path.join(dirpath, filename)
                rel_path = os.path.relpath(py_path, input_root)
                docx_rel_path = rel_path.replace(".py", ".docx")
                docx_path = os.path.join(output_root, docx_rel_path)

                try:
                    py_to_docx(py_path, docx_path)
                except Exception as e:
                    logging.info(f"❌ 转换失败：{py_path}，错误：{e}")

# === 输入输出目录 ===
input_root = r"D:\project\data\Discop-main"
output_root = r"D:\project\knowledgerestesting_lgl\output\代码\WORD"

# === 开始转换 ===
if __name__ == "__main__":
    batch_convert_py_to_docx(input_root, output_root)
