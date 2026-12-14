# -*- coding: utf-8 -*-
"""
环境配置加载工具
- 读取 config/config.yaml
- 根据 env_name 返回对应配置字典
- 所有 URL 均从这里获取，项目中任何 .py 文件不得硬编码 base_url
"""

import os
import yaml

# 配置文件绝对路径，基于当前文件位置计算
CONFIG_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.yaml")


def load_config(env_name: str = "test") -> dict:
    """
    加载指定环境的配置。

    Args:
        env_name: 环境名，对应 config.yaml 的一级 key，默认 "test"

    Returns:
        dict: 该环境下的所有配置项

    Raises:
        FileNotFoundError: config.yaml 不存在
        KeyError: env_name 在 yaml 中未定义
    """
    if not os.path.exists(CONFIG_FILE):
        raise FileNotFoundError(f"配置文件不存在：{CONFIG_FILE}")

    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        all_config = yaml.safe_load(f)

    if env_name not in all_config:
        raise KeyError(
            f"环境 '{env_name}' 未在 config.yaml 中定义，可选值：{list(all_config.keys())}"
        )

    return all_config[env_name]


def get_base_url(env_name: str = "test") -> str:
    """快捷获取 base_url。"""
    return load_config(env_name)["base_url"]
