import os
from docx import Document
import pandas as pd
import json
from typing import List, Dict, Optional
import time
from dataclasses import dataclass
import requests
from datetime import datetime
import logging
import shutil


@dataclass
class TestCase:
    """
    用来存储单个测试用例的信息，包括用例编号(case_id)、问题(question)和标准答案(standard_answer)
    """
    case_id: str
    question: str
    standard_answer: str


class PathManager:
    def _chunk_text(self, text: str) -> List[str]:
        """
        将长文本分割为适合处理的块,并在相邻块之间保留一定数量的重叠字符，防止信息割裂
        """
        chunk_size = self.batch_settings['chunk_size']
        overlap = self.batch_settings['overlap_size']

        chunks = []
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            chunk = text[start:end]
            chunks.append(chunk)
            start = end - overlap  # 保留重叠部分避免信息割裂
        return chunks

    def __init__(self, file_paths: Dict, path_variables: Dict, batch_settings: Dict):
        """
        初始化路径管理器
        :param file_paths: 文件路径配置
        :param path_variables: 路径变量配置
        """
        self.file_paths = file_paths
        self.path_variables = path_variables
        self.batch_settings = batch_settings  # 保存 batch_settings
        self._setup_directories()

    def _setup_directories(self):
        """
        根据配置创建目录结构，确保文件读写路径存在
        """
        directories = [
            os.path.dirname(self.get_path('input.docx_files.main')),
            os.path.dirname(self.get_path('output.excel_files.test_cases')),
            os.path.dirname(self.get_path('output.log_files.processing_log')),
            self.get_path('temp.cache_dir'),
            self.get_path('temp.backup_dir')
        ]
        
        for directory in directories:
            os.makedirs(directory, exist_ok=True)

    def get_path(self, path_key: str, **kwargs) -> str:
        """
        获取格式化后的文件路径
        :param path_key: 路径键值，使用点号分隔
        :param kwargs: 额外的格式化参数
        :return: 格式化后的路径
        """
        # 获取当前时间戳
        timestamp = datetime.now().strftime(self.path_variables.get('timestamp', '%Y%m%d_%H%M%S'))
        date = datetime.now().strftime(self.path_variables.get('date', '%Y%m%d'))
        
        # 分解路径键值
        keys = path_key.split('.')
        value = self.file_paths
        for key in keys:
            value = value[key]
            
        # 格式化路径
        formatted_path = value.format(
            timestamp=timestamp,
            date=date,
            **kwargs
        )
        
        # 确保路径分隔符正确
        return os.path.normpath(formatted_path)


class Config:
    """
    负责加载配置文件config.json，并解析出各个配置项(api_configs\active_api\prompts\batch_settings)
    """
    def __init__(self, config_path: str = "config.json.dak"):
        """
        加载配置文件
        :param config_path: 配置文件路径
        """
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)

        self.api_configs = config['api_configs']
        self.active_api = config['active_api']
        self.prompts = config['prompts']
        self.batch_settings = config['batch_settings']
        self.path_manager = PathManager(config['file_paths'], config.get('path_variables', {}))

    def get_active_api_config(self) -> Dict:
        """
        获取当前激活的API配置
        :return: API配置字典
        """
        return self.api_configs[self.active_api]

    def switch_to_next_api(self) -> Optional[str]:
        """
        切换到下一个可用的API配置
        :return: 新的API名称，如果没有可用的API则返回None
        """
        current_apis = list(self.api_configs.keys())
        current_index = current_apis.index(self.active_api)

        for i in range(len(current_apis)):
            next_index = (current_index + i + 1) % len(current_apis)
            next_api = current_apis[next_index]
            if next_api != self.active_api:
                self.active_api = next_api
                return next_api
        return None


