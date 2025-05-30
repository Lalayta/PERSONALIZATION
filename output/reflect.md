# utils

## [cacul_recall.py](assets/cacul_recall.py)

计算指定列的召回率

```
        correct = df[col].apply(lambda x: 
            1 if str(x).strip() in ['是', '1'] else 
            0 if str(x).strip() in ['否', '0'] else 
            None
```

将 DataFrame df 中某一列 col 的值转换为 1、0 或 None，规则如下：
如果值是 '是' 或 '1'（忽略前后空格），则转为 1
如果值是 '否' 或 '0'（忽略前后空格），则转为 0
其他情况返回 None
结果保存在变量 correct 中。

## [ffs.py](assets/ffs.py)











# aipublic_interface

## [file_upload_client.py](assets/file_upload_client.py)

该脚本是一个文件上传客户端工具，主要完成以下功能：

从本地加载配置；
使用 requests 发起 HTTP 文件上传请求；
支持判断 Excel 文件格式是否为 QA 表格；
返回上传后的文件信息（如唯一 ID、类型等）；
可用于自动化上传知识库或问答数据到服务端。

```
# 禁用 SSL 证书验证警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)
```

```
 root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")) 
# “os.path.abspath” 是 Python 中 “os.path” 模块下的一个函数。它的作用是将指定的路径转换为绝对路径。
```

```
        # os.path.basename 是 Python 中 os.path 模块的一个函数，它用于从完整的文件路径中提取出文件名部分。
        file_name = os.path.basename(file_path)
        name = os.path.splitext(file_name)[0]  # 新增：不带扩展名
        # Path(file_path).suffix 会获取文件路径对应的文件扩展名部分
        file_type = Path(file_path).suffix.lower().strip(".")
```

```apache
# 尝试执行文件上传操作
try:
    # 打开文件以二进制模式读取
    with open(file_path, 'rb') as file:
        # 准备文件字典，包含文件名、文件对象和MIME类型
        files = {'file': (file_name, file, 'application/octet-stream')}
        # 发起POST请求上传文件，同时禁用SSL验证
        response = self.session.post(upload_url, data=payload, files=files, verify=False)
        # 打印响应对象
        print(f"{response}")
        # 检查响应状态，如果存在错误则抛出异常
        response.raise_for_status()
        # 解析响应JSON数据
        data = response.json()
        # 从响应数据中提取ffsId
        ffs_id = data.get("data", {}).get("ffsId", "")

        # 初始化storageForm变量
        storageForm = ""
        # 如果文件类型是Excel，则进一步检查其类型
        if file_type in ["xls", "xlsx"]:
            storageForm = self.check_excel_type(file_path)

        # 返回包含上传文件信息的字典
        return {
            "ffs_id": ffs_id,
            "name": name,
            "type": file_type,
            "file_name": file_name,
            "storageForm": storageForm
        }

# 捕获请求异常
except requests.RequestException as e:
    # 打印错误信息
    print(f"[错误] 文件上传失败: {e}")
    # 返回空字典表示上传失败
    return {}
```

## [get_session.py](assets/get_session.py)

这个脚本是 SessionManager 类的实现，主要用于：
加载配置文件；
初始化请求会话（session）；
向服务端发起登录请求，获取 SESSION_ID 用于后续接口认证。


```
# 忽略 SSL 证书警告（仅用于测试环境）
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)
```
