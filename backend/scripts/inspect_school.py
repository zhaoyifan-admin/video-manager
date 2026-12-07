"""智慧校园子系统流程巡检（只读扫描）。

用进程内 Flask test_client 跑，避免占用端口。
用法：cd backend && ../.venv/bin/python scripts/inspect_school.py scan
"""
from __future__ import annotations

import os
import sys
import traceback

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)
sys.path.insert(1, os.path.join(BACKEND, "video"))

from school.app import create_app  # noqa: E402
from school.core.routing import DOMAIN_ROUTES, _segment  # noqa: E402
from school.schema_def import ALL_TABLES  # noqa: E402

app = create_app()

#: 巡检账号：(用户名, 期望角色编码)
ACTORS = [
    ("principal", "R001"),        # 校级领导 ALL
    ("academic_admin", "R002"),  # 教务管理员 ORG_CHILD
    ("teacher_zhang", "R004"),    # 任课教师 TEACH_CLASS
    ("head_teacher", "R005"),    # 班主任 CLASS
    ("counselor", "R007"),       # 辅导员 CLASS
    ("student_zhang", "R008"),   # 学生 SELF
    ("parent_wang", "R009"),     # 家长 SELF
    ("hr_admin", "R006"),
    ("asset_admin", "R012"),
    ("repair_tech", "R013"),
    ("security_admin", "R014"),
    ("finance_admin", "R015"),
    ("library_admin", "R018"),
    ("ecard_admin", "R019"),
    ("sys_admin", "R022"),
]

USER_IDS = {
    "principal": 900045, "academic_admin": 900046, "teacher_zhang": 900047,
    "teacher_li": 900048, "head_teacher": 900049, "counselor": 900050,
    "student_zhang": 900051, "student_li": 900052, "parent_wang": 900053,
    "hr_admin": 900054, "asset_admin": 900055, "repair_tech": 900056,
    "security_admin": 900057, "finance_admin": 900058, "library_admin": 900059,
    "ecard_admin": 900060, "sys_admin": 900061,
}


def client_for(username: str):
    c = app.test_client()
    with c.session_transaction() as sess:
        sess["user_id"] = USER_IDS[username]
    return c


def resource_paths():
    """返回 (前缀, 表名) 列表。"""
    out = []
    for t in ALL_TABLES:
        prefix = DOMAIN_ROUTES.get(t.domain)
        if not prefix:
            continue
        out.append((f"/api/{prefix}/{_segment(t.name)}", t.name))
    return out


def call(c, method, path, **kw):
    try:
        r = c.open(path, method=method, **kw)
    except Exception as exc:  # noqa: BLE001
        return None, f"EXC {type(exc).__name__}: {exc}"
    return r, None


def scan_gets():
    """对每个角色 GET 全部资源列表 / schema / options。"""
    failures = []
    paths = resource_paths()
    print(f"资源数: {len(paths)}，角色数: {len(ACTORS)}")
    for username, role in ACTORS:
        c = client_for(username)
        print(f"\n===== 角色 {username} ({role}) =====")
        for path, table in paths:
            for suffix in ("", "/schema", "/options"):
                url = path + suffix
                r, err = call(c, "GET", url)
                if err:
                    failures.append((username, url, err))
                    print(f"  [EXC ] {url} -> {err}")
                    continue
                if r.status_code >= 400:
                    body = r.get_data(as_text=True)[:200]
                    failures.append((username, url, f"HTTP {r.status_code} {body}"))
                    print(f"  [FAIL] {url} -> {r.status_code} {body}")
        # 汇总
        print(f"  完成，累计失败 {len(failures)}")
    return failures


def scan_domain_gets():
    """扫描各域业务专用 GET 接口。"""
    domain_gets = [
        "/api/portal/dashboard", "/api/portal/calendar", "/api/portal/messages",
        "/api/sys/overview", "/api/sys/orgs/tree", "/api/sys/orgs/children",
        "/api/sys/dict/options", "/api/sys/next-code",
        "/api/spc/tree", "/api/spc/distribution", "/api/spc/flatrooms",
        "/api/spc/floorplan", "/api/spc/usage",
        "/api/edu/schedule/grid", "/api/edu/schedule/conflicts",
        "/api/edu/score/statistics", "/api/edu/term/current", "/api/edu/teaching/overview",
        "/api/stu/overview", "/api/stu/attendance/statistics", "/api/stu/children",
        "/api/stu/attendance/today", "/api/stu/mental/overview",
        "/api/res/overview", "/api/adm/overview", "/api/hr/overview",
        "/api/ast/overview", "/api/proc/repair/overview", "/api/proc/repair/workers",
        "/api/proc/repair/my-orders", "/api/proc/purchase/statistics",
        "/api/cms/overview", "/api/cms/notices/mine",
        "/api/ecard/overview", "/api/ecard/account/mine", "/api/ecard/txn/my",
        "/api/ecard/subsidy/my", "/api/ecard/merchant/statistics", "/api/ecard/reconcile/diff",
        "/api/sec/overview", "/api/sec/access/statistics",
        "/api/wf/todo", "/api/wf/instances/mine", "/api/wf/statistics",
        "/api/fin/overview", "/api/fin/bill-pending", "/api/fin/arrear-list",
        "/api/dwt/dashboard/overview", "/api/dwt/warnings",
        "/api/dwt/indicator-list", "/api/dwt/report-list",
        "/api/meta/resources", "/api/meta/dicts",
        "/api/auth/me", "/api/auth/menus",
    ]
    failures = []
    for username, role in ACTORS:
        c = client_for(username)
        print(f"\n===== 业务接口 角色 {username} ({role}) =====")
        for url in domain_gets:
            r, err = call(c, "GET", url)
            if err:
                failures.append((username, url, err))
                print(f"  [EXC ] {url} -> {err}")
                continue
            if r.status_code >= 400:
                body = r.get_data(as_text=True)[:200]
                failures.append((username, url, f"HTTP {r.status_code} {body}"))
                print(f"  [FAIL] {url} -> {r.status_code} {body}")
    return failures


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "scan"
    if mode == "scan":
        f1 = scan_gets()
        f2 = scan_domain_gets()
        allf = f1 + f2
        print("\n\n================ 汇总 ================")
        print(f"失败总数: {len(allf)}")
        seen = {}
        for u, url, msg in allf:
            seen.setdefault((url, msg[:120]), []).append(u)
        for (url, msg), users in sorted(seen.items(), key=lambda x: -len(x[1])):
            print(f"  {url} :: {msg} :: 受影响角色 {users}")
    else:
        traceback.print_exc()
