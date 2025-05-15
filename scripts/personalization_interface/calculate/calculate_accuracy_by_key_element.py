import os
import pandas as pd
import re
from difflib import SequenceMatcher
from dataclasses import dataclass
from pathlib import Path


@dataclass
class PrecisionResult:
    correct_count: int
    total_count: int
    precision_rate: float


class TextPrecisionAnalyzer:
    def __init__(self, input_file: str):
        self.input_file = input_file
        self.output_file = self._generate_output_path()

    def _generate_output_path(self) -> str:
        """生成输出文件路径"""
        input_path = Path(self.input_file)
        return str(input_path.parent / f"{input_path.stem}_accuracy{input_path.suffix}")

    @staticmethod
    def extract_key_elements(text: str) -> set:
        """提取关键元素：电话、邮箱、内线、网址等"""
        elements = set()
        patterns = {
            'phone': r'\d{3,4}-\d{7,8}|\(\d+\)\d+|\d{8,11}',
            'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
            'extension': r'(?i)(内线|分机)\s*\d+',
            'url': r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+',
            'location': r'总部[一二三四五六七八九十1234567890]+层|西塔|东塔|北门'
        }
        
        for pattern in patterns.values():
            elements.update(re.findall(pattern, text))
        return elements

    def calculate_precision(self, row: pd.Series) -> int:
        """计算单条记录的精确率"""
        std_answer = str(row['标准答案'])
        reply = str(row['生成答案'])

        # 关键元素比对
        std_elements = self.extract_key_elements(std_answer)
        reply_elements = self.extract_key_elements(reply)

        # 文本相似度比对
        text_similarity = SequenceMatcher(None, std_answer, reply).ratio()

        # 判断逻辑（满足任意一个条件即视为正确）
        if (
                len(std_elements) == 0 or  # 若无关键元素
                std_elements.issubset(reply_elements) or  # 包含所有关键元素
                text_similarity > 0.7  # 文本相似度超过阈值
        ):
            return 1
        return 0

    def analyze_precision(self) -> PrecisionResult:
        """分析精确率并返回结果"""
        try:
            # 读取数据
            df = pd.read_excel(self.input_file)
            
            # 计算每条记录的准确率
            df['准确率'] = df.apply(self.calculate_precision, axis=1)
            
            # 汇总统计
            total = len(df)
            correct = df['准确率'].sum()
            precision = correct / total if total > 0 else 0
            
            # 保存带标注的结果
            df.to_excel(self.output_file, index=False)
            
            return PrecisionResult(
                correct_count=int(correct),
                total_count=total,
                precision_rate=precision
            )
            
        except FileNotFoundError:
            raise FileNotFoundError(f"找不到输入文件：{self.input_file}")
        except Exception as e:
            raise Exception(f"分析过程中出现错误：{str(e)}")


def main():
    try:
        # 设置输入文件路径
        input_file = 'knowledgerestesting\output\I\8000\8000_1.xlsx'
        
        # 创建分析器实例
        analyzer = TextPrecisionAnalyzer(input_file)
        
        # 执行分析
        result = analyzer.analyze_precision()
        
        # 输出结果
        print(f"准确回答数：{result.correct_count}")
        print(f"总用例数：{result.total_count}")
        print(f"精确率：{result.precision_rate:.2%}")
        
    except Exception as e:
        print(f"错误：{str(e)}")


if __name__ == "__main__":
    main()