class KnowledgeGenerator:
    def __init__(self, config_path: str = "config.json"):
        """
        初始化知识生成器
        :param config_path: 配置文件路径
        """
        self.config = Config(config_path)
        self.retry_count = self.config.batch_settings['retry_count']
        self.retry_delay = self.config.batch_settings['retry_delay']
        self._setup_logging()

    def _setup_logging(self):
        """设置日志记录"""
        log_file = self.config.path_manager.get_path('output.log_files.processing_log')
        logging.basicConfig(
            filename=log_file,
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )

    def read_and_process_docx(self, file_path: str = None) -> str:
        """
        直接读取Word文档内容，返回按段落顺序排列的纯文本
        （不合并短段落，不进行任何格式处理）
        """
        # 1. 获取文件路径
        if file_path is None:
            file_path = self.config.path_manager.get_path('input.docx_files.main')

        # 2. 初始化文本容器
        full_text = []

        try:
            # 3. 加载Word文档
            doc = Document(file_path)

            # 4. 遍历所有段落
            for para in doc.paragraphs:
                # 5. 去除首尾空白字符
                text = para.text.strip()

                # 6. 过滤空段落
                if text:
                    full_text.append(text)

        except Exception as e:
            # 7. 异常处理
            logging.error(f"文档读取失败: {str(e)}")
            raise RuntimeError(f"无法处理文档: {file_path}") from e

        # 8. 合并为换行分隔的字符串
        return '\n'.join(full_text)

    def _make_api_request(self, messages: List[Dict]) -> Dict:
        """
        发送API请求
        :param messages: 消息列表
        :return: API响应
        """
        api_config = self.config.get_active_api_config()
        url = api_config['base_url']
        headers = api_config['headers']
        
        data = {
            "model": api_config['model'],
            "messages": messages,
            "temperature": api_config['temperature']
        }
        
        response = requests.post(url, headers=headers, json=data)
        response.raise_for_status()  # 如果响应状态码不是200，将引发异常
        return response.json()

    def generate_test_cases(self) -> List[TestCase]:
        full_text = self.read_and_process_docx()

        text_chunks = self.config.path_manager._chunk_text(full_text)


        all_test_cases = []
        for chunk in text_chunks:
            for attempt in range(self.retry_count):
                try:
                    messages = [
                        {"role": "system", "content": self.config.prompts['system_prompt']},
                        {"role": "user", "content": self.config.prompts['user_prompt_template'].format(full_text=chunk)}
                    ]

                    response = self._make_api_request(messages)
                    response_content = response.get('choices', [{}])[0].get('message', {}).get('content', '')

                    # 增强JSON解析容错
                    try:
                        test_cases = json.loads(response_content)
                    except json.JSONDecodeError:
                        response_content = response_content.replace("'", '"').replace("\\", "")
                        test_cases = json.loads(response_content)

                    # 数据校验
                    valid_cases = []
                    for tc in test_cases:
                        if all(key in tc for key in ['case_id', 'question', 'standard_answer']):
                            valid_cases.append(TestCase(**tc))

                    all_test_cases.extend(valid_cases)
                    break

                except Exception as e:
                    logging.error(f"处理失败: {str(e)}")
                    if attempt == self.retry_count - 1:
                        logging.warning(f"跳过当前文本块: {chunk[:50]}...")
                    time.sleep(self.retry_delay)

        # 去重处理
        seen = set()
        return [tc for tc in all_test_cases if not (tc.case_id in seen or seen.add(tc.case_id))]

    def _create_batch_prompt(self, batch: List[Dict]) -> str:
        """
        创建批量处理的提示词
        :param batch: 待处理的内容批次
        :return: 格式化的提示词
        """
        questions_text = ""
        for i, item in enumerate(batch, 1):
            questions_text += f"\n{i}. 问题：{item['question']}"
            if 'context' in item:
                questions_text += f"\n   上下文：{item['context']}"
        
        return self.config.prompts['user_prompt_template'].format(questions=questions_text)

    def save_to_excel(self, test_cases: List[TestCase], output_file: str = None):
        """
        将测试用例保存到Excel文件
        :param test_cases: 测试用例列表
        :param output_file: 输出文件路径
        """
        if output_file is None:
            output_file = self.config.path_manager.get_path('output.excel_files.test_cases')
            
        # 创建输出目录（如果不存在）
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
            
        df = pd.DataFrame([
            {
                '用例编号': tc.case_id,
                '问题': tc.question,
                '标准答案': tc.standard_answer
            } for tc in test_cases
        ])
        
        # 保存前备份已存在的文件
        if os.path.exists(output_file):
            backup_path = self.config.path_manager.get_path('temp.backup_dir')
            backup_file = os.path.join(
                backup_path, 
                f"backup_{os.path.basename(output_file)}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            )
            shutil.copy2(output_file, backup_file)
            logging.info(f"已创建备份文件: {backup_file}")
        
        df.to_excel(output_file, index=False)
        logging.info(f"已生成 {len(test_cases)} 个测试用例，保存至: {output_file}")
        print(f"已生成 {len(test_cases)} 个测试用例，保存至: {output_file}")


if __name__ == "__main__":
    # 创建知识生成器实例
    generator = KnowledgeGenerator()

    # 读取并预处理Word文档
    print(f"正在读取和处理文档...,generator{generator}")

    # 批量生成测试用例
    print("正在生成测试用例...")
    test_cases = generator.generate_test_cases()
    print(f"生成的测试用例内容有：{test_cases}")

    # 保存到Excel
    generator.save_to_excel(test_cases)
