"""D00 元数据域：向前端暴露资源目录、字段元数据与业务字典。

为什么需要这一层
----------------
前端 137 个功能页面共享同一套「列表 + 搜索 + 表单」的交互，
若每个页面各自硬编码字段，字段一改就要动 137 个文件，且必然漂移。
本模块把 `schema_def` 的表元数据一次性下发给前端，由前端按元数据驱动渲染：

- `GET /meta/resources` —— 资源目录：每个资源的 URL、标题与字段清单
- `GET /meta/dicts` —— 业务字典：下拉选项的 value/label 对照表

外键推断
--------
字段元数据里的 `ref` 表示该列是一个指向其它资源的外键（如 `class_id` → `edu_class`）。
推断规则是约定式的：列名去掉 `_id` 后与表名后缀匹配，同域优先、唯一命中才采用，
避免把 `room_id` 这类跨域歧义字段强行绑定到错误的表上。推断失败的字段保持 null，
前端退化为数字输入，不影响数据的正确性。
"""
from __future__ import annotations

from flask import Blueprint

from ..auth import require_login
from ..core.crud import permission_segments
from ..core.governance import write_permission_map
from ..core.responses import ok
from ..core.routing import DOMAIN_ROUTES, _segment
from ..core.tenant import current_tenant
from ..db import query
from ..schema_def import ALL_TABLES

bp = Blueprint("domain_meta", __name__)

#: 字段名 → 目标表名 的强制映射（约定式推断失效时使用）
_FORCED_REFS = {
    "campus_id": "sys_campus",
    "org_id": "sys_org",
    "term_id": "edu_term",
    "course_id": "edu_course",
    "class_id": "edu_class",
    "class_course_id": "edu_class_course",
    "schedule_id": "edu_schedule",
    "plan_id": "edu_plan",
    "exam_plan_id": "edu_exam_plan",
    "exam_room_id": "edu_exam_room",
    "score_item_id": "edu_score_item",
    "textbook_id": "edu_textbook",
    "student_id": "stu_student",
    "guardian_id": "stu_guardian_relation",
    "attendance_id": "stu_attendance",
    "leave_id": "stu_leave",
    "award_id": "stu_award",
    "punish_id": "stu_punish",
    "aid_grant_id": "stu_aid_grant",
    "psych_record_id": "stu_psych_record",
    "moral_score_id": "stu_moral_score",
    "evaluation_id": "stu_evaluation",
    "checkin_id": "stu_checkin",
    "building_id": "spc_building",
    "floor_id": "spc_floor",
    "space_id": "spc_space",
    "equip_id": "spc_space_equip",
    "floor_plan_id": "spc_floor_plan",
    "project_id": "res_project",
    "fund_id": "res_fund",
    "achievement_id": "res_achievement",
    "lab_id": "res_lab",
    "supervisor_id": "res_supervisor",
    "thesis_topic_id": "res_thesis_topic",
    "recruit_id": "emp_recruit",
    "agreement_id": "emp_agreement",
    "employ_id": "emp_employment",
    "admission_plan_id": "adm_plan",
    "enroll_id": "adm_enroll",
    "admit_id": "adm_admit",
    "employee_id": "hr_employee",
    "position_id": "hr_position",
    "contract_id": "hr_contract",
    "transfer_id": "hr_transfer",
    "payroll_id": "hr_payroll",
    "performance_id": "hr_performance",
    "title_id": "hr_title",
    "training_id": "hr_training",
    "category_id": "ast_category",
    "item_id": "ast_item",
    "transaction_id": "ast_transaction",
    "check_id": "ast_check",
    "maintain_id": "ast_maintain",
    "supplier_id": "proc_supplier",
    "requirement_id": "proc_requirement",
    "purchase_id": "proc_purchase",
    "receipt_id": "proc_receipt",
    "repair_order_id": "proc_repair_order",
    "repair_plan_id": "proc_repair_plan",
    "canteen_id": "cat_canteen",
    "stall_id": "cat_stall",
    "dish_id": "cat_dish",
    "menu_id": "cat_menu",
    "line_id": "traf_line",
    "stop_id": "traf_stop",
    "vehicle_id": "traf_vehicle",
    "trip_id": "traf_trip",
    "fee_item_id": "fin_fee_item",
    "bill_id": "fin_fee_bill",
    "payment_id": "fin_payment",
    "arrears_id": "fin_arrears",
    "voucher_id": "fin_voucher",
    "budget_id": "fin_budget",
    "reimburse_id": "fin_reimburse",
    "notice_id": "cms_notice",
    "board_id": "cms_board",
    "topic_id": "cms_topic",
    "comment_id": "cms_comment",
    "report_id": "cms_report",
    "alumnus_id": "cms_alumnus",
    "book_id": "lib_book",
    "copy_id": "lib_copy",
    "lend_id": "lib_lend",
    "reserve_id": "lib_reserve",
    "seat_id": "lib_seat",
    "reader_id": "lib_reader",
    "account_id": "ecard_account",
    "topup_id": "ecard_topup",
    "txn_id": "ecard_txn",
    "subsidy_id": "ecard_subsidy",
    "merchant_id": "ecard_merchant",
    "reconcile_id": "ecard_reconcile",
    "device_id": "sec_device",
    "visitor_id": "sec_visitor",
    "patrol_id": "sec_patrol",
    "hazard_id": "sec_hazard",
    "emergency_id": "sec_emergency",
    "incident_id": "sec_incident",
    "definition_id": "wf_definition",
    "instance_id": "wf_instance",
    "task_id": "wf_task",
    "activity_id": "evt_activity",
    "signup_id": "evt_signup",
    "award_record_id": "evt_award",
    "club_id": "club_info",
    "indicator_id": "dwt_indicator",
    "report_config_id": "dwt_report",
    "warn_rule_id": "dwt_warn_rule",
    "warn_record_id": "dwt_warn_record",
    "dashboard_id": "dwt_dashboard",
    "template_id": "msg_template",
    "channel_id": "msg_channel",
    "msg_task_id": "msg_task",
    "holiday_id": "cal_holiday",
    "attendance_period_id": "cal_attendance_period",
    "union_id": "stu_union",
    "vol_record_id": "vol_record",
    "resource_id": "edu_resource",
    "question_bank_id": "edu_question_bank",
    "online_course_id": "edu_online_course",
    "homework_id": "edu_homework",
}

