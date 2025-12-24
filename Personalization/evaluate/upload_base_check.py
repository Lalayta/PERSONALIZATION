import json
import pandas as pd
import os
import ast


def safe_load_dict(value):
    """
    安全解析 initiaData/config 字段：
    - 输入是 Python dict 字符串（单引号）
    - 输出 Python dict
    """
    if isinstance(value, dict):
        return value

    if not isinstance(value, str):
        raise ValueError("不是字符串格式")

    value = value.strip()

    if value.startswith("{") and value.endswith("}"):
        try:
            return ast.literal_eval(value)
        except Exception as e:
            raise ValueError(f"无法解析为 dict：{e}")
    else:
        raise ValueError("不是 dict 字符串")


def check_api_response(upload_data, response_data):
    errors = []

    # ---------- 规则 1：上传数据的键值对必须存在且一致 ----------
    for key, value in upload_data.items():
        if key not in response_data:
            errors.append(f"缺少字段：{key}")
            continue

        if isinstance(value, dict):
            if value != response_data[key]:
                errors.append(f"{key} 不一致：upload={value}, resp={response_data[key]}")
        else:
            if value != response_data[key]:
                errors.append(f"{key} 不一致：upload={value}, resp={response_data[key]}")

    # ---------- 规则 2：is_recommend ----------
    expected_is_recommend = len(upload_data.get("recommended_fields", [])) != 0
    actual_is_recommend = response_data.get("is_recommend")
    if expected_is_recommend != actual_is_recommend:
        errors.append(
            f"is_recommend 错误：expected={expected_is_recommend}, resp={actual_is_recommend}"
        )

    # ---------- 规则 3：global_update_time/count ----------
    if "global_update_time" not in response_data:
        errors.append("缺少 global_update_time")
    if "global_update_count" not in response_data:
        errors.append("缺少 global_update_count")

    # ---------- 规则 4：basic_profile ----------
    for field in upload_data.get("basic_fields", []):
        if response_data.get("basic_profile", {}).get(field) != {
            "value": "",
            "update_time": "",
        }:
            errors.append(f"basic_profile 字段不正确：{field}")

    # ---------- 规则 5：recommended_profile ----------
    for field in upload_data.get("recommended_fields", []):
        if response_data.get("recommended_profile", {}).get(field) != {
            "value": "",
            "update_time": "",
        }:
            errors.append(f"recommended_profile 字段不正确：{field}")

    return errors


# ===================================================
# 批量验证并写回原文件
# ===================================================

def validate_excel_folder(folder_path):

    for filename in os.listdir(folder_path):
        if not filename.endswith(".xlsx"):
            continue

        file_path = os.path.join(folder_path, filename)
        print(f"\n=== 正在处理文件：{filename} ===")

        df = pd.read_excel(file_path)

        if "initiaData" not in df.columns or "config" not in df.columns:
            print(f"[错误] 文件 {filename} 缺少 initiaData 或 config 列，跳过")
            continue

        # 初始化列
        df["validate_result"] = ""
        df["validate_errors"] = ""

        # 对每一行进行校验
        for idx, row in df.iterrows():

            try:
                upload_data = safe_load_dict(row["initiaData"])
                response_data = safe_load_dict(row["config"])
            except Exception as e:
                df.at[idx, "validate_result"] = "解析错误"
                df.at[idx, "validate_errors"] = str(e)
                continue

            # 执行校验
            errors = check_api_response(upload_data, response_data)

            if errors:
                df.at[idx, "validate_result"] = "失败"
                df.at[idx, "validate_errors"] = "; ".join(errors)
            else:
                df.at[idx, "validate_result"] = "通过"
                df.at[idx, "validate_errors"] = ""

        # 写回原文件
        df.to_excel(file_path, index=False)
        print(f"✔ 校验结果已写回文件：{filename}")

    print("\n=== 所有文件校验完成 ===")


# ===================================================
# 主流程
# ===================================================

if __name__ == "__main__":
    folder = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\upload_init_result\基础表单初始化结果\base_config_5"
    validate_excel_folder(folder)
