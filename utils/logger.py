# -*- coding: utf-8 -*-
"""
日志工具
- 按天切分文件（TimedRotatingFileHandler，午夜切分）
- 同时输出到控制台
- logs/ 目录自动创建
"""

import logging
import os
from logging.handlers import TimedRotatingFileHandler


_LOGGERS = {}
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_LOG_DIR = os.path.join(_PROJECT_ROOT, "logs")


def _ensure_log_dir():
    """确保日志目录存在。"""
    if not os.path.exists(_LOG_DIR):
        os.makedirs(_LOG_DIR, exist_ok=True)


def get_logger(
    name: str = "api_test",
    level: int = logging.INFO,
    log_file_prefix: str = "run",
) -> logging.Logger:
    """
    获取一个按天切分、同时输出到控制台和文件的 logger。

    多次用相同 name 调用只会创建一次（handler 不会重复挂载）。

    Args:
        name: logger 名称
        level: 日志级别，默认 INFO
        log_file_prefix: 日志文件名前缀，实际文件为 {prefix}.log，按午夜切分

    Returns:
        logging.Logger
    """
    if name in _LOGGERS:
        return _LOGGERS[name]

    _ensure_log_dir()

    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False

    fmt = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s [%(filename)s:%(lineno)d] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 控制台 handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(fmt)
    logger.addHandler(console_handler)

    # 文件 handler：按天切分
    log_file = os.path.join(_LOG_DIR, f"{log_file_prefix}.log")
    file_handler = TimedRotatingFileHandler(
        filename=log_file,
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8",
        utc=False,
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)

    _LOGGERS[name] = logger
    return logger
