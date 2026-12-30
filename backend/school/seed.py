"""种子数据执行：菜单、角色、字典、演示账号与业务示例数据。

用法：
    cd backend && python3 -m school.seed

幂等：重复执行不会产生重复数据（按业务键 upsert）。
"""
from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _path in (BACKEND_DIR, os.path.join(BACKEND_DIR, "video")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from werkzeug.security import generate_password_hash  # noqa: E402

import db  # noqa: E402

from .seed_def import COMPONENT_PATHS, DICTS, MENU_TREE, ROLES  # noqa: E402

#: 演示租户（天津大学）
DEMO_CUSTOMER_ID = 36
DEMO_PASSWORD = "school123"

#: 演示账号：(username, 显示名, 角色编码, 手机号)
#: 显示名会写入平台 sys_user_profile.display_name，供各界面展示中文姓名。
DEMO_USERS = [
    ("principal", "王建国", "R001", "13801000001"),
    ("academic_admin", "李文博", "R002", "13801000002"),
    ("teacher_zhang", "张伟", "R004", "13801000003"),
    ("teacher_li", "李静", "R004", "13801000004"),
    ("head_teacher", "刘芳", "R005", "13801000005"),
    ("counselor", "陈明", "R007", "13801000006"),
    ("student_zhang", "张小雨", "R008", "13801000007"),
    ("student_li", "李浩然", "R008", "13801000008"),
    ("student_wang", "王思远", "R008", "13801000009"),
    ("student_liu", "刘思琪", "R008", "13801000010"),
    ("student_chen", "陈嘉怡", "R008", "13801000011"),
    ("parent_wang", "王先生", "R009", "13801000012"),
    ("hr_admin", "赵红", "R006", "13801000013"),
    ("asset_admin", "孙磊", "R012", "13801000014"),
    ("repair_tech", "周强", "R013", "13801000015"),
    ("security_admin", "吴刚", "R014", "13801000016"),
    ("finance_admin", "郑洁", "R015", "13801000017"),
    ("library_admin", "冯雪", "R018", "13801000018"),
    ("ecard_admin", "许涛", "R019", "13801000019"),
    ("sys_admin", "何平", "R022", "13801000020"),
]


def _now() -> datetime:
    return datetime.now()


def _rows(sql: str, args=()) -> list:
    return db.query(sql, args) or []


def _one(sql: str, args=()):
    return db.query(sql, args, one=True)


def _exec(sql: str, args=()):
    return db.execute(sql, args)


# ---------------------------------------------------------------------------
# 菜单与组件
# ---------------------------------------------------------------------------

# 菜单图标映射（menu_code → Element Plus 图标，tvue 口径 el-icon-xxx）。
# 与 schema_menu_icons.sql（B 类补丁）保持同步：改图标两处一起改。
MENU_ICONS: dict[str, str] = {
    "school-portal": "el-icon-home-filled",
    "school-academic": "el-icon-reading",
    "school-student": "el-icon-user",
    "school-research": "el-icon-search",
    "school-admission": "el-icon-document-add",
    "school-hr": "el-icon-avatar",
    "school-space": "el-icon-map-location",
    "school-asset": "el-icon-box",
    "school-cms": "el-icon-chat-dot-round",
    "school-library": "el-icon-notebook",
    "school-ecard": "el-icon-credit-card",
    "school-security": "el-icon-camera",
    "school-workflow": "el-icon-set-up",
    "school-activity": "el-icon-basketball",
    "school-finance": "el-icon-money",
    "school-databoard": "el-icon-data-line",
    "school-message": "el-icon-bell",
    "school-resource": "el-icon-files",
    "school-system": "el-icon-tools",
    "school-portal-todo": "el-icon-finished",
    "school-portal-calendar": "el-icon-calendar",
    "school-portal-messages": "el-icon-chat-dot-square",
    "school-academic-term": "el-icon-timer",
    "school-academic-course": "el-icon-collection",
    "school-academic-class": "el-icon-management",
    "school-academic-schedule": "el-icon-clock",
    "school-academic-exam": "el-icon-edit-pen",
    "school-academic-score": "el-icon-document-checked",
    "school-academic-textbook": "el-icon-notebook",
    "school-academic-workload": "el-icon-data-board",
    "school-academic-visit": "el-icon-position",
    "school-academic-eval": "el-icon-star",
    "school-academic-program": "el-icon-document",
    "school-student-profile": "el-icon-postcard",
    "school-student-class": "el-icon-user-filled",
    "school-student-status": "el-icon-refresh",
    "school-student-attendance": "el-icon-alarm-clock",
    "school-student-leave": "el-icon-document-remove",
    "school-student-award": "el-icon-medal",
    "school-student-punish": "el-icon-warning",
    "school-student-aid": "el-icon-present",
    "school-student-psych": "el-icon-magic-stick",
    "school-student-moral": "el-icon-circle-check",
    "school-student-eval": "el-icon-select",
    "school-student-guardian": "el-icon-cellphone",
    "school-student-dorm": "el-icon-house",
    "school-student-checkin": "el-icon-checked",
    "school-research-project": "el-icon-files",
    "school-research-achievement": "el-icon-trophy",
    "school-research-lab": "el-icon-cpu",
    "school-research-supervisor": "el-icon-user",
    "school-research-thesis": "el-icon-memo",
    "school-research-employment": "el-icon-opportunity",
    "school-research-recruit": "el-icon-search",
    "school-admission-plan": "el-icon-tickets",
    "school-admission-enroll": "el-icon-edit",
    "school-admission-admit": "el-icon-circle-check",
    "school-admission-checkin": "el-icon-guide",
    "school-admission-notice": "el-icon-bell",
    "school-hr-employee": "el-icon-folder",
    "school-hr-position": "el-icon-grid",
    "school-hr-contract": "el-icon-paperclip",
    "school-hr-transfer": "el-icon-switch",
    "school-hr-attendance": "el-icon-alarm-clock",
    "school-hr-payroll": "el-icon-coin",
    "school-hr-performance": "el-icon-medal",
    "school-hr-title": "el-icon-stamp",
    "school-hr-training": "el-icon-lightning",
    "school-space-building": "el-icon-office-building",
    "school-space-floor": "el-icon-menu",
    "school-space-room": "el-icon-location",
    "school-space-map": "el-icon-picture",
    "school-space-distribution": "el-icon-pie-chart",
    "school-space-booking": "el-icon-stopwatch",
    "school-space-energy": "el-icon-odometer",
    "school-asset-category": "el-icon-collection-tag",
    "school-asset-item": "el-icon-goods",
    "school-asset-transaction": "el-icon-sort",
    "school-asset-check": "el-icon-view",
    "school-asset-maintain": "el-icon-setting",
    "school-supplier": "el-icon-shop",
    "school-requirement": "el-icon-shopping-cart",
    "school-purchase": "el-icon-shopping-bag",
    "school-receipt": "el-icon-suitcase",
    "school-proc-contract": "el-icon-document-copy",
    "school-repair": "el-icon-tools",
    "school-clean": "el-icon-brush",
    "school-green": "el-icon-cherry",
    "school-canteen": "el-icon-dish",
    "school-traffic": "el-icon-van",
    "school-cms-notice": "el-icon-notification",
    "school-cms-board": "el-icon-folder-opened",
    "school-cms-topic": "el-icon-chat-line-round",
    "school-cms-comment": "el-icon-comment",
    "school-cms-report": "el-icon-circle-close",
    "school-cms-sensitive": "el-icon-lock",
    "school-cms-alumnus": "el-icon-connection",
    "school-lib-book": "el-icon-reading",
    "school-lib-copy": "el-icon-copy-document",
    "school-lib-lend": "el-icon-sort-down",
    "school-lib-reader": "el-icon-ticket",
    "school-lib-seat": "el-icon-place",
    "school-lib-purchase": "el-icon-message",
    "school-ecard-account": "el-icon-wallet",
    "school-ecard-topup": "el-icon-circle-plus",
    "school-ecard-txn": "el-icon-list",
    "school-ecard-subsidy": "el-icon-present",
    "school-ecard-limit": "el-icon-remove",
    "school-ecard-merchant": "el-icon-shop",
    "school-ecard-reconcile": "el-icon-data-analysis",
    "school-sec-device": "el-icon-monitor",
    "school-sec-access": "el-icon-open",
    "school-sec-visitor": "el-icon-headset",
    "school-sec-patrol": "el-icon-compass",
    "school-sec-hazard": "el-icon-warn-triangle-filled",
    "school-sec-emergency": "el-icon-phone",
    "school-sec-incident": "el-icon-warning-filled",
    "school-wf-instance": "el-icon-share",
    "school-wf-task": "el-icon-tickets",
    "school-wf-definition": "el-icon-operation",
    "school-evt-activity": "el-icon-basketball",
    "school-evt-signup": "el-icon-plus",
    "school-evt-award": "el-icon-trophy-base",
    "school-vol-record": "el-icon-service",
    "school-union": "el-icon-briefcase",
    "school-club": "el-icon-football",
    "school-fin-fee": "el-icon-coin",
    "school-fin-bill": "el-icon-tickets",
    "school-fin-payment": "el-icon-credit-card",
    "school-fin-arrears": "el-icon-delete",
    "school-fin-voucher": "el-icon-postcard",
    "school-fin-budget": "el-icon-histogram",
    "school-fin-reimburse": "el-icon-wallet-filled",
    "school-dwt-overview": "el-icon-data-board",
    "school-dwt-warning": "el-icon-message-box",
    "school-dwt-indicator": "el-icon-aim",
    "school-dwt-report": "el-icon-printer",
    "school-msg-template": "el-icon-document-copy",
    "school-msg-channel": "el-icon-link",
    "school-msg-task": "el-icon-promotion",
    "school-msg-record": "el-icon-memo",
    "school-res-library": "el-icon-film",
    "school-res-question": "el-icon-question-filled",
    "school-res-course": "el-icon-video-play",
    "school-res-homework": "el-icon-edit-pen",
    "school-res-wrong": "el-icon-close",
    "school-res-qa": "el-icon-chat-round",
    "school-sys-profile": "el-icon-collection",
    "school-sys-campus": "el-icon-location-information",
    "school-sys-org": "el-icon-rank",
    "school-sys-user": "el-icon-user",
    "school-sys-scope": "el-icon-unlock",
    "school-sys-code": "el-icon-magnet",
    "school-sys-job": "el-icon-watch",
    "school-sys-file": "el-icon-download",
    "school-sys-template": "el-icon-copy-document",
    "school-system-account": "el-icon-user-filled",
    "school-system-role": "el-icon-key",
}


def seed_menus() -> dict[str, int]:
    """写入菜单树与组件注册表，返回 menu_code → id 映射。"""
    # 先清理旧的 school 菜单（含角色关联）
    old = _rows("SELECT id FROM sys_menu WHERE sub_code = 'school'")
    if old:
        ids = [row["id"] for row in old]
        placeholders = ", ".join(["%s"] * len(ids))
        _exec(f"DELETE FROM sys_role_menu WHERE menu_id IN ({placeholders})", ids)
        _exec("DELETE FROM sys_menu WHERE sub_code = 'school'")
    _exec("DELETE FROM sys_menu_component WHERE sub_code = 'school'")

    code_to_id: dict[str, int] = {}
    sort_no = 10
    for (code, parent_code, title, menu_type, route_path,
         component_key, permission_code, node_sort) in MENU_TREE:
        if not title:
            continue
        parent_id = code_to_id.get(parent_code, 0)
        _exec(
            "INSERT INTO sys_menu (menu_code, parent_id, parent_code, menu_type, title, "
            "route_path, component_key, redirect_path, icon_key, permission_code, link_url, "
            "visible_flag, cache_flag, sort_no, status, sub_code, created_at, component_props, "
            "route_hidden, is_home) VALUES (%s, %s, %s, %s, %s, %s, %s, '', %s, %s, "
            "'', 1, 0, %s, 1, 'school', %s, '{}', 0, %s)",
            (code, parent_id, parent_code, menu_type, title, route_path, component_key,
             MENU_ICONS.get(code, ""), permission_code, node_sort or sort_no, _now(),
             1 if code == "school-dashboard" else 0))
        code_to_id[code] = _one("SELECT id FROM sys_menu WHERE menu_code = %s AND sub_code = 'school'",
                                (code,))["id"]
        sort_no += 10

    # 组件注册
    for index, (key, path) in enumerate(COMPONENT_PATHS.items()):
        _exec(
            "INSERT INTO sys_menu_component (sub_code, component_key, component_path, "
            "path_type, label, sort_no, status, created_at) "
            "VALUES ('school', %s, %s, 'MENU', %s, %s, 1, %s)",
            (key, path, path.split("/")[-1].replace(".vue", ""), (index + 1) * 10, _now()))
    return code_to_id


# ---------------------------------------------------------------------------
# 角色
# ---------------------------------------------------------------------------

def _match_grants(all_menus: list[dict], by_code: dict[str, dict], permissions: list[str]) -> set[int]:
    """按角色授权串匹配菜单授权集合（权限码模式 + 目录自动包含）。

    seed_roles（演示库重建）与 refresh_demo_role_grants（存量库重刷）共用，
    保证两路径授权口径零漂移。
    """
    granted: set[int] = set()
    for menu in all_menus:
        perm = menu["permission_code"] or ""
        if not perm:
            # 目录与首页：全角色可见
            if menu["menu_type"] == "DIR" or menu["menu_code"] == "school-dashboard":
                granted.add(menu["id"])
            continue
        if "*" in permissions:
            granted.add(menu["id"])
            continue
        for pattern in permissions:
            if pattern.endswith(":*"):
                if perm.startswith(pattern[:-1]):
                    granted.add(menu["id"])
                    break
            elif pattern == perm:
                granted.add(menu["id"])
                break
    # 父目录自动授权
    for menu in all_menus:
        if menu["id"] in granted and menu["parent_code"]:
            parent = by_code.get(menu["parent_code"])
            if parent:
                granted.add(parent["id"])
    return granted


def seed_roles(menu_ids: dict[str, int]) -> dict[str, int]:
    """写入 22 类角色，并按权限码匹配菜单授权。

    有迹可查铁律：平台模板角色（built_in=1，如 school-admin，归属 customer_id=1）
    不属于演示数据，禁止删除；本函数只重建客户侧演示角色（built_in=0）。
    """
    _exec("DELETE FROM sys_role WHERE sub_code = 'school' AND built_in = 0")
    role_ids: dict[str, int] = {}
    for code, name, scope, sort_no, _permissions in ROLES:
        _exec(
            "INSERT INTO sys_role (customer_id, sub_code, role_code, role_name, data_scope, "
            "sort_no, status, built_in, remark, created_at) "
            "VALUES (%s, 'school', %s, %s, %s, %s, 1, 0, %s, %s)",
            (DEMO_CUSTOMER_ID, code, name, scope, sort_no, "蓝图 22 类角色", _now()))
        role_ids[code] = _one(
            "SELECT id FROM sys_role WHERE role_code = %s AND sub_code = 'school'",
            (code,))["id"]

    # 菜单授权：权限码匹配 + 目录自动包含
    all_menus = _rows(
        "SELECT id, menu_code, parent_code, permission_code, menu_type FROM sys_menu "
        "WHERE sub_code = 'school'")
    by_code = {row["menu_code"]: row for row in all_menus}

    for code, _name, _scope, _sort, permissions in ROLES:
        role_id = role_ids[code]
        granted = _match_grants(all_menus, by_code, permissions)
        for menu_id in granted:
            _exec(
                "INSERT INTO sys_role_menu (role_id, customer_id, menu_id) VALUES (%s, %s, %s)",
                (role_id, DEMO_CUSTOMER_ID, menu_id))
    _grant_template_admin()
    return role_ids


def refresh_demo_role_grants() -> int:
    """按 seed_def ROLES 授权串重刷存量库演示角色的菜单授权（不清角色行）。

    供迁移脚本调用：写码按钮等新增种子行落库后，存量库演示角色的
    sys_role_menu 需重新匹配，否则角色拿不到新码（写收敛期触发 403）。
    只处理 built_in=0 的演示角色；customer_id 沿用角色现有归属（有迹可查铁律）。
    """
    refreshed = 0
    for code, _name, _scope, _sort, permissions in ROLES:
        roles = _rows(
            "SELECT id, customer_id FROM sys_role "
            "WHERE role_code = %s AND sub_code = 'school' AND built_in = 0 AND status = 1",
            (code,))
        if not roles:
            continue
        all_menus = _rows(
            "SELECT id, menu_code, parent_code, permission_code, menu_type FROM sys_menu "
            "WHERE sub_code = 'school'")
        by_code = {row["menu_code"]: row for row in all_menus}
        for role in roles:
            granted = _match_grants(all_menus, by_code, permissions)
            _exec("DELETE FROM sys_role_menu WHERE role_id = %s", (role["id"],))
            for menu_id in granted:
                _exec(
                    "INSERT INTO sys_role_menu (role_id, customer_id, menu_id) "
                    "VALUES (%s, %s, %s)",
                    (role["id"], role["customer_id"], menu_id))
            refreshed += 1
    return refreshed


def _grant_template_admin() -> None:
    """重灌 school-admin 模板角色授权（与 schema_school_system_admin.sql §5.2 同口径）。

    seed_menus 重建校务菜单时清空了旧 sys_role_menu 引用，模板角色
    （归属平台运营方 customer_id=1，有迹可查铁律）的授权需按客户维度重建：
    平台运营方维度 + 已订阅校务且在有效期内的客户维度。
    """
    roles = _rows(
        "SELECT id FROM sys_role WHERE role_code = 'school-admin' "
        "AND sub_code = 'school' AND customer_id = 1 AND built_in = 1")
    for role in roles:
        _exec(
            "INSERT IGNORE INTO sys_role_menu (role_id, customer_id, menu_id) "
            "SELECT %s, 1, id FROM sys_menu WHERE sub_code = 'school' AND status = 1",
            (role["id"],))
        _exec(
            "INSERT IGNORE INTO sys_role_menu (role_id, customer_id, menu_id) "
            "SELECT %s, cs.customer_id, m.id "
            "  FROM sys_customer_subsystem cs "
            "  JOIN sys_menu m ON m.sub_code = 'school' AND m.status = 1 "
            " WHERE cs.sub_code = 'school' AND cs.enabled_flag = 1 "
            "   AND (cs.expires_at IS NULL OR cs.expires_at > NOW())",
            (role["id"],))


# ---------------------------------------------------------------------------
# 字典
# ---------------------------------------------------------------------------

def seed_dicts() -> None:
    """写入业务字典（复用平台 sys_dict_type / sys_dict_item）。"""
    for dict_code, dict_name, items in DICTS:
        existing = _one("SELECT id FROM sys_dict_type WHERE dict_code = %s", (dict_code,))
        if existing:
            type_id = existing["id"]
            _exec("DELETE FROM sys_dict_item WHERE dict_type_id = %s", (type_id,))
        else:
            _exec(
                "INSERT INTO sys_dict_type (dict_code, dict_name, enabled_flag, remark, "
                "created_at, updated_at) VALUES (%s, %s, 1, '智慧校园业务字典', %s, %s)",
                (dict_code, dict_name, _now(), _now()))
            type_id = _one("SELECT id FROM sys_dict_type WHERE dict_code = %s",
                           (dict_code,))["id"]
        for index, (value, label) in enumerate(items):
            _exec(
                "INSERT INTO sys_dict_item (dict_type_id, item_value, item_label, sort_no, "
                "enabled_flag, created_at, updated_at) VALUES (%s, %s, %s, %s, 1, %s, %s)",
                (type_id, value, label, (index + 1) * 10, _now(), _now()))


# ---------------------------------------------------------------------------
# 账号
# ---------------------------------------------------------------------------

def seed_users(role_ids: dict[str, int]) -> dict[str, int]:
    """创建演示账号并绑定角色。"""
    password_hash = generate_password_hash(DEMO_PASSWORD)
    user_ids: dict[str, int] = {}
    for username, display_name, role_code, phone in DEMO_USERS:
        existing = _one("SELECT id FROM users WHERE username = %s", (username,))
        if existing:
            user_id = existing["id"]
            _exec(
                "UPDATE users SET customer_id = %s, sub_code = 'school', password_hash = %s, "
                "role = %s WHERE id = %s",
                (DEMO_CUSTOMER_ID, password_hash, role_code, user_id))
        else:
            _exec(
                "INSERT INTO users (customer_id, sub_code, is_subsystem_admin, username, "
                "password_hash, created_at, role, avatar) "
                "VALUES (%s, 'school', 0, %s, %s, %s, %s, '')",
                (DEMO_CUSTOMER_ID, username, password_hash, _now(), role_code))
            user_id = _one("SELECT id FROM users WHERE username = %s", (username,))["id"]
        user_ids[username] = user_id

        # 绑定角色
        _exec("DELETE FROM sys_user_role WHERE user_id = %s", (user_id,))
        _exec(
            "INSERT INTO sys_user_role (user_id, role_id) VALUES (%s, %s)",
            (user_id, role_ids[role_code]))

        # 写入平台用户档案：显示名是界面唯一可展示的中文姓名来源，
        # 缺失时全系统只能显示 users.id 这类原始数字。
        _exec(
            "INSERT INTO sys_user_profile (user_id, display_name, phone, email, enabled_flag, "
            "created_at, updated_at) VALUES (%s, %s, %s, %s, 1, %s, %s) "
            "ON DUPLICATE KEY UPDATE display_name = VALUES(display_name), "
            "phone = VALUES(phone), email = VALUES(email), enabled_flag = 1, "
            "updated_at = VALUES(updated_at)",
            (user_id, display_name, phone, f"{username}@tju.edu.cn", _now(), _now()))
    return user_ids


# ---------------------------------------------------------------------------
# 业务示例数据
# ---------------------------------------------------------------------------

_TABLE_COLUMNS: dict[str, set[str]] = {}


def _columns_of(table: str) -> set[str]:
    """缓存表字段集合，用于校验插入数据的列名。"""
    if table not in _TABLE_COLUMNS:
        rows = _rows(
            "SELECT COLUMN_NAME FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = %s", (table,))
        _TABLE_COLUMNS[table] = {row["COLUMN_NAME"] for row in rows}
    return _TABLE_COLUMNS[table]


def seed_business(user_ids: dict[str, int]) -> None:
    """写入空间主数据、组织架构、学期课程、示例学生等演示数据。"""
    cid = DEMO_CUSTOMER_ID
    now = _now()

    # 清理旧的演示业务数据
    for table in ("stu_student", "edu_schedule", "edu_class_course", "edu_class", "edu_course",
                  "edu_term", "edu_period", "spc_space", "spc_floor", "spc_building",
                  "sys_org", "sys_campus", "cms_notice", "cms_topic", "cms_board",
                  "sys_tenant_profile", "sys_user_ext", "sys_org_member", "drm_building",
                  "drm_room", "drm_bed", "ast_item", "ast_category", "ecard_account",
                  "proc_supplier", "wf_definition", "stu_guardian_relation", "stu_class",
                  "lib_book", "cat_canteen", "hr_employee", "adm_plan"):
        _exec(f"DELETE FROM `{table}` WHERE customer_id = %s", (cid,))

    def insert(table: str, data: dict) -> int:
        payload = dict(data)
        payload.setdefault("customer_id", cid)
        payload.setdefault("campus_id", 0)
        payload.setdefault("org_id", 0)
        payload.setdefault("create_by", 0)
        payload.setdefault("update_by", 0)
        payload.setdefault("del_flag", 0)
        payload.setdefault("create_time", now)
        payload.setdefault("update_time", now)
        payload.setdefault("remark", "")
        # 按实际表结构过滤字段，避免元数据与库表不一致时整条插入失败
        allowed = _columns_of(table)
        unknown = [k for k in payload if k not in allowed]
        if unknown:
            raise ValueError(f"{table} 不存在字段：{unknown}")
        cols = ", ".join(f"`{k}`" for k in payload)
        placeholders = ", ".join(["%s"] * len(payload))
        result = _exec(f"INSERT INTO `{table}` ({cols}) VALUES ({placeholders})",
                       list(payload.values()))
        return result["lastrowid"]

    # ---- 学校档案 ----
    insert("sys_tenant_profile", {
        "school_code": "TJU", "school_name": "天津大学", "school_type": "UNIVERSITY",
        "stage": "UNIVERSITY", "education_years": 4, "term_pattern": "SEMESTER",
        "week_start": 1, "principal_user_id": user_ids.get("principal", 0),
        "slogan": "实事求是", "status": 1,
    })

    # ---- 校区 ----
    main_campus = insert("sys_campus", {
        "campus_code": "TJU-BH", "campus_name": "北洋园校区", "campus_short_name": "北洋园",
        "campus_type": "MAIN", "address": "天津市海河教育园区", "sort_no": 1, "status": 1,
    })
    insert("sys_campus", {
        "campus_code": "TJU-BL", "campus_name": "滨海校区", "campus_short_name": "滨海",
        "campus_type": "BRANCH", "address": "天津市滨海新区", "sort_no": 2, "status": 1,
    })

    # ---- 组织架构 ----
    root_org = insert("sys_org", {
        "org_code": "ROOT", "org_name": "天津大学", "org_type": "DEPT",
        "parent_id": 0, "ancestor_path": "/", "sort_no": 1, "status": 1,
    })
    academic_org = insert("sys_org", {
        "org_code": "ACADEMIC", "org_name": "教务处", "org_type": "DEPT",
        "parent_id": root_org, "ancestor_path": f"/{root_org}/", "sort_no": 2, "status": 1,
    })
    student_org = insert("sys_org", {
        "org_code": "STUDENT", "org_name": "学生工作部", "org_type": "DEPT",
        "parent_id": root_org, "ancestor_path": f"/{root_org}/", "sort_no": 3, "status": 1,
    })
    logistics_org = insert("sys_org", {
        "org_code": "LOGISTICS", "org_name": "后勤保障部", "org_type": "DEPT",
        "parent_id": root_org, "ancestor_path": f"/{root_org}/", "sort_no": 4, "status": 1,
    })
    security_org = insert("sys_org", {
        "org_code": "SECURITY", "org_name": "保卫处", "org_type": "DEPT",
        "parent_id": root_org, "ancestor_path": f"/{root_org}/", "sort_no": 5, "status": 1,
    })
    finance_org = insert("sys_org", {
        "org_code": "FINANCE", "org_name": "财务处", "org_type": "DEPT",
        "parent_id": root_org, "ancestor_path": f"/{root_org}/", "sort_no": 6, "status": 1,
    })

    # ---- 空间主数据 ----
    buildings = [
        ("BLD-A", "逸夫教学楼", "TEACHING", 6),
        ("BLD-B", "化工楼", "LAB", 8),
        ("BLD-C", "行政楼", "OFFICE", 5),
        ("BLD-D", "图书馆", "LIBRARY", 4),
        ("BLD-E", "学生公寓1号楼", "DORM", 6),
    ]
    building_ids = []
    for code, name, btype, floors in buildings:
        building_ids.append((insert("spc_building", {
            "building_code": code, "building_name": name, "campus_id_ref": main_campus,
            "building_type": btype, "floor_count": floors, "total_area": floors * 2000,
            "build_year": 2010 + len(building_ids), "sort_no": len(building_ids) + 1,
            "status": 1,
        }), name, floors))

    space_ids = []
    for bidx, (bid, bname, floors) in enumerate(building_ids):
        for floor_no in range(1, min(floors, 3) + 1):
            floor_id = insert("spc_floor", {
                "building_id": bid, "floor_no": floor_no,
                "floor_name": f"{floor_no}层", "floor_area": 2000, "space_count": 8,
            })
            for room in range(1, 9):
                stype = "CLASSROOM" if bname.startswith("逸夫") else (
                    "LAB" if bname.startswith("化工") else (
                        "OFFICE" if bname.startswith("行政") else (
                            "LIBRARY" if bname.startswith("图书") else "DORM")))
                space_ids.append(insert("spc_space", {
                    "space_code": f"{bname[:2]}-{floor_no}{room:02d}",
                    "space_name": f"{bname[:2]}{floor_no}-{room:02d}",
                    "campus_id_ref": main_campus, "building_id": bid, "floor_id": floor_id,
                    "space_type": stype, "capacity": 60 if stype == "CLASSROOM" else 40,
                    "area": 120, "teaching_stage": "UNIVERSITY", "is_seatable": 1,
                    "is_bookable": 1, "is_reservable": 1, "has_multimedia": 1,
                    "status": 1,
                }))

    # ---- 学期与节次 ----
    term_id = insert("edu_term", {
        "term_code": "2026-2027-1", "term_name": "2026-2027 学年第一学期",
        "academic_year": "2026-2027", "term_seq": 1,
        "start_date": date(2026, 9, 1), "end_date": date(2027, 1, 15),
        "total_weeks": 18, "status": "ACTIVE", "is_current": 1,
    })
    periods = [("第1节", "08:00:00", "08:45:00"), ("第2节", "08:55:00", "09:40:00"),
               ("第3节", "10:00:00", "10:45:00"), ("第4节", "10:55:00", "11:40:00"),
               ("第5节", "14:00:00", "14:45:00"), ("第6节", "14:55:00", "15:40:00"),
               ("第7节", "16:00:00", "16:45:00")]
    for index, (name, start, end) in enumerate(periods, start=1):
        insert("edu_period", {
            "term_id": term_id, "period_seq": index, "period_name": name,
            "start_time": start, "end_time": end,
            "is_afternoon": 1 if index >= 5 else 0,
        })

    # ---- 课程与班级 ----
    course_data = [
        ("C001", "高等数学", 5.0, "教师_a"),
        ("C002", "大学英语", 4.0, "teacher_zhang"),
        ("C003", "数据结构", 4.0, "teacher_li"),
        ("C004", "大学物理", 5.0, "teacher_zhang"),
        ("C005", "中国近现代史纲要", 2.0, "teacher_li"),
        ("C006", "计算机程序设计", 3.0, "teacher_zhang"),
    ]
    course_ids = []
    for code, name, credit, teacher in course_data:
        course_ids.append(insert("edu_course", {
            "course_code": code, "course_name": name, "org_id_ref": academic_org,
            "course_type": "REQUIRED", "credit": credit, "total_hours": int(credit * 16),
            "theory_hours": int(credit * 12), "practice_hours": int(credit * 4),
            "teacher_id": user_ids.get(teacher, 0), "stage": "UNIVERSITY",
            "status": "ACTIVE",
        }))

    class_data = [
        ("CS2026-1", "计算机科学与技术 2026 级 1 班", 42),
        ("CS2026-2", "计算机科学与技术 2026 级 2 班", 40),
        ("SE2026-1", "软件工程 2026 级 1 班", 38),
    ]
    class_ids = []
    class_id_by_code: dict[str, int] = {}
    for code, name, count in class_data:
        new_id = insert("edu_class", {
            "class_code": code, "class_name": name, "org_id_ref": academic_org,
            "stage": "UNIVERSITY", "grade_name": "2026 级", "student_count": count,
            "status": "ACTIVE",
        })
        class_ids.append(new_id)
        class_id_by_code[code] = new_id

    # ---- 学生 ----
    student_names = [
        ("2026010101", "张小雨", "女", "CS2026-1"),
        ("2026010102", "李浩然", "男", "CS2026-1"),
        ("2026010103", "王思远", "男", "CS2026-2"),
        ("2026010104", "刘思琪", "女", "CS2026-2"),
        ("2026010105", "陈嘉怡", "女", "SE2026-1"),
        ("2026010106", "杨宇航", "男", "SE2026-1"),
        ("2026010107", "黄雅涵", "女", "CS2026-1"),
        ("2026010108", "赵子轩", "男", "CS2026-2"),
    ]
    student_ids = []
    for index, (sno, name, gender, class_code) in enumerate(student_names):
        class_id = class_id_by_code[class_code]
        student_ids.append(insert("stu_student", {
            "student_no": sno, "student_name": name, "gender": gender,
            "birthday": date(2008, 1 + index % 12, 1 + index % 27),
            "id_card": f"1201012008{index + 1:04d}", "student_type": "BOARDING",
            "stage": "UNIVERSITY", "org_id_ref": academic_org, "class_id": class_id,
            "enroll_date": date(2026, 9, 1), "enroll_grade": "2026 级",
            "enroll_status": "ENROLLED", "phone": f"1390000{index:04d}",
            "email": f"{sno}@tju.edu.cn", "nation": "汉族",
        }))

    for student_id, (sno, name, gender, class_code) in zip(student_ids, student_names):
        class_id = class_id_by_code[class_code]
        insert("stu_class", {
            "class_id": class_id, "student_id": student_id, "seat_no": 0,
            "join_date": date(2026, 9, 1), "is_leader": 1 if student_id == student_ids[0] else 0,
            "status": "ACTIVE",
        })

    # ---- 家长绑定 ----
    insert("stu_guardian_relation", {
        "student_id": student_ids[0], "guardian_user_id": user_ids["parent_wang"],
        "relation_type": "FATHER", "guardian_name": "王先生", "guardian_phone": "13900000001",
        "is_main": 1, "can_query_score": 1, "can_consume": 1,
    })

    # ---- 班级开课计划 ----
    class_course_ids = []
    for ci, class_id in enumerate(class_ids):
        for course_id in course_ids[:4]:
            cc_id = insert("edu_class_course", {
                "class_id": class_id, "course_id": course_id, "term_id": term_id,
                "teacher_id": user_ids.get("teacher_zhang", 0) if course_id != course_ids[2]
                else user_ids.get("teacher_li", 0),
                "weekly_hours": 2, "course_hours": 32, "credit": 4.0,
                "class_type": "REGULAR", "status": "ACTIVE",
            })
            class_course_ids.append((cc_id, class_id, course_id))

    # ---- 课表 ----
    weekday = 1
    slot = 0
    for cc_id, class_id, course_id in class_course_ids:
        period_seq = (slot % 6) + 1
        week_day = (slot % 5) + 1
        space_id = space_ids[slot % len(space_ids)]
        insert("edu_schedule", {
            "class_course_id": cc_id, "term_id": term_id, "space_id": space_id,
            "period_seq": period_seq, "weekday": week_day, "week_start": 1, "week_end": 18,
            "single_week": 0, "teacher_id": user_ids.get("teacher_zhang", 0),
            "course_id": course_id, "class_id": class_id, "status": "NORMAL",
        })
        slot += 1

    # ---- 宿舍 ----
    dorm_id = insert("drm_building", {
        "dorm_code": "DORM-1", "dorm_name": "学生公寓1号楼", "campus_id_ref": main_campus,
        "gender_type": "MIXED", "floor_count": 6, "room_count": 60, "bed_count": 240,
        "manager_user_id": user_ids.get("counselor", 0), "sort_no": 1, "status": 1,
    })
    for room_no in range(1, 7):
        room_id = insert("drm_room", {
            "dorm_id": dorm_id, "room_no": f"{room_no:03d}", "room_name": f"1-0{room_no}",
            "floor_no": 1, "capacity": 4, "bed_count": 4, "room_type": "STANDARD",
            "has_aircon": 1, "has_bathroom": 0, "status": "AVAILABLE",
        })
        for bed_no in range(1, 5):
            insert("drm_bed", {
                "room_id": room_id, "bed_no": f"{bed_no:02d}", "occupant_student_id": 0,
                "status": "FREE",
            })

    # ---- 公告栏与公告 ----
    board_id = insert("cms_board", {
        "board_code": "BOARD-NOTICE", "board_name": "校园公告栏", "parent_id": 0,
        "board_type": "CAMPUS", "sort_no": 1, "status": 1,
    })
    forum_id = insert("cms_board", {
        "board_code": "BOARD-FORUM", "board_name": "校园论坛", "parent_id": 0,
        "board_type": "CAMPUS", "sort_no": 2, "status": 1,
    })
    notices = [
        ("关于2026-2027学年第一学期开学安排的通知", "NOTICE", 1),
        ("2026年秋季运动会报名启动", "CAMPUS", 0),
        ("图书馆新学期开放时间调整说明", "NOTICE", 0),
    ]
    for index, (title, ntype, top) in enumerate(notices):
        insert("cms_notice", {
            "notice_code": f"NT{datetime.now().strftime('%Y%m%d')}{index + 1:04d}",
            "notice_title": title, "notice_content": f"{title}。具体内容请登录后查看详情。",
            "notice_type": ntype, "publish_scope": "ALL", "org_id_ref": root_org,
            "publisher_id": user_ids.get("academic_admin", 0),
            "publish_date": now, "top_flag": top, "need_read_confirm": 0,
            "status": "PUBLISHED",
        })
    topics = [
        ("这学期的选课系统什么时候开放？", "QUESTION"),
        ("分享一份食堂窗口的隐藏菜单", "SHARE"),
        ("关于期末考试周的安排讨论", "DISCUSSION"),
    ]
    for title, ttype in topics:
        insert("cms_topic", {
            "board_id": forum_id, "title": title, "content": "欢迎大家在这里交流讨论。",
            "author_id": user_ids.get("student_zhang", 0), "topic_type": ttype,
            "is_top": 0, "is_essence": 0, "reply_count": 0, "view_count": 12,
            "like_count": 3, "status": "PUBLISHED",
        })

    # ---- 资产 ----
    cat_id = insert("ast_category", {
        "category_code": "CAT-01", "category_name": "教学设备", "parent_id": 0,
        "fixed_flag": 1, "depreciation_years": 5, "sort_no": 1, "status": 1,
    })
    for index, (code, name, price) in enumerate([
        ("AST-0001", "多媒体教学一体机", 12800),
        ("AST-0002", "教师办公电脑", 6800),
        ("AST-0003", "实验室服务器", 45000),
        ("AST-0004", "空调机组", 3500),
    ]):
        insert("ast_item", {
            "asset_code": code, "asset_name": name, "category_id": cat_id,
            "org_id_ref": academic_org, "space_id": space_ids[index],
            "brand": "通用", "model": f"M{index + 1}", "price": price, "net_value": price * 0.8,
            "unit": "台", "quantity": 1, "purchase_date": date(2023, 6, 1),
            "custodian_id": user_ids.get("asset_admin", 0), "status": "IN_USE",
        })

    # ---- 一卡通 ----
    for index, username in enumerate(["student_zhang", "student_li", "teacher_zhang"]):
        insert("ecard_account", {
            "card_no": f"62{index + 10:016d}", "holder_user_id": user_ids[username],
            "holder_name": dict((u[0], u[1]) for u in
                                [("student_zhang", "张小雨"), ("student_li", "李浩然"),
                                 ("teacher_zhang", "张伟")])[username],
            "holder_type": "TEACHER" if username.startswith("teacher") else "STUDENT",
            "balance": 500 + index * 100, "credit_limit": 200, "campus_id_ref": main_campus,
            "status": "ACTIVE", "open_date": date(2026, 9, 1),
        })

    # ---- 供应商 ----
    insert("proc_supplier", {
        "supplier_code": "SUP-001", "supplier_name": "天津滨海办公设备有限公司",
        "contact_name": "钱经理", "contact_phone": "022-88880001",
        "address": "天津市滨海新区", "supplier_type": "GOODS",
        "tax_no": "91120116MA0", "status": "ACTIVE", "cooperation_count": 3,
    })

    # ---- 图书 ----
    for index, (isbn, name, author) in enumerate([
        ("9787115428028", "数据结构与算法分析", "Mark Allen Weiss"),
        ("9787302541270", "中国近现代史纲要", "中国近现代史纲要编写组"),
        ("9787111213826", "大学物理学", "赵凯华"),
    ]):
        insert("lib_book", {
            "isbn": isbn, "book_name": name, "author": author,
            "publisher": "人民邮电出版社" if index == 0 else "高等教育出版社",
            "publish_date": date(2020 + index, 5, 1), "category_code": f"T{index + 1}",
            "category_name": "计算机" if index == 0 else "基础",
            "price": 45 + index * 10, "language": "ZH", "summary": f"{name} 教材。",
        })

    # ---- 食堂 ----
    insert("cat_canteen", {
        "canteen_code": "CAN-01", "canteen_name": "第一食堂", "campus_id_ref": main_campus,
        "space_id": space_ids[0], "manager_id": user_ids.get("asset_admin", 0),
        "stall_count": 12, "seat_count": 800, "business_hours": "06:30-21:00", "status": 1,
    })

    # ---- 教职工 ----
    for index, (emp_no, name, emp_type) in enumerate([
        ("TJU00001", "张伟", "TEACHER"), ("TJU00002", "李静", "TEACHER"),
        ("TJU00003", "刘芳", "TEACHER"), ("TJU00004", "王建国", "LEADER"),
        ("TJU00005", "孙磊", "SUPPORT"), ("TJU00006", "周强", "TECHNICIAN"),
        ("TJU00007", "赵红", "ADMIN"), ("TJU00008", "冯雪", "ADMIN"),
    ]):
        insert("hr_employee", {
            "employee_no": emp_no, "employee_name": name, "gender": "男" if index % 2 == 0 else "女",
            "phone": f"1380000{index:04d}", "email": f"{emp_no}@tju.edu.cn",
            "employee_type": emp_type, "org_id_ref": academic_org if emp_type == "TEACHER" else logistics_org,
            "position_id": 0, "title": "副教授" if emp_type == "TEACHER" else "",
            "hire_date": date(2018 + index % 5, 9, 1), "work_status": "ACTIVE",
            "political_status": "中共党员", "education": "博士",
        })

    # ---- 招生计划 ----
    insert("adm_plan", {
        "plan_code": "ADM2026", "plan_name": "2026 年本科招生计划", "plan_type": "COLLEGE",
        "stage": "UNIVERSITY", "enroll_year": 2026, "org_id_ref": academic_org,
        "major_code": "080901", "major_name": "计算机科学与技术", "plan_count": 120,
        "tuition": 5400, "start_date": date(2026, 6, 1), "end_date": date(2026, 8, 31),
        "status": "PUBLISHED",
    })

    # ---- 校园用户扩展档案 ----
    ext_map = {
        "principal": (root_org, 0), "academic_admin": (academic_org, 0),
        "teacher_zhang": (academic_org, 0), "teacher_li": (academic_org, 0),
        "head_teacher": (student_org, class_ids[0]), "counselor": (student_org, class_ids[0]),
        "hr_admin": (student_org, 0), "asset_admin": (logistics_org, 0),
        "repair_tech": (logistics_org, 0), "security_admin": (security_org, 0),
        "finance_admin": (finance_org, 0), "library_admin": (academic_org, 0),
        "ecard_admin": (finance_org, 0), "sys_admin": (root_org, 0),
    }
    for username, (org_id, class_id) in ext_map.items():
        insert("sys_user_ext", {
            "user_id": user_ids.get(username, 0),
            "person_no": f"EXT{username}",
            "person_type": "TEACHER" if "teacher" in username else "STAFF",
            "stage": "UNIVERSITY", "org_id": org_id, "class_id": class_id,
            "campus_id": main_campus, "id_card_masked": 1, "status": 1,
        })
    # 学生账号与学生主数据按学号一一对应
    student_accounts = [
        ("student_zhang", 0), ("student_li", 1), ("student_wang", 2),
        ("student_liu", 3), ("student_chen", 4),
    ]
    for username, index in student_accounts:
        insert("sys_user_ext", {
            "user_id": user_ids[username], "person_no": student_names[index][0],
            "person_type": "STUDENT", "stage": "UNIVERSITY", "org_id": academic_org,
            "class_id": class_id_by_code[student_names[index][3]],
            "campus_id": main_campus, "id_card_masked": 1, "status": 1,
        })
    insert("sys_user_ext", {
        "user_id": user_ids["parent_wang"], "person_no": "PARENT001", "person_type": "PARENT",
        "stage": "UNIVERSITY", "org_id": student_org, "class_id": 0, "campus_id": main_campus,
        "id_card_masked": 1, "status": 1,
    })

    # ---- 组织成员 ----
    for username, (org_id, _class_id) in ext_map.items():
        insert("sys_org_member", {
            "org_id": org_id, "user_id": user_ids.get(username, 0),
            "member_type": "ADMIN", "member_role": "", "is_primary": 1,
            "join_date": date(2018, 9, 1), "status": 1,
        })

    # ---- 流程定义（10 类审批）----
    from .domains.workflow import DEFAULT_CHAINS
    for biz_type, chain in DEFAULT_CHAINS.items():
        def_id = insert("wf_definition", {
            "def_code": f"WF_{biz_type}", "def_name": f"{biz_type} 审批流程",
            "biz_type": biz_type, "version_no": 1, "current_flag": 1, "status": "ACTIVE",
        })
        for index, node_key in enumerate(chain.split(",")):
            insert("wf_node", {
                "def_id": def_id, "node_key": node_key,
                "node_name": {"TUTOR": "辅导员审批", "CLASS_HEAD": "班主任审批",
                              "DEPT_HEAD": "部门负责人审批", "FINANCE": "财务审核",
                              "ADMIN": "行政审核", "LEGAL": "法务审核",
                              "PURCHASE": "采购审核", "HR": "人事审核"}.get(node_key, node_key),
                "node_type": "TASK", "approver_type": "ROLE", "approver_value": node_key,
                "node_order": index + 1, "condition_expr": "",
            })


def main() -> int:
    print("=== 智慧校园种子数据 ===")
    menu_ids = seed_menus()
    print(f"菜单：{len(menu_ids)} 个")
    role_ids = seed_roles(menu_ids)
    print(f"角色：{len(role_ids)} 类")
    seed_dicts()
    print(f"字典：{len(DICTS)} 组")
    user_ids = seed_users(role_ids)
    print(f"账号：{len(user_ids)} 个")
    seed_business(user_ids)
    print("业务示例数据：已写入")

    # 各功能域明细数据 + 归属列回填（独立模块，便于单独重跑）
    from .seed_demo import seed_demo_data
    demo_stats = seed_demo_data()
    print(f"演示明细：{demo_stats['filled_tables']}/{demo_stats['managed_tables']} 张表已填充")

    # 递增权限缓存版本，让新权限立即生效
    db.execute(
        "INSERT INTO sys_config (config_key, config_value, config_group, value_type, "
        "cache_flag, remark, updated_at) VALUES ('permission_version', %s, 'system', "
        "'string', 1, '权限版本号', NOW()) ON DUPLICATE KEY UPDATE config_value = %s, "
        "updated_at = NOW()",
        (str(int(datetime.now().timestamp())), str(int(datetime.now().timestamp()))))

    print(f"\n演示账号统一密码：{DEMO_PASSWORD}")
    print("常用账号：principal（校领导）/ academic_admin（教务）/ teacher_zhang（教师）")
    print("             head_teacher（班主任）/ student_zhang（学生）/ parent_wang（家长）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
