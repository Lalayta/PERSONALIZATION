import os
import docx
import re
import numpy as np
from collections import Counter

# Load English NLP model
import spacy
from spacy.cli import download

try:
    nlp = spacy.load("en_core_web_md")
except OSError:
    print("Downloading 'en_core_web_md' model...")
    download("en_core_web_sm")
    nlp = spacy.load("en_core_web_sm")
import os
import docx
from io import StringIO
from PyPDF2 import PdfReader

def read_document(path):
    """
    Unified reader: supports .docx and .pdf
    Returns extracted plain text from the document.
    """
    ext = os.path.splitext(path)[1].lower()

    if ext == ".docx":
        doc = docx.Document(path)
        text = "\n".join([p.text for p in doc.paragraphs])
        return text

    elif ext == ".pdf":
        try:
            reader = PdfReader(path)
            text_pages = []
            for page in reader.pages:
                text_pages.append(page.extract_text() or "")
            text = "\n".join(text_pages)
            return text
        except Exception as e:
            print(f"[ERROR] Failed to read PDF: {e}")
            return ""

    else:
        print("[ERROR] Unsupported file format. Please use .docx or .pdf.")
        return ""


# ----------- Indicator 1: Content & Concept -----------
def content_concept_score(text):
    doc = nlp(text)
    words = [token.text for token in doc if token.is_alpha]
    total_words = len(words)

    # 1. Professional term density (heuristic: count long or rare words)
    long_words = [w for w in words if len(w) > 10]
    term_density = len(long_words) / (total_words + 1e-6)

    # 2. Concept quantity and relation (NER entity count)
    entities = [ent.text for ent in doc.ents]
    concept_density = len(entities) / (total_words + 1e-6)

    # 3. Abstraction (ratio of abstract words)
    abstract_words = ['theory', 'concept', 'idea', 'model', 'system', 'method', 'principle']
    abstraction_score = sum(w.lower() in abstract_words for w in words) / (total_words + 1e-6)

    # Normalize and average
    raw_score = (term_density * 3 + concept_density * 3 + abstraction_score * 5)
    return min(raw_score, 1.0)

# ----------- Indicator 2: Structure & Organization -----------
import re
import numpy as np
from textstat import flesch_reading_ease

def structure_score(text):
    """
    Evaluate document structural and organizational complexity.
    Three sub-indicators:
    1. Structural Depth        -> hierarchy level inferred from headings or nested patterns
    2. Discontinuity           -> proportion of non-continuous elements (lists, figures, tables, codes)
    3. Cohesion & Coherence    -> logical fluency between adjacent sentences
    """

    # ========== 1️⃣ Structural Depth ==========
    # Detect section-like patterns: numbers (1., 1.1., I., A.), Markdown headers, or all-caps titles
    headings = re.findall(r'(^#+\s|^\d+(\.\d+)*\s|^[IVXLC]+\.\s|^[A-Z][A-Z ]{3,}$)', text, flags=re.M)
    estimated_depth = 1
    if headings:
        # Estimate depth by presence of multi-level numbering (e.g. 1.2.3)
        levels = [h[0].count('.') + 1 for h in headings]
        estimated_depth = max(levels)
    # Normalize: assume max practical depth ≈ 6
    depth_score = min(estimated_depth / 6, 1.0)

    # ========== 2️⃣ Discontinuity ==========
    # Count list bullets, tables, figures, code blocks, equations, and references
    discontinuous_elems = re.findall(r'[-*•`]|Table|Figure|Fig\.|Code|Example|Equation|Ref\.|\[.*?\]', text)
    discontinuity_ratio = len(discontinuous_elems) / (len(text.split()) + 1e-6)
    # Normalize, higher discontinuity = higher complexity (until 0.15 threshold)
    discontinuity_score = min(discontinuity_ratio / 0.15, 1.0)

    # ========== 3️⃣ Cohesion & Coherence ==========
    # 3.1 Cohesion: average similarity between consecutive sentences (semantic flow)
    doc = nlp(text)
    sentences = list(doc.sents)
    if len(sentences) < 3:
        cohesion_score = 0.5
    else:
        sims = [sentences[i].similarity(sentences[i+1]) for i in range(len(sentences)-1)]
        cohesion_score = np.mean(sims)
        cohesion_score = 1 - abs(cohesion_score - 0.7)  # closer to 0.7 = smoother

    # 3.2 Coherence: readability (linguistic consistency) via Flesch Reading Ease
    try:
        readability = flesch_reading_ease(text)
        # Flesch score ≈ 60–100 easy → coherence low (simple structure)
        # Flesch score < 30 → complex, harder to parse
        coherence_score = 1 - min(readability / 100, 1.0)
    except Exception:
        coherence_score = 0.5

    # Combine cohesion and coherence (equal weights)
    flow_score = np.clip((cohesion_score + coherence_score) / 2, 0, 1)

    # ========== Final Weighted Combination ==========
    # Each subindicator weight = 1/3
    final_score = np.clip((depth_score + discontinuity_score + flow_score) / 3, 0, 1)

    return final_score


