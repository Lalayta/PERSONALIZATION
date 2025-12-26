import pandas as pd
import random
import os
import chardet

# ----------------------------
# 配置部分
# ----------------------------
input_folder = r"C:\Users\chenjialing\Desktop\销售问答"
typo_min, typo_max = 1,1
sample_ratio = 1

# ----------------------------
# 错别字替换规则
# ----------------------------
typo_dict = {
    "的": ["地", "得", "滴"],
    "是": ["事", "市", "士"],
    "在": ["再", "载"],
    "不": ["步", "布", "卜"],
    "我": ["窝", "哦", "喔"],
    "你": ["呢", "尼", "妳"],
    "他": ["它", "她"],
    "这": ["者", "着", "折"],
    "有": ["又", "友", "油"],
    "好": ["号", "浩", "耗"],
    "想": ["响", "项", "象"],
    "看": ["刊", "砍", "侃"],
    "说": ["硕", "锁", "税"],
    "就": ["旧", "纠", "救"],
    "还": ["孩", "含", "韩"],
    "要": ["药", "邀", "咬"],
    "吗": ["嘛", "马", "吗？"],
    "会": ["绘", "惠", "汇"],
    "能": ["呢", "嫩", "恁"],
}

keyboard_neighbors = {
    "你": ["呢", "泥", "妮"],
    "我": ["哦", "窝", "饿"],
    "是": ["事", "市", "士"],
    "在": ["再", "载"],
    "有": ["友", "油", "由"],
    "好": ["耗", "号", "浩"],
    "不": ["步", "布"],
    "看": ["砍", "刊"],
}

def random_insert(text):
    pos = random.randint(0, len(text))
    insert_char = random.choice("的一是在有不我你他吗和就也还再能会说要去来看吧真给没想都")
    return text[:pos] + insert_char + text[pos:]

def random_delete(text):
    if len(text) <= 1:
        return text
    pos = random.randint(0, len(text)-1)
    return text[:pos] + text[pos+1:]

def introduce_typos(text, n_typos=1):
    if not isinstance(text, str) or len(text) < 2:
        return text
    chars = list(text)
    for _ in range(n_typos):
        typo_type = random.choice(["replace", "insert", "delete"])
        if typo_type == "replace":
            idx = random.randint(0, len(chars)-1)
            ch = chars[idx]
            if ch in typo_dict:
                chars[idx] = random.choice(typo_dict[ch])
            elif ch in keyboard_neighbors:
                chars[idx] = random.choice(keyboard_neighbors[ch])
            else:
                chars[idx] = random.choice("的一是在有不我你他吗和就也还再能会说要去来看吧真给没想都")

        elif typo_type == "insert":
            text = "".join(chars)
            text = random_insert(text)
            chars = list(text)

        elif typo_type == "delete":
            text = "".join(chars)
            text = random_delete(text)
            chars = list(text)

    return "".join(chars)

def detect_encoding(file_path):
    with open(file_path, 'rb') as f:
        return chardet.detect(f.read(200000))['encoding']


# ----------------------------
# 主流程：自动处理 CSV + XLSX
# ----------------------------
for filename in os.listdir(input_folder):

    file_path = os.path.join(input_folder, filename)

    # 判断文件格式
    is_csv = filename.lower().endswith(".csv")
    is_xlsx = filename.lower().endswith(".xlsx")

    if not (is_csv or is_xlsx):
        continue

    try:
        print(f"\n📂 正在处理：{filename}")

        # ----------- 读取 CSV 文件 -----------
        if is_csv:
            encoding = detect_encoding(file_path)
            print(f"   - CSV 编码: {encoding}")
            df = pd.read_csv(file_path, encoding="gbk")

        # ----------- 读取 XLSX 文件 -----------
        elif is_xlsx:
            df = pd.read_excel(file_path)
            print(f"   - XLSX 已读取")

        # ----------- 自动识别 question 列名 -----------
        if "question" in df.columns:
            q_col = "question"
        elif "query" in df.columns:
            q_col = "query"
        else:
            print(f"⚠️ 跳过 {filename}：找不到 question 或 query 列")
            continue

        # 抽样
        sample_n = max(1, int(len(df) * sample_ratio))
        df_sample = df.sample(n=sample_n, random_state=42).copy()

        # 为抽样行生成错别字版本
        df_sample["f-question"] = df_sample[q_col].apply(
            lambda q: introduce_typos(q, random.randint(typo_min, typo_max))
        )

        # 写回原 DataFrame
        df.loc[df_sample.index, "f-question"] = df_sample["f-question"]

        # ----------- 保存回原文件 -----------
        if is_csv:
            df.to_csv(file_path, index=False, encoding="utf-8-sig")
        else:
            df.to_excel(file_path, index=False)

        print(f"✅ 已更新：{filename}")

    except Exception as e:
        print(f"❌ 处理失败：{filename}，错误：{e}")
