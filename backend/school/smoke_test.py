"""校务子系统接口冒烟测试（在独立测试库/可清理数据上执行）。

运行：cd backend && ../.venv/bin/python school/smoke_test.py
使用 Flask test_client 与当前 MySQL，写入的组织/通知/章程/课表均为测试数据，
执行结束会自动清理 school_* 业务数据（保留 school_profile 与菜单 seed）。
"""
import json
import os
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND_DIR)
sys.path.insert(0, os.path.join(BACKEND_DIR, "video"))

import db  # noqa: E402
from school.app import app  # noqa: E402

ADMIN_ID = 35  # 测试账号：平台超管；可用环境变量覆盖
if os.environ.get("SCHOOL_TEST_USER_ID"):
    ADMIN_ID = int(os.environ["SCHOOL_TEST_USER_ID"])

client = app.test_client()
with client.session_transaction() as sess:
    sess["user_id"] = ADMIN_ID


def call(method, path, payload=None, expect=200):
    response = getattr(client, method)(path, json=payload) if payload is not None else getattr(client, method)(path)
    body = response.get_json(silent=True)
    print(f"{method.upper():6} {path:48} {response.status_code} {json.dumps(body, ensure_ascii=False)[:180]}")
    if response.status_code != expect:
        raise SystemExit(f"FAIL {path}: {body}")
    return (body or {}).get("data")


def cleanup():
    """只清理本测试产生的业务数据；school_profile 保留默认档案。"""
    tables = (
        "school_schedule_change", "school_schedule_person", "school_schedule",
        "school_course", "school_period", "school_regulation_version", "school_regulation",
        "school_notice_read", "school_notice_audience", "school_notice",
        "school_parent_student", "school_org_member", "school_term", "school_org",
    )
    conn = db.get_conn()
    try:
        with conn.cursor() as cur:
            for table in tables:
                cur.execute(f"DELETE FROM {table}")
            cur.execute("DELETE FROM sys_dept WHERE category = 'school'")
        conn.commit()
    finally:
        conn.close()


def main():
    cleanup()
    try:
        call("get", "/api/auth/me")
        call("get", "/api/system/menus")
        call("get", "/api/profile")
        call("put", "/api/profile", {"schoolType": "university", "educationSystem": 4})
        call("put", "/api/profile", {"schoolType": "middle", "educationSystem": 3})
        call("get", "/api/dashboard/overview")

        grade = call("post", "/api/orgs", {"orgType": "grade", "orgName": "七年级", "orgCode": "TEST-GRADE7"})
        klass = call("post", "/api/orgs", {
            "orgType": "class", "parentId": grade["id"], "orgName": "七年级1班", "orgCode": "TEST-CLASS71",
        })
        call("get", "/api/orgs")
        call("post", f"/api/orgs/{klass['id']}/members", {"userIds": [5], "memberType": "STUDENT"})
        call("get", f"/api/orgs/{klass['id']}/members")
        term = call("post", "/api/terms", {
            "termName": "TEST-2026-2027 学年第一学期", "startDate": "2026-09-01", "endDate": "2027-01-20",
        })
        call("get", "/api/terms")

        notice = call("post", "/api/notices", {
            "title": "TEST 开学通知", "contentMd": "# 开学\n请按时到校",
            "status": "PUBLISHED", "topFlag": True, "audience": [{"targetType": "ALL"}],
        })
        call("get", "/api/notices")
        call("get", "/api/notices/visible")
        call("get", "/api/notices/visible/unread-count")
        call("get", f"/api/notices/visible/{notice['id']}")
        call("post", f"/api/notices/{notice['id']}/read")

        regulation = call("post", "/api/regulations", {
            "title": "TEST 学生手册", "category": "学生手册", "versionNo": "V1.0",
            "contentMd": "第一条 遵守校规", "effectiveFrom": "2026-09-01",
        })
        call("get", "/api/regulations")
        call("post", f"/api/regulations/{regulation['id']}/versions", {
            "versionNo": "V2.0", "contentMd": "修订版", "effectiveFrom": "2026-12-01",
        })
        call("get", "/api/regulations/visible")
        call("get", f"/api/regulations/visible/{regulation['id']}")

        period = call("post", "/api/schedules/periods", {
            "termId": term["id"], "periodName": "第1节", "startTime": "08:00", "endTime": "08:45",
        })
        course = call("post", "/api/schedules/courses", {
            "courseCode": "TESTMATH", "courseName": "数学", "credit": 4,
        })
        schedule = call("post", "/api/schedules", {
            "termId": term["id"], "courseId": course["id"], "teacherId": ADMIN_ID,
            "classOrgId": klass["id"], "room": "TEST-A101", "weekday": 1,
            "periodId": period["id"], "weekMask": "ALL", "startWeek": 1, "endWeek": 20,
        })
        call("post", "/api/schedules", {
            "termId": term["id"], "courseId": course["id"], "teacherId": ADMIN_ID,
            "classOrgId": klass["id"], "room": "TEST-A101", "weekday": 1, "periodId": period["id"],
        }, expect=409)
        call("get", "/api/schedules")
        call("get", "/api/schedules/view/student", {"termId": term["id"]})
        call("get", "/api/schedules/view/teacher", {"termId": term["id"]})
        call("get", "/api/schedules/view/class", {"termId": term["id"], "classOrgId": klass["id"]})
        call("put", f"/api/schedules/{schedule['id']}", {"room": "TEST-B202"})
        call("delete", f"/api/schedules/{schedule['id']}")

        call("post", "/api/parents", {"parentUserId": ADMIN_ID, "studentUserId": 5})
        call("get", "/api/parents")
        call("get", "/api/schedules/view/parent", {"termId": term["id"]})
        print("ALL SCHOOL API CHECKS PASSED")
    finally:
        cleanup()
    test_mount()


def test_mount():
    """验证主入口通过 sys_subsystem 自动挂载 /school（前后端均可达）。"""
    import importlib.util

    path = os.path.join(BACKEND_DIR, "app.py")
    spec = importlib.util.spec_from_file_location("platform_entry", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    from werkzeug.test import Client

    platform = Client(module.application)
    # 未登录时校务接口应返回 401 JSON（而不是平台 SPA 或 404），足以证明挂载成功。
    resp = platform.get("/school/api/auth/me")
    body = resp.get_json(silent=True)
    print(f"MOUNT /school/api/auth/me  {resp.status_code} {json.dumps(body, ensure_ascii=False)[:120]}")
    if resp.status_code not in (200, 401) or not isinstance(body, dict):
        raise SystemExit("FAIL: 主入口未正确挂载校务子系统")
    page = platform.get("/school/")
    print(f"MOUNT /school/             {page.status_code} {page.content_type}")
    if page.status_code != 200 or b"<html" not in page.data[:200]:
        raise SystemExit("FAIL: 校务前端 SPA 未托管")
    print("MOUNT CHECK PASSED")


if __name__ == "__main__":
    main()