# ----------- Indicator 3: Domain Knowledge Dependence -----------
def domain_score(text):
    # Domain dependency (detect presence of technical words)
    domain_terms = ['math','algorithm', 'quantum', 'neural', 'fiC1nancial', 'contract', 'data', 'physics', 'law']
    domain_density = sum(w.lower() in domain_terms for w in text.split()) / (len(text.split()) + 1e-6)

    # Context dependency (references, citations)
    ref_count = len(re.findall(r'\[.*?\]|\(see|ref\.|et al\.', text, re.I))
    context_dep = min(ref_count / 10, 1.0)

    return min((domain_density * 5 + context_dep) / 2, 1.0)

# ----------- Total Scoring and Mapping -----------
def evaluate_document(path):
    text = read_document(path)
    content = content_concept_score(text)
    structure = structure_score(text)
    domain = domain_score(text)

    indicators = {
        "Content & Concept": content,
        "Structure & Organization": structure,
        "Domain Knowledge Dependence": domain
    }

    total_score = np.mean(list(indicators.values())) * 3  # scale to [0–3]

    # Map to C0–C4
    if total_score < 0.6:
        level = "C0"
    elif total_score < 1.2:
        level = "C1"
    elif total_score < 1.8:
        level = "C2"
    elif total_score < 2.4:
        level = "C3"
    else:
        level = "C4"

    return indicators, total_score, level
import glob

def batch_evaluate(folder_path, ask_manual=True):
    """
    批量评估文件夹下的所有 .docx / .pdf 文档。
    每个文档评估后自动保存结果。
    参数:
        folder_path (str): 文件夹路径
        ask_manual (bool): 是否人工输入等级
    """
    # 搜索文档
    files = glob.glob(os.path.join(folder_path, "*.docx")) + glob.glob(os.path.join(folder_path, "*.pdf"))
    if not files:
        print("[WARN] No .docx or .pdf files found in the folder.")
        return

    print(f"\n[INFO] Found {len(files)} files. Starting batch evaluation...\n")

    for idx, path in enumerate(files, 1):
        print("="*70)
        print(f"[{idx}/{len(files)}] Evaluating: {os.path.basename(path)}")

        try:
            indicators, total, auto_level = evaluate_document(path)

            print("\n--- Automatic Document Complexity Assessment ---")
            for k, v in indicators.items():
                print(f"{k}: {v:.3f}")
            print(f"Automatic Total Score: {total:.3f} / 3.0")
            print(f"Automatic Level: {auto_level}")

            if ask_manual:
                while True:
                    manual_level = input("\nEnter manual level (C0–C4): ").strip().upper()
                    if manual_level in ["C0", "C1", "C2", "C3", "C4"]:
                        break
                    else:
                        print("Invalid input. Please enter one of: C0, C1, C2, C3, C4.")
            else:
                manual_level = auto_level  # 自动评估

            # 计算最终融合分数
            auto_value = total
            manual_value = level_to_numeric(manual_level)
            final_value = (0.3 * auto_value) + (0.7 * manual_value)
            final_level = numeric_to_level(final_value)

            print("\n--- Final Weighted Evaluation ---")
            print(f"Manual Level: {manual_level}")
            print(f"Weighted Total Score: {final_value:.3f} / 3.0")
            print(f"Final Level: {final_level}")

            save_to_excel(path, indicators, total, auto_level, manual_level, final_level)

        except Exception as e:
            print(f"[ERROR] Failed to evaluate {os.path.basename(path)}: {e}")

    print("\n[INFO] Batch evaluation completed.")

