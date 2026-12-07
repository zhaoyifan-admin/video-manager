"""统一响应契约（沿用项目铁律 B1）。

约定：
- `code === 0` 表示成功
- `code === 1` 表示业务失败，`msg` 可直接展示给用户
- 分页数据统一为 `{records, total, pageNum, pageSize}`
"""
from __future__ import annotations

from typing import Any

from flask import jsonify


def ok(data: Any = None, msg: str = "success"):
    """成功响应。"""
    return jsonify({"code": 0, "msg": msg, "data": data})


def fail(msg: str, code: int = 1, status: int = 200):
    """业务失败响应。

    `code` 保留业务语义（默认 1），`status` 控制 HTTP 状态码。
    两者独立，便于前端按 `code === 0` 判定、网关按 status 路由。
    """
    return jsonify({"code": code, "msg": msg, "data": None}), status


def page(records: list, total: int, page_num: int, page_size: int):
    """分页响应。"""
    return ok({
        "records": records,
        "total": total,
        "pageNum": page_num,
        "pageSize": page_size,
    })


def page_result(records: list, total: int, page_num: int, page_size: int):
    """分页响应（别名，保持与其他子系统一致的调用习惯）。"""
    return page(records, total, page_num, page_size)
