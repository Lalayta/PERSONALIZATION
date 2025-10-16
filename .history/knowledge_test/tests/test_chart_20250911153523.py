import matplotlib.pyplot as plt
import numpy as np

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

# 创建图形
plt.figure(figsize=(14, 8))

# 绘制柱状图
plt.bar(x_pos - 2.5*bar_width, machine_car, width=bar_width, label='Machine CAR', color='#1f77b4')
plt.bar(x_pos - 1.5*bar_width, machine_completeness, width=bar_width, label='Machine Completeness', color='#ff7f0e')
plt.bar(x_pos - 0.5*bar_width, machine_coverage, width=bar_width, label='Machine Coverage', color='#2ca02c')
plt.bar(x_pos + 0.5*bar_width, manual_car, width=bar_width, label='Manual CAR', color='#d62728')
plt.bar(x_pos + 1.5*bar_width, manual_completeness, width=bar_width, label='Manual Completeness', color='#9467bd')
plt.bar(x_pos + 2.5*bar_width, manual_coverage, width=bar_width, label='Manual Coverage', color='#8c564b')

# 添加标签和标题
plt.xlabel('文件复杂度类别', fontsize=12)
plt.ylabel('得分（百分制）', fontsize=12)
plt.title('不同文件复杂度类别下机器与人工检查方式的得分对比', fontsize=14)
plt.xticks(x_pos, categories)
plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')

# 调整布局
plt.tight_layout()

# 显示图形
plt.show()