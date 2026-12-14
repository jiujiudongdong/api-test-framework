# -*- coding: utf-8 -*-
"""
断言工具
- 封装状态码 / 字段存在 / 字段值 / 列表长度 / 通用 dict 相等 等常用断言
- 失败信息**必须**包含：字段路径 / 期望值 / 实际值（按用户要求）
"""

import json
from typing import Any, Dict, List, Optional

import requests


class AssertionErrorWithDetail(AssertionError):
    """带详细 diff 信息的断言异常，便于测试报告阅读。"""
    pass


def _pretty(obj: Any) -> str:
    """把对象转成易读字符串；JSON 可序列化的会格式化。"""
    if isinstance(obj, (dict, list)):
        try:
            return json.dumps(obj, ensure_ascii=False, indent=2)
        except Exception:
            pass
    return str(obj)


def _safe_text(response: requests.Response) -> str:
    """安全读取响应文本，避免二进制或异常 body 导致断言本身崩溃。"""
    try:
        return response.text[:500] + ("..." if len(response.text) > 500 else "")
    except Exception:
        return "<无法读取响应文本>"


# --------------------------------------------------------------------------- #
# 入口：对 requests.Response 的常用断言
# --------------------------------------------------------------------------- #
def assert_status_code(
    response: requests.Response,
    expected: int,
    msg: str = "",
) -> None:
    """断言 HTTP 状态码等于期望值。"""
    actual = response.status_code
    if actual != expected:
        raise AssertionErrorWithDetail(
            f"{msg}\n"
            f"—— 字段路径: response.status_code\n"
            f"—— 期望值   : {expected}\n"
            f"—— 实际值   : {actual}\n"
            f"响应内容   : {_safe_text(response)}"
        )


def assert_response_time_lt(
    response: requests.Response,
    max_seconds: float,
    msg: str = "",
) -> None:
    """断言接口响应时间小于阈值（用 response.elapsed 近似）。"""
    actual = response.elapsed.total_seconds()
    if actual >= max_seconds:
        raise AssertionErrorWithDetail(
            f"{msg}\n"
            f"—— 字段路径: response.elapsed.total_seconds()\n"
            f"—— 期望值   : < {max_seconds}s\n"
            f"—— 实际值   : {actual:.3f}s"
        )


# --------------------------------------------------------------------------- #
# 针对 JSON body 的字段断言
# --------------------------------------------------------------------------- #
def assert_json_field_exists(
    response: requests.Response,
    field_path: str,
    msg: str = "",
) -> None:
    """
    断言 JSON 响应中存在指定字段。

    路径格式：点号分隔，如 "data.user.name"；数组下标用 .0 / .1 等数字，
    如 "tags.0" 或 "items.2.id"。

    限制：**字段名本身不能包含点号**（README 会注明）。
    """
    body = response.json()
    actual_val, exists = _get_by_path(body, field_path)
    if not exists:
        raise AssertionErrorWithDetail(
            f"{msg}\n"
            f"—— 字段路径: {field_path}\n"
            f"—— 期望值   : 路径存在\n"
            f"—— 实际值   : 路径不存在\n"
            f"实际响应    : {_pretty(body)}"
        )


def assert_json_field_value(
    response: requests.Response,
    field_path: str,
    expected: Any,
    msg: str = "",
) -> None:
    """
    断言 JSON 响应中指定字段的值等于期望值。

    失败信息包含：字段路径 / 期望值 / 实际值（必含三项）。
    """
    body = response.json()
    actual_val, exists = _get_by_path(body, field_path)
    if not exists:
        raise AssertionErrorWithDetail(
            f"{msg}\n"
            f"—— 字段路径: {field_path}\n"
            f"—— 期望值   : {_pretty(expected)}\n"
            f"—— 实际值   : <路径不存在>\n"
            f"实际响应    : {_pretty(body)}"
        )

    # 先严格比较；若不相等再尝试宽松 str 比较作为兜底（数字 1 和 "1" 不算相等，
    # 这里只做 exact，避免掩盖接口类型 bug）
    if actual_val != expected:
        raise AssertionErrorWithDetail(
            f"{msg}\n"
            f"—— 字段路径: {field_path}\n"
            f"—— 期望值   : {_pretty(expected)}\n"
            f"—— 实际值   : {_pretty(actual_val)}"
        )


