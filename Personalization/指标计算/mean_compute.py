import os
import pandas as pd

# -----------------------------
# 配置
# -----------------------------
INPUT_DIR = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\result\结构化"
OUTPUT_SUMMARY = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\auto-init\result\结构化\整体字段正确率.xlsx"

# 要计算均值的列名（可以修改为其他列名）
TARGET_COLUMN_NAMES = ["字段正确率"]  # 修改为您需要的列名


def analyze_file(filepath):
    """分析单个文件，计算指定列的均值"""
    df = pd.read_excel(filepath)
    
    # 查找目标列
    target_cols = []
    for col in df.columns:
        if str(col).strip().lower() in [name.lower() for name in TARGET_COLUMN_NAMES]:
            target_cols.append(col)
    
    if not target_cols:
        return None
    
    file_results = []
    
    for col in target_cols:
        # 获取列数据，去除空值
        s = df[col].dropna()
        
        if len(s) == 0:
            continue
        
        # 计算均值
        mean_value = s.mean()
        
        stats = {
            "文件名": os.path.basename(filepath),
            "文件夹": os.path.dirname(filepath),
            "列名": col,
            "均值": mean_value,
            "数据量": len(s)
        }
        file_results.append(stats)
    
    return file_results


def main():
    # 存储所有结果
    all_results = []
    all_values = []  # 存储所有数值用于计算总体均值
    
    print(f"正在计算列 '{TARGET_COLUMN_NAMES}' 的均值...")
    
    # 遍历所有Excel文件
    for root, dirs, files in os.walk(INPUT_DIR):
        for fname in files:
            if fname.endswith(".xlsx") and not fname.startswith("~$"):  # 忽略临时文件
                filepath = os.path.join(root, fname)
                
                print(f"处理文件: {fname}")
                file_results = analyze_file(filepath)
                
                if file_results:
                    # 添加文件结果到总列表
                    all_results.extend(file_results)
                    
                    # 收集所有数值用于计算总体均值
                    df = pd.read_excel(filepath)
                    for result in file_results:
                        col_name = result["列名"]
                        if col_name in df.columns:
                            values = df[col_name].dropna()
                            all_values.extend(values.tolist())
    
    if not all_results:
        print(f"\n❌ 没有在指定列 '{TARGET_COLUMN_NAMES}' 中找到数据")
        return
    
    # 创建汇总DataFrame
    summary_df = pd.DataFrame(all_results)
    
    # 计算总体均值
    if all_values:
        overall_mean = pd.Series(all_values).mean()
        overall_stats = {
            "文件名": "所有文件",
            "文件夹": "总体统计",
            "列名": TARGET_COLUMN_NAMES[0] if TARGET_COLUMN_NAMES else "目标列",
            "均值": overall_mean,
            "数据量": len(all_values)
        }
        summary_df = pd.concat([summary_df, pd.DataFrame([overall_stats])], ignore_index=True)
    
    # 输出结果
    print("\n" + "="*80)
    print("均值计算结果汇总:")
    print("="*80)
    print(summary_df.to_string(index=False))
    
    # 显示简单的统计摘要
    print("\n" + "="*80)
    print("统计摘要:")
    print("="*80)
    
    # 按文件显示
    print("\n📁 按文件统计:")
    for _, row in summary_df.iterrows():
        if row["文件名"] != "所有文件":
            print(f"  文件: {row['文件名']}, 列: {row['列名']}, 均值: {row['均值']:.6f}, 数据量: {row['数据量']}")
    
    # 显示总体均值
    if all_values:
        print(f"\n🎯 总体均值: {overall_mean:.6f}")
        print(f"📊 总数据量: {len(all_values)} 条记录")
        print(f"📈 处理文件数: {len(set([r['文件名'] for r in all_results if r['文件名'] != '所有文件']))} 个")
    
    # 保存到Excel
    summary_df.to_excel(OUTPUT_SUMMARY, index=False)
    print(f"\n💾 结果已保存到: {OUTPUT_SUMMARY}")


if __name__ == "__main__":
    main()