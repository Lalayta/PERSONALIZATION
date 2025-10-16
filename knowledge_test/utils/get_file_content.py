"""
文档内容提取工具
功能：从Word/PDF/Markdown文件中提取结构化内容
"""

import os
import sys
import re
from dotenv import load_dotenv
from pathlib import Path
from typing import Dict, List, Union
from dataclasses import dataclass

# 1. 加载 .env 文件
load_dotenv()
# 2. 读取 PYTHONPATH 环境变量
python_path = os.getenv("PYTHONPATH")
# 3. 如果路径存在并且没在 sys.path 里，就加进去
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)

from knowledge_test.utils.logger import Logger

logger = Logger.get_logger("get_file_content")

try:
    from docx import Document
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    import pdfplumber
    import pandas as pd
    import openpyxl
    from openpyxl import load_workbook
except ImportError:
    logger.info("请先安装依赖：pip install python-docx pdfplumber pandas openpyxl")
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
            '.md': self._read_markdown,
            '.xlsx': self._read_excel,
            '.xls': self._read_excel
        }.get(ext)

        if not handler:
            raise ValueError(f"不支持的文件格式：{ext}")

        try:
            return handler(file_path)
        except Exception as e:
            if self.raise_errors:
                raise
            logger.error(f"解析失败：{str(e)}")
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

    def _read_excel(self, path: Path) -> DocumentContent:
        """读取Excel文档，保持原始格式包括合并单元格"""
        content = DocumentContent([], [], [], [])
        
        try:
            # 使用openpyxl读取，保持合并单元格格式
            workbook = load_workbook(path, data_only=True)
            
            for sheet_name in workbook.sheetnames:
                worksheet = workbook[sheet_name]
                content.text.append(f"=== Sheet: {sheet_name} ===")
                
                # 获取工作表的最大行和列
                max_row = worksheet.max_row
                max_col = worksheet.max_column
                
                if max_row == 0 or max_col == 0:
                    continue
                
                # 创建表格数据存储
                table_data = []
                
                # 处理每一行
                for row in range(1, max_row + 1):
                    row_data = []
                    row_text_parts = []
                    
                    for col in range(1, max_col + 1):
                        cell = worksheet.cell(row=row, column=col)
                        cell_value = ""
                        
                        if cell.value is not None:
                            cell_value = str(cell.value)
                        
                        # 检查是否为合并单元格
                        is_merged = False
                        for merged_range in worksheet.merged_cells.ranges:
                            if cell.coordinate in merged_range:
                                # 如果是合并单元格的左上角，获取值
                                if cell.coordinate == merged_range.start_cell.coordinate:
                                    cell_value = str(merged_range.start_cell.value) if merged_range.start_cell.value else ""
                                else:
                                    # 如果是合并单元格的其他部分，显示为合并标记
                                    cell_value = f"[合并单元格继续]"
                                is_merged = True
                                break
                        
                        row_data.append(cell_value)
                        if cell_value:
                            row_text_parts.append(cell_value)
                    
                    # 添加到表格数据
                    table_data.append(row_data)
                    
                    # 添加到文本内容
                    if row_text_parts:
                        row_text = " | ".join(row_text_parts)
                        content.text.append(f"第{row}行: {row_text}")
                
                # 添加表格数据
                if table_data:
                    content.tables.append(table_data)
                
                # 添加合并单元格信息到文本中
                merged_info = []
                for merged_range in worksheet.merged_cells.ranges:
                    start_cell = merged_range.start_cell
                    merged_info.append(f"合并区域 {merged_range}: {start_cell.value}")
                
                if merged_info:
                    content.text.append("=== 合并单元格信息 ===")
                    content.text.extend(merged_info)
                    
        except Exception as e:
            logger.error(f"读取Excel文件出错：{e}")
            # 如果openpyxl失败，回退到pandas
            try:
                df_dict = pd.read_excel(path, sheet_name=None)
                for sheet_name, df in df_dict.items():
                    content.text.append(f"=== Sheet: {sheet_name} (回退模式) ===")
                    if not df.empty:
                        for _, row in df.iterrows():
                            row_text = " | ".join(row.astype(str).fillna(""))
                            if row_text.strip():
                                content.text.append(row_text)
            except Exception as e2:
                logger.error(f"回退读取Excel也失败：{e2}")
            
        return content

    def get_text_only(self, file_path: Union[str, Path]) -> str:
        """仅提取文档的纯文本内容，用于文本分析"""
        try:
            doc_content = self.read(file_path)
            return "\n".join(doc_content.text)
        except Exception as e:
            logger.error(f"提取文本内容出错：{e}")
            return ""

if __name__ == "__main__":
    # 使用示例
    reader = DocumentReader()
    
    # 读取Word文档
    docx_content = reader.read("example.docx")
    logger.info(f"Word文档解析结果：{len(docx_content.text)}段文本，{len(docx_content.tables)}个表格")
    
    # 读取PDF文档
    pdf_content = reader.read("sample.pdf")
    logger.info(f"PDF文档包含链接：{[link['url'] for link in pdf_content.links[:2]]}")
    
    # 读取Markdown
    md_content = reader.read("README.md")
    logger.info(f"Markdown文档图片：{[img['alt'] for img in md_content.images]}")
    
    # 读取Excel文档
    excel_content = reader.read("data.xlsx")
    logger.info(f"Excel文档解析结果：{len(excel_content.text)}段文本，{len(excel_content.tables)}个表格")