import os
import random
import string

def get_folder_size(folder_path):
    total_size = 0
    for root, dirs, files in os.walk(folder_path):
        for f in files:
            fp = os.path.join(root, f)
            if os.path.islink(fp):
                continue
            total_size += os.path.getsize(fp)
    return total_size

def get_file_size(file_path):
    return os.path.getsize(file_path)

def format_size(size_bytes):
    size_mb = round(size_bytes / (1024 * 1024))
    return f"{size_mb}MB"

def random_str(length=6):
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))

def rename_folders_and_files(base_dir):
    folders = []
    for name in os.listdir(base_dir):
        full_path = os.path.join(base_dir, name)
        if os.path.isdir(full_path):
            size = get_folder_size(full_path)
            folders.append((name, full_path, size))

    folders.sort(key=lambda x: (x[2], x[0]))

    temp_names = []
    for idx, (name, full_path, size) in enumerate(folders, 1):
        temp_name = f"temp_folder_rename_{idx}_{random_str()}"
        temp_path = os.path.join(base_dir, temp_name)
        os.rename(full_path, temp_path)
        temp_names.append((name, temp_path, size))

    for idx, (orig_name, temp_path, size) in enumerate(temp_names, 1):
        new_folder_name = f"{idx:02d}_{orig_name}_{format_size(size)}"
        new_folder_path = os.path.join(base_dir, new_folder_name)
        os.rename(temp_path, new_folder_path)

        files = []
        for f in os.listdir(new_folder_path):
            fpath = os.path.join(new_folder_path, f)
            if os.path.isfile(fpath):
                fsize = get_file_size(fpath)
                files.append((f, fpath, fsize))

        files.sort(key=lambda x: (x[2], x[0]))

        temp_file_names = []
        for f_idx, (fname, fpath, fsize) in enumerate(files, 1):
            ext = os.path.splitext(fname)[1]
            temp_fname = f"temp_file_rename_{f_idx}_{random_str()}{ext}"
            temp_fpath = os.path.join(new_folder_path, temp_fname)
            os.rename(fpath, temp_fpath)
            temp_file_names.append((fname, temp_fpath, fsize))

        for f_idx, (orig_fname, temp_fpath, fsize) in enumerate(temp_file_names, 1):
            base_name, ext = os.path.splitext(orig_fname)
            new_file_name = f"{f_idx:02d}_{base_name}_{format_size(fsize)}{ext}"
            new_file_path = os.path.join(new_folder_path, new_file_name)
            os.rename(temp_fpath, new_file_path)

if __name__ == "__main__":
    base_directory = r"D:\project\data\fold"  # 请替换为你的路径
    rename_folders_and_files(base_directory)
    print("重命名完成！")
