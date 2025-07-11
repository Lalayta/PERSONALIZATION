import os
import logging
from fpdf import FPDF

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

def py_to_pdf(py_path, pdf_path):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_font("Courier", size=10)

    filename = os.path.basename(py_path)
    pdf.set_font("Courier", "B", 12)
    pdf.cell(200, 10, txt=f"Filename: {filename}", ln=True)
    pdf.set_font("Courier", size=10)

    with open(py_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.replace('\t', '    ')  # 替换 tab 保证缩进
            pdf.multi_cell(0, 5, txt=line.rstrip())  # 自动换行显示代码

    os.makedirs(os.path.dirname(pdf_path), exist_ok=True)
    pdf.output(pdf_path)


# === 设置输入和输出根目录 ===
input_root = r"D:\project\data\Discop-main"        # 输入根目录：包含所有.py文件的顶层目录
output_root = r"D:\project\knowledgerestesting_lgl\output\代码"        # 输出根目录：希望生成的PDF结构所在路径

# === 遍历并转换 ===
for dirpath, _, filenames in os.walk(input_root):
    for filename in filenames:
        if filename.endswith(".py"):
            # 完整路径
            py_path = os.path.join(dirpath, filename)

            # 相对路径（相对于输入根目录）
            rel_path = os.path.relpath(py_path, input_root)
            pdf_rel_path = rel_path.replace(".py", ".pdf")

            # 最终输出路径
            pdf_path = os.path.join(output_root, pdf_rel_path)

            try:
                py_to_pdf(py_path, pdf_path)
                logging.info(f"✅ 转换成功：{py_path} → {pdf_path}")
            except Exception as e:
                logging.info(f"❌ 转换失败：{py_path}，错误：{e}")
