def process_accuracy_data(data):
    """
    处理包含"是否准确"字段的数据
    
    Args:
        data: 包含"是否准确"字段的数据列表
    """
    try:
        for item in data:
            value = item.get('是否准确', '')
            if '，' in value:
                answer, detail = value.split('，', 1)
                print("是否准确:", answer)
                print("具体说明:", detail)
            else:
                print("是否准确:", value)
    except Exception as e:
        print(f"处理数据时出错: {str(e)}")

def main():
    # 示例数据
    data = [{'是否准确': '否，\'有问题原始语句\': "中的换行符、特殊字符等无关内容清除后，"'}]
    
    # 处理数据
    process_accuracy_data(data)

if __name__ == "__main__":
    main()