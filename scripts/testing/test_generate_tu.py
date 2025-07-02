import matplotlib.pyplot as plt
import pandas as pd

file = r"C:\Users\zhuli1001\Desktop\新建 XLSX 工作表.xlsx"

excel_data = pd.ExcelFile(file)

# 选择 Sheet1，并清洗数据
df = excel_data.parse('Sheet1')

# 去除空行
df_clean = df.dropna(subset=['统计指标介绍', '第一次统计指标值'])

# 只保留“准确率”相关的行
accuracy_df = df_clean[df_clean['统计指标'].astype(str).str.contains('准确率')]

# 提取要画图的数据
x_labels = accuracy_df['统计指标介绍']
y_values_first = accuracy_df['第一次统计指标值']
y_values_second = accuracy_df['第二次统计指标值']

# 画图
plt.figure(figsize=(10, 6))
bar_width = 0.35
x = range(len(x_labels))

# 绘制第一轮和第二轮准确率
plt.bar(x, y_values_first, width=bar_width, label='第一次准确率', color='skyblue')
plt.bar([i + bar_width for i in x], y_values_second, width=bar_width, label='第二次准确率', color='orange')

# 添加标签与标题
plt.xlabel('统计指标')
plt.ylabel('准确率值')
plt.title('准确率对比图')
plt.xticks([i + bar_width / 2 for i in x], x_labels, rotation=45, ha='right')
plt.legend()
plt.tight_layout()

plt.show()
