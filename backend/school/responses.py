"""校务子系统统一响应：code === 0 表示成功。"""
from flask import jsonify


def ok(data=None):
    return jsonify({"code": 0, "msg": "ok", "data": data})


def fail(message, status=400, data=None):
    return jsonify({"code": 1, "msg": message, "data": data}), status


def conflict(message, details=None):
    """409：后端强校验冲突（排课等），details 返回给前端逐项展示。"""
    return fail(message, 409, details)
