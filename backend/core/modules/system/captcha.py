"""滑块验证码接口：/api/captcha/get|check|verify。

协议沿用 aj-captcha（{repCode, repMsg, repData}，repCode='0000' 成功），
与前端滑块组件 VerifySlide 保持一致；与系统其他接口的 {code,msg,data} 不同，
因为这里需要对接成熟的前端交互协议。
"""
from flask import Blueprint, jsonify, request

from core import captcha as captcha_core

bp = Blueprint("captcha", __name__, url_prefix="/api/captcha")


def _reply(result: dict) -> object:
    body = {"repCode": result["repCode"], "repMsg": result.get("repMsg", "")}
    if "repData" in result:
        body["repData"] = result["repData"]
    return jsonify(body)


@bp.post("/get")
def get():
    return _reply(captcha_core.get_captcha())


@bp.post("/check")
def check():
    data = request.get_json(silent=True) or {}
    return _reply(captcha_core.check_captcha(
        token=str(data.get("token") or ""),
        point_json=str(data.get("pointJson") or ""),
    ))


@bp.post("/verify")
def verify():
    data = request.get_json(silent=True) or {}
    return _reply(captcha_core.verify_captcha(
        str(data.get("captchaVerification") or ""),
    ))