def assert_json_list_length(
    response: requests.Response,
    field_path: str,
    expected_length: int,
    msg: str = "",
) -> None:
    """断言 JSON 响应中某字段是列表且长度符合预期。"""
    body = response.json()
    actual_val, exists = _get_by_path(body, field_path)
    if not exists:
        raise AssertionErrorWithDetail(
            f"{msg}\n"
            f"—— 字段路径: {field_path}\n"
            f"—— 期望值   : 长度 = {expected_length}\n"
            f"—— 实际值   : <路径不存在>"
        )
    if not isinstance(actual_val, list):
        raise AssertionErrorWithDetail(
            f"{msg}\n"
            f"—— 字段路径: {field_path}\n"
            f"—— 期望值   : list 类型，长度 = {expected_length}\n"
            f"—— 实际值   : 类型 {type(actual_val).__name__}, 值 {_pretty(actual_val)}"
        )
    if len(actual_val) != expected_length:
        raise AssertionErrorWithDetail(
            f"{msg}\n"
            f"—— 字段路径: {field_path}\n"
            f"—— 期望值   : 长度 = {expected_length}\n"
            f"—— 实际值   : 长度 = {len(actual_val)}"
        )


# --------------------------------------------------------------------------- #
# 通用：针对 dict 对象的断言（绕开 response 直接用）
# --------------------------------------------------------------------------- #
def assert_dict_equal(expected: Dict[str, Any], actual: Dict[str, Any], msg: str = "") -> None:
    """断言两个 dict 完全相等。"""
    if expected != actual:
        raise AssertionErrorWithDetail(
            f"{msg}\n"
            f"—— 字段路径: <dict 整体>\n"
            f"—— 期望值   : {_pretty(expected)}\n"
            f"—— 实际值   : {_pretty(actual)}"
        )


def assert_in_list(item: Any, target_list: List[Any], msg: str = "") -> None:
    """断言 item 在列表中。"""
    if item not in target_list:
        raise AssertionErrorWithDetail(
            f"{msg}\n"
            f"—— 字段路径: <list 包含检查>\n"
            f"—— 期望值   : 存在 {item}\n"
            f"—— 实际值   : 不在列表中；列表: {_pretty(target_list)}"
        )


# --------------------------------------------------------------------------- #
# 内部工具：按点号路径取值
# --------------------------------------------------------------------------- #
# 哨兵值：区分"调用方没传 default"与"显式传了 None 作为 default"
_UNSET = object()


def _get_by_path(
    obj: Any,
    path: str,
    default: Any = _UNSET,
    _return_exists: bool = True,
):
    """
    按点号路径从嵌套结构中取值。

    Args:
        obj: 起始对象
        path: 点号路径，如 "data.user.name"；数组下标用数字，如 "tags.0"；
              空字符串 "" 或单点 "." 都表示根对象本身
        default: 路径不存在时的默认返回值。
                 用哨兵值 _UNSET 作为默认，以区分"调用方未传"与"显式传 None"。
        _return_exists: True 时返回 (value, exists) 二元组，False 时直接返回值

    Returns:
        _return_exists=True 时: (value, exists)；不存在时 value 为 default（未传则 None）
        _return_exists=False 时: value；不存在时返回 default（未传则返回 None）

    限制：**字段名本身不能包含点号**；字段名包含点号时路径解析会错误切分。
    """
    # 规范化 path："" 或 "." 都视为根对象
    if path is None or path == "" or path == ".":
        return (obj, True) if _return_exists else obj

    # 用 . 分割，空字符串/首尾多余的 . 会导致出现空片段，一并过滤
    parts = [p for p in path.split(".") if p != ""]

    # 计算"不存在时返回什么"的兜底值
    fallback = default if default is not _UNSET else None

    current = obj
    for part in parts:
        if isinstance(current, dict):
            if part not in current:
                return (fallback, False) if _return_exists else fallback
            current = current[part]
        elif isinstance(current, list):
            try:
                idx = int(part)
            except ValueError:
                return (fallback, False) if _return_exists else fallback
            if idx < 0 or idx >= len(current):
                return (fallback, False) if _return_exists else fallback
            current = current[idx]
        else:
            return (fallback, False) if _return_exists else fallback

    return (current, True) if _return_exists else current
