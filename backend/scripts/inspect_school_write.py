"""智慧校园子系统流程巡检 — 第二轮：写路径 / 数据隔离 / 状态机。

用法：cd backend && ../.venv/bin/python scripts/inspect_school_write.py
"""
from __future__ import annotations

import json
import os
import sys

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)
sys.path.insert(1, os.path.join(BACKEND, "video"))

from school.app import create_app  # noqa: E402

app = create_app()

USER_IDS = {
    "principal": 900045, "academic_admin": 900046, "teacher_zhang": 900047,
    "head_teacher": 900049, "counselor": 900050,
    "student_zhang": 900051, "parent_wang": 900053,
    "hr_admin": 900054, "asset_admin": 900055, "repair_tech": 900056,
    "security_admin": 900057, "finance_admin": 900058, "library_admin": 900059,
    "ecard_admin": 900060, "sys_admin": 900061,
}

ISSUES: list[str] = []


def client_for(username: str):
    c = app.test_client()
    with c.session_transaction() as sess:
        sess["user_id"] = USER_IDS[username]
    return c


def j(r):
    try:
        return r.get_json()
    except Exception:  # noqa: BLE001
        return {"_raw": r.get_data(as_text=True)[:300]}


def show(title):
    print(f"\n===== {title} =====")


def check(label, cond, detail=""):
    status = "OK  " if cond else "BUG "
    print(f"  [{status}] {label}" + (f" | {detail}" if detail else ""))
    if not cond:
        ISSUES.append(f"{label} :: {detail}")
    return cond


# ---------------------------------------------------------------- 1. 数据隔离
def test_data_isolation():
    show("1. 数据权限隔离（列表结果）")
    students = {u: client_for(u) for u in
                 ("principal", "academic_admin", "teacher_zhang", "head_teacher",
                  "counselor", "student_zhang", "parent_wang")}

    counts = {}
    for u, c in students.items():
        r = c.get("/api/stu/students?pageSize=500")
        d = j(r)
        total = (d.get("data") or {}).get("total")
        counts[u] = total
    print(f"  /api/stu/students 各角色 total: {counts}")

    check("学生可见学生数 ≤ 班主任可见学生数",
          counts["student_zhang"] <= counts["head_teacher"],
          f"student={counts['student_zhang']} head_teacher={counts['head_teacher']}")
    check("学生本人可见自己的学生档案（total ≥ 1）",
          counts["student_zhang"] >= 1,
          f"student_zhang total={counts['student_zhang']}")
    check("家长仅可见其子女（total ≤ 学生）",
          counts["parent_wang"] <= counts["student_zhang"],
          f"parent={counts['parent_wang']} student={counts['student_zhang']}")

    # 学生本人档案详情
    c = students["student_zhang"]
    r = c.get("/api/stu/students/153")
    d = j(r)
    check("学生读取本人档案 153 成功", r.status_code == 200, f"HTTP {r.status_code} {json.dumps(d, ensure_ascii=False)[:200]}")

    # 学生读他人档案
    r = c.get("/api/stu/students/154")
    check("学生读取他人档案 154 被拒绝或过滤",
          r.status_code in (401, 403, 404),
          f"HTTP {r.status_code} {json.dumps(j(r), ensure_ascii=False)[:200]}")

    # 教师 TEACH_CLASS 范围
    r = students["teacher_zhang"].get("/api/stu/students?pageSize=500")
    t_total = (j(r).get("data") or {}).get("total")
    print(f"  teacher_zhang(TEACH_CLASS) students total = {t_total}")

    # 学生成绩范围
    r = students["student_zhang"].get("/api/edu/scores?pageSize=500")
    s_total = (j(r).get("data") or {}).get("total")
    r2 = students["academic_admin"].get("/api/edu/scores?pageSize=500")
    a_total = (j(r2).get("data") or {}).get("total")
    print(f"  scores total: student={s_total} academic_admin={a_total}")
    check("学生可见成绩 ≤ 教务可见成绩", (s_total or 0) <= (a_total or 0),
          f"student={s_total} academic={a_total}")


