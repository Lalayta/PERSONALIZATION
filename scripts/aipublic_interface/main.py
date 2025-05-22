import json
from get_session import SessionManager
from knowledge_search_client import KnowledgeSearchClient
from knowledge_chat_client import KnowledgeChatClient


def main():
    # 指定环境和用户名
    env = "prod"
    user_name = "zhuli1001"

    # 初始化 SessionManager 并获取 SESSION_ID
    session_manager = SessionManager(env=env)
    session_id = session_manager.get_session_id(user_name)

    if not session_id:
        print("[错误] 无法获取 SESSION_ID，程序终止")
        return

    # 初始化 KnowledgeSearchClient
    # search_client = KnowledgeSearchClient(env=env)
    query_client = KnowledgeChatClient(env=env)

    query = "你好，我该如何连接公司的打印机。"
    PROMPT = (
        "我需要你扮演一个专业的客服，请以正式的风格回答用户的问题\n"
        "在你的回答中，不要出现“上下文信息”等字段。\n"
        "请按照下面的步骤顺序，一步一步来给出的答案\n"
        "1. **信息抽取**：这一步要求从用户问题中抽取出实体和意图信息\n"
        "2. **知识ID内容选择**：从参考知识信息中找到能够回答用户问题的一个或多个知识片段。\n"
        "3. **实体概念确认**：确认步骤1抽取的实体是否出现在步骤2选择的知识内容中，如不一致则返回‘否’并给出原因\n"
        "4. **答案总结生成**：如果实体一致，根据知识内容和用户意图生成最终回答"
    )

    # 更新 session 中的 Cookie 头部
    cookie_str = f"SESSION_ID={session_id}"
    if 'Cookie' in query_client.session.headers:
        # 如果已有 Cookie，追加
        query_client.session.headers['Cookie'] += f"; {cookie_str}"
    else:
        query_client.session.headers['Cookie'] = cookie_str

    # 示例调用搜索接口
    query = "请假"
    kb_id = 80125
    # result = query_client.search_knowledge(query, knowledge_base_id=kb_id)
    result = query_client.chat(query=query, prompt=PROMPT, knowledge_base_id=80125)

    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
