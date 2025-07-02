import os
from docx import Document
import PyPDF2

def count_chars_in_docx(file_path):
    try:
        doc = Document(file_path)
        text = '\n'.join([para.text for para in doc.paragraphs])
        return len(text)
    except Exception as e:
        print(f"处理 Word 文件失败：{file_path}，错误：{e}")
        return 0

def count_chars_in_pdf(file_path):
    try:
        with open(file_path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            text = ''
            for page in reader.pages:
                text += page.extract_text() or ''
            return len(text)
    except Exception as e:
        print(f"处理 PDF 文件失败：{file_path}，错误：{e}")
        return 0

def count_chars_in_folder(folder_path):
    total_chars = 0
    for root, dirs, files in os.walk(folder_path):
        for file in files:
            file_path = os.path.join(root, file)
            if file.lower().endswith('.docx'):
                total_chars += count_chars_in_docx(file_path)
            elif file.lower().endswith('.pdf'):
                total_chars += count_chars_in_pdf(file_path)
    return total_chars

# 示例用法
folder_path = r'D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\input\II\wiki\知识库评测数据集V2.0'  # 替换为你实际的路径
total = count_chars_in_folder(folder_path)
print(f"总字符数：{total}")
