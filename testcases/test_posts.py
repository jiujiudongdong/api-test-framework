# -*- coding: utf-8 -*-
"""
Posts 业务接口测试用例
- 用 pytest.mark.parametrize 驱动 data/post_cases.yaml
- 模块级只 load_yaml 一次，避免重复读文件
- 用例互相独立：每条用例用独立 post_id，不依赖执行顺序
"""

import os
from typing import Any, Dict, List

import allure
import pytest
import yaml

from utils import assert_util as au


# --------------------------------------------------------------------------- #
# 模块级数据：只 load 一次，parametrize 和 ids 都引用这一份
# --------------------------------------------------------------------------- #
_DATA_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "post_cases.yaml",
)


def _load_yaml(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _flatten_cases(cases_by_action: dict) -> List[tuple]:
    """
    把 yaml 按 action 分组的用例，拍平成 [(action, case_dict), ...]，
    方便 pytest.mark.parametrize 消费。
    """
    result = []
    for action, cases in cases_by_action.items():
        for case in cases:
            result.append((action, case))
    return result


# 模块级常量：文件只 load 一次
CASES_BY_ACTION = _load_yaml(_DATA_FILE)
CASES_FLAT = _flatten_cases(CASES_BY_ACTION)
# ids 格式：action::用例名，报告里一眼能看出是哪个 action
CASE_IDS = [f"{a}::{c['name']}" for a, c in CASES_FLAT]


# --------------------------------------------------------------------------- #
# fixture
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="session")
def cases_data():
    """对外暴露的 yaml 原始字典（session 级复用）。"""
    return CASES_BY_ACTION


# --------------------------------------------------------------------------- #
# 分发 & 断言辅助
# --------------------------------------------------------------------------- #
def _dispatch(post_api, action: str, case: dict):
    """根据 action 调用 PostApi 对应方法，返回 response。"""
    if action == "list_posts":
        return post_api.list_posts(params=case.get("params"))

    if action == "get_post":
        return post_api.get_post(**case.get("path_args", {}))

    if action == "get_post_comments":
        return post_api.get_post_comments(**case.get("path_args", {}))

    if action == "create_post":
        payload = case.get("payload", {})
        return post_api.create_post(
            title=payload.get("title", ""),
            body=payload.get("body", ""),
            user_id=payload.get("userId"),
            extra={k: v for k, v in payload.items()
                   if k not in ("title", "body", "userId")},
        )

    if action == "update_post":
        return post_api.update_post(
            post_id=case["path_args"]["post_id"],
            payload=case["payload"],
        )

    if action == "patch_post":
        return post_api.patch_post(
            post_id=case["path_args"]["post_id"],
            payload=case["payload"],
        )

    if action == "delete_post":
        return post_api.delete_post(**case.get("path_args", {}))

    raise ValueError(f"未识别的 action: {action}")


def _apply_expectations(response, expect: dict):
    """根据 yaml 的 expect 段依次执行断言。"""
    # 1) 状态码
    if "status_code" in expect:
        au.assert_status_code(response, expect["status_code"])

    # 2) 空 body 断言
    if expect.get("empty_body") is True:
        try:
            body = response.json()
        except Exception:
            raise au.AssertionErrorWithDetail(
                f"—— 字段路径: response.json()\n"
                f"—— 期望值   : {{}}\n"
                f"—— 实际值   : 无法解析为 JSON\n"
                f"原始响应    : {response.text}"
            )
        if body != {}:
            raise au.AssertionErrorWithDetail(
                f"—— 字段路径: response.json()\n"
                f"—— 期望值   : {{}}\n"
                f"—— 实际值   : {body}"
            )
        return

    # 3) 字段存在性
    for field in expect.get("field_exist", []):
        au.assert_json_field_exists(response, field)

    # 4) 字段精确值断言
    for field_path, expected in expect.get("field_values", {}).items():
        au.assert_json_field_value(response, field_path, expected)

    # 5) 列表长度断言
    if "list_length" in expect:
        path, length = expect["list_length"]
        au.assert_json_list_length(response, path, length)

    # 6) 数组逐项字段值相等（所有元素某字段必须等于固定值）
    field_values_each = expect.get("field_values_each")
    if field_values_each:
        body = response.json()
        if not isinstance(body, list):
            raise au.AssertionErrorWithDetail(
                f"—— 字段路径: response.json()\n"
                f"—— 期望值   : list 类型（field_values_each 要求）\n"
                f"—— 实际值   : {type(body).__name__}, 值 {body}"
            )
        for idx, item in enumerate(body):
            for fld, expected in field_values_each.items():
                actual, exists = au._get_by_path(item, fld)
                if not exists:
                    raise au.AssertionErrorWithDetail(
                        f"—— 字段路径: [list].{idx}.{fld}\n"
                        f"—— 期望值   : {expected}\n"
                        f"—— 实际值   : <字段不存在>"
                    )
                if actual != expected:
                    raise au.AssertionErrorWithDetail(
                        f"—— 字段路径: [list].{idx}.{fld}\n"
                        f"—— 期望值   : {expected}\n"
                        f"—— 实际值   : {actual}"
                    )


# --------------------------------------------------------------------------- #
# 测试类
# --------------------------------------------------------------------------- #
@allure.epic("Posts 模块接口")
@allure.feature("posts CRUD")
class TestPosts:
    """Posts 业务接口测试集合。"""

    # 模块级 CASES_FLAT 已只 load 一次，ids 也用同一份
    @pytest.mark.parametrize(
        "action, case",
        CASES_FLAT,
        ids=CASE_IDS,
    )
    def test_posts_all(self, post_api, action, case):
        """驱动所有 yaml 中定义的 Posts 接口用例。"""
        allure.dynamic.title(f"[{action}] {case['name']}")
        allure.dynamic.description(
            f"请求入参:\n"
            f"  params    : {case.get('params')}\n"
            f"  path_args : {case.get('path_args')}\n"
            f"  payload   : {case.get('payload')}\n"
            f"期望: {case.get('expect')}"
        )

        with allure.step(f"调用 {action}"):
            response = _dispatch(post_api, action, case)

        with allure.step("执行断言"):
            _apply_expectations(response, case.get("expect", {}))
