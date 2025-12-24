import os
import json
import pandas as pd
from datetime import datetime
import ast
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from interfaces.upload_initialize import UploadInitializeClient


# -------------------------------------------------------
# 将字符串格式的 list / dict 转换为 python 对象
# -------------------------------------------------------
def safe_parse(value):
    if isinstance(value, str):
        try:
            return ast.literal_eval(value)
        except Exception:
            return value
    return value


# -------------------------------------------------------
# 上传 Excel 中每条 configuration
# -------------------------------------------------------
def upload_profiles_to_server(excel_path, test=True):
    client = UploadInitializeClient()

    df = pd.read_excel(excel_path)
    print(f"📄 成功读取：{excel_path}，共 {len(df)} 条 configuration")

    success_count = 0
    fail_count = 0

    result_records = []   # ⭐ 用于保存上传结果

    for idx, row in df.iterrows():
        raw_dict = row.to_dict()

        # 字段自动转成真正的 list/dict
        initial_data = {k: safe_parse(v) for k, v in raw_dict.items()}

        # 生成 uuid
        import uuid
        uuid_val = f"reqtest-{datetime.now().strftime('%Y%m%d')}--{uuid.uuid4().hex[:8]}"

        # 从 Excel 读取 configId
        config_id = initial_data.get("configId")

        print(f"\n🚀 正在上传配置 {idx+1}/{len(df)} | uuid={uuid_val} | configId={config_id}")
        print(json.dumps(initial_data, ensure_ascii=False, indent=2))

        result, res_time = client.upload_initialize(
            uuid=uuid_val,
            configId=config_id,
            initialData=initial_data,
            test=test
        )

        # 默认记录
        status = None
        reason = None

        # 根据 status 判断上传成功
        if result is not None:
            status = result.get("data", {}).get("status")
            reason = result.get("data", {}).get("reason")
            config = result.get("data", {}).get("config")
            if status is True:
                print(f"✅ 状态判断：上传成功 | uuid={uuid_val} | 响应时间={res_time}")
                success_count += 1
            else:
                print(f"❌ 状态判断：上传失败 | uuid={uuid_val} | reason={reason}")
                fail_count += 1
        else:
            print(f"❌ 接口返回 None（可能是异常）| uuid={uuid_val}")
            fail_count += 1

        # ⭐ 添加到结果记录
        result_records.append({ 
            "uuid": uuid_val,
            "configId": config_id,
            "initiaData":initial_data,
            "status": status,
            "reason": reason,
            "config":config,
            "response_time": res_time
        })

    print("\n====================== 总结 ======================")
    print(f"初始化成功：{success_count}")
    print(f"初始化失败：{fail_count}")
    print("===================================================")

    # 保存结果
    save_upload_results(excel_path, result_records)


# -------------------------------------------------------
# 保存上传结果
# -------------------------------------------------------
def save_upload_results(excel_path, result_records):
    script_dir = os.path.dirname(__file__)
    result_dir = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_data\data_generator\base_profile"
    os.makedirs(result_dir, exist_ok=True)

    upload_filename = os.path.basename(excel_path).replace(".xlsx", "")
    result_file = os.path.join(result_dir, f"{upload_filename}_init_result.xlsx")

    df_result = pd.DataFrame(result_records)
    df_result.to_excel(result_file, index=False)

    print(f"\n💾 上传结果已保存：{result_file}")


# -------------------------------------------------------
# ⭐ 新增：批量上传整个文件夹中的所有 Excel 文件
# -------------------------------------------------------
def batch_upload_from_directory(directory_path, test=True):
    if not os.path.exists(directory_path):
        print(f"❌ 文件夹不存在：{directory_path}")
        return

    files = [f for f in os.listdir(directory_path) if f.endswith(".xlsx")]

    if not files:
        print(f"⚠️ 未找到任何 .xlsx 文件：{directory_path}")
        return

    print(f"📂 发现 {len(files)} 个 Excel 文件，将逐个上传：\n")
    for f in files:
        excel_path = os.path.join(directory_path, f)
        print(f"\n===============================")
        print(f"▶ 开始处理文件：{excel_path}")
        print(f"===============================")
        upload_profiles_to_server(excel_path, test=test)


# -------------------------------------------------------
# 主入口
# -------------------------------------------------------
if __name__ == "__main__":
    # ⭐ 修改为指定文件夹路径（批量上传）
    folder_path = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_data\data_generator\base_profile"

    batch_upload_from_directory(folder_path)
