import os
import re
import requests
import pandas as pd
import json
def verify_generated_answers(file_path, api_url, headers):
    # 读取Excel文件
    df = pd.read_excel(file_path, sheet_name='Sheet1')

    # 验证必要列
    required_columns = ["标准答案", "生成内容", "生成正确"]
    if not all(col in df.columns for col in required_columns):
        raise ValueError("Excel必须包含'标准答案','生成答案','生成正确'三列")

    def split_content(text, max_length=2000):
        """智能分割生成内容"""
        if not text.strip():
            return []

        # 按段落分割保留结构
        paragraphs = [p.strip() for p in re.split(r'\n{2,}', text) if p.strip()]
        segments = []
        current_segment = []
        current_length = 0

        for para in paragraphs:
            para_len = len(para) + 2  # 保留段落间距
            if current_length + para_len > max_length:
                segments.append("\n\n".join(current_segment))
                current_segment = [para]
                current_length = para_len
            else:
                current_segment.append(para)
                current_length += para_len

        if current_segment:
            segments.append("\n\n".join(current_segment))

        return segments

    # 处理每行数据
    for index, row in df.iterrows():
        try:
            standard = str(row["标准答案"]).strip()
            raw_generated = str(row["生成内容"]).strip()

            # 提取 data.result 作为生成内容
            generated = ""
            try:
                json_data = json.loads(raw_generated)

                if json_data is None:  # 处理 "null"
                    print(f"行 {index + 1} 是 null，使用空值")
                    generated = ""
                else:
                    generated = json_data.get("data", {}).get("result", "").strip()
                    if not generated:
                        print(f"行 {index + 1} 提取到空 result，使用空值")

            except json.JSONDecodeError:
                print(f"行 {index + 1} 的生成内容不是合法 JSON，使用原始内容")
                generated = raw_generated.strip()

            # 如果提取后 generated 为空，则直接标记为不通过并跳过调用 API
            if not generated:
                df.at[index, "生成正确"] = 0
                print(f"行 {index + 1} 的生成内容为空，标记为不通过")
                continue

            # 分割生成内容
            segments = split_content(generated, 3800)
            final_result = 0  # 初始化最终结果

            # 逐段验证
            for seg in segments:
                prompt = f"""
                【验证任务】判断生成内容是否符合标准答案要求
    
                ██ 验证标准 ██
                通过条件（结论=1）：
                1. 包含至少一个标准答案的核心要点
                2. 关键数据/步骤准确
                3. 无事实性错误
    
                不通过条件（结论=0）：
                1. 与标准答案完全无关
                2. 包含错误信息
                3. 关键要素缺失
    
                ██ 对比内容 ██
                [标准答案]（完整）
                {standard}
    
                [生成内容]（当前分段）
                {seg}
    
                ██ 输出要求 ██
                只需返回单个数字：
                1（通过） 或 0（不通过）
                """

                try:
                    response = requests.post(
                        api_url,
                        headers=headers,
                        json={
                            "messages": [
                                {"role": "system", "content": "您是严格的质量审核员，只需返回结论数字"},
                                {"role": "user", "content": prompt}
                            ],
                            "model": "gpt-4o-mini",
                            "temperature": 0.1,
                            "maxTokens": 100
                        },
                        timeout=30
                    )

                    # 直接提取数字结果
                    if response.status_code == 200:
                        result = response.json().get("data", {}).get("text", "").strip()
                        if result == "1":
                            # df.at[index, "生成正确"] = 1
                            final_result = 1
                            break  # 发现有效段落即终止

                except Exception as e:
                    print(f"行 {index + 1} 处理异常：{str(e)}")
                    continue

            df.at[index, "生成正确"] = final_result
            print(f"行 {index + 1} 结果 | 生成正确: {final_result}")

        except Exception as e_outer:
            print(f"🚨 行 {index + 1} 发生致命错误，跳过该行：{str(e_outer)}")
            df.at[index, "生成正确"] = 0
    # 保存结果
    output_path = file_path.replace(".xlsx", "_验证结果.xlsx")
    df.to_excel(output_path, index=False)
    print(f"处理完成！结果已保存至：{output_path}")


if __name__ == '__main__':
    # API配置
    api_config = {
        "url": "http://fosp-gateway.vemic.com/aigc-direct/api/aigc-server-t2/mix/v1/chat/completion/plus",
        "headers": {
            "Content-Type": "application/json",
            "Open-ID": "Im14F3LHQa72ool5Od",
            "Developer-Secret": "lRMpLoRP",
            "Service-Code": "aigc-direct",
            "Service-Type": "3",
            "User-Flag": "auto_test_answer_quality"
        }
    }

    # 文件输入
    while True:
        file_path = input("请输入Excel文件路径：").strip()
        if os.path.exists(file_path) and file_path.lower().endswith(('.xlsx', '.xls')):
            break
        print("文件路径无效或不是Excel文件！")

    verify_generated_answers(file_path, api_config["url"], api_config["headers"])