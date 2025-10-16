"""
通用日志工具类
"""
import logging
import os
from logging.handlers import RotatingFileHandler

class Logger:
    
    # 已创建的日志记录器缓存
    _loggers = {}
    _log_file = None   # 全局单一日志文件

    @staticmethod
    def get_logger(name: str, log_file: str = None, level=logging.INFO,
                   max_bytes: int = 10 * 1024 * 1024, backup_count: int = 5):
        """
        获取指定名称的日志对象。
        如果没有提供 log_file，则整个项目共用一个默认日志文件 project.log

        :param name: 日志记录器名称
        :param log_file: 日志文件路径
        :param level: 日志级别
        :param max_bytes: 单个日志文件最大大小（默认 10MB）
        :param backup_count: 轮转文件个数（默认保留 5 个）
        """

        # 如果第一次调用，初始化全局日志文件路径
        if Logger._log_file is None:
            if not log_file:
                log_dir = "logs"
                os.makedirs(log_dir, exist_ok=True)
                Logger._log_file = os.path.join(log_dir, "project.log")
            else:
                Logger._log_file = log_file

        # 如果已经创建过该 logger，直接返回
        if name in Logger._loggers:
            return Logger._loggers[name]

        # 创建 logger
        logger = logging.getLogger(name)
        logger.setLevel(level)
        logger.propagate = False

        # 避免重复添加 handler
        if not logger.handlers:
            # 文件输出 handler（所有模块写入同一个文件）
            # 文件输出 handler（支持轮转）
            fh = RotatingFileHandler(
                Logger._log_file, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8"
            )
            fh.setLevel(level)

            # 控制台输出 handler
            ch = logging.StreamHandler()
            ch.setLevel(level)

            # 日志格式
            formatter = logging.Formatter(
                fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S"
            )
            fh.setFormatter(formatter)
            ch.setFormatter(formatter)

            # 绑定 handler
            logger.addHandler(fh)
            logger.addHandler(ch)

        Logger._loggers[name] = logger
        return logger