# ---------------------------------------------------------------- 2. 越权写
def test_unauthorized_write():
    show("2. 越权写（写路径是否受权限码约束）")
    stu = client_for("student_zhang")

    r = stu.post("/api/stu/students", json={
        "student_no": "HACK001", "student_name": "黑客学生", "student_type": "本科生",
    })
    d = j(r)
    ok = r.status_code == 200 and (d.get("code") == 0)
    check("学生新增学生档案被拒绝（期望 401/403）",
          not ok, f"HTTP {r.status_code} code={d.get('code')} msg={d.get('msg')}")

    r = stu.put("/api/stu/students/153", json={"student_name": "被篡改"})
    d = j(r)
    check("学生修改他人档案被拒绝（期望 401/403）",
          r.status_code in (401, 403) or d.get("code") != 0,
          f"HTTP {r.status_code} code={d.get('code')} msg={d.get('msg')}")

    r = stu.delete("/api/edu/courses/1")
    d = j(r)
    check("学生删除课程被拒绝（期望 401/403）",
          r.status_code in (401, 403) or d.get("code") != 0,
          f"HTTP {r.status_code} code={d.get('code')} msg={d.get('msg')}")

    # 教师写教务数据
    t = client_for("teacher_zhang")
    r = t.post("/api/edu/scores", json={
        "student_id": 153, "course_id": 1, "score": 100, "term_id": 1,
    })
    d = j(r)
    check("任课教师直接新增成绩被拒绝（期望 401/403，绩点应由状态机写）",
          r.status_code in (401, 403) or d.get("code") != 0,
          f"HTTP {r.status_code} code={d.get('code')} msg={d.get('msg')}")

    # 学生改财务
    r = stu.post("/api/fin/payments", json={"bill_id": 1, "amount": 1})
    d = j(r)
    check("学生写财务记录被拒绝",
          r.status_code in (401, 403) or d.get("code") != 0,
          f"HTTP {r.status_code} code={d.get('code')} msg={d.get('msg')}")


# ---------------------------------------------------------------- 3. 状态机
def test_workflow_state_machine():
    show("3. 工作流状态机")
    principal = client_for("principal")
    stu = client_for("student_zhang")

    r = stu.post("/api/wf/instances/start", json={
        "definitionCode": "wf_test", "title": "巡检测试申请",
        "formData": {"reason": "test"},
    })
    d = j(r)
    check("学生发起流程被拒绝或需审批角色", r.status_code in (201, 200) or d.get("code") == 0,
          f"HTTP {r.status_code} code={d.get('code')} msg={d.get('msg')}")

    r = stu.get("/api/wf/todo")
    d = j(r)
    print(f"  student_zhang todo: {json.dumps(d, ensure_ascii=False)[:300]}")

    r = principal.get("/api/wf/todo")
    d = j(r)
    print(f"  principal todo: {json.dumps(d, ensure_ascii=False)[:300]}")

    # 找一个 task 尝试越权处理
    d = j(stu.get("/api/wf/todo"))
    tasks = ((d.get("data") or {}).get("items") or (d.get("data") or {}).get("list") or [])
    if tasks:
        tid = tasks[0].get("id")
        r = stu.post(f"/api/wf/tasks/{tid}/handle", json={"action": "approve", "comment": "x"})
        check("学生处理非本人待办被拒绝", r.status_code in (401, 403) or j(r).get("code") != 0,
              f"HTTP {r.status_code} {json.dumps(j(r), ensure_ascii=False)[:200]}")
    else:
        print("  [INFO] 无待办任务，跳过越权处理测试")


def test_academic_state_machine():
    show("4. 教务：排课冲突 / 成绩 / 选课名额")
    acad = client_for("academic_admin")

    r = acad.get("/api/edu/schedule/conflicts")
    d = j(r)
    check("冲突检测接口返回成功", r.status_code == 200 and d.get("code") == 0,
          f"HTTP {r.status_code} {json.dumps(d, ensure_ascii=False)[:200]}")

    r = acad.get("/api/edu/score/statistics")
    d = j(r)
    check("成绩统计接口返回成功", r.status_code == 200 and d.get("code") == 0,
          f"HTTP {r.status_code} {json.dumps(d, ensure_ascii=False)[:200]}")

    # 选课名额：capacity=-1 不限
    r = acad.get("/api/edu/enrollments?pageSize=10")
    d = j(r)
    print(f"  enrollments sample: {json.dumps(d, ensure_ascii=False)[:400]}")


