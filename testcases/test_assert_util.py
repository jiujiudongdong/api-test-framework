# -*- coding: utf-8 -*-
"""
断言工具 _get_by_path 的离线单元测试
- 不访问网络，构造假 Response 测试断言方法
- 覆盖：根路径 "" / "."、字典嵌套、数组下标、路径不存在、default 三种情况
"""

import io
import json

import pytest
import requests

from utils.assert_util import (
    AssertionErrorWithDetail,
    _UNSET,
    _get_by_path,
    assert_json_field_exists,
    assert_json_field_value,
    assert_json_list_length,
    assert_status_code,
)


# --------------------------------------------------------------------------- #
# 假 Response 构造工具
# --------------------------------------------------------------------------- #
def _fake_response(status_code: int = 200, body=None) -> requests.Response:
    """构造一个最小可用的 requests.Response 假对象（仅 status_code / json / text）。"""
    r = requests.Response()
    r.status_code = status_code
    body_json = json.dumps(body if body is not None else {})
    r._content = body_json.encode("utf-8")
    return r


# ===================================================================== #
# 第一部分：_get_by_path 核心逻辑
# ===================================================================== #
class TestGetByPath:
    """纯函数 _get_by_path 的路径解析能力。"""

    # -------- 根路径 --------
    def test_root_empty_string(self):
        """path="" 应返回根对象本身。"""
        obj = {"a": 1}
        val, exists = _get_by_path(obj, "")
        assert exists is True
        assert val == obj

    def test_root_single_dot(self):
        """path="." 应返回根对象本身。"""
        obj = [1, 2, 3]
        val, exists = _get_by_path(obj, ".")
        assert exists is True
        assert val == obj

    def test_root_with_trailing_dots(self):
        """path=".." 应视为根对象（过滤空片段后等价于 ""）。"""
        obj = {"x": 1}
        val, exists = _get_by_path(obj, "..")
        assert exists is True
        assert val == obj

    # -------- 字典嵌套 --------
    def test_dict_nested_two_level(self):
        obj = {"a": {"b": {"c": 42}}}
        val, exists = _get_by_path(obj, "a.b.c")
        assert exists is True
        assert val == 42

    def test_dict_top_level(self):
        obj = {"name": "foo", "age": 18}
        val, exists = _get_by_path(obj, "name")
        assert exists is True
        assert val == "foo"

    def test_dict_missing_key(self):
        obj = {"a": 1}
        val, exists = _get_by_path(obj, "b")
        assert exists is False
        assert val is None

    def test_dict_missing_nested_key(self):
        obj = {"a": {"b": 1}}
        val, exists = _get_by_path(obj, "a.c")
        assert exists is False

    def test_dict_deep_missing_intermediate(self):
        """中间层不存在，整条路径返回不存在。"""
        obj = {"a": 1}
        val, exists = _get_by_path(obj, "a.b.c")
        assert exists is False

    # -------- 数组下标 --------
    def test_list_index_basic(self):
        obj = [10, 20, 30]
        val, exists = _get_by_path(obj, "0")
        assert exists is True
        assert val == 10

    def test_list_index_out_of_range(self):
        obj = [10, 20, 30]
        val, exists = _get_by_path(obj, "99")
        assert exists is False

    def test_list_index_negative(self):
        """负数下标视为不存在（不做 Python 原生负索引语义）。"""
        obj = [10, 20, 30]
        val, exists = _get_by_path(obj, "-1")
        assert exists is False

    def test_list_index_on_non_int(self):
        """数组路径上用非数字片段视为不存在。"""
        obj = [10, 20, 30]
        val, exists = _get_by_path(obj, "abc")
        assert exists is False

    def test_list_of_dicts(self):
        obj = [{"name": "a"}, {"name": "b"}]
        val, exists = _get_by_path(obj, "1.name")
        assert exists is True
        assert val == "b"

    def test_dict_to_list_to_deep(self):
        obj = {"items": [{"id": 1, "val": "x"}, {"id": 2, "val": "y"}]}
        val, exists = _get_by_path(obj, "items.1.val")
        assert exists is True
        assert val == "y"

    # -------- 类型不匹配 --------
    def test_path_on_scalar(self):
        """遇到标量后继续走路径，返回不存在。"""
        obj = {"a": 123}
        val, exists = _get_by_path(obj, "a.b")
        assert exists is False

    # -------- default 参数的三种情况 --------
    def test_default_not_passed_returns_none(self):
        """未传 default 时，不存在路径返回 (None, False)。"""
        val, exists = _get_by_path({"a": 1}, "b")
        assert exists is False
        assert val is None

    def test_default_passed_none_distinguished(self):
        """显式传 default=None 与"未传"语义相同（都返回 None），
        但哨兵值 _UNSET 只有内部逻辑关心，调用方看到的结果是一致的。"""
        val, exists = _get_by_path({"a": 1}, "b", default=None)
        assert exists is False
        assert val is None

    def test_default_passed_specific_value(self):
        """显式传 default=具体值时，不存在路径返回该具体值。"""
        val, exists = _get_by_path({"a": 1}, "b", default="not-found")
        assert exists is False
        assert val == "not-found"

    def test_default_zero_and_false_allowed(self):
        """default 允许 0 和 False 这类 falsy 值。"""
        val1, _ = _get_by_path({"a": 1}, "b", default=0)
        val2, _ = _get_by_path({"a": 1}, "b", default=False)
        val3, _ = _get_by_path({"a": 1}, "b", default="")
        assert val1 == 0
        assert val2 is False
        assert val3 == ""

    def test_default_UNSET_value_equals_internal_sentinel(self):
        """可以从外部断言未传 default 时使用的是内部 _UNSET 哨兵。"""
        # 这条主要保证 _UNSET 没有被意外修改导致逻辑分支错乱
        assert _UNSET is not None
        assert _UNSET is not False
        assert _UNSET != 0

    # -------- _return_exists=False 模式 --------
    def test_return_exists_false_returns_value_only(self):
        val = _get_by_path({"a": 1}, "a", _return_exists=False)
        assert val == 1

    def test_return_exists_false_default_used(self):
        val = _get_by_path({"a": 1}, "b", default="missing", _return_exists=False)
        assert val == "missing"

    # -------- 边界：None 输入 --------
    def test_root_path_on_none_object(self):
        """根路径上 obj=None 时，直接返回 (None, True) 表示"根对象就是 None"。"""
        val, exists = _get_by_path(None, "")
        assert exists is True
        assert val is None

    def test_deep_path_on_none_object(self):
        """深层路径上 obj=None 时，无法再往下走，返回不存在。"""
        val, exists = _get_by_path(None, "a.b")
        assert exists is False


