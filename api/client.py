# -*- coding: utf-8 -*-
"""
统一 HTTP 请求客户端
- 封装 get / post / put / delete / request
- 自动带 headers、超时
- 指数退避重试（默认 3 次），仅对 GET / PUT / DELETE 等幂等方法重试，
  POST 不重试以避免重复创建资源
- 请求/响应日志记录（debug 级记录 body，info 级记录摘要）
"""

import logging
import time
from typing import Any, Optional, Dict

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class ApiClient:
    """接口请求统一入口。"""

    # 默认重试配置（实例构造时可被覆盖）
    DEFAULT_MAX_RETRIES = 3
    DEFAULT_BACKOFF = 0.5
    # 需要触发重试的 HTTP 状态码（含连接错误 / 超时）
    RETRY_STATUS_CODES = (500, 502, 503, 504, 429)

    def __init__(
        self,
        base_url: str,
        timeout: int = 15,
        default_headers: Optional[Dict[str, str]] = None,
        max_retries: Optional[int] = None,
        retry_backoff: Optional[float] = None,
        logger: Optional[logging.Logger] = None,
    ):
        """
        Args:
            base_url: 接口基础地址，如 "https://jsonplaceholder.typicode.com"
            timeout: 单次请求超时秒数
            default_headers: 所有请求默认携带的请求头
            max_retries: 最大重试次数，None 时读 DEFAULT_MAX_RETRIES
            retry_backoff: 指数退避基数（秒），None 时读 DEFAULT_BACKOFF
            logger: 外部传入的 Logger；不传则使用模块级默认 logger
        """
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.default_headers = default_headers or {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        self.max_retries = max_retries if max_retries is not None else self.DEFAULT_MAX_RETRIES
        self.retry_backoff = retry_backoff if retry_backoff is not None else self.DEFAULT_BACKOFF
        self.logger = logger or logging.getLogger(__name__)

        self.session = self._build_session()

    # ------------------------------------------------------------------ #
    # Session 构建（含自动重试）
    # ------------------------------------------------------------------ #
    def _build_session(self) -> requests.Session:
        """
        构建启用指数退避重试的 Session。
        注意：allowed_methods 不传时使用 urllib3 默认值，
        默认值 = frozenset(["HEAD", "GET", "PUT", "DELETE", "OPTIONS", "TRACE"])，
        明确**不包含 POST**，避免 POST 重试导致重复创建资源。
        """
        session = requests.Session()
        retry_strategy = Retry(
            total=self.max_retries,
            backoff_factor=self.retry_backoff,
            status_forcelist=self.RETRY_STATUS_CODES,
            # allowed_methods 使用默认值，不包含 POST
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session

    # ------------------------------------------------------------------ #
    # 公共请求入口
    # ------------------------------------------------------------------ #
    def request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        json: Optional[Any] = None,
        data: Optional[Any] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: Optional[int] = None,
        allow_redirects: bool = True,
        **kwargs,
    ) -> requests.Response:
        """
        统一请求入口。

        Args:
            method: HTTP 方法（大小写不敏感）
            path: 请求路径，可以是完整 URL 或相对 base_url 的路径
            params: URL 查询参数
            json: 请求体（JSON，requests 会自动序列化）
            data: 请求体（form / 其他），与 json 二选一
            headers: 本次请求额外追加的 headers（会覆盖 default_headers 中同名项）
            timeout: 本次请求单独指定的超时，覆盖 self.timeout
            allow_redirects: 是否允许重定向
            **kwargs: 透传给 requests.request 的额外参数

        Returns:
            requests.Response 对象
        """
        url = self._build_url(path)
        merged_headers = {**self.default_headers, **(headers or {})}
        req_timeout = timeout or self.timeout
        method_upper = method.upper()

        # ---- 请求日志 ----
        self.logger.info(f"========== 请求开始 ==========")
        self.logger.info(f"方法: {method_upper}  URL: {url}")
        if params:
            self.logger.debug(f"Query Params: {params}")
        if json:
            self.logger.debug(f"JSON Body: {json}")
        if data:
            self.logger.debug(f"Form Data: {data}")
        self.logger.debug(f"Headers: {merged_headers}")

        # ---- 发送请求 ----
        start = time.time()
        response: requests.Response = self.session.request(
            method=method_upper,
            url=url,
            params=params,
            json=json,
            data=data,
            headers=merged_headers,
            timeout=req_timeout,
            allow_redirects=allow_redirects,
            **kwargs,
        )
        elapsed_ms = (time.time() - start) * 1000

        # ---- 响应日志 ----
        self.logger.info(
            f"状态码: {response.status_code}  耗时: {elapsed_ms:.1f}ms"
        )
        self.logger.debug(f"响应 Headers: {dict(response.headers)}")
        try:
            self.logger.debug(f"响应 Body: {response.text}")
        except Exception as e:
            self.logger.debug(f"响应 Body 读取失败: {e}")
        self.logger.info(f"========== 请求结束 ==========")

        return response

    # ------------------------------------------------------------------ #
    # 便捷方法
    # ------------------------------------------------------------------ #
    def get(self, path: str, **kwargs) -> requests.Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs) -> requests.Response:
        return self.request("POST", path, **kwargs)

    def put(self, path: str, **kwargs) -> requests.Response:
        return self.request("PUT", path, **kwargs)

    def delete(self, path: str, **kwargs) -> requests.Response:
        return self.request("DELETE", path, **kwargs)

    # ------------------------------------------------------------------ #
    # 内部工具
    # ------------------------------------------------------------------ #
    def _build_url(self, path: str) -> str:
        """把相对路径拼到 base_url；如果 path 已经是完整 URL 就直接返回。"""
        if path.startswith("http://") or path.startswith("https://"):
            return path
        if not path.startswith("/"):
            path = "/" + path
        return f"{self.base_url}{path}"
