import os
import logging
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import base64
from io import BytesIO
from PIL import Image
import matplotlib.font_manager as fm
from scripts.utils.get_seatable_content import SeaTableClient
from scripts.utils.write_seatable_content import InputSeaTableClient

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

# 设置支持中文的字体
def set_chinese_font():
    """设置支持中文的字体"""
    try:
        # 尝试使用系统中已安装的思源黑体
        font_path = fm.findfont(fm.FontProperties(family=['Source Han Sans', 'SimHei', 'Microsoft YaHei']))
        plt.rcParams['font.family'] = fm.FontProperties(fname=font_path).get_name()
    except:
        # 如果找不到合适的字体，使用默认设置但设置字体为支持中文的
        plt.rcParams['font.family'] = ['Arial Unicode MS', 'SimHei', 'Microsoft YaHei', 'sans-serif']
    plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题


def analyze_seatable_data(
        table_name: str,
        api_token: str,
        server_url: str = 'https://seatable.vemic.com/'
):
    """
    分析SeaTable数据：
    1. 计算前三列(生成正确、top1准确性、召回内容准确性)中1的比率
    2. 绘制后两列(余弦相似度、BLEU分数)的分布图
    3. 创建新的行存储分析结果
    """
    # 设置中文字体
    set_chinese_font()

    # 创建读取客户端
    read_client = SeaTableClient(api_token=api_token, table_name=table_name, server_url=server_url)
    # 创建写入客户端
    write_client = InputSeaTableClient(api_token=api_token, table_name=table_name, server_url=server_url)

    logging.info(f"✅ 从SeaTable表 {table_name} 读取数据...")
    # 获取所有行数据
    all_rows = read_client.get_all_rows()

    if not all_rows:
        logging.info(f"⚠️ 表 {table_name} 中没有找到数据")
        return

    logging.info(f"📊 共读取到 {len(all_rows)} 条记录")

    # 打印实际列名
    if all_rows:
        logging.info("表中实际存在的列名:")
        for col_name in all_rows[0].keys():
            logging.info(f"- {col_name}")

    # 转换为DataFrame便于分析
    df = pd.DataFrame(all_rows)

    # 1. 计算准确率指标
    summary_results = {}

    # 更精确的列名匹配
    gen_correct_col = next((col for col in df.columns if "生成正确" in col), None)
    top1_col = next((col for col in df.columns if "top1" in col and "准确性" in col), None)
    recall_col = next((col for col in df.columns if "召回" in col and "内容" in col and "准确性" in col), None)
    cosine_col = next((col for col in df.columns if "余弦" in col and "相似度" in col), None)
    bleu_col = next((col for col in df.columns if "BLEU" in col and "分数" in col), None)

    logging.info("\n🔍 列名匹配结果:")
    logging.info(f"生成正确列: {gen_correct_col or '未找到'}")
    logging.info(f"top1准确性列: {top1_col or '未找到'}")
    logging.info(f"召回内容准确性列: {recall_col or '未找到'}")
    logging.info(f"余弦相似度列: {cosine_col or '未找到'}")
    logging.info(f"BLEU分数列: {bleu_col or '未找到'}")

    # 定义要处理的列
    accuracy_columns = [
        (gen_correct_col, "生成正确准确率"),
        (top1_col, "top1准确率"),
        (recall_col, "召回内容准确率")
    ]

    # 计算每列的准确率
    for col, metric in accuracy_columns:
        if col and col in df.columns:
            # 确保值为数值型
            df[col] = pd.to_numeric(df[col], errors='coerce')
            # 计算1的比率
            accuracy = df[col].mean()
            summary_results[metric] = round(accuracy, 4)
            logging.info(f"📈 {metric}: {summary_results[metric]}")
        elif col:
            logging.info(f"⚠️ 列 '{col}' 不存在于数据表中")
        else:
            logging.info(f"⚠️ 未找到匹配列，无法计算 {metric}")

    # 2. 绘制分布图
    dist_images = {}

    # 余弦相似度分布
    if cosine_col and cosine_col in df.columns:
        plt.figure(figsize=(10, 6))
        sns.histplot(df[cosine_col].dropna(), kde=True, bins=20, color='skyblue')
        plt.title("余弦相似度分布", fontsize=14)
        plt.xlabel("余弦相似度", fontsize=12)
        plt.ylabel("频数", fontsize=12)
        plt.grid(True, linestyle='--', alpha=0.7)

        # 保存为字节流
        buf = BytesIO()
        plt.savefig(buf, format='png', dpi=150, bbox_inches='tight')
        buf.seek(0)
        dist_images["余弦相似度分布图"] = buf
        plt.close()
        logging.info("✅ 成功创建余弦相似度分布图")
    else:
        logging.info("⚠️ 余弦相似度相关列不存在，无法绘制分布图")

    # BLEU分数分布
    if bleu_col and bleu_col in df.columns:
        plt.figure(figsize=(10, 6))
        sns.histplot(df[bleu_col].dropna(), kde=True, bins=20, color='salmon')
        plt.title("BLEU分数分布", fontsize=14)
        plt.xlabel("BLEU分数", fontsize=12)
        plt.ylabel("频数", fontsize=12)
        plt.grid(True, linestyle='--', alpha=0.7)

        # 保存为字节流
        buf = BytesIO()
        plt.savefig(buf, format='png', dpi=150, bbox_inches='tight')
        buf.seek(0)
        dist_images["BLEU分布图"] = buf
        plt.close()
        logging.info("✅ 成功创建BLEU分布图")
    else:
        logging.info("⚠️ BLEU分数相关列不存在，无法绘制分布图")

    # 3. 创建新的行存储分析结果
    logging.info("\n🔄 创建新的行存储分析结果...")

    # 确保数值列存在
    columns_to_ensure = {}
    for metric in summary_results.keys():
        columns_to_ensure[metric] = "number"
    for image_name in dist_images.keys():
        columns_to_ensure[image_name] = "image"

    write_client.ensure_columns_exist(columns_to_ensure)

    # 添加分布图 (使用base64数据URI方式)
    for col_name, image_buf in dist_images.items():
        try:
            # 创建图片base64数据URI
            base64_data = base64.b64encode(image_buf.getvalue()).decode('utf-8')
            data_uri = f"data:image/png;base64,{base64_data}"

            # 添加到新行数据
            summary_results[col_name] = [data_uri]
            logging.info(f"✅ 成功创建图片数据URI: {col_name}")
        except Exception as e:
            logging.info(f"❌ 处理图片失败: {str(e)}")

    # 添加新行到SeaTable
    if summary_results:
        try:
            write_client.append_row(summary_results)
            logging.info(f"✅ 成功添加统计结果行: {summary_results}")
        except Exception as e:
            logging.info(f"❌ 添加统计结果行失败: {str(e)}")
    else:
        logging.info("⚠️ 无有效分析结果，跳过添加新行")

    logging.info(f"\n✅ 分析完成，统计结果已添加到表 {table_name}")


if __name__ == "__main__":
    # SeaTable配置信息
    API_TOKEN = '14ae3c82ec669afd66ab20d343bf2a6ad7815441'
    TABLE_NAME = 'Table_test_sim'
    SERVER_URL = 'https://seatable.vemic.com/'

    # 执行分析
    analyze_seatable_data(
        table_name=TABLE_NAME,
        api_token=API_TOKEN,
        server_url=SERVER_URL
    )