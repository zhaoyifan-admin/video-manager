"""测试数据冒烟：只读校验 P0–P12 接口都能看到种子数据。

运行：cd video-manager && .venv/bin/python backend/school/test_data_smoke.py
不会修改任何数据；使用前先执行 `.venv/bin/python backend/school/load_test_data.py`。
"""
import json
import os
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND_DIR)
sys.path.insert(0, os.path.join(BACKEND_DIR, "video"))

from school.app import app  # noqa: E402

USER_ID = 900001  # test_principal，admin 角色
TERM_ID = 900201

RESOURCES = {
    "exams": 3, "homework": 3, "enrollments": 2,
    "awards": 2, "aids": 2, "assessments": 5, "alerts": 3, "growth": 3,
    "mentor-records": 2, "home-contacts": 2,
    "meetings": 2, "calendar": 3,
    "dorms": 2, "dorm-assigns": 2, "repairs": 3, "cards": 3,
    "books": 3, "borrows": 3, "assets": 3,
    "research-projects": 3, "research-outputs": 3, "teaching-research": 2,
    "visitors": 3, "access-logs": 6, "messages": 4,
}


def call(client, method, path, payload=None):
    response = getattr(client, method)(path, json=payload) if payload is not None else getattr(client, method)(path)
    body = response.get_json(silent=True)
    if response.status_code != 200 or not isinstance(body, dict) or body.get("code") != 0:
        raise SystemExit(f"FAIL {method.upper()} {path}: {response.status_code} {body}")
    return body.get("data")


def main():
    client = app.test_client()
    with client.session_transaction() as session:
        session["user_id"] = USER_ID

    call(client, "get", "/api/auth/me")
    call(client, "get", "/api/system/menus")
    call(client, "get", "/api/profile")
    call(client, "get", "/api/dashboard/overview")

    orgs = call(client, "get", "/api/orgs")
    org_codes = set()

    def collect_orgs(nodes):
        for node in nodes:
            org_codes.add(node.get("orgCode"))
            collect_orgs(node.get("children") or [])

    collect_orgs(orgs.get("tree") or [])
    assert "TEST-CLASS1" in org_codes, "缺少班级组织"
    terms = call(client, "get", "/api/terms")
    assert any(row.get("id") == TERM_ID for row in terms.get("items", [])), "缺少测试学期"
    users = call(client, "get", "/api/orgs/user-options")
    assert any(row.get("value") == 900004 for row in users.get("items", [])), "成员候选缺少测试学生"
    call(client, "get", "/api/notices")
    call(client, "get", "/api/notices/visible")
    call(client, "get", "/api/regulations/visible")
    call(client, "get", "/api/schedules/view/student", {"termId": TERM_ID})
    call(client, "get", "/api/schedules/view/teacher", {"termId": TERM_ID})
    call(client, "get", "/api/schedules/view/parent", {"termId": TERM_ID})

    courses = call(client, "get", "/api/academic/courses", {"termId": TERM_ID})
    assert len(courses.get("items", [])) >= 6, "选课课程不足"
    selections = call(client, "get", "/api/academic/selections", {"termId": TERM_ID})
    assert len(selections.get("items", [])) >= 4, "选课记录不足"
    scores = call(client, "get", "/api/academic/scores", {"termId": TERM_ID})
    assert len(scores.get("items", [])) >= 7, "成绩记录不足"
    call(client, "get", "/api/workflow/document")
    call(client, "get", "/api/workflow/approval")
    call(client, "get", "/api/mentorship/groups")
    call(client, "get", "/api/analytics/overview")
    call(client, "get", "/api/analytics/score-trend")
    call(client, "get", "/api/analytics/alerts")

    for resource, minimum in RESOURCES.items():
        data = call(client, "get", f"/api/catalog/{resource}")
        total = data.get("total") if isinstance(data.get("total"), int) else len(data.get("items", []))
        if total < minimum:
            raise SystemExit(f"FAIL catalog/{resource}: {total} < {minimum}")

    print(f"ALL TEST DATA CHECKS PASSED ({len(RESOURCES)} catalogs + flows)")
    print(json.dumps({"account": "test_principal", "password": "Test@123456", "userId": USER_ID}, ensure_ascii=False))


if __name__ == "__main__":
    main()
