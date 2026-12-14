# -*- coding: utf-8 -*-
"""
Posts 业务接口层（对应 jsonplaceholder /posts）
- 每个方法返回原始 response 对象，断言逻辑交给测试用例
- 本文件不硬编码 URL，全部通过 ApiClient 从 config 取 base_url
"""

from typing import Any, Dict, Optional

import requests

from api.client import ApiClient


class PostApi:
    """Posts 业务接口封装。"""

    PATH = "/posts"

    def __init__(self, client: ApiClient):
        self.client = client

    # -------------------------------------------------------------- #
    # 查询
    # -------------------------------------------------------------- #
    def list_posts(self, params: Optional[Dict[str, Any]] = None) -> requests.Response:
        """查询帖子列表，支持 ?userId=1&_limit=10 等参数。"""
        return self.client.get(self.PATH, params=params)

    def get_post(self, post_id: int) -> requests.Response:
        """根据 id 查询单条帖子。"""
        return self.client.get(f"{self.PATH}/{post_id}")

    def get_post_comments(self, post_id: int) -> requests.Response:
        """查询某帖子下的评论。"""
        return self.client.get(f"{self.PATH}/{post_id}/comments")

    # -------------------------------------------------------------- #
    # 新增
    # -------------------------------------------------------------- #
    def create_post(
        self,
        title: str,
        body: str,
        user_id: int,
        extra: Optional[Dict[str, Any]] = None,
    ) -> requests.Response:
        """新增帖子。"""
        payload = {
            "title": title,
            "body": body,
            "userId": user_id,
        }
        if extra:
            payload.update(extra)
        return self.client.post(self.PATH, json=payload)

    # -------------------------------------------------------------- #
    # 修改
    # -------------------------------------------------------------- #
    def update_post(
        self,
        post_id: int,
        payload: Dict[str, Any],
    ) -> requests.Response:
        """PUT 全量更新帖子。"""
        return self.client.put(f"{self.PATH}/{post_id}", json=payload)

    def patch_post(
        self,
        post_id: int,
        payload: Dict[str, Any],
    ) -> requests.Response:
        """PATCH 局部更新帖子。"""
        return self.client.request("PATCH", f"{self.PATH}/{post_id}", json=payload)

    # -------------------------------------------------------------- #
    # 删除
    # -------------------------------------------------------------- #
    def delete_post(self, post_id: int) -> requests.Response:
        """根据 id 删除帖子。"""
        return self.client.delete(f"{self.PATH}/{post_id}")
