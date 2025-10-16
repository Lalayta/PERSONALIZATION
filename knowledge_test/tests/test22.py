import os
import sys
import json
import time
import requests
from pathlib import Path
from urllib3.exceptions import InsecureRequestWarning
from typing import List, Optional
from dotenv import load_dotenv
load_dotenv()
python_path = os.getenv("PYTHONPATH")
if python_path and python_path not in sys.path:
    sys.path.insert(0, python_path)
from knowledge_test.utils.logger import Logger
from knowledge_test.interfaces.ai_interfaces.decode_ffsId import DecodeFfsID
from knowledge_test.interfaces.get_session import SessionManager
from knowledge_test.interfaces.ai_interfaces.file_anal_cut_client import FileAnalysisAndCut
from knowledge_test.interfaces.file_upload_client import FileUploadClient
from knowledge_test.interfaces.ai_interfaces.get_cut_status import TaskResultClient

logger = Logger.get_logger("test_get_cut_status")

# 禁止日志冒泡到 root，避免重复打印
logger.propagate = False

# 禁用 SSL 警告
requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

def get_file_paths(file_fold_path: str, extensions: Optional[List[str]] = None, absolute: bool = True) -> List[str]:
    """
    根据输入路径获取文件列表：
    - 如果是文件，直接返回 [文件路径]
    - 如果是目录，返回目录下所有文件的路径（支持扩展名过滤）

    :param file_fold_path: 文件或目录路径
    :param extensions: 可选，指定文件扩展名过滤，例如 ['.pdf', '.docx']
    :param absolute: 是否返回绝对路径，默认 True，False 则返回相对路径
    :return: 文件路径列表
    """
    p = Path(file_fold_path)
    if not p.exists():
        raise FileNotFoundError(f"路径不存在: {file_fold_path} (请确认是文件还是目录)")

    # 处理扩展名：统一转小写，保证兼容 ".docx" 和 "docx"
    if extensions:
        extensions = [ext.lower() if ext.startswith('.') else f".{ext.lower()}" for ext in extensions]

    def format_path(path: Path) -> str:
        return str(path.resolve()) if absolute else str(path)

    result_files: List[str] = []

    if p.is_file():
        if not extensions or p.suffix.lower() in extensions:
            result_files.append(format_path(p))
    elif p.is_dir():
        for file in p.rglob("*"):
            if file.is_file():
                if not extensions or file.suffix.lower() in extensions:
                    result_files.append(format_path(file))

    return result_files

def save_results_to_file(results: List[dict], output_file: Path):
    """把结果写入文件"""
    if not results:
        return
    with open(output_file, "a", encoding="utf-8") as f_out:
        for r in results:
            f_out.write(f"{r['file_path']},{r['file_size']},{r['elapsed_seconds']}\n")
    logger.info(f"已保存 {len(results)} 条结果到 {output_file}")

# ========== 使用示例 ==========
if __name__ == "__main__":
    
    env = "formal"
    user_name = "zhuli1001"
    
    # 输入文件路径模块
    file_fold_path = r"D:\Users\zhuli1001\pyprojects\LangChainTest\knowledge-test\data\source-input\download_20251010_163742"
    file_paths = get_file_paths(file_fold_path= file_fold_path) # 获取目录中所有文件路径
    # 输出文件路径模块
    output_dir = Path("data/output/analysis")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / "file_analysis_cut_results.csv"

    # 如果文件不存在则写入表头
    if not output_file.exists():
        with open(output_file, "w", encoding="utf-8") as f_out:
            f_out.write("file_path,file_size,elapsed_seconds\n")

    results = [] # 保存结果地址
    SESSION_MAX_RETRIES = 10
    SESSION_RETRY_INTERVAL = 2

    # 1.2 遍历文件路径并且串行调用上传接口
    for idx, f in enumerate(file_paths, start= 1):

        # 1、登陆获取session_id
        session_manager = SessionManager(env= env)

        session_id = None

        for attempt in range(1, SESSION_MAX_RETRIES+1):
            session_id = session_manager.get_session_id(user_name)

            if session_id:
                logger.info(f"第{attempt} 次尝试成功获取Session_id:{session_id}")
                break
            
            else:
                logger.warning(f"第{attempt}次尝试获取session_id失败，将在{SESSION_RETRY_INTERVAL}s后重试")
                time.sleep(SESSION_RETRY_INTERVAL)

        if not session_id:
            logger.info("获取 SESSION_ID 失败，无法继续上传。")
        else:
            session_manager.session.cookies.set("SESSION_ID", session_id)# 设置 Cookie

        logger.info(f"正在处理第{idx}/{len(file_paths)} 个文件：{f}")

        try:
            start_time = time.time()
            # 2、文件上传获取
            upload_client = FileUploadClient(env= env, session= session_manager.session)
            client_result = upload_client.upload_file(file_path= f)
            
            if not client_result:
                logger.error(f"文件上传失败：{f}")
                continue
                
            # 3、获取ffs_id并且解析
            ffsID = client_result["ffsId"]
            file_size = client_result["fileSize"]
            logger.info(f"这个是文件上传的加密id{ffsID}")

            decode_ffsId_client = DecodeFfsID(env= env, session= session_manager.session)
            ffs_id = decode_ffsId_client.decode_ffsid(ffsID) # 解析后的密码
            
            if not ffs_id:
                logger.error(f"ffsId解析失败：{ffsID}")
                continue
                
            # 4、文件切片解析
            fileType = client_result["fileExtension"]
            fileName = client_result["name"]
            ffsKey = ffs_id["ffsKey"]

            analysis_cut_client = FileAnalysisAndCut(env= env, session= session_manager.session)
            result = analysis_cut_client.upload(
                uuid= "359cd891-f04b-465c-ab58-8f97de8cb5fd",
                file_type= fileType,
                file_name= fileName,
                ffs_key= ffsKey
            )

            # 5.获取参数名称
            task_id = result['task_id']
            task_client = TaskResultClient(env= env, session= session_manager.session)

            # 5.1 设置循环参数
            max_retries = 200
            retries = 0
            polling_interval = 0.5
            task_result = ""

            while(retries <= max_retries):

                task_result = task_client.get_task_result(task_id= task_id)
                logger.info(f"这个是第{retries+1}次轮询！，返回内容为{task_result}")
                if task_result["status"] == "processing":
                    retries += 1
                    time.sleep(polling_interval)
                    continue
                
                else:
                    logger.info(f"轮询结束！")
                    break

            end_time = time.time()
            elapsed = end_time - start_time
            logger.info(f"文件 {f} 处理完成，总耗时: {elapsed:.2f} 秒")

            # 保存到列表
            results.append({
                "file_path": f,
                "file_size": file_size,
                "elapsed_seconds" : f"{elapsed:.2f}"
            })

            # 如果超过1000条，立即保存
            if len(results) >= 1000:
                save_results_to_file(results= results, output_file= output_file)
                results.clear()

        except Exception as e:
            logger.error(f"处理文件失败：{f},错误：{e}")
            save_results_to_file(results= results, output_file= output_file)

    if results:
        save_results_to_file(results= results, output_file= output_file)
        results.clear()