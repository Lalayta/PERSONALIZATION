from docx import Document
import os


def split_docx(input_path, output_folder):
    # 读取原始文档
    """"""
    doc = Document(input_path)

    # 初始化变量
    sections = []
    current_section = []

    # 分割文档内容
    for para in doc.paragraphs:
        if para.text.strip() == "":
            if current_section:  # 遇到空行时保存当前段落
                sections.append(current_section)
                current_section = []
        else:
            current_section.append(para.text)

    # 添加最后一个段落
    if current_section:
        sections.append(current_section)

    # 确保分割出7个部分
    if len(sections) != 6:
        raise ValueError(f"文档分割出{len(sections)}个部分，预期7个")

    # 创建输出目录
    os.makedirs(output_folder, exist_ok=True)

    # 生成并保存新文档
    for i, section in enumerate(sections, 1):
        # 创建新文档
        new_doc = Document()

        # 添加内容
        for line in section:
            new_doc.add_paragraph(line)

        # 生成文件名（i个1）
        file_name = f"推荐{'7' * i}.docx"
        output_path = os.path.join(output_folder, file_name)

        # 保存文档
        new_doc.save(output_path)
        print(f"已创建文件：{output_path}")


if __name__ == "__main__":
    # 配置参数
    input_file = "C:\\Users\\zhuli1001\\Desktop\\推荐\\推荐7.docx"  # 原始文档路径
    output_dir = "C:\\Users\\zhuli1001\\Desktop\\推荐\\拆分结果\\"  # 输出目录

    # 执行拆分
    try:
        split_docx(input_file, output_dir)
        print("文档拆分完成！")
    except Exception as e:
        print(f"处理出错：{str(e)}")