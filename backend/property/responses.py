"""物业子系统统一响应：code === 0 表示成功。"""
from flask import jsonify


def ok(data=None):
    return jsonify({"code": 0, "msg": "ok", "data": data})


def fail(message, status=400):
    return jsonify({"code": 1, "msg": message, "data": None}), status
