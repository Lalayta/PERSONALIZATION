import os
import json
import pandas as pd
from datetime import datetime
from docx import Document
from dataclasses import dataclass
from utils.get_aigc_api import AIGCClient

@dataclass
class TestCase:
    case_id: str
    question: str
    standard_answer: str


class KnowledgeGenerator:
    def __init__(self, input_dir='./input', output_dir='./output'):
        self.input_dir = input_dir
        self.output_dir = output_dir
        os.makedirs(self.input_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        self.client = AIGCClient()

    def read_docx(self, filepath) -> str:
        """读取 DOCX 文件内容"""
        try:
            doc = Document(filepath)
            content = '\n'.join([para.text.strip() for para in doc.paragraphs if para.text.strip()])
            return content
        except Exception as e:
            print(f"[错误] 无法读取文件: {filepath} - {e}")
            return ""

    def generate_QA_collections_by_model(self, filepath) -> list[TestCase]:
        """调用模型生成 QA 对"""
        document_content = self.read_docx(filepath)
        if not document_content:
            print(f"[警告] 文件内容为空: {filepath}")
            return []

        system_prompt = (
            "你是一个专业的知识库生成器。请仔细阅读以下文档内容，生成完整且结构化的标准QA对，确保覆盖文档所有关键知识点。\n"
            "1. 提问的问题可以尽量模糊一点，生成的内容尽量有多个答案，例如：如何配置邮箱。\n"
            "2. 答案必须直接引用文档内容，简洁准确。\n"
            "3. 输出结果必须严格为完整的JSON数组格式，不包含任何其他多余的文字或说明。\n"
            "4. 返回结果请只输出JSON，不要任何前缀或后缀。"
        )

        user_prompt = f"""
            请严格按照以下格式输出标准JSON数组，每个元素必须包含以下键：\n
            - case_id: 编号（格式TC-0001，依序递增）\n
            - question: 模拟实际使用场景提出的问题，风格真实自然\n

            - standard_answer: 直接引用文档内容的答案\n

            【文档内容】\n{document_content}
        """

        try:
            response = self.client.call_api(model_type="qianwen", system_prompt=system_prompt, user_prompt=user_prompt)
            test_cases = json.loads(response)
            return [TestCase(**case) for case in test_cases]
        except Exception as e:
            print(f"[错误] 模型调用失败: {e}")
            return []

    def save_to_excel(self, test_cases: list[TestCase], filename=None):
        """将生成的 QA 对保存到 Excel"""
        if not test_cases:
            print("[警告] 无有效的 QA 对，跳过保存。")
            return

        # 默认使用时间戳命名
        if not filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'test_cases_{timestamp}.xlsx'
        output_file = os.path.join(self.output_dir, filename)

        df = pd.DataFrame([
            {'用例编号': tc.case_id, '问题': tc.question, '标准答案': tc.standard_answer}
            for tc in test_cases
        ])
        df.to_excel(output_file, index=False)
        print(f"[成功] 已生成 {len(test_cases)} 个测试用例，保存至: {output_file}")

if __name__ == "__main__":
    generator = KnowledgeGenerator()
    input_file = './input/邮箱配置.docx'
    print(f"[信息] 正在处理文件: {input_file}")
    test_cases = generator.generate_QA_collections_by_model(input_file)
    generator.save_to_excel(test_cases)

