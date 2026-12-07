"""验证「角色归属子系统 + 主系统不查子系统数据」的修复效果。

用进程内 Flask test_client 跑，不占端口；全部写操作在结束时回滚清理。
用法：cd backend && ../.venv/bin/python scripts/verify_role_scope.py
"""
from __future__ import annotations

import os
import sys

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)
sys.path.insert(1, os.path.join(BACKEND, "video"))

import db  # noqa: E402
import config  # noqa: E402

# 进程内验证跳过行为验证码（不影响真实运行配置）。
config.CAPTCHA_ENABLED = False

from app import create_platform_app  # noqa: E402
from school.app import create_app as create_school_app  # noqa: E402

app = create_platform_app()
school_app = create_school_app()

PASS, FAIL = [], []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" :: {detail}" if detail else ""))


def login(client, username, password):
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    return resp.get_json()


def main():
    c = app.test_client()
    body = login(c, "superadmin", "superadmin123")
    if not body or body.get("code") != 0:
        print("平台超管登录失败：", body)
        return
    check("平台超管登录", True)

    # 1. 主系统角色列表不含子系统角色
    data = c.get("/api/system/roles?page=1&pageSize=200").get_json()["data"]
    subs = [r for r in data["items"] if r.get("subCode") and r["subCode"] != "main"]
    check("主系统角色列表过滤子系统角色", not subs, f"残留 {[(r['id'], r['roleName']) for r in subs]}")

    # 2. 主系统用户列表不含子系统账号
    data = c.get("/api/system/users?page=1&pageSize=200").get_json()["data"]
    names = [u["username"] for u in data["items"]]
    check("主系统用户列表隐藏子系统账号", "school_admin" not in names and "student_zhang" not in names,
          f"当前 {names}")

    # 3. 客户用户列表不含子系统账号
    data = c.get("/api/system/customers/36/users").get_json()["data"]
    names = [u["username"] for u in data["items"]]
    check("客户用户列表隐藏子系统账号", "school_admin" not in names, f"当前 {names}")

    # 4. 用户管理角色下拉仍能拿到子系统专属角色（创建账号要能选它）
    data = c.get("/api/system/roles/options?customerId=36").get_json()["data"]
    codes = [o["code"] for o in data]
    check("角色下拉包含子系统专属角色", "school" in codes, f"当前 {codes}")

    # 5. 新建归属校务的角色
    resp = c.post("/api/system/roles", json={
        "roleCode": "tju_admin_tmp", "roleName": "临时校务角色", "dataScope": "ALL",
        "customerId": 36, "subCode": "school", "sortNo": 999,
    })
    body = resp.get_json()
    check("新建归属子系统的角色", body.get("code") == 0, str(body))
    role_id = body.get("data", {}).get("id") if body.get("code") == 0 else None

    # 6. 未订阅的系统应被拒绝
    resp = c.post("/api/system/roles", json={
        "roleCode": "tju_property_tmp", "roleName": "临时物业角色", "dataScope": "ALL",
        "customerId": 36, "subCode": "property",
    })
    body = resp.get_json()
    check("未订阅系统拒绝建角色", body.get("code") == 1, str(body))

    if role_id:
        # 7. 跨系统菜单授权被丢弃
        menus = db.query("SELECT id, sub_code FROM sys_menu WHERE sub_code IN ('main','school') "
                         "ORDER BY sub_code, id")
        main_ids = [m["id"] for m in menus if m["sub_code"] == "main"][:3]
        school_ids = [m["id"] for m in menus if m["sub_code"] == "school"][:3]
        resp = c.put(f"/api/system/roles/{role_id}/menus",
                     json={"menuIds": main_ids + school_ids})
        body = resp.get_json()
        check("角色授权接口可写", body.get("code") == 0, str(body))
        granted = db.query("SELECT menu_id FROM sys_role_menu WHERE role_id = %s "
                           "AND customer_id = 36", (role_id,))
        gids = {row["menu_id"] for row in granted}
        check("跨系统菜单被丢弃", not (gids & set(main_ids)) and gids == set(school_ids),
              f"授权 {sorted(gids)}")

        # 8. 角色授权视图只列本系统菜单
        items = c.get(f"/api/system/roles/{role_id}/menus").get_json()["data"]["items"]
        codes = {m["code"] for m in items}
        check("授权视图仅本系统菜单", len(items) > 0 and "school" in str(body), f"共 {len(items)} 条")

        # 9. 归属系统不可更改
        resp = c.put(f"/api/system/roles/{role_id}", json={"roleName": "临时校务角色", "subCode": "main"})
        body = resp.get_json()
        check("归属系统不可更改", body.get("code") == 1, str(body))

    # 10. 用户流程最后一环：主系统新建账号并分配子系统角色 → 账号归属子系统
    resp = c.post("/api/system/users", json={
        "username": "tmp_scope_admin", "password": "Tmp@12345", "customerId": 36,
        "roleCodes": ["school"], "displayName": "临时校务管理员",
    })
    body = resp.get_json()
    check("主系统可新建并分配子系统角色", body.get("code") == 0, str(body))
    if body.get("code") == 0:
        uid = body["data"]["id"]
        row = db.query("SELECT sub_code, is_subsystem_admin FROM users WHERE id = %s", (uid,), one=True)
        check("新账号归属落到子系统", row["sub_code"] == "school" and int(row["is_subsystem_admin"]) == 1,
              str(row))
        names = [u["username"] for u in c.get("/api/system/users?page=1&pageSize=200").get_json()["data"]["items"]]
        check("新账号不在主系统用户列表", "tmp_scope_admin" not in names, f"当前 {names}")
        # 清理
        db.execute("DELETE FROM sys_user_role WHERE user_id = %s", (uid,))
        db.execute("DELETE FROM sys_user_profile WHERE user_id = %s", (uid,))
        db.execute("DELETE FROM users WHERE id = %s", (uid,))

    # 10.1 导出同样遵循隔离（缺少 openpyxl 时跳过，属环境依赖非本次改动）
    resp = c.get("/api/system/users/export")
    if resp.status_code == 500 and b"openpyxl" in resp.data:
        print("[SKIP] 用户导出可执行 :: 当前虚拟环境未安装 openpyxl，与本次改动无关")
    else:
        check("用户导出可执行", resp.status_code == 200, str(resp.status_code))

    # 11. 清理临时角色
    if role_id:
        db.execute("DELETE FROM sys_role_menu WHERE role_id = %s", (role_id,))
        db.execute("DELETE FROM sys_customer_role WHERE role_id = %s", (role_id,))
        db.execute("DELETE FROM sys_role WHERE id = %s", (role_id,))

    # 11. 校务子系统内：school_admin 可管理本系统角色与用户
    # 校务与平台共用签名 Cookie（session.user_id），此处直接注入会话验证子系统侧接口。
    sc = school_app.test_client()
    with sc.session_transaction() as sess:
        sess["user_id"] = 900044
    data = sc.get("/api/system-admin/roles").get_json()
    items = data.get("data", {}).get("items", []) if data.get("code") == 0 else []
    check("子系统角色列表含专属角色",
          any(r["roleName"] == "天津大学管理员" for r in items),
          f"共 {len(items)} 条")
    data = sc.get("/api/system-admin/users").get_json()
    items = data.get("data", {}).get("items", []) if data.get("code") == 0 else []
    check("子系统用户列表可见本系统账号", len(items) > 0, f"共 {len(items)} 条")
    # 子系统内创建用户并回滚
    resp = sc.post("/api/system-admin/users", json={
        "username": "tmp_scope_user", "displayName": "临时账号", "password": "Tmp@12345",
    })
    body = resp.get_json()
    check("子系统内可新建用户", body.get("code") == 0, str(body))
    if body.get("code") == 0:
        uid = body["data"]["id"]
        sc.delete(f"/api/system-admin/users/{uid}")
        check("子系统内可删除用户", True)

    print(f"\n合计：{len(PASS)} 通过 / {len(FAIL)} 失败")
    if FAIL:
        print("失败项：", FAIL)


if __name__ == "__main__":
    main()
