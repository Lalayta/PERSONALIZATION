import json
import requests
import logging
import os
import sys

from torch.fx.experimental.unification.multipledispatch.dispatcher import source

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.utils.get_seatable_content import SeaTableClient
from scripts.utils.write_seatable_content import InputSeaTableClient
from scripts.utils.get_aigc_api import AIGCClient
from scripts.utils.get_results_response import get_results_response

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

class SimilarQuestionGenerator:
    def __init__(self, api_token: str, server_url: str = 'https://seatable.vemic.com/',source_table: str="Table1", target_table: str="Table1_sim"):
        """
        初始化相似问题生成器
        
        :param api_token: SeaTable API Token
        :param server_url: SeaTable服务器地址
        """
        self.api_token = api_token
        self.server_url = server_url
        self.source_table = source_table
        self.target_table = target_table
        
        # 初始化客户端
        self.source_client = SeaTableClient(api_token, self.source_table, server_url)
        self.target_client = InputSeaTableClient(api_token, self.target_table, server_url)
        self.aigc_client = AIGCClient()
    
    def get_source_questions(self):
        """从智能客服表获取问题列表"""
        logging.info(f"从表格 {self.source_table} 获取问题数据...")
        rows = self.source_client.get_all_rows()
        return [row for row in rows if '问题' in row and row['问题']]
    
    def generate_similar_question(self, question: str):
        """使用千问模型生成相似问题"""
        system_prompt = "你是一个AI助手，负责通过问题生成相似问题，请严格按照json格式输出/no_think"
        
        json_template = json.dumps({
            "原始问题": question,
            "相似问题": "<模型生成的相似问题>"
        }, ensure_ascii=False, indent=4)

        user_prompt = f"""
        请为以下客服问题生成一个语义相似的问题：
        原始问题：{question}

        要求：
        1. 保持相同意图但表达不同
        2. 使用自然的口语化表达
        3. 长度不超过原问题的150%

        返回格式：
        {json_template}/no_think
        """
        
        data = self.aigc_client.call_api(
            model_type="qianwen",
            system_prompt=system_prompt,
            user_prompt=user_prompt
        )
        
        result = get_results_response(data, "qianwen")
        return result[0] if isinstance(result, list) and len(result) == 1 else result
    
    def prepare_target_table(self):
        """准备目标表格"""
        logging.info(f"准备目标表格 {self.target_table}...")
        
        # 删除已存在的目标表（如果存在）
        try:
            self.target_client.base.delete_table(self.target_table)
            logging.info(f"已删除已存在的表格 {self.target_table}")
        except:
            pass
        
        # 创建新表
        self.target_client.base.add_table(self.target_table)
        
        # 从源表复制列结构
        source_columns = self.source_client.base.list_columns(self.source_table)
        for col in source_columns:
            if col['name'] not in ['_id', '_creator', '_ctime', '_last_modifier', '_mtime']:
                self.target_client.add_column(col['name'], col['type'])
        
        # 添加相似问题列
        self.target_client.add_column('相似问题', 'text')
    
    def transfer_data(self, results):
        """将数据转移到新表"""
        logging.info(f"正在将数据写入 {self.target_table}...")
        
        rows_to_add = []
        for result in results:
            new_row = result['original_data'].copy()
            new_row['相似问题'] = result['similar_question']
            
            # 移除系统字段
            for sys_field in ['_id', '_creator', '_ctime', '_last_modifier', '_mtime']:
                new_row.pop(sys_field, None)
            
            rows_to_add.append(new_row)
        
        if rows_to_add:
            self.target_client.append_rows(rows_to_add)
            logging.info(f"成功写入 {len(rows_to_add)} 条记录")
    
    def run(self):
        """执行完整流程"""
        # 1. 获取源数据
        questions = self.get_source_questions()
        if not questions:
            logging.info("源表中没有找到问题数据")
            return
        
        # 2. 生成相似问题
        processed_data = []
        total = len(questions)
        for i, row in enumerate(questions):
            logging.info(f"\n处理进度: {i+1}/{total}")
            logging.info(f"原始问题: {row['问题']}")
            
            try:
                result = self.generate_similar_question(row['问题'])
                similar_q = result.get('相似问题', '生成失败')
                logging.info(f"生成结果: {similar_q}")
                
                processed_data.append({
                    'original_data': row,
                    'similar_question': similar_q
                })
            except Exception as e:
                logging.info(f"处理失败: {str(e)}")
                processed_data.append({
                    'original_data': row,
                    'similar_question': ''
                })
        
        # 3. 准备并写入目标表
        self.prepare_target_table()
        self.transfer_data(processed_data)
        
        logging.info("\n处理完成！")
        logging.info(f"源表: {self.source_table}")
        logging.info(f"结果表: {self.target_table}")

if __name__ == '__main__':
    # 配置你的SeaTable API Token
    API_TOKEN = "14ae3c82ec669afd66ab20d343bf2a6ad7815441"
    SOURCE_TABLE  = "Table_test"
    TARGET_TABLE = "Table_test_sim"

    
    # 创建并运行生成器
    generator = SimilarQuestionGenerator(api_token=API_TOKEN, source_table=SOURCE_TABLE, target_table=TARGET_TABLE)
    generator.run()