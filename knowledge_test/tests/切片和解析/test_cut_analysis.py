import os
import json
import difflib
import pandas as pd
from pathlib import Path
from docx import Document
from PyPDF2 import PdfReader

# ========== 1. 工具函数 ==========

def extract_text_from_file(file_path: str) -> str:
    """从 pdf 或 docx 提取全文文本"""
    ext = file_path.lower().split(".")[-1]
    if ext == "docx":
        doc = Document(file_path)
        return "\n".join([p.text for p in doc.paragraphs if p.text.strip()])
    elif ext == "pdf":
        reader = PdfReader(file_path)
        return "\n".join([page.extract_text() or "" for page in reader.pages])
    else:
        raise ValueError(f"不支持的文件类型: {ext}")

def get_car(raw_text: str, sliced_text: str) -> float:
    """字符准确率（CAR）"""
    sm = difflib.SequenceMatcher(None, raw_text, sliced_text)
    return sm.ratio()

def get_coverage(raw_text: str, sliced_text: str) -> float:
    """覆盖率"""
    sm = difflib.SequenceMatcher(None, raw_text, sliced_text)
    matched = sum(tr.size for tr in sm.get_matching_blocks())
    return matched / len(raw_text) if raw_text else 0.0

def check_completeness(contents: list) -> float:
    """切片完整性（简单检查是否有结束符）"""
    good = 0
    for c in contents:
        text = c.strip()
        if not text:
            continue
        if text[-1] in ("。", "！", "？", ".", "!", "?"):  # 常见结束符
            good += 1
    return good / len(contents) if contents else 0.0


# ========== 2. 主函数 ==========

def evaluate_excel_and_file(work_dir: str):
    """直接评估目录下的 Excel 和文件"""
    # 1. 找 Excel 文件
    excel_files = [f for f in os.listdir(work_dir) if f.endswith(".xlsx")]
    if not excel_files:
        raise FileNotFoundError("❌ 目录下未找到 Excel 文件")
    excel_path = os.path.join(work_dir, excel_files[0])

    # 2. 找原始文件（docx/pdf）
    raw_files = [f for f in os.listdir(work_dir) if f.endswith((".docx", ".pdf"))]
    if not raw_files:
        raise FileNotFoundError("❌ 目录下未找到 docx/pdf 文件")
    raw_file_path = os.path.join(work_dir, raw_files[0])

    # 3. 读取 Excel
    df = pd.read_excel(excel_path)

    # 4. 读取原始文件文本
    raw_text = extract_text_from_file(raw_file_path)

    # 5. 拼接切片
    contents = [json.loads(r["content_json"])["content"] for _, r in df.iterrows()]
    sliced_text = "\n".join(contents)

    # 6. 计算指标
    car = get_car(raw_text, sliced_text)
    coverage = get_coverage(raw_text, sliced_text)
    completeness = check_completeness(contents)

    result_df = pd.DataFrame([{
        "knowledge_id": df.iloc[0]["knowledge_id"],
        "file_name": raw_files[0],
        "car": round(car, 4),# 字符准确率
        "coverage": round(coverage, 4),# 切片完整性
        "completeness": round(completeness, 4)# 覆盖率
    }])

    # 7. 保存结果
    out_file = Path(work_dir) / (Path(excel_path).stem + "_result.xlsx")
    result_df.to_excel(out_file, index=False)
    print(f"✅ 已保存结果到 {out_file}")


# ========== 3. 调用示例 ==========

if __name__ == "__main__":
    work_dir = r"C:\Users\zhuli1001\Desktop\test1"  # 目录下只有 Excel 和原始文件
    evaluate_excel_and_file(work_dir)
