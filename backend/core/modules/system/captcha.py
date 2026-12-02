"""行为验证码接口：/api/captcha/get|check|verify。

支持 blockPuzzle（滑块）与 clickWord（文字点选），题型由各子系统在管理页
新增/编辑表单里配置（sys_subsystem.captcha_type），请求体传 subsystem 指定系统；
前端也可显式传 captchaType 覆盖。
协议沿用 aj-captcha（{repCode, repMsg, repData}，repCode='0000' 成功），
与系统其他接口的 {code,msg,data} 不同，因为这里需要对接成熟的前端交互协议。
"""
from flask import Blueprint, jsonify, request

from core import captcha as captcha_core
from core import captcha_config

bp = Blueprint("captcha", __name__, url_prefix="/api/captcha")


def _request_type(data: dict) -> str:
    """题型优先级：显式 captchaType > 子系统配置（缺省 console）。"""
    explicit = data.get("captchaType")
    if explicit:
        return captcha_core.normalize_type(explicit)
    subsystem = data.get("subsystem")
    return captcha_config.get_captcha_type(str(subsystem) if subsystem else None)


def _reply(result: dict) -> object:
    body = {"repCode": result["repCode"], "repMsg": result.get("repMsg", "")}
    if "repData" in result:
        body["repData"] = result["repData"]
    return jsonify(body)


@bp.post("/get")
def get():
    data = request.get_json(silent=True) or {}
    captcha_type = _request_type(data)
    return _reply(captcha_core.get_captcha(captcha_type))


@bp.post("/check")
def check():
    data = request.get_json(silent=True) or {}
    return _reply(captcha_core.check_captcha(
        token=str(data.get("token") or ""),
        point_json=str(data.get("pointJson") or ""),
        captcha_type=_request_type(data),
    ))


@bp.post("/verify")
def verify():
    data = request.get_json(silent=True) or {}
    return _reply(captcha_core.verify_captcha(
        str(data.get("captchaVerification") or ""),
    ))
