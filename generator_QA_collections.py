import os
from docx import Document
import pandas as pd
import json
import requests
from datetime import datetime
from dataclasses import dataclass


@dataclass
class TestCase:
    case_id: str
    question: str
    standard_answer: str


class Config:
    def __init__(self):
        try:
            with open('config.json', 'r',encoding='utf-8') as f:
                config = json.load(f)
        except FileNotFoundError:
            raise FileNotFoundError("配置文件不存在")
        except json.JSONDecodeError:
            raise json.JSONDecodeError("配置文件格式错误")
        
        self.api_config = config["gpt_config"]
        self.system_prompt = config["system_prompt"]
        self.user_prompt = config["user_prompt"]


class KnowledgeGenerator:
    def __init__(self):
        self.config = Config()

    def read_docx(self) -> str:
        """简单读取文档内容"""
        doc = Document('D:\\Users\\zhuli1001\\pyprojects\\knowledgetesting\\knowledgeGen\\input\\fileType\\邮箱配置.docx')
        return '\n'.join([para.text.strip() for para in doc.paragraphs if para.text.strip()])

    def make_api_request(self, text: str) -> dict:
        """发送API请求"""
        messages = [
            {"role": "system", "content": self.config.system_prompt},
            {"role": "user", "content": self.config.user_prompt.format(full_text=text)}
        ]
        
        data = {
            "model": self.config.api_config["model"],
            "messages": messages,
            # "temperature": self.config.api_config["temperature"]
        }
        
        response = requests.post(
            self.config.api_config["base_url"],
            headers=self.config.api_config["headers"],
            json=data
        )
        return response.json()

    def generate_test_cases(self) -> list:
        """生成测试用例"""
        # 读取文档
        text = self.read_docx()
        
        # 调用API
        response = self.make_api_request(text)
        contents = response["choices"][0]["message"]["content"]

        # 去除<think>部分（如果存在），只保留JSON部分
        # 方法1：直接查找第一个'['和最后一个']'
        start_index = contents.find('[')
        end_index = contents.rfind(']')
        if start_index == -1 or end_index == -1:
            raise ValueError("无法找到JSON内容")

        json_str = contents[start_index:end_index + 1]

        # 如果需要进一步清洗，比如去掉多余的换行或空白，可用strip()
        json_str = json_str.strip()

        # 解析JSON
        test_cases = json.loads(json_str)

        return [TestCase(**case) for case in test_cases]

    def save_to_excel(self, test_cases: list):
        """保存到Excel"""
        df = pd.DataFrame([
            {
                '用例编号': tc.case_id,
                '问题': tc.question,
                '生成答案': "",
                '标准答案': tc.standard_answer,
                '召回内容': ""
            } for tc in test_cases
        ])

        # 使用时间戳命名输出文件
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = f'./input/test_cases_{timestamp}.xlsx'

        df.to_excel(output_file, index=False)
        print(f"已生成 {len(test_cases)} 个测试用例，保存至: {output_file}")


def main():
    # 确保输入目录存在
    os.makedirs('./input', exist_ok=True)
    
    # 运行生成器
    generator = KnowledgeGenerator()
    print("正在处理文档...")
    test_cases = generator.generate_test_cases()
    generator.save_to_excel(test_cases)


if __name__ == "__main__":
    main()