# ===================================================================== #
# 第二部分：断言方法的失败信息格式（确保字段路径/期望值/实际值都在）
# ===================================================================== #
class TestAssertionErrorDetail:
    """所有 assert_* 方法抛出的 AssertionErrorWithDetail 必须包含三项：
    字段路径、期望值、实际值。"""

    def test_status_code_detail(self):
        r = _fake_response(status_code=404)
        with pytest.raises(AssertionErrorWithDetail) as exc_info:
            assert_status_code(r, 200)
        msg = str(exc_info.value)
        assert "字段路径" in msg and "status_code" in msg
        assert "期望值" in msg
        assert "实际值" in msg

    def test_field_exists_detail(self):
        r = _fake_response(body={"a": 1})
        with pytest.raises(AssertionErrorWithDetail) as exc_info:
            assert_json_field_exists(r, "missing_key")
        msg = str(exc_info.value)
        assert "字段路径" in msg and "missing_key" in msg
        assert "期望值" in msg
        assert "实际值" in msg

    def test_field_value_detail(self):
        r = _fake_response(body={"name": "alice"})
        with pytest.raises(AssertionErrorWithDetail) as exc_info:
            assert_json_field_value(r, "name", "bob")
        msg = str(exc_info.value)
        assert "字段路径" in msg and "name" in msg
        assert "期望值" in msg and "bob" in msg
        assert "实际值" in msg and "alice" in msg

    def test_field_value_path_missing_detail(self):
        r = _fake_response(body={"a": 1})
        with pytest.raises(AssertionErrorWithDetail) as exc_info:
            assert_json_field_value(r, "nonexistent", 99)
        msg = str(exc_info.value)
        assert "字段路径" in msg and "nonexistent" in msg
        assert "期望值" in msg
        assert "实际值" in msg

    def test_list_length_detail(self):
        r = _fake_response(body=[1, 2, 3])
        with pytest.raises(AssertionErrorWithDetail) as exc_info:
            assert_json_list_length(r, "", 100)
        msg = str(exc_info.value)
        assert "字段路径" in msg
        assert "期望值" in msg and "100" in msg
        assert "实际值" in msg and "3" in msg

    def test_list_length_not_list_detail(self):
        r = _fake_response(body={"a": 1})
        with pytest.raises(AssertionErrorWithDetail) as exc_info:
            assert_json_list_length(r, "", 100)
        msg = str(exc_info.value)
        assert "字段路径" in msg
        assert "期望值" in msg
        assert "实际值" in msg


# ===================================================================== #
# 第三部分：根路径断言端到端（端到端测试 "" 与 "." 行为一致）
# ===================================================================== #
class TestRootPathEndToEnd:
    """确保根路径在实际断言方法里也能正常工作。"""

    def test_list_length_empty_string(self):
        r = _fake_response(body=[1, 2, 3, 4, 5])
        assert_json_list_length(r, "", 5)  # 通过

    def test_list_length_single_dot(self):
        r = _fake_response(body=[1, 2, 3, 4, 5])
        assert_json_list_length(r, ".", 5)  # 通过

    def test_field_value_on_root_dict_via_empty_path(self):
        """根对象是 dict 时，"" 就是整个 dict，断言值需要精确匹配。"""
        root = {"a": 1, "b": 2}
        r = _fake_response(body=root)
        assert_json_field_value(r, "", root)  # 通过
