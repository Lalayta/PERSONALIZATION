"""
文档内容提取工具
功能：从Word/PDF/Markdown文件中提取结构化内容
"""

import os
import re
import logging
from pathlib import Path
from typing import Dict, List, Union
from dataclasses import dataclass

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

try:
    from docx import Document
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    import pdfplumber
except ImportError:
    logging.info("请先安装依赖：pip install python-docx pdfplumber")
    exit()

@dataclass
class DocumentContent:
    """文档内容结构化容器"""
    text: List[str]
    links: List[Dict[str, str]]
    tables: List[List[List[str]]]
    images: List[Dict[str, str]]

class DocumentReader:
    def __init__(self, raise_errors: bool = False):
        self.raise_errors = raise_errors
    
    def read(self, file_path: Union[str, Path]) -> DocumentContent:
        """读取文档主入口"""
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在：{file_path}")

        ext = file_path.suffix.lower()
        handler = {
            '.docx': self._read_docx,
            '.pdf': self._read_pdf,
            '.md': self._read_markdown
        }.get(ext)

        if not handler:
            raise ValueError(f"不支持的文件格式：{ext}")

        try:
            return handler(file_path)
        except Exception as e:
            if self.raise_errors:
                raise
            logging.info(f"解析失败：{str(e)}")
            return DocumentContent([], [], [], [])

    def _read_docx(self, path: Path) -> DocumentContent:
        """读取Word文档"""
        doc = Document(path)
        content = DocumentContent([], [], [], [])

        # 提取段落文本
        content.text = [para.text.strip() for para in doc.paragraphs if para.text.strip()]

        # 提取超链接
        for rel in doc.part.rels.values():
            if rel.reltype == RT.HYPERLINK:
                content.links.append({
                    'text': rel._target, 
                    'url': rel._target
                })

        # 提取表格
        for table in doc.tables:
            content.tables.append([
                [cell.text.strip() for cell in row.cells]
                for row in table.rows
            ])

        # 提取图片信息
        for shape in doc.inline_shapes:
            if shape.type == 3:  # 图片类型
                content.images.append({
                    'width': round(shape.width.inches, 2),
                    'height': round(shape.height.inches, 2),
                    'format': Path(shape._inline.graphic.graphicData.uri).suffix[1:]
                })

        return content

    def _read_pdf(self, path: Path) -> DocumentContent:
        """读取PDF文档"""
        content = DocumentContent([], [], [], [])

        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                # 提取文本
                if text := page.extract_text():
                    content.text.append(text)
                
                # 提取链接
                for annot in page.annots:
                    if url := annot.get('uri'):
                        content.links.append({'text': '', 'url': url})
                
                # 提取表格
                if tables := page.extract_tables():
                    content.tables.extend([
                        [[str(cell).strip() for cell in row] for row in table]
                        for table in tables
                    ])
                
                # 提取图片元数据
                if images := page.images:
                    content.images.extend({
                        'width': img['width'],
                        'height': img['height'],
                        'name': img['name']
                    } for img in images)

        return content

    def _read_markdown(self, path: Path) -> DocumentContent:
        """读取Markdown文档"""
        content = DocumentContent([], [], [], [])

        with open(path, 'r', encoding='utf-8') as f:
            text = f.read()

        # 提取纯文本
        content.text = [line.strip() for line in text.split('\n') if line.strip()]
        
        # 提取链接和图片
        link_pattern = r'\[(.*?)\]\((.*?)\)'
        for match in re.finditer(link_pattern, text):
            text, url = match.groups()
            if url.lower().split('?')[0].endswith(('png', 'jpg', 'jpeg', 'gif')):
                content.images.append({'alt': text, 'url': url})
            else:
                content.links.append({'text': text, 'url': url})

        # 提取表格
        table_pattern = r'(\|.*\|)\n'
        for table in re.findall(table_pattern, text):
            rows = [
                [cell.strip() for cell in row.split('|') if cell.strip()]
                for row in table.split('\n')
            ]
            if len(rows) > 1:
                content.tables.append(rows)

        return content

if __name__ == "__main__":
    # 使用示例
    reader = DocumentReader()
    
    # 读取Word文档
    docx_content = reader.read("example.docx")
    logging.info(f"Word文档解析结果：{len(docx_content.text)}段文本，{len(docx_content.tables)}个表格")
    
    # 读取PDF文档
    pdf_content = reader.read("sample.pdf")
    logging.info(f"PDF文档包含链接：{[link['url'] for link in pdf_content.links[:2]]}")
    
    # 读取Markdown
    md_content = reader.read("README.md")
    logging.info(f"Markdown文档图片：{[img['alt'] for img in md_content.images]}")