#: 这些列指向平台用户表，前端不做下拉（平台用户接口与校园字典不同源）
_USER_COLUMNS = {"user_id", "create_by", "update_by", "leader_user_id", "manager_user_id"}


def _resource_url(table) -> str:
    """资源的后端访问路径。

    返回相对子系统 base 的路径（如 `/edu/terms`），前端 axios 的 baseURL
    已是 `/school/api`，此处若再带 `/api` 前缀会拼成重复路径。
    """
    prefix = DOMAIN_ROUTES.get(table.domain, table.prefix)
    return f"/{prefix}/{_segment(table.name)}"


def _ref_of(table, column_name: str) -> str | None:
    """推断列指向的资源表名，推断失败返回 None。"""
    if column_name in _USER_COLUMNS:
        return None
    if column_name in _FORCED_REFS:
        return _FORCED_REFS[column_name]
    if not column_name.endswith("_id"):
        return None
    base = column_name[:-3]
    # 约定式：表名 = <前缀>_<base>，同域优先
    same_domain = [t.name for t in ALL_TABLES
                   if t.domain == table.domain and t.name.endswith(f"_{base}")]
    if len(same_domain) == 1:
        return same_domain[0]
    candidates = [t.name for t in ALL_TABLES if t.name.endswith(f"_{base}")]
    if len(candidates) == 1:
        return candidates[0]
    return None


def _widget_of(column) -> str:
    """由列定义推导前端控件类型（与 CRUD 引擎保持一致）。"""
    upper = column.sql_type.upper()
    if column.options:
        # 注释里带枚举说明的列用下拉，选项直接来自元数据
        return "select"
    if "DATETIME" in upper or "TIMESTAMP" in upper:
        return "datetime"
    if upper.startswith("DATE"):
        return "date"
    if upper.startswith("TIME"):
        return "time"
    if "TINYINT(1)" in upper:
        return "switch"
    if "INT" in upper or "DECIMAL" in upper or "FLOAT" in upper or "DOUBLE" in upper:
        return "number"
    if "TEXT" in upper:
        return "textarea"
    if "JSON" in upper:
        return "json"
    return "input"


@bp.get("/meta/resources")
@require_login  # 豁免读权限：catalog 元数据，页面渲染依赖
def resources():
    """资源目录：全部业务资源的 URL、标题、字段元数据与写按钮权限码映射。

    `permissions` 与通用 CRUD 的 `guard_write` 判定同源
    （`governance.write_permission_map`，共用 sys_menu 登记事实）：
    - ``None``：资源未登记功能权限码，前端按钮不做显隐限制；
    - 各动作为显式写码：前端按用户持有码逐按钮判定；
    - 各动作为 `:list` 码：代理写能力，持页面权限即显示按钮。
    """
    items = []
    for table in ALL_TABLES:
        fields = []
        for col in table.business_columns:
            fields.append({
                "name": col.name,
                "label": col.label or col.comment or col.name,
                "type": _widget_of(col),
                "required": col.required,
                "default": col.default,
                "advanced": col.advanced,
                "dictCode": col.dict_code,
                "ref": _ref_of(table, col.name),
                "options": [{"value": v, "label": lb} for v, lb in col.options],
            })
        # 前缀口径与 catalog 注册（domains/__init__.py）完全一致：
        # 未在 DOMAIN_ROUTES 的域 catalog 不注册，permissions 给 None。
        prefix = DOMAIN_ROUTES.get(table.domain)
        items.append({
            "name": table.name,
            "label": table.label,
            "domain": table.domain,
            "url": _resource_url(table),
            "defaultSort": table.default_sort,
            "fields": fields,
            "permissions": (
                write_permission_map(prefix, permission_segments(table.name))
                if prefix else None
            ),
        })
    return ok(items)


@bp.get("/meta/dicts")
@require_login  # 豁免读权限：字典元数据，页面渲染依赖
def dicts():
    """业务字典：校园子系统自建的字典组（value / label 对照）。"""
    ctx = current_tenant()
    # 注意两点：
    # 1. 平台字典表用 enabled_flag 而非 status 标记启用状态；
    # 2. SQL 字面量里不能出现裸 `%`，PyMySQL 会把它当占位符处理，
    #    因此用 LEFT 判前缀替代 LIKE 'school_%'。
    rows = query(
        "SELECT t.dict_code AS code, t.dict_name AS name, i.item_value AS value, "
        "i.item_label AS label, i.sort_no AS sortNo "
        "FROM sys_dict_type t JOIN sys_dict_item i ON i.dict_type_id = t.id "
        "WHERE LEFT(t.dict_code, 6) = 'school' AND t.enabled_flag = 1 "
        "AND i.enabled_flag = 1 "
        "ORDER BY t.dict_code, i.sort_no"
    )
    groups: dict[str, dict] = {}
    for row in rows:
        code = row["code"]
        group = groups.setdefault(code, {"code": code, "name": row["name"], "items": []})
        group["items"].append({"value": row["value"], "label": row["label"], "sortNo": row["sortNo"]})
    _ = ctx
    return ok(list(groups.values()))
