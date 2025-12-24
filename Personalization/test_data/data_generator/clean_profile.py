import os
import pandas as pd
import ast

folder = r"C:\Users\chenjialing\model\chenjialing\Personalization\test_data\personal_data"
column_name = "functionProfile"

for file in os.listdir(folder):
    if file.endswith(".xlsx"):
        path = os.path.join(folder, file)
        print(f"Processing: {path}")

        df = pd.read_excel(path)

        def remove_config_id(cell):
            if isinstance(cell, str):
                try:
                    data = ast.literal_eval(cell)
                except:
                    return cell
            elif isinstance(cell, dict):
                data = cell
            else:
                return cell

            data.pop("configId", None)
            return data

        df[column_name] = df[column_name].apply(remove_config_id)

        df.to_excel(path, index=False)
        print("✔ Saved")

print("All files processed.")
