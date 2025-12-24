import os
import glob
import json
import sys
import uuid
import pandas as pd

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from interfaces.profile_initialize import ProfileClient

# -------------------------------
# 配置输入文件夹与输出文件夹
# -------------------------------
INPUT_DIR = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_data\data_generator\base_config\反向data"
OUTPUT_DIR = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\profile_init_result"

os.makedirs(OUTPUT_DIR, exist_ok=True)

# 递归搜索所有子目录下的 .xlsx
excel_files = glob.glob(os.path.join(INPUT_DIR, "**", "*.xlsx"), recursive=True)

if not excel_files:
    print(f"❌ 未找到 Excel 文件，请检查目录: {INPUT_DIR}")
    exit(1)

print(f"📁 发现 {len(excel_files)} 个 Excel 文件")
for f in excel_files:

    print(" -", f)

client = ProfileClient()

# 辅助函数：把 Python 风格字符串转为 JSON 对象
def parse_json_field(raw):
    if isinstance(raw, str):
        try:
            return json.loads(raw.replace("'", '"'))
        except:
            return None
    return raw

# -------------------------------
# 处理每一个 Excel 输入文件
# -------------------------------
for file_path in excel_files:

    # === 提取相对路径以保留输入子目录结构 ===
    relpath = os.path.relpath(file_path, INPUT_DIR)  # e.g., "folder1/file.xlsx"
    sub_folder = os.path.dirname(relpath)            # e.g., "folder1"

    # === 输出子目录 ===
    output_subdir = os.path.join(OUTPUT_DIR, sub_folder)
    os.makedirs(output_subdir, exist_ok=True)

    # === 输出文件名 ===
    base_name = os.path.splitext(os.path.basename(file_path))[0]
    output_file = os.path.join(output_subdir, f"{base_name}_init_result.xlsx")

    # === 读取 Excel ===
    try:
        df = pd.read_excel(file_path)
    except Exception as e:
        print(f"⚠ 无法读取文件 {file_path}: {e}")
        continue

    print(f"📥 处理文件: {file_path}，共 {len(df)} 条记录 -> 输出至: {output_subdir}")

    results = []

    # 遍历记录
    for idx, row in df.iterrows():

        # 自动组装 functionProfile
        if "functionProfile" in df.columns:
            raw_fp = row.get("functionProfile")
            if isinstance(raw_fp, str):
                try:
                    function_profile = json.loads(raw_fp.replace("'", '"'))
                except Exception as e:
                    print(f"⚠ 解析 functionProfile 失败 idx={idx}: {e}")
                    continue
            else:
                function_profile = raw_fp
        else:
            function_profile = {
                "function_summary": row.get("function_summary", ""),
                "basic_fields": parse_json_field(row.get("basic_fields", [])),
                "recommended_fields": parse_json_field(row.get("recommended_fields", [])),
                "update_method": row.get("update_method", ""),
                "update_freq": row.get("update_freq", ""),
                "timeliness": row.get("timeliness", ""),
            }
        print(function_profile)
        config_id = row.get("configId")
        user_id = f"user-{uuid.uuid4().hex[:8]}"

        req_uuid = f"req-profile-{uuid.uuid4().hex[:8]}"

        start_time = pd.Timestamp.now()
        result = client.profile_initialize(
            uuid=req_uuid,
            configId=config_id,
            userId=user_id,
            functionProfile=function_profile,
            test=True
        )
        end_time = pd.Timestamp.now()
        elapsed_s = (end_time - start_time).total_seconds()

        if result is not None:
            data = result.get("data", {})
            results.append({
                "uuid": req_uuid,
                "configId": config_id,
                "userId": user_id,
                "functionProfile" : function_profile,
                "success": result.get("success"),
                "reason": data.get("reason"),
                "response_time_s": elapsed_s,
                "config": data.get("config")
            })
        else:
            results.append({
                "uuid": req_uuid,
                "configId": config_id,
                "userId": user_id,
                "functionProfile" : function_profile,
                "success": False,
                "reason": data.get("reason"),
                "response_time_s": elapsed_s,
                "config": data.get("config")
            })

    # 保存结果
    if results:
        pd.DataFrame(results).to_excel(output_file, index=False)
        print(f"✅ 已保存结果：{output_file}")
    else:
        print(f"⚠ 文件 {file_path} 未生成任何结果")

print("🎉 全部文件处理完成！")
