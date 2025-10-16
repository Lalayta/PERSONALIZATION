import matplotlib.pyplot as plt
import numpy as np

# 设置中文字体 - 如果您的系统没有SimHei字体，可以使用其他字体或英文
plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans', 'Arial']
plt.rcParams['axes.unicode_minus'] = False

# 数据准备
categories = ['C0', 'C1', 'C2']
x = np.arange(len(categories))  # 类别位置
width = 0.12  # 稍微调整柱状图宽度，使图形更美观

# 机器检查数据
machine_car = [94.62, 94.62, 94.62]
machine_completeness = [90.98, 90.98, 90.98]
machine_coverage = [93.76, 93.76, 93.76]

# 人工检查数据
manual_car = [75.71, 75.71, 75.71]
manual_completeness = [89.05, 89.05, 89.05]
manual_coverage = [83.81, 83.81, 83.81]

# 创建图形和轴
fig, ax = plt.subplots(figsize=(14, 8))

# 定义颜色
colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b']

# 绘制柱状图
rects1 = ax.bar(x - width*2.5, machine_car, width, label='机器-car', color=colors[0])
rects2 = ax.bar(x - width*1.5, machine_completeness, width, label='机器-completeness', color=colors[1])
rects3 = ax.bar(x - width*0.5, machine_coverage, width, label='机器-coverage', color=colors[2])
rects4 = ax.bar(x + width*0.5, manual_car, width, label='人工-car', color=colors[3])
rects5 = ax.bar(x + width*1.5, manual_completeness, width, label='人工-completeness', color=colors[4])
rects6 = ax.bar(x + width*2.5, manual_coverage, width, label='人工-coverage', color=colors[5])

# 添加标签、标题和自定义x轴标签
ax.set_xlabel('文件复杂度等级', fontsize=12)
ax.set_ylabel('百分制平均分', fontsize=12)
ax.set_title('不同复杂度等级下机器与人工检查得分对比', fontsize=14, fontweight='bold')
ax.set_xticks(x)
ax.set_xticklabels(categories)
ax.legend(bbox_to_anchor=(1.05, 1), loc='upper left')  # 将图例放在图表右侧

# 设置y轴范围，使图表更美观
ax.set_ylim(0, 100)

# 在柱状图上添加数值标签
def autolabel(rects):
    for rect in rects:
        height = rect.get_height()
        ax.annotate('{:.1f}'.format(height),
                    xy=(rect.get_x() + rect.get_width() / 2, height),
                    xytext=(0, 3),  # 3点垂直偏移
                    textcoords="offset points",
                    ha='center', va='bottom', fontsize=8)

autolabel(rects1)
autolabel(rects2)
autolabel(rects3)
autolabel(rects4)
autolabel(rects5)
autolabel(rects6)

# 添加网格线以便于读取数值
ax.grid(axis='y', linestyle='--', alpha=0.7)

# 调整布局
plt.tight_layout()

# 显示图形
plt.show()

# 可选：保存图像
# plt.savefig('score_comparison.png', dpi=300, bbox_inches='tight')