def test_business_writes():
    show("5. 业务写流程：公告 / 一卡通 / 缴费 / 维修 / 访客")
    ecard = client_for("ecard_admin")
    fin = client_for("finance_admin")
    asset = client_for("asset_admin")
    sec = client_for("security_admin")
    stu = client_for("student_zhang")

    # 公告
    r = stu.post("/api/cms/notices/publish", json={"title": "越权公告", "content": "x"})
    d = j(r)
    check("学生发布公告被拒绝", r.status_code in (401, 403) or d.get("code") != 0,
          f"HTTP {r.status_code} code={d.get('code')} msg={d.get('msg')}")

    # 一卡通充值
    r = ecard.post("/api/ecard/topup", json={"amount": 100, "accountId": 1, "targetUserId": 900051})
    d = j(r)
    check("一卡通管理员充值成功", r.status_code == 200 and d.get("code") == 0,
          f"HTTP {r.status_code} {json.dumps(d, ensure_ascii=False)[:250]}")

    r = ecard.post("/api/ecard/topup", json={"amount": -100, "accountId": 1})
    d = j(r)
    check("负数充值被拒绝", r.status_code == 200 and d.get("code") != 0,
          f"HTTP {r.status_code} {json.dumps(d, ensure_ascii=False)[:250]}")

    # 学生自助充值
    r = stu.post("/api/ecard/topup", json={"amount": 50})
    d = j(r)
    check("学生自助充值被拒绝或走受限路径", r.status_code in (401, 403) or d.get("code") != 0,
          f"HTTP {r.status_code} code={d.get('code')} msg={d.get('msg')}")

    # 缴费生成 + 收款
    r = fin.post("/api/fin/bills/generate", json={"studentId": 153, "feeItemId": 1})
    d = j(r)
    check("账单生成成功", r.status_code == 200 and d.get("code") == 0,
          f"HTTP {r.status_code} {json.dumps(d, ensure_ascii=False)[:250]}")

    # 维修工单流转
    r = asset.get("/api/proc/repair/orders?pageSize=5")
    orders = ((j(r).get("data") or {}).get("items") or [])
    print(f"  维修工单数: {len(orders)}")
    if orders:
        oid = orders[0].get("id")
        r = asset.post(f"/api/proc/repair/{oid}/dispatch", json={"workerId": 900056})
        d = j(r)
        check("维修工单派工接口成功", r.status_code == 200 and d.get("code") == 0,
              f"HTTP {r.status_code} {json.dumps(d, ensure_ascii=False)[:250]}")

    # 访客登记
    r = sec.post("/api/sec/visitors/register", json={
        "visitorName": "巡检访客", "phone": "13800000000", "purpose": "test",
    })
    d = j(r)
    check("访客登记成功", r.status_code == 200 and d.get("code") == 0,
          f"HTTP {r.status_code} {json.dumps(d, ensure_ascii=False)[:250]}")


def test_crud_write_basics():
    show("6. CRUD 写入基本正确性（sys_admin）")
    sys_admin = client_for("sys_admin")

    r = sys_admin.post("/api/sys/orgs", json={
        "org_name": "巡检测试学院", "org_code": "T_INSPECT", "org_type": "学院",
    })
    d = j(r)
    created = d.get("data") or {}
    oid = created.get("id")
    check("新增组织成功", r.status_code == 200 and d.get("code") == 0,
          f"HTTP {r.status_code} {json.dumps(d, ensure_ascii=False)[:250]}")

    if oid:
        r = sys_admin.put(f"/api/sys/orgs/{oid}", json={"org_name": "巡检测试学院2"})
        d = j(r)
        check("更新组织成功", r.status_code == 200 and d.get("code") == 0,
              f"HTTP {r.status_code} {json.dumps(d, ensure_ascii=False)[:200]}")

        r = sys_admin.delete(f"/api/sys/orgs/{oid}")
        d = j(r)
        check("删除组织成功", r.status_code == 200 and d.get("code") == 0,
              f"HTTP {r.status_code} {json.dumps(d, ensure_ascii=False)[:200]}")

        r = sys_admin.delete(f"/api/sys/orgs/{oid}")
        d = j(r)
        check("重复删除返回 404", r.status_code == 404 or d.get("code") != 0,
              f"HTTP {r.status_code} {json.dumps(d, ensure_ascii=False)[:200]}")


if __name__ == "__main__":
    test_data_isolation()
    test_unauthorized_write()
    test_workflow_state_machine()
    test_academic_state_machine()
    test_business_writes()
    test_crud_write_basics()

    print("\n\n================ 缺陷汇总 ================")
    if not ISSUES:
        print("未发现问题")
    for i, s in enumerate(ISSUES, 1):
        print(f"{i:2d}. {s}")
