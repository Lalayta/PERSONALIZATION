import matplotlib.pyplot as plt
import numpy as np

# 设置中文字体支持
plt.rcParams['font.sans-serif'] = ['SimHei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# 数据准备
categories = ['C0', 'C1', 'C2']
machine_car = [95.8, 93.9, 92]
machine_completeness = [93, 90, 87]
machine_coverage = [96.3, 93.3, 90.6]
manual_car = [90, 86, 85.7]
manual_completeness = [85, 91, 77.1]
manual_coverage = [100, 83, 77.1]

# 设置柱状图参数
bar_width = 0.12
x_pos = np.arange(len(categories))

# 创建图形和坐标轴
fig, ax = plt.subplots(figsize=(14, 8))

# 绘制柱状图
bars1 = ax.bar(x_pos - 2.5*bar_width, machine_car, width=bar_width, label='Machine CAR', color='#1f77b4')
bars2 = ax.bar(x_pos - 1.5*bar_width, machine_completeness, width=bar_width, label='Machine Completeness', color='#ff7f0e')
bars3 = ax.bar(x_pos - 0.5*bar_width, machine_coverage, width=bar_width, label='Machine Coverage', color='#2ca02c')
bars4 = ax.bar(x_pos + 0.5*bar_width, manual_car, width=bar_width, label='Manual CAR', color='#d62728')
bars5 = ax.bar(x_pos + 1.5*bar_width, manual_completeness, width=bar_width, label='Manual Completeness', color='#9467bd')
bars6 = ax.bar(x_pos + 2.5*bar_width, manual_coverage, width=bar_width, label='Manual Coverage', color='#8c564b')

# 添加数值标签
def add_value_labels(bars):
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height + 0.5,
                f'{height:.1f}', ha='center', va='bottom', fontsize=9)

add_value_labels(bars1)
add_value_labels(bars2)
add_value_labels(bars3)
add_value_labels(bars4)
add_value_labels(bars5)
add_value_labels(bars6)

# 添加标签和标题
ax.set_xlabel('文件复杂度类别', fontsize=12)
ax.set_ylabel('得分（百分制）', fontsize=12)
ax.set_title('不同文件复杂度类别下机器与人工检查方式的得分对比', fontsize=14)
ax.set_xticks(x_pos)
ax.set_xticklabels(categories)
ax.legend(bbox_to_anchor=(1.05, 1), loc='upper left')

# 设置y轴范围
ax.set_ylim(0, 105)

# 添加网格线以便更容易读取数值
ax.grid(axis='y', alpha=0.3)

# 调整布局
plt.tight_layout()

# 显示图形
plt.show()