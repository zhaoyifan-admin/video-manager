"""演示数据扩展：为 20 个功能域补齐可展示、可交互的业务数据。

为什么需要这个模块
------------------
`seed.py` 负责的是「主数据骨架」——校区、楼栋、空间、学期、课程、班级、学生、
课表等 33 张表。这部分构成了系统可用性的下限，但业务明细几乎为空：
成绩、考勤、考试、论坛回复、一卡通流水、财务账单、报修工单、消息、活动、
预警、访客等表都是 0 行。用户登录后点进任何业务页面，看到的都是空列表，
无法判断功能是否真的接通。

本模块按功能域补齐明细数据，目标有两个：

1. 每个菜单页点开都有真实内容，页面结构、字段渲染、筛选与图表都能被验证；
2. 演示账号（校领导 / 教师 / 学生 / 家长）各自能看到符合数据权限范围的数据。

设计约束
--------
- **幂等**：每次执行先清掉本模块负责的表再重写，重复执行结果一致；
- **自解析**：不依赖 `seed.py` 的局部变量，而是按业务键（学号、班号、课程号）
  从库里反查主键，因此可以独立运行与单独重跑；
- **字段白名单**：写入前按实际表结构校验字段，避免元数据与库表漂移时整批失败。
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta

from .db import execute, query

#: 本模块负责写入的表。执行时按此顺序先清空。
MANAGED_TABLES = (
    # 教务
    "edu_score", "edu_score_item", "edu_exam_plan", "edu_exam_room", "edu_exam_arrange",
    "edu_workload", "edu_textbook", "edu_course_eval", "edu_lesson_visit", "edu_plan",
    "edu_online_course", "edu_question_bank", "edu_homework", "edu_homework_submit",
    "edu_score_rule",
    # 学工
    "stu_attendance", "stu_evaluation", "stu_award", "stu_leave", "stu_aid_grant",
    "stu_moral_score", "stu_psych_record", "stu_status_change", "stu_checkin",
    "stu_union", "stu_punish",
    # 社区 / 公告
    "cms_comment", "cms_notice_read", "cms_notice_target", "cms_reaction", "cms_report",
    # 一卡通
    "ecard_merchant", "ecard_txn", "ecard_topup", "ecard_subsidy", "ecard_reconcile",
    # 财务
    "fin_fee_item", "fin_fee_bill", "fin_payment", "fin_arrears", "fin_budget",
    # 资产 / 采购 / 报修
    "ast_check", "ast_transaction", "proc_repair_order", "proc_repair_log",
    "proc_requirement", "proc_purchase",
    # 消息
    "msg_channel", "msg_template", "msg_task", "msg_record",
    # 活动 / 社团 / 志愿
    "evt_activity", "evt_signup", "evt_award", "evt_checkin", "club_info",
    "club_member", "vol_record",
    # 驾驶舱
    "dwt_indicator", "dwt_warn_rule", "dwt_warn_record", "dwt_dashboard", "dwt_report",
    # 安防
    "sec_device", "sec_visitor", "sec_access_log", "sec_hazard", "sec_patrol",
    "sec_emergency",
    # 科研
    "res_project", "res_achievement", "res_fund", "res_lab", "res_thesis_topic",
    # 招生
    "adm_notice", "adm_enroll", "adm_score",
    # 人事
    "hr_position", "hr_contract", "hr_attendance", "hr_payroll", "hr_title",
    "hr_training", "hr_performance",
    # 图书 / 餐饮 / 交通
    "lib_copy", "lib_reader", "lib_lend", "lib_seat", "cat_stall", "cat_dish",
    "cat_menu", "cat_safety", "traf_line", "traf_stop",
    # 流程实例
    "wf_instance", "wf_task", "wf_log",
    # 空间
    "spc_space_equip", "spc_booking", "spc_energy_reading", "spc_floor_plan",
    # 校历 / 系统
    "cal_holiday", "cal_attendance_period", "cal_schedule", "sys_job", "sys_code_rule",
    "sys_template", "sys_file",
)

_BASE_DATE = date(2026, 9, 1)


def _now() -> datetime:
    return datetime(2026, 12, 7, 10, 0, 0)


def _one(sql, args=None):
    return query(sql, args, one=True)


def _rows(sql, args=None):
    return query(sql, args) or []


def _exec(sql, args=None):
    return execute(sql, args)


#: 表 → 列类型的缓存
_COLUMN_TYPE_CACHE: dict[str, dict[str, str]] = {}


def _column_types(table: str) -> dict[str, str]:
    """返回该表的列名 → SQL 类型 映射（以库表结构为准）。"""
    if table not in _COLUMN_TYPE_CACHE:
        rows = _rows(f"SHOW COLUMNS FROM `{table}`")
        _COLUMN_TYPE_CACHE[table] = {r["Field"]: str(r.get("Type", "")) for r in rows}
    return _COLUMN_TYPE_CACHE[table]


def _columns_of(table: str) -> set[str]:
    rows = _rows(f"SHOW COLUMNS FROM `{table}`")
    return {r["Field"] for r in rows}


def _type_problems(table: str, payload: dict) -> list[str]:
    """校验字段值与实际列类型是否匹配，返回问题描述列表。

    元数据与库表可能存在漂移，这里以库表结构为准：
    数值列收到字符串、文本列收到数字都会被 MySQL 静默截断或直接报错，
    与其在插入时失败，不如一次列全。
    """
    columns = _column_types(table)
    problems: list[str] = []
    for key, value in payload.items():
        sql_type = columns.get(key)
        if not sql_type or value is None:
            continue
        upper = sql_type.upper()
        json_col = "JSON" in upper
        if json_col:
            if isinstance(value, str):
                try:
                    json.loads(value)
                except json.JSONDecodeError:
                    problems.append(f"{key} 不是合法 JSON（{value[:40]}...）")
            continue
        if re.match(r"^(TINY|SMALL|MEDIUM|BIG)?INT", upper) or upper.startswith(
                ("DECIMAL", "FLOAT", "DOUBLE", "NUMERIC")):
            if isinstance(value, bool):
                continue
            if isinstance(value, str):
                try:
                    float(value)
                except ValueError:
                    problems.append(f"{key}={value!r} 但列类型是 {sql_type}")
            elif not isinstance(value, (int, float)):
                problems.append(f"{key}={value!r} 但列类型是 {sql_type}")
        elif upper.startswith(("CHAR", "VARCHAR", "TEXT", "ENUM", "LONGTEXT", "MEDIUMTEXT")):
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                problems.append(f"{key}={value!r} 但列类型是 {sql_type}")
    return problems


def _json_columns(table: str) -> set[str]:
    """返回该表的 JSON 类型列名集合。"""
    if table not in _JSON_COLUMN_CACHE:
        rows = _rows(f"SHOW COLUMNS FROM `{table}`")
        _JSON_COLUMN_CACHE[table] = {
            r["Field"] for r in rows if "json" in str(r.get("Type", "")).lower()
        }
    return _JSON_COLUMN_CACHE[table]


class Writer:
    """带字段白名单校验的写入器。"""

    def __init__(self, customer_id: int):
        self.customer_id = customer_id
        self.now = _now()

    def insert(self, table: str, data: dict) -> int:
        payload = dict(data)
        payload.setdefault("customer_id", self.customer_id)
        payload.setdefault("campus_id", 0)
        payload.setdefault("org_id", 0)
        payload.setdefault("create_by", 0)
        payload.setdefault("update_by", 0)
        payload.setdefault("del_flag", 0)
        payload.setdefault("create_time", self.now)
        payload.setdefault("update_time", self.now)
        payload.setdefault("remark", "")
        allowed = _columns_of(table)
        unknown = [k for k in payload if k not in allowed]
        if unknown:
            raise ValueError(f"{table} 不存在字段：{unknown}")
        # 一次性校验所有字段的类型，避免修一个报一个
        problems = _type_problems(table, payload)
        if problems:
            raise ValueError(f"{table} 字段类型不匹配：{problems}")
        cols = ", ".join(f"`{k}`" for k in payload)
        placeholders = ", ".join(["%s"] * len(payload))
        result = _exec(f"INSERT INTO `{table}` ({cols}) VALUES ({placeholders})",
                       list(payload.values()))
        return result["lastrowid"]


class Refs:
    """按业务键从库里反查主键，避免依赖 seed.py 的局部变量。"""

    def __init__(self, customer_id: int):
        self.cid = customer_id
        self.term = _one(
            "SELECT id, term_name FROM edu_term WHERE customer_id=%s AND del_flag=0 "
            "ORDER BY id LIMIT 1", (customer_id,))
        self.classes = _rows(
            "SELECT id, class_code, class_name FROM edu_class WHERE customer_id=%s "
            "AND del_flag=0 ORDER BY id", (customer_id,))
        self.courses = _rows(
            "SELECT id, course_name, course_code FROM edu_course WHERE customer_id=%s "
            "AND del_flag=0 ORDER BY id", (customer_id,))
        self.students = _rows(
            "SELECT id, student_no, student_name, class_id, phone, gender FROM stu_student "
            "WHERE customer_id=%s AND del_flag=0 ORDER BY id", (customer_id,))
        self.class_courses = _rows(
            "SELECT id, class_id, course_id, teacher_id FROM edu_class_course "
            "WHERE customer_id=%s AND del_flag=0 ORDER BY id", (customer_id,))
        self.users = {
            r["username"]: r["id"]
            for r in _rows("SELECT id, username FROM users WHERE customer_id=%s "
                           "AND sub_code='school'", (customer_id,))
        }
        self.campus = _one(
            "SELECT id FROM sys_campus WHERE customer_id=%s AND del_flag=0 "
            "ORDER BY sort_no, id LIMIT 1", (customer_id,))
        self.orgs = {
            r["org_code"]: r["id"]
            for r in _rows("SELECT id, org_code FROM sys_org WHERE customer_id=%s "
                           "AND del_flag=0", (customer_id,))
        }
        self.spaces = _rows(
            "SELECT id, space_code, space_type, capacity FROM spc_space "
            "WHERE customer_id=%s AND del_flag=0 ORDER BY id", (customer_id,))
        self.classrooms = [s for s in self.spaces if s["space_type"] == "CLASSROOM"]
        self.dorms = [s for s in self.spaces if s["space_type"] == "DORM"]
        self.labs = [s for s in self.spaces if s["space_type"] == "LAB"]
        self.cards = _rows(
            "SELECT id, card_no, holder_user_id FROM ecard_account WHERE customer_id=%s "
            "AND del_flag=0 ORDER BY id", (customer_id,))
        self.topics = _rows(
            "SELECT id, title FROM cms_topic WHERE customer_id=%s AND del_flag=0 "
            "ORDER BY id", (customer_id,))
        self.notices = _rows(
            "SELECT id, notice_title FROM cms_notice WHERE customer_id=%s AND del_flag=0 "
            "ORDER BY id", (customer_id,))
        self.books = _rows(
            "SELECT id, book_name FROM lib_book WHERE customer_id=%s AND del_flag=0 "
            "ORDER BY id", (customer_id,))
        self.canteen = _one(
            "SELECT id FROM cat_canteen WHERE customer_id=%s AND del_flag=0 LIMIT 1",
            (customer_id,))
        self.dorm_building = _one(
            "SELECT id FROM drm_building WHERE customer_id=%s AND del_flag=0 LIMIT 1",
            (customer_id,))
        self.dorm_rooms = _rows(
            "SELECT id, room_no FROM drm_room WHERE customer_id=%s AND del_flag=0 "
            "ORDER BY id", (customer_id,))
        self.asset_category = _one(
            "SELECT id FROM ast_category WHERE customer_id=%s AND del_flag=0 LIMIT 1",
            (customer_id,))
        self.assets = _rows(
            "SELECT id, asset_name FROM ast_item WHERE customer_id=%s AND del_flag=0 "
            "ORDER BY id", (customer_id,))
        self.definitions = {
            r["biz_type"]: r["id"]
            for r in _rows("SELECT id, biz_type FROM wf_definition WHERE customer_id=%s "
                           "AND del_flag=0", (customer_id,))
        }

    def user(self, name: str) -> int:
        return self.users.get(name, 0)

    @property
    def term_id(self) -> int:
        return self.term["id"] if self.term else 0

    @property
    def campus_id(self) -> int:
        return self.campus["id"] if self.campus else 0


# ---------------------------------------------------------------------------
# 各功能域的数据生成
# ---------------------------------------------------------------------------

def _seed_academic(w: Writer, r: Refs) -> None:
    """教务域：成绩、考试、教材、工作量、评课、听评课、培养方案。"""
    teacher = r.user("teacher_zhang")
    recorder = r.user("academic_admin")

    # 成绩与成绩构成
    score_ids = []
    item_names = ["平时成绩", "期中成绩", "期末成绩", "实验成绩"]
    for idx, student in enumerate(r.students):
        cc = r.class_courses[idx % len(r.class_courses)] if r.class_courses else None
        if not cc:
            continue
        base = 68 + (idx * 7) % 30
        total = float(min(100, base))
        score_id = w.insert("edu_score", {
            "class_course_id": cc["id"],
            "student_id": student["id"],
            "term_id": r.term_id,
            "course_id": cc["course_id"],
            "class_id": cc["class_id"],
            "total_score": total,
            "credit": 4.0,
            "grade_point": round(total / 10, 1) if total >= 60 else 0.0,
            "status": "APPROVED",
            "recorder_id": teacher,
            "audit_user_id": recorder,
            "audit_time": _now() - timedelta(days=idx),
        })
        score_ids.append(score_id)
        weights = [30, 20, 40, 10]
        for seq, (name, weight) in enumerate(zip(item_names, weights), start=1):
            w.insert("edu_score_item", {
                "score_id": score_id,
                "item_name": name,
                "item_score": round(total * weight / 100, 1),
                "item_weight": weight,
                "item_seq": seq,
            })

    # 考试计划 / 考场 / 考位
    exam_plan_id = w.insert("edu_exam_plan", {
        "exam_code": "EXAM2026-1",
        "exam_name": "2026-2027 学年第一学期期末考试",
        "term_id": r.term_id,
        "exam_type": "FINAL",
        "exam_date": _BASE_DATE + timedelta(days=90),
        "start_time": "09:00",
        "end_time": "11:00",
        "duration": 120,
        "total_score": 100,
        "pass_score": 60,
        "org_id_ref": r.orgs.get("ACADEMIC", 0),
        "status": "PUBLISHED",
    })
    exam_rooms = []
    for room in r.classrooms[:3]:
        exam_rooms.append(w.insert("edu_exam_room", {
            "exam_plan_id": exam_plan_id,
            "space_id": room["id"],
            "exam_date": _BASE_DATE + timedelta(days=90),
            "invigilator_id": r.user("teacher_li"),
            "seat_count": room["capacity"] or 60,
            "status": "CONFIRMED",
        }))
    # 唯一键为 (exam_plan_id, student_id)，每名学生只能落在一个考场
    for sidx, student in enumerate(r.students[:6]):
        room_index = sidx % len(exam_rooms)
        w.insert("edu_exam_arrange", {
            "exam_plan_id": exam_plan_id,
            "exam_room_id": exam_rooms[room_index],
            "student_id": student["id"],
            "class_id": student["class_id"],
            "seat_no": sidx // len(exam_rooms) + 1,
            "absent_reason": "",
            "status": "NORMAL",
        })

    # 教师工作量
    for idx, cc in enumerate(r.class_courses):
        student_count = sum(1 for s in r.students if s["class_id"] == cc["class_id"])
        w.insert("edu_workload", {
            "teacher_id": cc["teacher_id"],
            "term_id": r.term_id,
            "workload_type": "TEACHING",
            "course_id": cc["course_id"],
            "class_id": cc["class_id"],
            "class_count": 1,
            "student_count": student_count,
            "workload": 4.0 * (1 + idx % 3),
            "audit_status": "APPROVED",
        })

    # 教材
    for idx, course in enumerate(r.courses):
        w.insert("edu_textbook", {
            "isbn": f"978-7-121-{30000 + idx}",
            "book_name": f"{course['course_name']}（第{idx + 1}版）",
            "author": "高等教育出版社",
            "publisher": "高等教育出版社",
            "price": 45.0 + idx * 5,
            "course_id": course["id"],
            "class_id": r.classes[idx % len(r.classes)]["id"] if r.classes else 0,
            "order_qty": 40 + idx * 5,
            "status": "ORDERED",
        })

    # 学生评教
    for idx, student in enumerate(r.students):
        cc = r.class_courses[idx % len(r.class_courses)] if r.class_courses else None
        if not cc:
            continue
        w.insert("edu_course_eval", {
            "class_course_id": cc["id"],
            "student_id": student["id"],
            "term_id": r.term_id,
            "teaching_score": 88 + idx % 8,
            "content_score": 86 + idx % 9,
            "attitude_score": 90 + idx % 6,
            "total_score": 88 + idx % 7,
            "comment_text": "教学认真，讲解清晰，作业反馈及时。",
            "is_anonymous": 1,
        })

    # 听评课
    for idx, cc in enumerate(r.class_courses[:4]):
        w.insert("edu_lesson_visit", {
            "schedule_id": 0,
            "visit_teacher_id": r.user("academic_admin"),
            "visited_teacher_id": cc["teacher_id"],
            "visit_date": _BASE_DATE + timedelta(days=20 + idx),
            "visit_period_seq": 1 + idx,
            "rating_score": 90 - idx,
            "comment_text": "教学组织良好，课堂互动充分，建议增加案例分析。",
            "status": "SUBMITTED",
        })

    # 培养方案
    w.insert("edu_plan", {
        "plan_code": "PLAN-CS-2026",
        "plan_name": "计算机科学与技术专业培养方案",
        "term_id": r.term_id,
        "org_id_ref": r.orgs.get("ACADEMIC", 0),
        "stage": "UNIVERSITY",
        "total_hours": 3200,
        "total_credit": 165.0,
        "plan_type": "UNDERGRADUATE",
        "status": "PUBLISHED",
    })

    # 在线课程
    for idx, course in enumerate(r.courses[:3]):
        w.insert("edu_online_course", {
            "course_code": f"OC{idx + 1:03d}",
            "course_name": f"{course['course_name']}（慕课）",
            "teacher_id": r.user("teacher_zhang"),
            "org_id_ref": r.orgs.get("ACADEMIC", 0),
            "cover_url": "",
            "intro": f"面向全校开设的{course['course_name']}在线课程。",
            "outline": "第一章 基础概念\n第二章 核心原理\n第三章 工程实践",
            "chapter_count": 12,
            "student_count": 120 + idx * 30,
            "total_minutes": 1440,
            "start_date": _BASE_DATE,
            "end_date": _BASE_DATE + timedelta(days=120),
            "status": "PUBLISHED",
        })

    # 题库与作业
    for idx, course in enumerate(r.courses[:2]):
        w.insert("edu_question_bank", {
            "question_code": f"QB{idx + 1:03d}",
            "subject": course["course_name"],
            "question_type": "SINGLE",
            "content": f"{course['course_name']}第 {idx + 1} 章 单选题",
            "options_json": "[]",
            "answer": "B",
            "analysis": "考查基本概念辨析。",
            "difficulty": 3,
            "knowledge_point": course["course_name"],
            "source": "自建题库",
            "uploader_id": r.user("teacher_zhang"),
            "use_count": 120 + idx * 10,
            "status": "PUBLISHED",
        })
    if r.class_courses:
        cc = r.class_courses[0]
        homework_id = w.insert("edu_homework", {
            "homework_title": "第 3 章 作业",
            "online_course_id": 0,
            "class_id": cc["class_id"],
            "teacher_id": cc["teacher_id"],
            "content": "完成课后习题 3.1 - 3.12，并提交推导过程。",
            "resource_ids": "",
            "question_ids": "",
            "assign_date": _now(),
            "due_date": _now() + timedelta(days=7),
            "total_score": 20,
            "submit_count": 38,
            "status": "PUBLISHED",
        })
        w.insert("edu_homework_submit", {
            "homework_id": homework_id,
            "student_id": r.students[0]["id"],
            "content": "已完成，见附件。",
            "submit_time": _now() - timedelta(days=1),
            "score": 18,
            "status": "REVIEWED",
        })

    # 成绩规则
    w.insert("edu_score_rule", {
        "rule_name": "本科通识课评分规则",
        "org_id_ref": r.orgs.get("ACADEMIC", 0),
        "stage": "UNIVERSITY",
        "item_config": json.dumps({
            "items": [
                {"name": "平时成绩", "weight": 30},
                {"name": "期中成绩", "weight": 20},
                {"name": "期末成绩", "weight": 40},
                {"name": "实验成绩", "weight": 10},
            ],
        }, ensure_ascii=False),
        "pass_line": 60,
        "absence_policy": "ZERO",
        "status": "ACTIVE",
    })


def _seed_student_affairs(w: Writer, r: Refs) -> None:
    """学工域：考勤、评价、奖惩、请假、资助、德育、心理、异动、住宿。"""
    counselor = r.user("counselor")
    head_teacher = r.user("head_teacher")
    attend_types = ["PRESENT", "LATE", "ABSENT", "LEAVE"]
    for sidx, student in enumerate(r.students):
        for day in range(1, 6):
            for period in range(1, 4):
                atype = attend_types[(sidx + day + period) % len(attend_types)]
                if (sidx + day * period) % 7 == 0:
                    atype = "PRESENT"
                w.insert("stu_attendance", {
                    "student_id": student["id"],
                    "class_id": student["class_id"],
                    "attend_date": _BASE_DATE + timedelta(days=day),
                    "period_seq": period,
                    "attend_type": atype,
                    "check_source": "FACE",
                    "leave_id": 0,
                    "course_id": r.class_courses[sidx % len(r.class_courses)]["course_id"]
                    if r.class_courses else 0,
                    "checked_by": head_teacher,
                    "check_time": _now(),
                })

    # 综合评价
    for idx, student in enumerate(r.students):
        w.insert("stu_evaluation", {
            "student_id": student["id"],
            "term_id": r.term_id,
            "eval_date": _BASE_DATE + timedelta(days=100),
            "dimension": "德智体美劳",
            "self_score": 85 + idx % 10,
            "peer_score": 84 + idx % 9,
            "teacher_score": 88 + idx % 8,
            "final_score": 86 + idx % 9,
            "comment_text": "学习态度端正，积极参与集体活动。",
            "evaluator_id": counselor,
        })

    # 奖惩
    award_names = [("国家奖学金", "NATIONAL", "一等奖"), ("校级三好学生", "SCHOOL", "二等奖")]
    for idx, student in enumerate(r.students[:4]):
        name, atype, level = award_names[idx % len(award_names)]
        w.insert("stu_award", {
            "student_id": student["id"],
            "award_name": name,
            "award_level": "SCHOOL",
            "award_level_code": level,
            "award_type": atype,
            "award_date": _BASE_DATE + timedelta(days=110),
            "issuer": "学生工作部",
            "award_grade": "2026 级",
            "certificate_no": f"AW{2026}{idx:04d}",
            "status": "CONFIRMED",
        })
    w.insert("stu_punish", {
        "student_id": r.students[2]["id"],
        "punish_name": "晚归通报",
        "punish_type": "WARNING",
        "punish_level": "轻微",
        "punish_date": _BASE_DATE + timedelta(days=45),
        "effective_date": _BASE_DATE + timedelta(days=46),
        "issuer": "学生工作部",
        "reason": "晚归未登记且未说明情况",
        "revoke_date": None,
        "revoke_reason": "",
        "status": "ACTIVE",
    })

    # 请假
    for idx, student in enumerate(r.students[:3]):
        w.insert("stu_leave", {
            "leave_no": f"LV{2026}{idx:04d}",
            "student_id": student["id"],
            "leave_type": ["SICK", "PERSONAL", "AFFAIR"][idx % 3],
            "start_time": _BASE_DATE + timedelta(days=30 + idx),
            "end_time": _BASE_DATE + timedelta(days=31 + idx),
            "leave_days": 2,
            "reason": "因故需要外出办理相关事务",
            "approver_id": head_teacher,
            "approve_status": "APPROVED",
            "approve_time": _now(),
            "flow_instance_id": 0,
        })

    # 资助
    for idx, student in enumerate(r.students[:3]):
        w.insert("stu_aid_grant", {
            "student_id": student["id"],
            "aid_type": ["SCHOLARSHIP", "SUBSIDY", "MATERIAL"][idx % 3],
            "aid_name": ["国家助学金", "生活补助", "教材补助"][idx % 3],
            "grant_amount": 3300 + idx * 500,
            "grant_date": _BASE_DATE + timedelta(days=60),
            "grant_user_id": r.user("hr_admin"),
            "grade_name": "2026 级",
            "status": "GRANTED",
        })

    # 德育量化
    for idx, student in enumerate(r.students[:4]):
        w.insert("stu_moral_score", {
            "student_id": student["id"],
            "term_id": r.term_id,
            "score_date": _BASE_DATE + timedelta(days=120),
            "dimension": "公民素养",
            "item_name": "志愿服务时长",
            "score_value": 20 + idx,
            "recorder_id": counselor,
            "evidence_url": "",
        })

    # 心理档案
    for idx, student in enumerate(r.students[:2]):
        w.insert("stu_psych_record", {
            "student_id": student["id"],
            "record_type": "CONSULT",
            "consult_date": _BASE_DATE + timedelta(days=50 + idx),
            "consult_user_id": r.user("counselor"),
            "risk_level": "LOW",
            "content": "近期适应情况良好，进行常规回访记录。",
            "advice": "保持规律作息，必要时安排二次回访。",
            "next_follow_date": _BASE_DATE + timedelta(days=80 + idx),
            "is_confidential": 1,
        })

    # 学籍异动
    w.insert("stu_status_change", {
        "student_id": r.students[1]["id"],
        "change_type": "SUSPEND",
        "before_value": "ENROLLED",
        "after_value": "SUSPENDED",
        "reason": "因身体原因申请休学一学期",
        "effective_date": _BASE_DATE + timedelta(days=70),
        "flow_instance_id": 0,
        "apply_user_id": counselor,
        "status": "APPROVED",
    })

    # 住宿登记
    beds = _rows("SELECT id, room_id FROM drm_bed WHERE customer_id=%s AND del_flag=0 "
                 "AND occupant_student_id=0 ORDER BY id LIMIT 8", (r.cid,))
    for idx, student in enumerate(r.students[:4]):
        bed = beds[idx % len(beds)] if beds else None
        w.insert("stu_checkin", {
            "student_id": student["id"],
            "bed_id": bed["id"] if bed else 0,
            "room_id": bed["room_id"] if bed else 0,
            "checkin_date": _BASE_DATE,
            "checkout_date": None,
            "checkin_type": "MOVE_IN",
            "operator_id": r.user("counselor"),
            "status": "ACTIVE",
        })

    # 学生组织
    union_id = w.insert("stu_union", {
        "union_code": "UN2026-01",
        "union_name": "校学生会",
        "union_type": "UNION",
        "org_id_ref": r.orgs.get("STUDENT", 0),
        "leader_id": r.user("head_teacher"),
        "member_count": 320,
        "recruit_status": "OPEN",
        "description": "负责校园文化建设与学生活动统筹。",
        "status": "ACTIVE",
    })
    member_accounts = ["student_zhang", "student_li", "student_wang"]
    for idx, username in enumerate(member_accounts):
        w.insert("club_member", {
            "club_id": union_id,
            "user_id": r.user(username),
            "member_role": ["LEADER", "VICE", "MEMBER"][idx % 3],
            "join_date": _BASE_DATE,
            "status": "ACTIVE",
        })


def _seed_community(w: Writer, r: Refs) -> None:
    """社区域：论坛回复、点赞、公告阅读回执、举报。"""
    authors = [r.user("student_zhang"), r.user("teacher_zhang"), r.user("academic_admin")]
    for tidx, topic in enumerate(r.topics):
        for cidx in range(3):
            author = authors[(tidx + cidx) % len(authors)]
            w.insert("cms_comment", {
                "topic_id": topic["id"],
                "parent_id": 0,
                "content": f"关于「{topic['title']}」的第 {cidx + 1} 条回复，附上我的观点与建议。",
                "author_id": author,
                "reply_user_id": 0,
                "like_count": cidx * 3,
                "status": "PUBLISHED",
            })
    for idx, notice in enumerate(r.notices):
        for user_id in list(r.users.values())[:4]:
            w.insert("cms_notice_read", {
                "notice_id": notice["id"],
                "reader_id": user_id,
                "read_time": _now() - timedelta(hours=idx + 1),
                "confirm_flag": 1,
                "feedback": "已阅",
            })
    w.insert("cms_report", {
        "target_type": "TOPIC",
        "target_id": r.topics[0]["id"] if r.topics else 0,
        "reporter_id": r.user("student_li"),
        "report_reason": "内容包含不实信息，与官方发布的数据不一致。",
        "report_type": "OTHER",
        "handle_result": "",
        "handler_id": 0,
        "handle_time": None,
        "status": "PENDING",
    })


def _seed_ecard(w: Writer, r: Refs) -> None:
    """一卡通域：商户、充值、补贴、消费流水、对账。"""
    canteen_id = r.canteen["id"] if r.canteen else 0
    merchant_ids = []
    merchants = [
        ("MER001", "第一食堂", "CANTEEN"),
        ("MER002", "第二食堂", "CANTEEN"),
        ("MER003", "逸夫教学楼超市", "SUPERMARKET"),
        ("MER004", "图书馆咖啡吧", "CAFE"),
        ("MER005", "校医院药房", "PHARMACY"),
    ]
    for idx, (code, name, mtype) in enumerate(merchants):
        merchant_ids.append(w.insert("ecard_merchant", {
            "merchant_code": code,
            "merchant_name": name,
            "merchant_type": mtype,
            "space_id": r.spaces[idx]["id"] if len(r.spaces) > idx else 0,
            "canteen_id": canteen_id if mtype == "CANTEEN" else 0,
            "manager_id": r.user("ecard_admin"),
            "settle_cycle": "DAILY",
            "status": "ACTIVE",
        }))

    # 给学生账户建卡
    for idx, student in enumerate(r.students):
        if idx >= len(r.cards):
            break
    for idx, card in enumerate(r.cards):
        w.insert("ecard_topup", {
            "card_no": card["card_no"],
            "topup_no": f"TP{2026}{idx:04d}",
            "amount": 200 + idx * 50,
            "gift_amount": 20,
            "pay_method": "BANK",
            "topup_time": _now() - timedelta(days=20 - idx),
            "operator_id": r.user("ecard_admin"),
            "status": "SUCCESS",
        })
        w.insert("ecard_subsidy", {
            "card_no": card["card_no"],
            "subsidy_type": "MEAL",
            "subsidy_name": "助餐补贴",
            "amount": 600,
            "grant_date": _BASE_DATE,
            "grant_user_id": r.user("finance_admin"),
            "valid_start": _BASE_DATE,
            "valid_end": _BASE_DATE + timedelta(days=120),
            "status": "GRANTED",
        })

    # 消费流水
    balance = 380.0
    for idx, card in enumerate(r.cards):
        for k in range(4):
            merchant = merchants[(idx + k) % len(merchants)]
            amount = round(8.5 + ((idx * 3 + k * 7) % 45), 2)
            balance = round(balance - amount, 2)
            w.insert("ecard_txn", {
                "txn_no": f"TX{2026}{idx:03d}{k:02d}",
                "card_no": card["card_no"],
                "merchant_id": merchant_ids[(idx + k) % len(merchant_ids)],
                "merchant_name": merchant[1],
                "txn_type": "CONSUME",
                "amount": amount,
                "balance_after": balance,
                "txn_time": _now() - timedelta(days=idx, hours=k * 3),
                "device_no": f"POS{idx}{k:02d}",
                "space_id": r.spaces[(idx + k) % len(r.spaces)]["id"] if r.spaces else 0,
                "status": "SUCCESS",
            })

    # 对账差异
    for idx, merchant in enumerate(merchants):
        system_amount = 12000 + idx * 800
        diff = 0 if idx % 2 == 0 else 35.5
        w.insert("ecard_reconcile", {
            "reconcile_date": _BASE_DATE + timedelta(days=15),
            "merchant_id": merchant_ids[idx],
            "total_count": 120 + idx * 10,
            "total_amount": system_amount,
            "system_amount": system_amount,
            "actual_amount": system_amount + diff,
            "diff_amount": diff,
            "diff_reason": "渠道侧存在延迟到账订单" if diff else "",
            "auditor_id": r.user("ecard_admin"),
            "status": "BALANCED" if not diff else "DIFF",
        })


def _seed_finance(w: Writer, r: Refs) -> None:
    """财务域：收费项目、账单、缴费、欠费、预算。"""
    fee_items = [
        ("TUITION", "学费", "TUITION", 5400.0, "学期"),
        ("ACCOMMODATION", "住宿费", "ACCOMMODATION", 1200.0, "学期"),
        ("MATERIAL", "教材费", "MATERIAL", 800.0, "学期"),
    ]
    fee_ids = []
    for code, name, ftype, amount, unit in fee_items:
        fee_ids.append(w.insert("fin_fee_item", {
            "fee_code": code,
            "fee_name": name,
            "fee_type": ftype,
            "amount": amount,
            "unit": unit,
            "applicable_stage": "UNIVERSITY",
            "charge_cycle": "SEMESTER",
            "is_optional": 0,
            "status": 1,
        }))

    bill_ids = []
    for idx, student in enumerate(r.students):
        for fidx, fee_id in enumerate(fee_ids):
            amount = fee_items[fidx][3]
            # 应收金额扣减免后得到应缴额；discount 部分为减免。
            payable = amount if idx % 5 else round(amount * 0.9, 2)
            discount = round(amount - payable, 2)
            # idx % 3 != 0 的账单视为已缴清，其余留作欠费台账样本。
            paid = idx % 3 != 0
            bill_id = w.insert("fin_fee_bill", {
                "bill_no": f"BL{2026}{idx:03d}{fidx:02d}",
                "student_id": student["id"],
                "fee_item_id": fee_id,
                "term_id": r.term_id,
                "amount": amount,
                "discount": discount,
                # actual_amount 是已收金额：已缴清账单记全额，未缴账单记 0。
                "actual_amount": payable if paid else 0,
                "bill_date": _BASE_DATE,
                "due_date": _BASE_DATE + timedelta(days=30),
                "status": "PAID" if paid else "UNPAID",
            })
            bill_ids.append((bill_id, student, payable, paid))
            if paid:
                w.insert("fin_payment", {
                    "payment_no": f"PM{2026}{idx:03d}{fidx:02d}",
                    "bill_id": bill_id,
                    "student_id": student["id"],
                    "amount": payable,
                    "pay_method": ["ONLINE", "ECARD", "BANK"][idx % 3],
                    "pay_time": _now() - timedelta(days=10 - idx % 5),
                    "cashier_id": r.user("finance_admin"),
                    "receipt_no": f"RC{2026}{idx:04d}",
                    "status": "SUCCESS",
                })

    # 欠费台账：未缴清账单的欠费金额等于应缴额（应收 − 减免 − 实收）
    for bill_id, student, payable, paid in bill_ids:
        if paid:
            continue
        w.insert("fin_arrears", {
            "student_id": student["id"],
            "bill_id": bill_id,
            "total_amount": payable,
            "overdue_days": 12,
            "first_overdue_date": _BASE_DATE + timedelta(days=30),
            "level_name": "LOW",
            "notify_count": 1,
            "last_notify_date": _now() - timedelta(days=2),
            "status": "OPEN",
        })

    w.insert("fin_budget", {
        "budget_code": "BUD2026-EDU",
        "budget_name": "2026 学年教学运行经费",
        "budget_year": 2026,
        "org_id_ref": r.orgs.get("ACADEMIC", 0),
        "total_amount": 5000000.0,
        "used_amount": 2180000.0,
        "budget_type": "EXPENSE",
        "status": "ACTIVE",
    })


def _seed_asset_repair(w: Writer, r: Refs) -> None:
    """资产与报修域：资产盘点、流转、报修工单与处理记录。"""
    check_id = w.insert("ast_check", {
        "check_code": "AC2026Q4",
        "check_name": "2026 年第四季度资产盘点",
        "org_id_ref": r.orgs.get("LOGISTICS", 0),
        "check_date": _BASE_DATE + timedelta(days=120),
        "total_count": len(r.assets),
        "checked_count": len(r.assets),
        "normal_count": max(0, len(r.assets) - 1),
        "profit_count": 1,
        "loss_count": 0,
        "checker_id": r.user("asset_admin"),
        "status": "FINISHED",
    })
    _ = check_id
    if r.assets:
        w.insert("ast_transaction", {
            "asset_id": r.assets[0]["id"],
            "txn_type": "TRANSFER",
            "from_org_id": r.orgs.get("LOGISTICS", 0),
            "to_org_id": r.orgs.get("ACADEMIC", 0),
            "from_space_id": r.spaces[0]["id"] if r.spaces else 0,
            "to_space_id": r.spaces[1]["id"] if len(r.spaces) > 1 else 0,
            "handler_id": r.user("asset_admin"),
            "txn_date": _BASE_DATE + timedelta(days=100),
            "reason": "教学设备调配",
            "flow_instance_id": 0,
        })

    repair_types = ["ELECTRIC", "PLUMBING", "FURNITURE", "NETWORK", "AIRCOND"]
    for idx, space in enumerate(r.spaces[:6]):
        status = ["PENDING", "ACCEPTED", "PROCESSING", "FINISHED", "CONFIRMED", "CANCELED"][idx]
        order_id = w.insert("proc_repair_order", {
            "order_no": f"RO{2026}{idx:04d}",
            "title": f"{space['space_code']} {repair_types[idx % len(repair_types)]}故障报修",
            "space_id": space["id"],
            "asset_id": r.assets[idx % len(r.assets)]["id"] if r.assets else 0,
            "repair_type": repair_types[idx % len(repair_types)],
            "urgency": ["LOW", "NORMAL", "URGENT", "CRITICAL"][idx % 4],
            "apply_user_id": r.user("teacher_zhang"),
            "contact_phone": "13800000000",
            "description": f"{space['space_code']} 现场设施需要检修，请安排人员处理。",
            "report_time": _now() - timedelta(days=idx),
            "dispatcher_id": r.user("asset_admin") if status != "PENDING" else 0,
            "worker_id": r.user("repair_tech") if status not in ("PENDING", "ACCEPTED") else 0,
            "accept_time": _now() - timedelta(days=idx, hours=4) if status not in ("PENDING", "ACCEPTED") else None,
            "finish_time": _now() - timedelta(days=idx, hours=1) if status in ("FINISHED", "CONFIRMED", "CANCELED") else None,
            "duration_minutes": 45 + idx * 10 if status in ("FINISHED", "CONFIRMED", "CANCELED") else 0,
            "cost": 60.0 + idx * 15 if status in ("FINISHED", "CONFIRMED", "CANCELED") else 0,
            "material_cost": 20.0 + idx * 5 if status in ("FINISHED", "CONFIRMED", "CANCELED") else 0,
            "rating_score": 4 + idx % 2 if status in ("CONFIRMED", "CANCELED") else 0,
            "rating_comment": "响应及时，处置规范。" if status in ("CONFIRMED", "CANCELED") else "",
            "status": status,
            "flow_instance_id": 0,
        })
        if status not in ("PENDING",):
            w.insert("proc_repair_log", {
                "order_id": order_id,
                "action_type": "DISPATCH" if status == "ACCEPTED" else "PROCESS",
                "operator_id": r.user("asset_admin") if status == "ACCEPTED" else r.user("repair_tech"),
                "action_content": "已派单至维修班组" if status == "ACCEPTED" else "现场处置完成",
                "action_time": _now() - timedelta(days=idx, hours=3),
            })

    for idx, student in enumerate(r.students[:2]):
        w.insert("proc_requirement", {
            "req_code": f"RQ{2026}{idx:04d}",
            "req_title": "多媒体教室设备补充申请",
            "apply_user_id": r.user("academic_admin"),
            "org_id_ref": r.orgs.get("ACADEMIC", 0),
            "category_id": r.asset_category["id"] if r.asset_category else 0,
            "budget_amount": 30000.0,
            "expect_date": _BASE_DATE + timedelta(days=60),
            "demand_desc": "拟补充 5 台教学用多媒体一体机。",
            "flow_instance_id": 0,
            "status": "APPROVED",
        })
    w.insert("proc_purchase", {
        "purchase_no": "PU20260001",
        "requirement_id": 0,
        "supplier_id": 0,
        "org_id_ref": r.orgs.get("LOGISTICS", 0),
        "total_amount": 180000.0,
        "order_date": _BASE_DATE + timedelta(days=40),
        "expect_date": _BASE_DATE + timedelta(days=70),
        "purchase_type": "EQUIPMENT",
        "contract_id": 0,
        "status": "APPROVED",
    })


def _seed_message(w: Writer, r: Refs) -> None:
    """消息域：渠道、模板、任务与发送记录。"""
    channel_id = w.insert("msg_channel", {
        "channel_code": "CH-SITE",
        "channel_name": "站内消息",
        "channel_type": "INAPP",
        "config_json": "{}",
        "daily_limit": 100000,
        "status": "ACTIVE",
    })
    template_id = w.insert("msg_template", {
        "template_code": "TPL-NOTICE",
        "template_name": "公告通知模板",
        "biz_type": "NOTICE",
        "channel_type": "INAPP",
        "title_tpl": "【校园公告】{title}",
        "content_tpl": "{content}",
        "status": "ACTIVE",
    })
    task_id = w.insert("msg_task", {
        "task_name": "2026 年秋季开学通知群发",
        "template_id": template_id,
        "channel_id": channel_id,
        "biz_type": "NOTICE",
        "biz_id": r.notices[0]["id"] if r.notices else 0,
        "receiver_ids": ",".join(str(uid) for uid in list(r.users.values())[:8]),
        "receiver_count": 8,
        "title": "【校园公告】关于 2026 年秋季开学的通知",
        "content": "各位师生请于 9 月 1 日前完成返校报到。",
        "send_time": _now() - timedelta(days=3),
        "success_count": 7,
        "fail_count": 1,
        "status": "SUCCESS",
    })
    for idx, (username, uid) in enumerate(list(r.users.items())[:6]):
        w.insert("msg_record", {
            "task_id": task_id,
            "template_id": template_id,
            "receiver_id": uid,
            "receiver_name": username,
            "receiver_contact": f"{uid}@tju.edu.cn",
            "channel_type": "INAPP",
            "title": "【校园公告】关于 2026 年秋季开学的通知",
            "content": "各位师生请于 9 月 1 日前完成返校报到。",
            "send_time": _now() - timedelta(days=3),
            "read_time": _now() - timedelta(days=3, hours=2) if idx % 2 == 0 else None,
            "status": "READ" if idx % 2 == 0 else "SUCCESS",
            "error_msg": "",
        })


def _seed_activity_club(w: Writer, r: Refs) -> None:
    """活动、社团与志愿服务域。"""
    activity_ids = []
    activities = [
        ("ACT2026001", "2026 新生迎新志愿周", "VOLUNTEER"),
        ("ACT2026002", "第十二届校园歌手大赛", "COMPETITION"),
        ("ACT2026003", "春季运动会", "SPORT"),
        ("ACT2026004", "图书馆读书节", "CULTURE"),
    ]
    for idx, (code, title, atype) in enumerate(activities):
        activity_ids.append(w.insert("evt_activity", {
            "activity_code": code,
            "activity_title": title,
            "activity_type": atype,
            "org_id_ref": r.orgs.get("STUDENT", 0),
            "space_id": r.spaces[idx]["id"] if len(r.spaces) > idx else 0,
            "start_time": _now() + timedelta(days=20 + idx * 10),
            "end_time": _now() + timedelta(days=21 + idx * 10),
            "signup_start": _now(),
            "signup_end": _now() + timedelta(days=15 + idx * 10),
            "max_count": 100,
            "signup_count": 30 + idx * 8,
            "need_checkin": 1,
            "description": f"{title}，欢迎全校师生踊跃报名。",
            "creator_id": r.user("head_teacher"),
            "status": "ONGOING",
        }))
    signup_accounts = ["student_zhang", "student_li", "student_wang"]
    for idx, activity_id in enumerate(activity_ids):
        for k, username in enumerate(signup_accounts):
            w.insert("evt_signup", {
                "activity_id": activity_id,
                "user_id": r.user(username),
                "user_name": username,
                "signup_time": _now() - timedelta(days=idx),
                "status": "SIGNED",
            })
        w.insert("evt_checkin", {
            "activity_id": activity_id,
            "user_id": r.user("student_zhang"),
            "check_time": _now(),
            "check_method": "QR",
            "check_address": "逸夫教学楼",
        })
        w.insert("evt_award", {
            "activity_id": activity_id,
            "award_name": "优秀志愿者" if idx == 0 else "优胜奖",
            "award_level": "SCHOOL",
            "user_id": r.user("student_zhang"),
            "org_id_ref": r.orgs.get("STUDENT", 0),
            "award_date": _now() + timedelta(days=22 + idx * 10),
            "certificate_url": "",
        })

    club_ids = []
    clubs = [
        ("CL001", "机器人创新协会", "PROFESSIONAL"),
        ("CL002", "大学生音乐协会", "ART"),
        ("CL003", "辩论队", "ACADEMIC"),
    ]
    for idx, (code, name, ctype) in enumerate(clubs):
        club_ids.append(w.insert("club_info", {
            "club_code": code,
            "club_name": name,
            "club_type": ctype,
            "union_id": 0,
            "leader_id": r.user("student_zhang"),
            "member_count": 45 + idx * 12,
            "max_member": 100,
            "recruit_start": _BASE_DATE,
            "recruit_end": _BASE_DATE + timedelta(days=60),
            "description": f"{name}，欢迎同学们加入。",
            "status": "ACTIVE",
        }))
    for idx, club_id in enumerate(club_ids):
        for student in r.students[:2]:
            w.insert("vol_record", {
                "user_id": r.user("student_zhang"),
                "activity_id": activity_ids[idx % len(activity_ids)],
                "vol_type": "ACTIVITY",
                "hours": 4 + idx * 2,
                "vol_date": _BASE_DATE + timedelta(days=10 * idx),
                "org_name": clubs[idx][1],
                "certificate_no": f"VL{2026}{idx:04d}",
                "status": "CONFIRMED",
            })


def _seed_databoard(w: Writer, r: Refs) -> None:
    """驾驶舱域：指标、预警规则、预警记录、看板与报表。"""
    indicators = [
        ("IND001", "在校生规模", "EDU", "人", 8000, 7500, "UP"),
        ("IND002", "学期开课率", "EDU", "%", 98, 95, "UP"),
        ("IND003", "教室使用率", "SPACE", "%", 76, 85, "DOWN"),
        ("IND004", "一卡通日交易额", "ECARD", "元", 128000, 120000, "UP"),
        ("IND005", "报修平均处理时长", "ASSET", "分钟", 96, 120, "DOWN"),
        ("IND006", "学生到课率", "EDU", "%", 93, 90, "UP"),
        ("IND007", "应收账款余额", "FIN", "元", 186000, 100000, "UP"),
        ("IND008", "安防事件处置及时率", "SECURITY", "%", 94, 90, "UP"),
    ]
    indicator_ids = []
    for idx, (code, name, domain, unit, target, threshold, trend) in enumerate(indicators):
        indicator_ids.append(w.insert("dwt_indicator", {
            "indicator_code": code,
            "indicator_name": name,
            "domain_code": domain,
            "data_source": "school",
            "calc_type": "CUSTOM",
            "calc_expr": f"SELECT COUNT(*) FROM demo WHERE domain='{domain}'",
            "unit": unit,
            "compare_type": "GTE",
            "target_value": target,
            "warn_threshold": threshold,
            "dimension": "CAMPUS",
            "refresh_cycle": "DAILY",
            "status": "ACTIVE",
        }))

    rule_ids = []
    for idx, (name, wtype, level) in enumerate([
        ("教室使用率偏低预警", "METRIC", "LOW"),
        ("一卡通交易额异常波动", "METRIC", "HIGH"),
        ("安防事件积压预警", "EVENT", "HIGH"),
        ("应收账款超期预警", "METRIC", "MEDIUM"),
    ]):
        rule_ids.append(w.insert("dwt_warn_rule", {
            "rule_name": name,
            "warn_type": wtype,
            "indicator_id": indicator_ids[idx],
            "condition_expr": f"value < {indicators[idx][5]}",
            "warn_level": level,
            "notify_channel": "SITE",
            "notify_role": "R001,R002",
            "status": "ACTIVE",
        }))

    for idx, rule_id in enumerate(rule_ids):
        w.insert("dwt_warn_record", {
            "rule_id": rule_id,
            "warn_type": "METRIC",
            "warn_level": ["HIGH", "MEDIUM", "LOW", "MEDIUM"][idx],
            "target_type": "ORG",
            "target_id": r.campus_id,
            "target_name": "全校",
            "warn_content": indicators[idx][1] + "低于预期阈值，需关注。",
            "trigger_value": indicators[idx][5] - 8 - idx,
            "threshold_value": indicators[idx][5],
            "warn_date": _now() - timedelta(days=idx),
            "handle_status": "CLOSED" if idx % 2 else "PENDING",
            "handle_user_id": r.user("principal") if idx % 2 else 0,
            "handle_time": _now() - timedelta(days=idx, hours=2) if idx % 2 else None,
            "handle_result": "已牵头核实并调整资源投放。" if idx % 2 else "",
        })

    w.insert("dwt_dashboard", {
        "dashboard_code": "DASH-MAIN",
        "dashboard_name": "校园运营总览看板",
        "scope_type": "SCHOOL",
        "scope_value": str(r.campus_id),
        "layout_json": "{\"widgets\":[\"metric\",\"todo\",\"notice\",\"schedule\"]}",
        "role_codes": "R001,R002",
        "status": "ACTIVE",
    })
    for idx, (code, name, rtype) in enumerate([
        ("RPT001", "学期教学运行报表", "EDU"),
        ("RPT002", "一卡通对账报表", "ECARD"),
        ("RPT003", "财务收费月报", "FIN"),
    ]):
        w.insert("dwt_report", {
            "report_code": code,
            "report_name": name,
            "report_type": "TABLE",
            "domain_code": rtype,
            "query_config": "{\"pageSize\":50}",
            "layout_json": "{\"columns\":[\"a\",\"b\"]}",
            "permission_code": f"school:{rtype.lower()}:list",
            "status": "ACTIVE",
        })


def _seed_security(w: Writer, r: Refs) -> None:
    """安防域：设备、访客、门禁记录、隐患、巡逻、应急预案。"""
    device_ids = []
    for idx in range(6):
        device_ids.append(w.insert("sec_device", {
            "device_code": f"CAM{idx + 1:04d}",
            "device_name": f"教学楼 {idx + 1} 号门禁摄像头",
            "device_type": "CAMERA",
            "space_id": r.spaces[idx]["id"] if len(r.spaces) > idx else 0,
            "vendor": "海康威视",
            "model": "DS-2CD3T46",
            "ip_address": f"10.20.30.{idx + 10}",
            "online_status": 1,
            "last_heartbeat": _now(),
            "install_date": date(2024, 9, 1),
            "status": "ACTIVE",
        }))

    for idx in range(4):
        w.insert("sec_visitor", {
            "visitor_name": ["刘先生", "陈女士", "赵先生", "孙女士"][idx],
            "id_card": f"120101199{idx}0{idx % 9}{idx + 1}1234",
            "phone": f"1390000{idx:04d}",
            "visit_reason": ["家长探访", "企业招聘宣讲", "校企合作洽谈", "专家来访"][idx],
            "host_user_id": r.user("academic_admin"),
            "host_org_id": r.orgs.get("ACADEMIC", 0),
            "visit_space_id": r.spaces[idx]["id"] if len(r.spaces) > idx else 0,
            "arrive_time": _now() - timedelta(days=idx),
            "leave_time": _now() - timedelta(days=idx, hours=-2) if idx % 2 else None,
            "plate_no": f"津A{idx + 1:05d}" if idx % 2 else "",
            "plate_pic_url": "",
            "id_pic_url": "",
            "status": "LEFT" if idx % 2 else "VISITING",
            "operator_id": r.user("security_admin"),
        })

    for idx in range(8):
        w.insert("sec_access_log", {
            "device_id": device_ids[idx % len(device_ids)],
            "card_no": r.cards[idx % len(r.cards)]["card_no"] if r.cards else "",
            "user_id": list(r.users.values())[idx % len(r.users)],
            "user_name": list(r.users.keys())[idx % len(r.users)],
            "space_id": r.spaces[idx]["id"] if len(r.spaces) > idx else 0,
            "access_time": _now() - timedelta(hours=idx * 2),
            "direction": "IN" if idx % 2 else "OUT",
            "access_type": "CARD",
            "access_result": "DENY" if idx == 5 else "ALLOW",
            "fail_reason": "权限不足" if idx == 5 else "",
        })

    for idx in range(3):
        w.insert("sec_hazard", {
            "hazard_type": ["FIRE", "ELECTRIC", "STRUCTURE"][idx],
            "hazard_level": ["HIGH", "MEDIUM", "LOW"][idx],
            "space_id": r.spaces[idx]["id"] if len(r.spaces) > idx else 0,
            "description": ["消防通道堆放杂物", "配电箱线路老化", "走廊照明灯具损坏"][idx],
            "discover_user_id": r.user("security_admin"),
            "discover_date": _now() - timedelta(days=idx * 3),
            "rectify_deadline": _now() + timedelta(days=7),
            "rectify_user_id": r.user("repair_tech"),
            "rectify_result": "已清理通道" if idx == 0 else "",
            "rectify_date": _now() - timedelta(days=idx * 3 - 1) if idx == 0 else None,
            "status": "RECTIFIED" if idx == 0 else "PENDING",
        })

    for idx in range(2):
        w.insert("sec_patrol", {
            "patrol_name": f"夜间巡逻 {idx + 1} 号线",
            "route_name": ["教学楼区", "宿舍与运动场"][idx],
            "patrol_user_id": r.user("security_admin"),
            "shift_type": "NIGHT",
            "start_time": _now() - timedelta(days=idx, hours=6),
            "end_time": _now() + timedelta(days=idx, hours=6),
            "check_point_count": 12,
            "checked_count": 12 - idx,
            "abnormal_count": idx,
            "status": "DONE",
        })

    w.insert("sec_emergency", {
        "emergency_name": "突发公共卫生事件应急预案",
        "emergency_type": "PUBLIC",
        "level_name": "三级",
        "plan_content": "启动应急响应机制，成立领导小组，统一调配医疗与后勤资源。",
        "duty_person": "周强",
        "duty_phone": "13800000006",
        "drill_date": _BASE_DATE + timedelta(days=30),
        "next_drill_date": _BASE_DATE + timedelta(days=395),
        "status": "ACTIVE",
    })


def _seed_research_admission(w: Writer, r: Refs) -> None:
    """科研与招生域。"""
    project_ids = []
    for idx, (code, name, ptype) in enumerate([
        ("PRJ2026001", "面向工业互联网的智能感知关键技术研究", "NATIONAL"),
        ("PRJ2026002", "天津市智慧校园协同平台研发", "PROVINCIAL"),
        ("PRJ2026003", "新工科背景下计算机类课程体系改革", "SCHOOL"),
    ]):
        project_ids.append(w.insert("res_project", {
            "project_code": code,
            "project_name": name,
            "project_type": ptype,
            "leader_id": r.user("teacher_zhang"),
            "org_id_ref": r.orgs.get("ACADEMIC", 0),
            "member_ids": ",".join(str(uid) for uid in list(r.users.values())[:4]),
            "start_date": _BASE_DATE,
            "end_date": _BASE_DATE + timedelta(days=730),
            "total_amount": 800000.0 - idx * 200000,
            "status": "RUNNING",
        }))
    for idx, project_id in enumerate(project_ids):
        w.insert("res_achievement", {
            "achievement_name": f"{['智能感知方法', '协同平台架构', '课程改革实践'][idx]}",
            "achievement_type": ["PAPER", "SOFT", "AWARD"][idx],
            "project_id": project_id,
            "first_author_id": r.user("teacher_zhang"),
            "author_ids": ",".join(str(uid) for uid in list(r.users.values())[:3]),
            "publish_date": _BASE_DATE + timedelta(days=180),
            "journal_name": ["自动化学报", "计算机工程", "高等工程教育研究"][idx],
            "level_name": ["SCI 一区", "中文核心", "校级教学成果"][idx],
            "status": "CONFIRMED",
        })
        w.insert("res_fund", {
            "project_id": project_id,
            "fund_type": "GRANT",
            "amount": 600000.0 - idx * 150000,
            "fund_date": _BASE_DATE + timedelta(days=30),
            "voucher_no": f"VCH{2026}{idx:04d}",
            "handler_id": r.user("finance_admin"),
        })
    for idx, lab in enumerate(["智能感知实验室", "智慧教室实验室", "网络安全实验室"]):
        w.insert("res_lab", {
            "lab_code": f"LAB{idx + 1:03d}",
            "lab_name": lab,
            "lab_type": "LAB",
            "space_id": r.labs[idx]["id"] if len(r.labs) > idx else 0,
            "org_id_ref": r.orgs.get("ACADEMIC", 0),
            "director_id": r.user("teacher_li"),
            "open_flag": 1,
            "equipment_count": 24 + idx * 8,
            "status": "ACTIVE",
        })
    for idx, student in enumerate(r.students[:3]):
        w.insert("res_thesis_topic", {
            "topic_name": f"{student['student_name']}的本科毕业论文选题",
            "student_id": student["id"],
            "supervisor_id": r.user("teacher_zhang"),
            "org_id_ref": r.orgs.get("ACADEMIC", 0),
            "topic_type": "UNDERGRADUATE",
            "select_date": _BASE_DATE + timedelta(days=60),
            "status": "SELECTED",
        })

    plan = _one("SELECT id FROM adm_plan WHERE customer_id=%s AND del_flag=0 LIMIT 1", (r.cid,))
    if plan:
        w.insert("adm_notice", {
            "notice_title": "天津大学 2026 年本科招生简章",
            "plan_id": plan["id"],
            "notice_content": "欢迎报考天津大学，详见附件招生简章。",
            "publish_user_id": r.user("academic_admin"),
            "publish_date": _BASE_DATE - timedelta(days=30),
            "view_count": 15230,
            "status": "PUBLISHED",
        })
    for idx, student in enumerate(r.students[:3]):
        w.insert("adm_enroll", {
            "plan_id": plan["id"] if plan else 0,
            "candidate_no": f"EN2026{idx:05d}",
            "candidate_name": student["student_name"],
            "gender": "女" if idx % 2 else "男",
            "id_card": student["student_no"],
            "phone": student["phone"],
            "source_school": "天津市第一中学",
            "score": 620 + idx * 5,
            "volunteer_no": "080901",
            "register_date": _BASE_DATE - timedelta(days=40),
            "status": "ADMITTED",
        })
        for subject, score in (("数学", 120 + idx), ("英语", 110 + idx), ("综合", 250 + idx * 5)):
            w.insert("adm_score", {
                "enroll_id": 0,
                "subject_name": subject,
                "score": score,
                "full_score": {"数学": 150, "英语": 150, "综合": 300}[subject],
            })


def _seed_hr(w: Writer, r: Refs) -> None:
    """人事域：岗位、合同、考勤、薪酬、职称、培训、绩效。"""
    position_ids = []
    for idx, (code, name, ptype) in enumerate([
        ("POS001", "教授", "TEACHING"),
        ("POS002", "副教授", "TEACHING"),
        ("POS003", "行政专员", "ADMIN"),
        ("POS004", "实验员", "TECHNICIAN"),
    ]):
        position_ids.append(w.insert("hr_position", {
            "position_code": code,
            "position_name": name,
            "org_id_ref": r.orgs.get("ACADEMIC", 0),
            "position_type": ptype,
            "headcount": 30 + idx * 10,
            "actual_count": 12 + idx * 3,
            "position_level": f"P{idx + 5}",
            "status": "ACTIVE",
        }))

    employees = _rows("SELECT id, employee_no, employee_name, employee_type FROM hr_employee "
                      "WHERE customer_id=%s AND del_flag=0 ORDER BY id", (r.cid,))
    for idx, emp in enumerate(employees):
        w.insert("hr_contract", {
            "employee_id": emp["id"],
            "contract_no": f"CT{emp['employee_no']}",
            "contract_type": "FIXED" if idx % 3 else "OPEN",
            "sign_date": date(2024 + idx % 3, 9, 1),
            "start_date": date(2024 + idx % 3, 9, 1),
            "end_date": date(2029 + idx % 3, 8, 31),
            "trial_flag": 0,
            "contract_file_id": 0,
            "status": "ACTIVE",
        })
        for day in range(1, 6):
            w.insert("hr_attendance", {
                "employee_id": emp["id"],
                "attend_date": _BASE_DATE + timedelta(days=day),
                "period_seq": 1,
                "attend_type": "PRESENT" if (idx + day) % 9 else "LATE",
                "check_source": "FACE",
                "work_hours": 8,
            })
        w.insert("hr_payroll", {
            "employee_id": emp["id"],
            "payroll_month": "2026-11",
            "base_salary": 12000 + idx * 500,
            "post_salary": 2000 + idx * 200,
            "performance_salary": 3000 + idx * 300,
            "allowance": 800,
            "deduction": 1500 + idx * 50,
            "tax": 900 + idx * 60,
            "total_amount": 15400 + idx * 890,
            "pay_date": date(2026, 12, 5),
            "status": "PAID",
        })
        w.insert("hr_title", {
            "employee_id": emp["id"],
            "title_level": "MIDDLE" if idx % 2 else "SENIOR",
            "title_name": "副教授" if idx % 2 else "讲师",
            "apply_date": date(2025, 9, 1),
            "review_status": "APPROVED" if idx % 2 else "REVIEWING",
            "reviewer_id": r.user("hr_admin"),
            "review_date": date(2025, 11, 20) if idx % 2 else None,
            "flow_instance_id": 0,
        })
        w.insert("hr_performance", {
            "employee_id": emp["id"],
            "assess_name": "2026 年第三季度绩效考核",
            "assess_type": "QUARTER",
            "assess_date": date(2026, 9, 30),
            "final_score": 89 + idx % 7,
            "level_name": "A",
            "award_name": "优秀",
            "assessor_id": r.user("hr_admin"),
            "status": "CONFIRMED",
        })

    w.insert("hr_training", {
        "training_name": "2026 年高校教师教学能力提升培训",
        "training_type": "TEACHER",
        "org_id_ref": r.orgs.get("ACADEMIC", 0),
        "start_date": _BASE_DATE + timedelta(days=40),
        "end_date": _BASE_DATE + timedelta(days=42),
        "credit_hours": 16,
        "participant_ids": ",".join(str(uid) for uid in list(r.users.values())[:6]),
        "place": "逸夫教学楼报告厅",
        "status": "PLANNED",
    })


def _seed_library_catering_traffic(w: Writer, r: Refs) -> None:
    """图书、餐饮与交通域。"""
    copy_ids = []
    for idx, book in enumerate(r.books):
        for k in range(2):
            copy_ids.append(w.insert("lib_copy", {
                "book_id": book["id"],
                "copy_no": f"{book['id']}-{k + 1:03d}",
                "barcode": f"B{book['id']:05d}{k:02d}",
                "shelf_no": f"{chr(65 + idx % 6)}-{idx + 1:02d}-{k + 1}",
                "status": "ON_SHELF",
                "acquire_date": date(2024, 9, 1),
                "price": 68.0 + idx * 10,
            }))

    reader_ids = []
    reader_biz_ids = []
    for idx, student in enumerate(r.students[:4]):
        reader_biz_ids.append(student["id"])
        reader_ids.append(w.insert("lib_reader", {
            "reader_id": student["id"],
            "card_no": f"LIB{idx:06d}",
            "reader_type": "STUDENT",
            "max_books": 10,
            "max_days": 30,
            "deposit_amount": 50,
            "borrow_count": 3 + idx,
            "overdue_count": idx % 2,
            "status": "ACTIVE",
            "issue_date": _BASE_DATE,
            "expire_date": _BASE_DATE + timedelta(days=365),
        }))

    for idx, copy_id in enumerate(copy_ids[:6]):
        reader_biz_id = reader_biz_ids[idx % len(reader_biz_ids)]
        returned = idx % 3 == 0
        w.insert("lib_lend", {
            "copy_id": copy_id,
            "reader_id": reader_biz_id,
            "lend_date": _BASE_DATE + timedelta(days=idx),
            "due_date": _BASE_DATE + timedelta(days=idx + 30),
            "return_date": _BASE_DATE + timedelta(days=idx + 12) if returned else None,
            "renew_count": idx % 2,
            "overdue_days": 0 if returned else (idx % 5),
            "fine_amount": 0 if returned else 2.0 * (idx % 5),
            "status": "RETURNED" if returned else "BORROWED",
        })
    for idx in range(4):
        w.insert("lib_seat", {
            "seat_code": f"A{idx + 1:02d}",
            "space_id": r.classrooms[0]["id"] if r.classrooms else 0,
            "floor_no": 1,
            "seat_row": idx // 2 + 1,
            "seat_col": idx % 2 + 1,
            "seat_type": "NORMAL",
            "has_power": 1,
            "has_network": 1,
            "status": "OCCUPIED" if idx % 2 else "FREE",
        })

    canteen_id = r.canteen["id"] if r.canteen else 0
    stall_ids = []
    for idx, name in enumerate(["一食堂·川味档口", "一食堂·家常档口", "二食堂·面食档口"]):
        stall_ids.append(w.insert("cat_stall", {
            "canteen_id": canteen_id,
            "stall_name": name,
            "stall_type": "OTHER",
            "merchant_id": 0,
            "operator_name": ["张师傅", "李师傅", "王师傅"][idx],
            "capacity": 40 + idx * 10,
            "status": 1,
        }))
    dish_names = ["宫保鸡丁", "红烧肉", "西红柿炒蛋", "牛肉面", "炸酱面", "麻辣香锅",
                  "清炒时蔬", "紫菜蛋花汤"]
    for idx, stall_id in enumerate(stall_ids):
        for k in range(3):
            w.insert("cat_dish", {
                "dish_name": dish_names[(idx * 3 + k) % len(dish_names)],
                "stall_id": stall_id,
                "price": 8.0 + k * 3,
                "cost": 4.5 + k * 1.5,
                "dish_type": "STAPLE" if k < 2 else "SOUP",
                "allergens": "花生" if k == 1 else "",
                "nutrition": json.dumps(
                    {"protein": 18, "carbohydrate": 45, "fat": 12}, ensure_ascii=False),
                "sales_count": 80 + idx * 20 + k * 5,
                "status": 1,
            })
    w.insert("cat_menu", {
        "canteen_id": canteen_id,
        "menu_date": _BASE_DATE + timedelta(days=1),
        "meal_type": "LUNCH",
        "stall_id": stall_ids[0] if stall_ids else 0,
        "dish_ids": ",".join(str(i) for i in range(1, 9)),
        "total_price": 15.0,
        "publish_status": "PUBLISHED",
    })
    w.insert("cat_safety", {
        "canteen_id": canteen_id,
        "stall_id": stall_ids[0] if stall_ids else 0,
        "check_date": _BASE_DATE + timedelta(days=2),
        "inspector_id": r.user("ecard_admin"),
        "check_score": 95,
        "issue_desc": "",
        "rectify_deadline": None,
        "rectify_result": "",
        "status": "CLOSED",
    })

    line_id = w.insert("traf_line", {
        "line_name": "校园 shuttle 1 号线",
        "line_code": "SHUTTLE-01",
        "line_type": "FIXED",
        "campus_id_ref": r.campus_id,
        "start_point": "北洋园校区南门",
        "end_point": "滨海校区北门",
        "stop_ids": "",
        "total_distance": 12.5,
        "status": "ACTIVE",
    })
    for idx, name in enumerate(["南门", "逸夫教学楼", "图书馆", "学生公寓", "体育馆", "滨海校区北门"]):
        w.insert("traf_stop", {
            "stop_code": f"ST{idx + 1:03d}",
            "stop_name": name,
            "longitude": 117.1 + idx * 0.02,
            "latitude": 39.1 + idx * 0.01,
            "address": name,
            "stop_type": "CUSTOM",
            "sort_no": idx + 1,
            "status": 1,
        })


def _seed_workflow(w: Writer, r: Refs) -> None:
    """流程域：审批实例、待办任务与流转日志。"""
    def_id = r.definitions.get("LEAVE", 0)
    if not def_id:
        return
    instance_ids = []
    for idx, student in enumerate(r.students[:3]):
        instance_id = w.insert("wf_instance", {
            "instance_no": f"WF{2026}{idx:06d}",
            "def_id": def_id,
            "biz_type": "LEAVE",
            "biz_id": student["id"],
            "biz_title": f"{student['student_name']}的请假申请",
            "apply_user_id": r.user("student_zhang"),
            "apply_org_id": r.orgs.get("STUDENT", 0),
            "current_node_key": "DEPT_APPROVE" if idx == 0 else "FINANCE_APPROVE",
            "form_data": f'{{"days":2,"type":"SICK"}}',
            "start_time": _now() - timedelta(days=2 + idx),
            "end_time": None,
            "duration_minutes": 0,
            "status": "RUNNING" if idx else "APPROVED",
        })
        instance_ids.append((instance_id, student))
        w.insert("wf_task", {
            "instance_id": instance_id,
            "node_key": "DEPT_APPROVE",
            "task_name": "辅导员审批",
            "assignee_id": r.user("counselor"),
            "candidate_ids": str(r.user("counselor")),
            "arrive_time": _now() - timedelta(days=2 + idx),
            "handle_time": _now() - timedelta(days=1 + idx) if idx else None,
            "action": "APPROVE" if idx else "PENDING",
            "opinion": "情况属实，同意请假。" if idx else "",
            "status": "DONE" if idx else "PENDING",
        })
        w.insert("wf_log", {
            "instance_id": instance_id,
            "node_key": "START",
            "operator_id": r.user("student_zhang"),
            "action": "SUBMIT",
            "opinion": "提交请假申请",
            "action_time": _now() - timedelta(days=2 + idx),
        })
        if idx:
            w.insert("wf_log", {
                "instance_id": instance_id,
                "node_key": "DEPT_APPROVE",
                "operator_id": r.user("counselor"),
                "action": "APPROVE",
                "opinion": "情况属实，同意请假。",
                "action_time": _now() - timedelta(days=1 + idx),
            })


def _seed_space_calendar_system(w: Writer, r: Refs) -> None:
    """空间、住宿、校历与系统运行域。"""
    for idx, space in enumerate(r.spaces[:10]):
        w.insert("spc_space_equip", {
            "space_id": space["id"],
            "equip_type": ["MULTIMEDIA", "PROJECTOR", "AIRCOND", "CAMERA"][idx % 4],
            "equip_name": ["希沃一体机", "教学投影仪", "立式空调", "半球摄像头"][idx % 4],
            "equip_code": f"EQ{idx:04d}",
            "quantity": 1 + idx % 4,
            "manufacturer": "希沃 / 松下 / 格力 / 海康",
            "install_date": date(2023, 9, 1),
            "status": 1,
        })

    for idx in range(4):
        w.insert("spc_booking", {
            "booking_no": f"BK{2026}{idx:04d}",
            "space_id": r.spaces[idx]["id"] if len(r.spaces) > idx else 0,
            "apply_user_id": r.user("teacher_zhang"),
            "activity_title": ["专业研讨课", "社团活动排练", "企业宣讲会", "学术讲座"][idx],
            "booking_type": ["CLASS", "CLUB", "RECRUIT", "LECTURE"][idx],
            "start_time": _now() + timedelta(days=idx),
            "end_time": _now() + timedelta(days=idx, hours=2),
            "head_count": 30 + idx * 10,
            "status": "APPROVED" if idx % 2 else "PENDING",
            "approve_user_id": r.user("academic_admin") if idx % 2 else 0,
            "approve_time": _now() if idx % 2 else None,
            "approve_opinion": "同意使用" if idx % 2 else "",
        })

    for idx in range(6):
        space = r.spaces[idx]
        for meter_type, unit, base in (("ELECTRIC", "KWH", 180 + idx * 15),
                                      ("WATER", "TON", 12 + idx)):
            w.insert("spc_energy_reading", {
                "space_id": space["id"],
                "meter_code": f"M-{space['id']}-{meter_type[:3]}",
                "meter_type": meter_type,
                "read_month": date(2026, 11, 1),
                "read_value": base,
                "unit": unit,
                "prev_value": base - 12,
                "usage_value": 12,
                "fee_amount": round(12 * 0.8, 2),
                "status": 1,
            })

    for idx, space in enumerate(r.classrooms[:3]):
        w.insert("spc_floor_plan", {
            "plan_name": f"{space['space_code']} 平面图",
            "building_id": 0,
            "floor_no": 1,
            "plan_url": "",
            "svg_content": "",
            "width": 1200,
            "height": 800,
            "version_no": 1,
            "status": 1,
        })

    # 校历
    holidays = [
        ("国庆节", "2026-10-01", "LEGAL", "OFF", 7),
        ("中秋节", "2026-09-25", "LEGAL", "OFF", 3),
        ("校运动会", "2026-10-16", "SCHOOL", "OFF", 2),
        ("劳动节", "2026-05-01", "LEGAL", "OFF", 5),
        ("元旦", "2027-01-01", "LEGAL", "OFF", 3),
    ]
    for name, dstr, htype, day_type, days in holidays:
        w.insert("cal_holiday", {
            "holiday_name": name,
            "holiday_date": dstr,
            "holiday_type": htype,
            "day_type": day_type,
            "days": days,
            "description": f"{name}放假安排",
        })
    for idx, (title, stype, start, end) in enumerate([
        ("秋季学期教学周", "CLASS", "2026-09-01", "2027-01-15"),
        ("迎新季", "ACTIVITY", "2026-08-20", "2026-09-10"),
        ("期末考试周", "EXAM", "2026-12-28", "2027-01-10"),
    ]):
        w.insert("cal_schedule", {
            "schedule_title": title,
            "schedule_type": stype,
            "start_time": start,
            "end_time": end,
            "space_id": 0,
            "owner_user_id": r.user("academic_admin"),
            "org_id_ref": r.orgs.get("ACADEMIC", 0),
            "remind_before": 7,
            "content": f"{title}安排",
            "status": "PUBLISHED",
        })

    # 系统运行
    for idx, (name, group, target, cron) in enumerate([
        ("每日考勤汇总", "SCHOOL", "school.tasks.attendance_daily", "0 30 22 * * ?"),
        ("一卡通对账任务", "SCHOOL", "school.tasks.ecard_reconcile", "0 0 2 * * ?"),
        ("驾驶舱指标刷新", "SCHOOL", "school.tasks.refresh_indicator", "0 0 5 * * ?"),
    ]):
        w.insert("sys_job", {
            "job_name": name,
            "job_group": group,
            "invoke_target": target,
            "cron_expression": cron,
            "misfire_policy": "DO_NOTHING",
            "concurrent_flag": 0,
            "status": 0 if idx == 2 else 1,
            "last_run_time": _now() - timedelta(days=1),
            "next_run_time": _now() + timedelta(days=1),
        })
    for idx, (code, name, prefix, fmt, length) in enumerate([
        ("CR001", "学号生成规则", "STU", "yyyyMMdd", 6),
        ("CR002", "课程编号规则", "CRS", "yyyyMM", 4),
        ("CR003", "设备资产编号规则", "AST", "yyyyMM", 4),
    ]):
        w.insert("sys_code_rule", {
            "rule_code": code,
            "rule_name": name,
            "prefix": prefix,
            "date_format": fmt,
            "seq_length": length,
            "seq_reset": "DAY",
            "current_value": 0,
            "resource_type": "SCHOOL",
            "status": 1,
        })
    for idx, (code, name, content) in enumerate([
        ("TPL001", "请假审批单模板", "请假申请单"),
        ("TPL002", "采购申请单模板", "采购申请单"),
        ("TPL003", "成绩单模板", "学生成绩单"),
    ]):
        w.insert("sys_template", {
            "template_code": code,
            "template_name": name,
            "template_type": "IMPORT",
            "resource_type": "SCHOOL",
            "file_id": 0,
            "field_mapping": json.dumps(
                {"title": content, "fields": ["a", "b"]}, ensure_ascii=False),
            "status": 1,
        })
    for idx in range(3):
        w.insert("sys_file", {
            "file_name": f"2026 学年第 {idx + 1} 次教务例会纪要.docx",
            "file_path": f"/school/upload/2026/meeting_{idx + 1}.docx",
            "file_size": 20480 + idx * 1024,
            "file_ext": "docx",
            "content_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "biz_type": "MEETING",
            "biz_id": 0,
            "checksum": f"sha256:{idx:064x}",
        })


# ---------------------------------------------------------------------------
# 归属列回填
# ---------------------------------------------------------------------------

def _backfill_ownership(customer_id: int, r: Refs) -> None:
    """回填 campus_id / org_id，让校区级与部门级数据权限真正生效。

    种子主数据写入时归属列一律为 0，导致 `SCOPE_CAMPUS` / `SCOPE_ORG`
    这类过滤条件永远命中不到任何行。本函数按表的语义补齐归属：

    - 空间主数据（楼栋/楼层/空间）→ 所属校区
    - 教学与学生数据 → 教务处 / 学生工作部
    - 资产、报修、食堂 → 后勤保障部
    - 门禁安防 → 保卫处
    - 财务、一卡通 → 财务处
    """
    campus_id = r.campus_id
    academic = r.orgs.get("ACADEMIC", 0)
    student = r.orgs.get("STUDENT", 0)
    logistics = r.orgs.get("LOGISTICS", 0)
    security = r.orgs.get("SECURITY", 0)
    finance = r.orgs.get("FINANCE", 0)
    root = r.orgs.get("ROOT", 0)

    space_tables = ("spc_building", "spc_floor", "spc_space", "spc_space_equip",
                    "spc_booking", "spc_energy_reading", "spc_floor_plan")
    academic_tables = ("edu_term", "edu_period", "edu_course", "edu_class",
                       "edu_class_course", "edu_schedule", "edu_score", "edu_score_item",
                       "edu_exam_plan", "edu_exam_room", "edu_exam_arrange", "edu_workload",
                       "edu_textbook", "edu_course_eval", "edu_lesson_visit",
                       "edu_plan", "edu_online_course", "edu_question_bank",
                       "edu_homework", "edu_homework_submit", "edu_score_rule",
                       "lib_book", "lib_copy", "lib_reader", "lib_lend", "lib_seat",
                       "res_project", "res_achievement", "res_fund", "res_lab",
                       "res_thesis_topic", "adm_plan", "adm_notice", "adm_enroll",
                       "adm_score")
    student_tables = ("stu_student", "stu_class", "stu_attendance", "stu_evaluation",
                      "stu_award", "stu_punish", "stu_leave", "stu_aid_grant",
                      "stu_moral_score", "stu_psych_record", "stu_status_change",
                      "stu_checkin", "stu_union", "club_member", "stu_guardian_relation",
                      "evt_activity", "evt_signup", "evt_checkin", "evt_award",
                      "vol_record", "wf_instance", "wf_task", "wf_log",
                      "cal_schedule", "cal_attendance_period")
    logistics_tables = ("ast_item", "ast_category", "ast_check", "ast_transaction",
                        "ast_maintain", "proc_repair_order", "proc_repair_log",
                        "proc_requirement", "proc_purchase", "proc_supplier",
                        "cat_canteen", "cat_stall", "cat_dish", "cat_menu", "cat_safety",
                        "drm_building", "drm_room", "drm_bed", "traf_line", "traf_stop")
    security_tables = ("sec_device", "sec_visitor", "sec_access_log", "sec_hazard",
                       "sec_patrol", "sec_emergency", "sec_incident")
    finance_tables = ("ecard_account", "ecard_merchant", "ecard_txn", "ecard_topup",
                      "ecard_subsidy", "ecard_reconcile", "ecard_limit",
                      "fin_fee_item", "fin_fee_bill", "fin_payment", "fin_arrears",
                      "fin_budget")
    hr_tables = ("hr_employee", "hr_position", "hr_contract", "hr_attendance",
                 "hr_payroll", "hr_title", "hr_training", "hr_performance")
    root_tables = ("sys_tenant_profile", "sys_org", "sys_campus", "sys_user_ext",
                   "sys_org_member", "sys_job", "sys_code_rule", "sys_template",
                   "sys_file", "sys_data_scope",
                   "cms_notice", "cms_board", "cms_topic", "cms_comment",
                   "cms_notice_read", "cms_notice_target", "cms_reaction", "cms_report",
                   "wf_definition", "wf_node",
                   "dwt_indicator", "dwt_warn_rule", "dwt_warn_record", "dwt_dashboard",
                   "dwt_report", "msg_channel", "msg_template", "msg_task", "msg_record",
                   "cal_holiday")

    plan = (
        (space_tables, campus_id, root),
        (academic_tables, campus_id, academic),
        (student_tables, campus_id, student),
        (logistics_tables, campus_id, logistics),
        (security_tables, campus_id, security),
        (finance_tables, campus_id, finance),
        (hr_tables, campus_id, academic),
        (root_tables, campus_id, root),
    )
    for tables, campus, org in plan:
        for table in tables:
            try:
                _exec(f"UPDATE `{table}` SET campus_id = %s, org_id = %s "
                      "WHERE customer_id = %s AND campus_id = 0",
                      (campus, org, customer_id))
            except Exception as exc:  # noqa: BLE001 - 单表失败不应中断整体回填
                print(f"    ! 归属回填跳过 {table}: {exc}")

    # 自引用表：校区行的 campus_id 指向自己，组织行的 org_id 指向自己
    _exec("UPDATE `sys_campus` SET campus_id = id, org_id = %s "
          "WHERE customer_id = %s AND campus_id = 0", (root, customer_id))
    _exec("UPDATE `sys_org` SET org_id = id, campus_id = %s "
          "WHERE customer_id = %s AND campus_id = 0", (campus_id, customer_id))

    # 教职工按用工类型归属到不同部门
    try:
        _exec("UPDATE `hr_employee` SET org_id = %s "
              "WHERE customer_id = %s AND employee_type = 'TEACHER' AND org_id = %s",
              (academic, customer_id, academic))
        _exec("UPDATE `hr_employee` SET org_id = %s "
              "WHERE customer_id = %s AND employee_type <> 'TEACHER' AND org_id = %s",
              (logistics, customer_id, academic))
    except Exception as exc:  # noqa: BLE001
        print(f"    ! 教职工归属回填跳过: {exc}")


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

def seed_demo_data() -> dict:
    """写入演示数据。返回各类统计信息。"""
    from .seed import DEMO_CUSTOMER_ID

    customer_id = DEMO_CUSTOMER_ID
    r = Refs(customer_id)
    w = Writer(customer_id)

    print("  清理旧的演示明细数据 ...", end="", flush=True)
    for table in MANAGED_TABLES:
        try:
            _exec(f"DELETE FROM `{table}` WHERE customer_id = %s", (customer_id,))
        except Exception as exc:  # noqa: BLE001
            print(f"\n    ! 清理跳过 {table}: {exc}")
    print(" 完成")

    print("  写入各功能域演示数据 ...")
    _seed_academic(w, r)
    _seed_student_affairs(w, r)
    _seed_community(w, r)
    _seed_ecard(w, r)
    _seed_finance(w, r)
    _seed_asset_repair(w, r)
    _seed_message(w, r)
    _seed_activity_club(w, r)
    _seed_databoard(w, r)
    _seed_security(w, r)
    _seed_research_admission(w, r)
    _seed_hr(w, r)
    _seed_library_catering_traffic(w, r)
    _seed_workflow(w, r)
    _seed_space_calendar_system(w, r)
    print("  写入完成")

    print("  回填数据归属（campus_id / org_id）...")
    _backfill_ownership(customer_id, r)

    filled = 0
    for table in MANAGED_TABLES:
        row = _one(f"SELECT COUNT(*) AS c FROM `{table}` WHERE customer_id = %s",
                    (customer_id,))
        if row and row["c"]:
            filled += 1
    print(f"  演示明细表已填充 {filled}/{len(MANAGED_TABLES)} 张")
    return {"managed_tables": len(MANAGED_TABLES), "filled_tables": filled}
