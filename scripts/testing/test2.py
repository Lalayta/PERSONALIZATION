import pandas as pd
import ast

# Path to your Excel file
excel_file = r"D:\Users\zhuli1001\pyprojects\knowledgetesting\knowledgeGen\output\II\aiTesting\wiki\wiki_query_collection_need.xlsx"

# Load the data from Sheet2
df = pd.read_excel(excel_file, sheet_name="Sheet1")

# Check if the required column exists
if "召回内容准确性" in df.columns:
    # Extract 'Transformers' and 'Sentence' from the 'top1准确性' column
    def extract_values(text):
        try:
            data = ast.literal_eval(text)
            return data.get("Transformers.1", ""), data.get("Sentence.1", "")
        except (ValueError, SyntaxError) as e:
            print(f"Error parsing row: {text} - {e}")
            return "", ""
    
    # Apply the extraction function
    df[['Transformers.1', 'Sentence.1']] = df['召回内容准确性'].apply(lambda x: pd.Series(extract_values(x)))

    # Save the updated data back to the same file
    with pd.ExcelWriter(excel_file, mode='a', if_sheet_exists='replace') as writer:
        df.to_excel(writer, sheet_name="Sheet1", index=False)
    
    print("Excel file updated successfully!")
else:
    print("The '召回内容准确性' column was not found in Sheet2.")