# ----------- Example Usage -----------

import os

def safe_input_path():
    """Robust file path input, supports quotes, backslashes, and Chinese characters."""
    raw_path = input("Enter document path: ").strip()
    cleaned_path = raw_path.strip('"').strip("'").replace("\\", "/")
    print(f"\n[INFO] Parsed path: {cleaned_path}")
    if not os.path.exists(cleaned_path):
        print("[ERROR] File not found. Please check the path and try again.")
        return None
    return cleaned_path


def level_to_numeric(level: str) -> float:
    """Convert level label (C0–C4) to numeric value 0–3."""
    mapping = {"C0": 0.0, "C1": 0.75, "C2": 1.5, "C3": 2.25, "C4": 3.0}
    return mapping.get(level.upper(), None)


def numeric_to_level(score: float) -> str:
    """Convert numeric [0–3] score back to C0–C4 label."""
    if score < 0.6:
        return "C0"
    elif score < 1.2:
        return "C1"
    elif score < 1.8:
        return "C2"
    elif score < 2.4:
        return "C3"
    else:
        return "C4"
import pandas as pd

# ========== 保存结果到 Excel ==========
def save_to_excel(file_path, indicators, total, auto_level, manual_level, final_level):
    """
    Append evaluation result to Excel file.
    Columns: 文件, 内容得分, 结构得分, 领域得分, 脚本计算总分, 脚本划分等级, 人工等级, 最终复杂等级
    """
    result_file = "document_complexity_results.xlsx"
    row = {
        "文件": os.path.basename(file_path),
        "内容得分": round(indicators.get("Content & Concept", 0), 3),
        "结构得分": round(indicators.get("Structure & Organization", 0), 3),
        "领域得分": round(indicators.get("Domain Knowledge Dependence", 0), 3),
        "脚本计算总分": f"{total:.3f}/3.0",
        "脚本划分等级": auto_level,
        "人工等级": manual_level,
        "最终复杂等级": final_level
    }

    # 如果文件不存在，创建新表；否则追加
    if not os.path.exists(result_file):
        df = pd.DataFrame([row])
        df.to_excel(result_file, index=False)
        print(f"[INFO] Created new results file: {result_file}")
    else:
        df = pd.read_excel(result_file)
        df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
        df.to_excel(result_file, index=False)
        print(f"[INFO] Appended result to: {result_file}")


if __name__ == "__main__":
    mode = input("\nSelect mode: [1] Single file  [2] Batch folder → ").strip()

    if mode == "1":
        path = safe_input_path()
        if path:
            indicators, total, auto_level = evaluate_document(path)
            print("\n--- Automatic Document Complexity Assessment ---")
            for k, v in indicators.items():
                print(f"{k}: {v:.3f}")
            print(f"\nAutomatic Total Score: {total:.3f} / 3.0")
            print(f"Automatic Level: {auto_level}")

            manual_level = input("\nEnter manual level (C0–C4): ").strip().upper()
            auto_value = total
            manual_value = level_to_numeric(manual_level)
            final_value = (0.3 * auto_value) + (0.7 * manual_value)
            final_level = numeric_to_level(final_value)

            print("\n--- Final Weighted Evaluation ---")
            print(f"Manual Level: {manual_level}")
            print(f"Weighted Total Score: {final_value:.3f} / 3.0")
            print(f"Final Combined Level: {final_level}")

            save_to_excel(path, indicators, total, auto_level, manual_level, final_level)

    elif mode == "2":
        folder = input("Enter folder path containing documents: ").strip().strip('"').replace("\\", "/")
        if os.path.exists(folder):
            ask = input("Ask for manual level for each file? (y/n): ").strip().lower()
            batch_evaluate(folder, ask_manual=(ask == "y"))
        else:
            print("[ERROR] Folder not found.")
    else:
        print("Invalid selection. Please choose 1 or 2.")
