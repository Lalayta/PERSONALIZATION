import re
import numpy as np
import logging
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from transformers import AutoTokenizer, AutoModel
import torch
from sentence_transformers import SentenceTransformer

# 配置参数
THRESHOLD = 0.7  # 相似度阈值
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

class SemanticChecker:
    def __init__(self):
        # 指定本地路径
        model_path = r"D:\Users\zhuli1001\pyprojects\bert-base-chinese"
        model_path_miniLM = r"D:\Users\zhuli1001\pyprojects\paraphrase-multilingual-MiniLM-L12-v2" #paraphrase-multilingual-MiniLM-L12-v2
        # 初始化所有模型
        self.tfidf_vectorizer = TfidfVectorizer()
        
        # 加载本地模型
        self.transformer_tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.transformer_model = AutoModel.from_pretrained(model_path).to("cpu")
        
        self.sentence_model = SentenceTransformer(model_path_miniLM)

    def preprocess(self, text):
        """文本预处理"""
        text = re.sub(r'[^\w\s]', '', text.lower())
        return text.strip()

    def tfidf_similarity(self, text1, text2):
        """TF-IDF + 余弦相似度"""
        vectors = self.tfidf_vectorizer.fit_transform([text1, text2])
        return cosine_similarity(vectors[0:1], vectors[1:2])[0][0]

    def transformers_similarity(self, text1, text2):
        """HuggingFace Transformers"""
        inputs = self.transformer_tokenizer([text1, text2], 
                                          padding=True, 
                                          truncation=True,
                                          return_tensors="pt",
                                          max_length=512).to(DEVICE)
        
        with torch.no_grad():
            outputs = self.transformer_model(**inputs)
        embeddings = outputs.last_hidden_state.mean(dim=1).cpu().numpy()
        return cosine_similarity([embeddings[0]], [embeddings[1]])[0][0]

    def sentence_similarity(self, text1, text2):
        """Sentence Transformers"""
        embeddings = self.sentence_model.encode([text1, text2])
        return cosine_similarity([embeddings[0]], [embeddings[1]])[0][0]

    def check_content(self, generated_answer, recall_content):
        """主检查逻辑"""
        # 提取目标内容
        target_knowledge = recall_content["search"][0]["knowledgec"] if len(recall_content["search"]) > 0 else ""
        all_knowledge = [item["knowledgec"] for item in recall_content["search"]]

        # 预处理文本
        processed_answer = self.preprocess(generated_answer)
        processed_target = self.preprocess(target_knowledge)
        processed_all = [self.preprocess(t) for t in all_knowledge]

        # 定义结果结构
        results = {
            "search[0]_match": {"TF-IDF": 0, "Transformers": 0, "Sentence": 0},  # 结果键名同步修改
            "any_match": {"TF-IDF": 0, "Transformers": 0, "Sentence": 0}
        }

        # 检查search[1]
        if processed_target:
            # TF-IDF
            sim_tfidf = self.tfidf_similarity(processed_answer, processed_target)
            results["search[0]_match"]["TF-IDF"] = 1 if sim_tfidf >= THRESHOLD else 0

            # Transformers
            sim_trans = self.transformers_similarity(generated_answer, target_knowledge)
            results["search[0]_match"]["Transformers"] = 1 if sim_trans >= THRESHOLD else 0

            # Sentence
            sim_sent = self.sentence_similarity(generated_answer, target_knowledge)
            results["search[0]_match"]["Sentence"] = 1 if sim_sent >= THRESHOLD else 0

        # 检查所有内容
        max_sim = {"TF-IDF": 0, "Transformers": 0, "Sentence": 0}
        for text in all_knowledge:
            # TF-IDF
            sim = self.tfidf_similarity(processed_answer, self.preprocess(text))
            max_sim["TF-IDF"] = max(max_sim["TF-IDF"], sim)

            # Transformers
            sim = self.transformers_similarity(generated_answer, text)
            max_sim["Transformers"] = max(max_sim["Transformers"], sim)

            # Sentence
            sim = self.sentence_similarity(generated_answer, text)
            max_sim["Sentence"] = max(max_sim["Sentence"], sim)

        for method in ["TF-IDF", "Transformers", "Sentence"]:
            results["any_match"][method] = 1 if max_sim[method] >= THRESHOLD else 0

        return results

# 使用示例
if __name__ == "__main__":
    checker = SemanticChecker()
    
    generated_answer = "使用快捷键Ctrl + B，输入:set -g mouse on 启用。"
    recall_content = {
        "search": [
            {"knowledgec": "远程Linux的常用工具——tmux终端复用器...3.3 在tmux设置鼠标滚动查看信息 tmux对滚屏不是很友好，默认是不能利用鼠标滚动的，但可以通过以下方法配置 按下ctrl+b,然后输入:set -g mouse on，按回车即可"},
            {"knowledgec": "标准问题：消息有声音提醒吗？...安装不了的原因..."},
            {"knowledgec": "具体实施方式..."}
        ]
    }

    results = checker.check_content(generated_answer, recall_content)
    
    logging.info("搜索结果匹配情况：")
    logging.info(f"在search[0]中的匹配：{results['search[0]_match']}")
    logging.info(f"在任意位置匹配：{results['any_match']}")