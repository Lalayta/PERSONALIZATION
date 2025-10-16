import os
import json
import logging
import requests
from urllib3.exceptions import InsecureRequestWarning
from .get_session import SessionManager

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# 忽略 SSL 警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)


class KnowledgeChatClient:
    def __init__(self, env="prod", config_path=None, session=None):
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
        if config_path is None:
            config_path = os.path.join(root_dir, "config", "aipublic_config.json")

        all_config = self.load_config(config_path)

        if env not in all_config:
            raise ValueError(f"[错误] 配置文件中不存在环境标识 '{env}'，请检查 config 文件")

        self.config = all_config[env]
        self.session = session or requests.Session()

        # 设置请求头
        default_headers = self.config.get("headers",{})
        self.session.headers.update(default_headers)

        # 设置代理
        proxies = self.config.get("proxies",{})
        self.session.proxies.update(proxies)

        # 设置base_url
        self.base_url = self.config.get("base_url", "https://aipublic.vemic.com")

    @staticmethod
    def load_config(config_path: str) -> dict:
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logging.info(f"[错误] 加载配置失败: {e}")
            return {}

    def chat(self, query: str, prompt: str, knowledge_base_id: int, model: int = 1, recall_count: int = 5, conversation_id: str = None) -> dict:
        """调用知识问答接口"""
        chat_url = f"{self.base_url}/knowledge-base/chat"
        params = {
            "query": query,
            "prompt": prompt,
            "model": model,
            "recallCount": recall_count,
            "knowledgeBaseId": knowledge_base_id
        }
        if conversation_id:
            params["conversationId"] = conversation_id

        # 从当前的requests.Session实例中赋值一份请求头
        request_headers = self.session.headers.copy()
        request_headers["Content-Type"] = "application/json"

        try:
            # 修复：使用 json 参数而不是 params
            response = self.session.post(
                chat_url,
                json=params,  # 自动处理 JSON 序列化
                headers=request_headers,
                verify=False,
                timeout=120  # 添加超时
            )
            response.raise_for_status()  # 检查 HTTP 错误

            result = response.json()
            if result.get("success"):
                logging.info(f"[成功] {result.get('data', {}).get('result', '')}")
                return result
            else:
                error_msg = result.get("message", "Unknown API error")
                logging.info(f"[API错误] {error_msg}")
                return {}

        except requests.RequestException as e:
            logging.info(f"[请求错误] 调用问答接口失败: {str(e)}")
            return {}
        except json.JSONDecodeError:
            logging.info(f"[响应错误] 无效的JSON响应: {response.text[:200]}")
            return {}

    def chat_messages(self, messages, knowledge_base_id: int, model: int = 1, recall_count: int = 5, conversation_id: str = None) -> dict:
        """发送 messages 列表"""
        chat_url = f"{self.base_url}/knowledge-base/chat"
        payload = {
            "messages": messages,
            "model": model,
            "recallCount": recall_count,
            "knowledgeBaseId": knowledge_base_id
        }
        if conversation_id:
            payload["conversationId"] = conversation_id

        request_headers = self.session.headers.copy()
        request_headers["Content-Type"] = "application/json"

        try:
            resp = self.session.post(
                chat_url,
                json=payload,
                headers=request_headers,
                verify=False,
                timeout=30
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("success"):
                logging.info(f"[成功] {data.get('data', {}).get('result', '')}")
                return data
            else:
                logging.info(f"[API错误] {data}")
                return {}
        except requests.RequestException as e:
            logging.info(f"[请求错误] 调用问答接口失败: {str(e)}")
            return {}
        except Exception as e:
            try:
                logging.info(f"[响应错误] 文本: {resp.text[:200]}")
            except Exception:
                pass
            logging.info(f"[异常] {e}")
            return {}


        except requests.RequestException as e:
            logging.info(f"[请求错误] 调用问答接口失败: {str(e)}")
            return {}
        except json.JSONDecodeError:
            logging.info(f"[响应错误] 无效的JSON响应: {resp.text[:200]}")
            return {}

if __name__ == "__main__":
    sm = SessionManager(env="prod")
    sid = sm.get_session_id("gexinyi0212")
    sm.session.cookies.set("SESSION_ID", sid)

    client = KnowledgeChatClient(env="prod", session=sm.session)

    kb_id = 61194 
    import uuid
    conv_id = "conv-" + uuid.uuid4().hex
    
    query = ["你好，我该如何连接公司的打印机。"]

    PROMPT = (
        '''
        请按照下面的步骤顺序，一步一步来给出的答案
        1. 信息抽取：这一步要求从用户问题中抽取出实体和意图信息
        2. 知识ID内容选择：在这一步，需要从提供的参考知识信息中找到能够回答用户问题的一个或者多个知识片段。
        3. 实体概念确认：这一步需要确认步骤1抽取的实体信息是否出现在步骤2选择的知识ID内容中，如果字面值不一样，则代表实体信息不一致，不要根据参考知识信息来判断问题实体与知识ID实体是否一致，返回'是'或者'否', 并给出原因
        4. 答案总结生成：如果步骤3中实体概念不一致，告诉用户你无法回答他的问题；如果步骤3实体概念一致，则需要根据步骤2选择的知识ID内容，结合步骤1抽取的实体和意图信息，生成最终的答案，如果步骤2中选择了多个与用户问题相关知识ID内容，请综合多个知识ID内容来回答用户的问题
        步骤1-3是你的思考过程，不需要输出到回答中,你只需要输出步骤4中答案总结后面的内容
        参考知识信息如下：{knowledge_str}
        用户问题: {query}
        你的回答:'''
    )

    
    for i, q in enumerate(query, 1):
        res = client.chat(query=q, prompt=PROMPT, knowledge_base_id = kb_id, conversation_id=conv_id)
        print(f"[第{i}轮答复]", json.dumps(res, ensure_ascii=False, indent=2))
