import os
import json
import logging
import requests
from urllib3.exceptions import InsecureRequestWarning
from ..get_session import SessionManager

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# 忽略 SSL 警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)


class KnowledgeChatClient:
    def __init__(self, env="prod", config_path=None, session=None):
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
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
    sid = sm.get_session_id("chenjialing")
    sm.session.cookies.set("SESSION_ID", sid)

    client = KnowledgeChatClient(env="prod", session=sm.session)

    kb_id = 62304 
    import uuid
    conv_id = "conv-" + uuid.uuid4().hex
    
    query = ["流形度规的参数形式是什么?"]

    PROMPT = (
        '''
        请按照下面的步骤顺序，一步一步来给出的答案
        1.信息抽取（内部）
            抽取问题中的：实体（人、组织、地点、术语等）、时间范围、欲求（意图：事实查询/比较/建议/生成/证明等）、约束（语言、格式、长度、引用需求）和任何隐含假设。
            将歧义点标记，但不要立即向用户提问；在多数情况下先做合理假设并在最终答案中列出这些假设（见下）。
            知识检索与选择（内部）
            在可用知识库/网络上检索候选证据（若问题时效性或细节敏感，必须实时检索）。
            保留并排序最相关的 3–5 条“承重”证据（即支持关键断言的证据），记录每条证据的来源与发布日期。
        2.实体/概念一致性检验（内部）
            检查步骤1抽取的实体是否在步骤2选中的知识片段中出现（逐字比对与语义比对）。
            若字面不一致但语义一致，标注为“语义一致”；若不一致，标注为“不一致并说明差异的具体点（例如：命名差、范围差、时间点差）”。
        3.答案合成（内部）
            如果实体概念不一致：在最终输出中明确说明不能基于现有知识可靠回答，并列出需要的澄清或正确实体形式。
            如果实体概念一致或语义可对齐：基于所选证据综合回答，优先用高质量来源，必要时并列不同观点与不确定性。
            对所有重要事实性断言，附上对应的证据引用。
            对时间敏感或易变信息，加入“信息检索时间戳”（例如：信息检索到的最新日期）。
            对数值/算术推理：在内部逐位计算并在输出中展示完整计算步骤与结果（外显计算，但不展示内部链式思考）。
            对于“陷阱式/谜题式/措辞微妙”的问题，严格遵循题面字面描述，并在答案中解释为何这样理解（必要时指出常见的变体与区别）。
        步骤1-3是你的思考过程，不需要输出到回答中,你只需要输出步骤4中答案总结后面的内容
        参考知识信息如下：{knowledge_str}
        用户问题: {query}
        你的回答:'''
    )

    
    for i, q in enumerate(query, 1):
        res = client.chat(query=q, prompt=PROMPT, knowledge_base_id = kb_id, conversation_id=conv_id)
        print(f"[第{i}轮答复]", json.dumps(res, ensure_ascii=False, indent=2)) 