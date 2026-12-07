"""验证 test 账号登录智慧校园：平台登录 → 校务 me/菜单。进程内跑，不占端口。"""
import os
import sys

BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, BACKEND)
sys.path.insert(1, os.path.join(BACKEND, "video"))

import config

config.CAPTCHA_ENABLED = False  # 进程内验证跳过验证码，不影响真实运行配置

from app import create_platform_app
from school.app import create_app as create_school_app

app = create_platform_app()
school_app = create_school_app()

c = app.test_client()
resp = c.post("/api/auth/login", json={"username": "test", "password": "test123456", "subsystem": "school"})
body = resp.get_json()
print("平台登录(subsystem=school):", resp.status_code, "code=", body.get("code"))

sc = school_app.test_client()
# 复制平台登录态 cookie（共享签名 Cookie，与浏览器真实行为一致）
for cookie in c._cookies.values():
    sc.set_cookie(cookie.key, cookie.value)

resp3 = sc.get("/api/auth/me")
b3 = resp3.get_json()
d3 = b3.get("data") or {}
print("school me: code=", b3.get("code"), "username=", d3.get("username"),
      "permissions数=", len(d3.get("permissions") or []), "customerId=", d3.get("customerId"))

resp2 = sc.get("/api/auth/menus")
b2 = resp2.get_json()
items = (b2.get("data") or {}).get("items") or []
print("校务菜单:", resp2.status_code, "code=", b2.get("code"), "顶级菜单数=", len(items))
for i in items[:8]:
    print("  -", i.get("title"), "| children:", len(i.get("children") or []))
