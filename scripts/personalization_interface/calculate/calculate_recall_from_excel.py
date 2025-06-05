import re
import pandas as pd


def calculate_recall_from_excel(input_path, output_path):
    """
    从Excel文件读取数据并计算召回率

    参数：
    input_path : 输入Excel文件路径
    output_path : 结果保存路径
    """
    # 读取Excel数据（注意需要openpyxl支持）
    try:
        df = pd.read_excel(input_path, engine='openpyxl')
    except ImportError:
        raise ImportError("请先安装依赖库：pip install openpyxl pandas")

    results = []

    for _, row in df.iterrows():
        # 解析标准产品列表（自动编号1-N）
        products = [
            p.strip()
            for p in str(row["产品名称"]).split('\n')
            if p.strip()
        ]
        total = len(products)

        # 提取召回产品ID（兼容中英文冒号）
        recalled_ids = set(
            re.findall(r"推荐产品\s*(\d+)[：:]", str(row["召回内容"]))
        )

        # 计算召回指标
        results.append({
            "问题": row["问题"],
            "总产品数": total,
            "召回产品数": len(recalled_ids),
            "召回产品ID": ", ".join(sorted(recalled_ids, key=int)),
            "召回率": len(recalled_ids) / total,
            "召回详情": f"{len(recalled_ids)}/{total}"
        })

    # 转换结果为DataFrame
    result_df = pd.DataFrame(results)

    # 优化显示格式
    result_df["召回率"] = result_df["召回率"].apply(
        lambda x: f"{x:.2%}")

    # 保存结果到新Excel文件
    result_df.to_excel(output_path, index=False)
    print(f"处理完成，结果已保存至：{output_path}")


if __name__ == "__main__":
    # 使用示例（请根据实际情况修改路径）
    calculate_recall_from_excel(
        input_path="/knowledgeGen/output/I/fileType\\reTesting\\productRecall_I.xlsx",  # 原始数据文件
        output_path="/knowledgeGen/output/I/fileType\\reTesting\\productRecall_II.xlsx"  # 输出结果文件
    )