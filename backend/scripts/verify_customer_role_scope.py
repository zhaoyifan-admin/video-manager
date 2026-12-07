"""验证「添加角色 = 本客户自建 + 超级管理员」口径。

进程内 test_client，跳过验证码；全部测试数据结束时清理。
用法：cd backend && ../.venv/bin/python scripts/verify_customer_role_scope.py
"""
from __future__ import annotations

import os
import sys

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)
sys.path.insert(1, os.path.join(BACKEND, "video"))

import config

config.CAPTCHA_ENABLED = False

from app import create_platform_app

app = create_platform_app()

PASS, FAIL = [], []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" :: {detail}" if detail else ""))


def main():
    c = app.test_client()
    body = c.post("/api/auth/login", json={"username": "superadmin", "password": "superadmin123"}).get_json()
    if body.get("code") != 0:
        print("超管登录失败：", body)
        return
    check("平台超管登录", True)

    # 1. 建临时客户（带 roleIds：admin 应登记、manager 应被忽略）
    resp = c.post("/api/system/customers", json={
        "code": "VRS_TMP", "name": "角色口径临时客户", "status": 1, "roleIds": [1, 2],
    })
    body = resp.get_json()
    check("建临时客户", body.get("code") == 0, str(body))
    cid = body.get("data", {}).get("id")

    import db
    reg = {r["role_id"] for r in db.query(
        "SELECT role_id FROM sys_customer_role WHERE customer_id=%s", (cid,))}
    check("建客户默认仅登记超级管理员", reg == {1}, f"登记={reg}")

    # 2. 订阅 school，建本客户自建角色
    c.put(f"/api/system/customers/{cid}/subsystems", json={"items": [{"subCode": "school", "enabled": True}]})
    resp = c.post("/api/system/roles", json={
        "roleCode": "vrs_tmp_own", "roleName": "临时自建角色", "dataScope": "ALL",
        "customerId": cid, "subCode": "school", "sortNo": 900,
    })
    body = resp.get_json()
    check("建本客户自建角色", body.get("code") == 0, str(body))
    own_role_id = body.get("data", {}).get("id")

    # 3. available：自建角色创建即自动登记 → 不出现在可选；超管已登记 → 排除；manager/user 永不出现
    body = c.get(f"/api/system/customers/{cid}/roles/available").get_json()
    items = body.get("data", {}).get("items", [])
    ids = {i["id"] for i in items}
    check("available 排除已登记角色(自建+超管)", not (ids & {1, own_role_id}), f"ids={ids}")
    check("available 不含 manager/user", not (ids & {2, 4}), f"ids={ids}")

    # 4. 已登记角色出现在角色列表（超管=模板、自建=自建）
    body = c.get(f"/api/system/customers/{cid}/roles").get_json()
    kinds = {i["id"]: i["roleKind"] for i in body.get("data", {}).get("items", [])}
    check("角色列表含超管(模板)+自建(own)", kinds.get(1) == "template" and kinds.get(own_role_id) == "own", f"kinds={kinds}")

    # 5. 重复添加被拒；普通内置角色(manager)不可登记
    body = c.post(f"/api/system/customers/{cid}/roles", json={"roleId": own_role_id}).get_json()
    check("重复添加自建角色被拒", body.get("code") != 0, str(body))
    body = c.post(f"/api/system/customers/{cid}/roles", json={"roleId": 2}).get_json()
    check("添加管理员被拒(仅超管可登记)", body.get("code") != 0, str(body))

    # 6. 移除自建角色 → available 重新出现该自建角色 → 再次登记成功
    body = c.delete(f"/api/system/customers/{cid}/roles/{own_role_id}").get_json()
    check("移除角色", body.get("code") == 0, str(body))
    body = c.get(f"/api/system/customers/{cid}/roles/available").get_json()
    ids = {i["id"] for i in body.get("data", {}).get("items", [])}
    check("移除后自建角色回到可选", own_role_id in ids, f"ids={ids}")
    body = c.post(f"/api/system/customers/{cid}/roles", json={"roleId": own_role_id}).get_json()
    check("重新登记自建角色", body.get("code") == 0, str(body))

    # 7. 清理：删临时角色与客户
    c.delete(f"/api/system/roles/{own_role_id}")
    c.delete(f"/api/system/customers/{cid}")
    left = db.query("SELECT COUNT(*) n FROM sys_customer WHERE customer_code='VRS_TMP'", one=True)
    check("临时数据清理", left["n"] == 0)

    print(f"\n通过 {len(PASS)}/{len(PASS)+len(FAIL)}")
    if FAIL:
        print("失败项：", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    main()
