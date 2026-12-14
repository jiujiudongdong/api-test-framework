# -*- coding: utf-8 -*-
"""
全局 conftest
- 注册自定义命令行参数 --env，支持 dev / test 切换（默认 test）
- 所有 fixture 从 config.yaml 动态加载 base_url，无硬编码
- 提供 api_client、post_api 等共享 fixture
"""

import pytest

from config.env import load_config
from utils.logger import get_logger


# --------------------------------------------------------------------------- #
# 命令行参数注册
# --------------------------------------------------------------------------- #
def pytest_addoption(parser):
    """注册自定义命令行参数 --env，默认 test。"""
    parser.addoption(
        "--env",
        action="store",
        default="test",
        choices=["dev", "test"],
        help="选择运行环境：dev 或 test，默认 test",
    )


# --------------------------------------------------------------------------- #
# 会话级 fixture
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="session")
def env_name(request):
    """返回本次运行的环境名（dev / test）。"""
    return request.config.getoption("--env")


@pytest.fixture(scope="session")
def config(env_name):
    """
    加载当前环境对应的配置。
    所有 URL、超时、重试次数等均从这里取，保证项目内无硬编码地址。
    """
    return load_config(env_name)


@pytest.fixture(scope="session")
def logger():
    """全局 logger，所有用例共用同一个实例。"""
    return get_logger("api_test")


@pytest.fixture(scope="session")
def api_client(config, logger):
    """
    会话级 HTTP 客户端。
    使用 requests.Session 复用连接；重试配置从 config 读取。
    """
    from api.client import ApiClient

    return ApiClient(
        base_url=config["base_url"],
        timeout=config["timeout"],
        default_headers=config.get("default_headers"),
        max_retries=config.get("max_retries"),
        retry_backoff=config.get("retry_backoff"),
        logger=logger,
    )


@pytest.fixture(scope="session")
def post_api(api_client):
    """Posts 业务接口实例（crud 用例共用，互不影响）。"""
    from api.post_api import PostApi

    return PostApi(api_client)


# --------------------------------------------------------------------------- #
# 测试会话钩子
# --------------------------------------------------------------------------- #
def pytest_terminal_summary(terminalreporter, exitstatus, config):
    """测试结束后打印汇总。"""
    passed = terminalreporter.stats.get("passed", [])
    failed = terminalreporter.stats.get("failed", [])
    error = terminalreporter.stats.get("error", [])
    skipped = terminalreporter.stats.get("skipped", [])
    total = len(passed) + len(failed) + len(error) + len(skipped)
    print(f"\n==== 测试汇总 ====")
    print(f"  总计: {total}  通过: {len(passed)}  失败: {len(failed)}  错误: {len(error)}  跳过: {len(skipped)}")
    print(f"==================")
