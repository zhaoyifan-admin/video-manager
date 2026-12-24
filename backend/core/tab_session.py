"""按浏览器标签页隔离 Flask 签名会话。

同一浏览器多个标签页访问同一地址、登录不同账号时，默认共享的 `session` cookie
会被后一次登录覆盖，导致先登录的标签刷新后变成最后一个账号。

前端为每个标签页生成持久标识（window.name + sessionStorage，刷新不变、新标签独立），
经 `X-Tab-Session` 请求头送达；本模块据此派生独立的会话 cookie 名
`session_<tab>`，使各标签持有互不影响的登录态。未带该请求头时回退默认 `session`，
保持命令行/第三方调用兼容。
"""
import re

from flask import request
from flask.sessions import SecureCookieSessionInterface

TAB_HEADER = "X-Tab-Session"
_TAB_ID_RE = re.compile(r"[^A-Za-z0-9_-]")


def tab_cookie_name(default_name: str = "session") -> str:
    """根据当前请求的标签标识返回独立的会话 cookie 名。"""
    raw = request.headers.get(TAB_HEADER, "") if request else ""
    tab = _TAB_ID_RE.sub("", raw)[:64]
    return f"{default_name}_{tab}" if tab else default_name


class TabSessionInterface(SecureCookieSessionInterface):
    """按 `X-Tab-Session` 分流签名会话 cookie。"""

    def get_cookie_name(self, app) -> str:
        return tab_cookie_name(super().get_cookie_name(app))

    def save_session(self, app, session, response) -> None:
        super().save_session(app, session, response)
        response.vary.add(TAB_HEADER)


def install_tab_session(app) -> None:
    """为 Flask 应用启用标签页级会话隔离。"""
    app.session_interface = TabSessionInterface()
