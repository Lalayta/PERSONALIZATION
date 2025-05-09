from docx import Document
import os
import math


def extract_qa_pairs(doc_path):
    """精准提取问答对，支持多段落答案"""
    doc = Document(doc_path)
    qa_pairs = []

    current_q = None  # 当前问题
    current_a = []  # 当前答案集合
    answer_mode = False  # 是否在收集答案

    for para in doc.paragraphs:
        text = para.text.strip()

        # 遇到新问题时触发保存
        if text.startswith('标准问题：'):
            if current_q is not None:
                qa_pairs.append((current_q, '\n'.join(current_a)))
            current_q = text[5:].strip()  # 去除"标准问题："前缀
            current_a = []
            answer_mode = False
            continue

        # 检测到答案开始
        if text.startswith('答案：'):
            answer_mode = True
            current_a.append(text[3:].strip())  # 去除"答案："前缀
            continue

        # 空行处理逻辑
        if not text:
            if answer_mode and current_q:  # 答案收集完毕
                qa_pairs.append((current_q, '\n'.join(current_a)))
                current_q = None
                current_a = []
                answer_mode = False
            continue

        # 收集答案内容
        if answer_mode:
            current_a.append(text)

    # 处理最后一个问答对
    if current_q is not None:
        qa_pairs.append((current_q, '\n'.join(current_a)))

    return qa_pairs


def create_split_docs(qa_list, base_name, ext):
    """创建分拆文档并保持格式"""
    total = len(qa_list)
    chunk_size = math.ceil(total / 10)  # 计算每份数量

    for i in range(10):
        doc = Document()
        start = i * chunk_size
        end = min((i + 1) * chunk_size, total)

        for q, a in qa_list[start:end]:
            # 添加标准问题（带格式）
            q_para = doc.add_paragraph()
            q_para.add_run('标准问题：').bold = True
            q_para.add_run(q)

            # 添加答案（支持多段落）
            a_para = doc.add_paragraph()
            a_para.add_run('答案：').bold = True
            if a:
                a_lines = a.split('\n')
                a_para.add_run(a_lines[0])
                for line in a_lines[1:]:
                    doc.add_paragraph(line)

            # 添加问答对间距
            doc.add_paragraph()

        # 生成文件名
        output_path = f"{base_name}{i + 1}{ext}"
        doc.save(output_path)
        print(f"已生成：{output_path}（包含{end - start}个问答对）")


def main():
    input_file = "D:\\Users\\zhuli1001\\pyprojects\\knowledgetesting\\knowledgeGen\\input\\II\\aiTesting\\ai_chat_testing_copy.docx"  # 修改为实际文件名
    base_name, ext = os.path.splitext(input_file)

    # 提取问答对
    qa_pairs = extract_qa_pairs(input_file)

    if not qa_pairs:
        print("未检测到有效问答对，请检查文档格式！")
        return

    # 创建分拆文档
    create_split_docs(qa_pairs, base_name, ext)


if __name__ == "__main__":
    main()