import os
import json
import copy
import openpyxl
import re

# -------------------------
# 继承字段值
# -------------------------
def inherit_value(field, parent_field):
    for key in ["update_method", "update_freq", "timeliness"]:
        if key in field and field[key] is None:
            field[key] = parent_field.get(key)
    return field

# -------------------------
# 补充 description 字段的 value/update_time
# -------------------------
def fill_description_fields(field):
    if "description" in field:
        field.setdefault("value", "")
        field.setdefault("update_time", "")
    return field

# -------------------------
# 递归处理 custom_profile 节点
# -------------------------
def normalize_custom_profile(upload_node, resp_node, global_upload_defaults):
    """
    递归处理 custom_profile 节点：
    - nested_fields = None 且含 description → 补 value/update_time
    - 子字段 update_method/update_freq/timeliness = None → 用最外层全局上传值覆盖
    - nested_fields != None → 保留 description/field_type/nested_fields
    """
    updated_resp = copy.deepcopy(resp_node)

    # 1. nested_fields = None 且含 description → 补 value/update_time & 用全局默认值
    if upload_node.get("nested_fields") is None and "description" in upload_node:
        updated_resp.setdefault("value", "")
        updated_resp.setdefault("update_time", "")
        for k in ["update_method", "update_freq", "timeliness"]:
            if updated_resp.get(k) is None:
                updated_resp[k] = global_upload_defaults.get(k)
        return updated_resp

    # 2. nested_fields != None → 保留 description/field_type/nested_fields
    if upload_node.get("nested_fields") is not None:
        updated_resp = {k: updated_resp[k] for k in ["description", "field_type", "nested_fields"] if k in updated_resp}

        for key, upload_sub in upload_node["nested_fields"].items():
            resp_sub = updated_resp["nested_fields"].get(key, {})
            # 用全局默认值覆盖空字段
            for k in ["update_method", "update_freq", "timeliness"]:
                if resp_sub.get(k) is None:
                    resp_sub[k] = global_upload_defaults.get(k)
            updated_resp["nested_fields"][key] = normalize_custom_profile(
                upload_sub,
                resp_sub,
                global_upload_defaults=global_upload_defaults
            )

    return updated_resp

# -------------------------
# 对比函数
# -------------------------
def compare_json_v3(upload_data, response_data):
    # 规则1：上传数据的键值必须在响应数据中完整出现
    for key in upload_data.keys():
        if key not in response_data:
            return False, f"字段缺失：{key}"

    # 规则2：响应必须包含 global_update_time/global_update_count
    for f in ["global_update_time", "global_update_count"]:
        if f not in response_data:
            return False, f"响应缺少 {f}"

    # 规则3 & 4：custom_profile
    if "custom_profile" in upload_data:
        processed_upload = {}
        processed_response = {}

        # 最外层全局默认值
        global_upload_defaults = {
            "update_method": upload_data.get("update_method"),
            "update_freq": upload_data.get("update_freq"),
            "timeliness": upload_data.get("timeliness")
        }

        for k, upload_sub in upload_data["custom_profile"].items():
            processed_upload[k] = normalize_custom_profile(
                upload_sub,
                response_data.get("custom_profile", {}).get(k, {}),
                global_upload_defaults=global_upload_defaults
            )

        for k, resp_sub in response_data.get("custom_profile", {}).items():
            upload_sub = upload_data["custom_profile"].get(k, {})
            processed_response[k] = normalize_custom_profile(
                upload_sub,
                resp_sub,
                global_upload_defaults=global_upload_defaults
            )

        # 对比
        if json.dumps(processed_upload, sort_keys=True, ensure_ascii=False) != \
        json.dumps(processed_response, sort_keys=True, ensure_ascii=False):
            return False, "custom_profile 字段内容不一致"


    return True, "成功"

# -------------------------
# 解析 Excel 中的伪 JSON
# -------------------------
def safe_json_loads(text):
    if text is None or text.strip() == "":
        raise ValueError("空 JSON 字符串")
    text = text.strip().replace("\ufeff", "")
    text = re.sub(r"'([^']*)'\s*:", r'"\1":', text)
    text = re.sub(r":\s*'([^']*)'", r': "\1"', text)
    text = text.replace("None", "null")
    text = text.replace("True", "true")
    text = text.replace("False", "false")
    text = text.replace("'", '"')
    return json.loads(text)

# ================================
# 批量处理 XLSX
# ================================
input_folder = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_script\upload_init_result\自定义表单初始化结果\custom_config2"

for file in os.listdir(input_folder):
    if not file.endswith(".xlsx"):
        continue

    path = os.path.join(input_folder, file)
    wb = openpyxl.load_workbook(path)
    ws = wb.active

    header = [cell.value for cell in ws[1]]
    upload_col = header.index("initiaData") + 1
    response_col = header.index("config") + 1

    # 添加写入列
    if "check_result" not in header:
        ws.cell(row=1, column=len(header) + 1).value = "check_result"
        ws.cell(row=1, column=len(header) + 2).value = "detail"
        header.extend(["check_result", "detail"])

    result_col = header.index("check_result") + 1
    detail_col = header.index("detail") + 1

    for row in range(2, ws.max_row + 1):
        try:
            upload_json = safe_json_loads(ws.cell(row=row, column=upload_col).value)
            response_json = safe_json_loads(ws.cell(row=row, column=response_col).value)

            ok, detail = compare_json_v3(upload_json, response_json)

            ws.cell(row=row, column=result_col).value = "成功" if ok else "失败"

            if isinstance(detail, dict):
                ws.cell(row=row, column=detail_col).value = json.dumps(detail, ensure_ascii=False)
            else:
                ws.cell(row=row, column=detail_col).value = detail

        except Exception as e:
            ws.cell(row=row, column=result_col).value = "失败"
            ws.cell(row=row, column=detail_col).value = f"解析异常: {e}"

    wb.save(path)
    print(f"处理完成：{file}")

print("全部文件处理完成！")
