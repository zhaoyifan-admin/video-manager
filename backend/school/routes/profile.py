"""学校档案与功能开关：大学/中学差异由配置驱动，不写死代码分支。"""
from flask import Blueprint, g, request

from ..auth import require_login
from ..common import current_customer_id, fetchone, fetchall, fields, require_perm, serialize_row, transaction
from ..responses import fail, ok

bp = Blueprint("school_profile", __name__, url_prefix="/api")

# 学校类型 → 默认功能开关（创建档案/切换类型时写入，已存在的开关保留管理员改动）
FEATURE_DEFAULTS = {
    "university": {
        "org.college": True, "org.major": True, "org.grade": True, "org.class": True,
        "schedule.by_person": True, "schedule.by_class": False, "notice.read_receipt": True,
    },
    "middle": {
        "org.college": False, "org.major": False, "org.grade": True, "org.class": True,
        "schedule.by_person": False, "schedule.by_class": True, "notice.read_receipt": True,
    },
    "primary": {
        "org.college": False, "org.major": False, "org.grade": True, "org.class": True,
        "schedule.by_person": False, "schedule.by_class": True, "notice.read_receipt": True,
    },
    "vocational": {
        "org.college": True, "org.major": True, "org.grade": False, "org.class": True,
        "schedule.by_person": False, "schedule.by_class": True, "notice.read_receipt": True,
    },
}

VALID_TYPES = set(FEATURE_DEFAULTS)
PROFILE_FIELDS = (
    "school_code", "school_name", "school_type", "education_system", "term_type",
    "week_start", "principal_user_id", "status", "remark",
)


def _profile(cid):
    return fetchone("SELECT * FROM school_profile WHERE customer_id = %s", (cid,))


def _default_profile(cid):
    customer = fetchone("SELECT customer_name, customer_code FROM sys_customer WHERE id = %s", (cid,)) or {}
    name = customer.get("customer_name") or f"学校 {cid}"
    return {"customer_id": cid, "school_code": f"SCHOOL-{cid}-{customer.get('customer_code') or cid}"[:64], "school_name": name,
            "school_type": "middle", "education_system": 3, "term_type": "semester",
            "week_start": 1, "principal_user_id": 0, "status": 1, "remark": ""}


def _ensure_profile(cid):
    """平台方首次进入学校时自动建立默认档案，避免页面空白。"""
    row = _profile(cid)
    if row:
        return row
    values = _default_profile(cid)
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT IGNORE INTO school_profile "
                "(customer_id, school_code, school_name, school_type, education_system, "
                "term_type, week_start, principal_user_id, status, remark) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                tuple(values[key] for key in (
                    "customer_id", "school_code", "school_name", "school_type",
                    "education_system", "term_type", "week_start", "principal_user_id",
                    "status", "remark")),
            )
    return _profile(cid)


def _seed_features(conn, cid, school_type):
    defaults = FEATURE_DEFAULTS.get(school_type, FEATURE_DEFAULTS["middle"])
    with conn.cursor() as cur:
        for key, enabled in defaults.items():
            cur.execute(
                "INSERT IGNORE INTO school_feature (customer_id, feature_key, enabled_flag) VALUES (%s,%s,%s)",
                (cid, key, int(enabled)),
            )


def _payload():
    data = fields(request.get_json(silent=True) or {}, PROFILE_FIELDS)
    # 前端功能开关以 features 对象提交；未提交时保持原值。
    features = (request.get_json(silent=True) or {}).get("features")
    return data, features


@bp.get("/profile")
@require_login
@require_perm("school:profile:list")
def get_profile():
    cid = current_customer_id()
    row = _ensure_profile(cid)
    features = {
        item["feature_key"]: bool(item["enabled_flag"])
        for item in fetchall("SELECT feature_key, enabled_flag FROM school_feature WHERE customer_id = %s", (cid,))
    }
    result = serialize_row(row)
    result["features"] = features
    return ok(result)


@bp.put("/profile")
@require_login
@require_perm("school:profile:update")
def update_profile():
    cid = current_customer_id()
    row = _ensure_profile(cid)
    data, features = _payload()
    school_type = data.get("school_type") or row["school_type"]
    if school_type not in VALID_TYPES:
        return fail("不支持的学校类型")
    data["school_type"] = school_type
    if "education_system" in data:
        try:
            data["education_system"] = max(1, min(10, int(data["education_system"])))
        except (TypeError, ValueError):
            return fail("学制必须是数字")
    if "week_start" in data:
        try:
            data["week_start"] = max(1, min(7, int(data["week_start"])))
        except (TypeError, ValueError):
            return fail("周起始日必须在 1~7 之间")
    updates = [key for key in PROFILE_FIELDS if key in data]
    with transaction() as conn:
        with conn.cursor() as cur:
            if updates:
                cur.execute(
                    "UPDATE school_profile SET " + ", ".join(f"{key}=%s" for key in updates) + " WHERE customer_id=%s",
                    [data[key] for key in updates] + [cid],
                )
            _seed_features(conn, cid, school_type)
            for key, enabled in (features or {}).items():
                if not isinstance(key, str) or not key.replace(".", "").replace("_", "").isalnum():
                    continue
                cur.execute(
                    "INSERT INTO school_feature (customer_id, feature_key, enabled_flag) VALUES (%s,%s,%s) "
                    "ON DUPLICATE KEY UPDATE enabled_flag = VALUES(enabled_flag)",
                    (cid, key[:64], int(bool(enabled))),
                )
    result = serialize_row(_profile(cid))
    result["features"] = {
        item["feature_key"]: bool(item["enabled_flag"])
        for item in fetchall("SELECT feature_key, enabled_flag FROM school_feature WHERE customer_id = %s", (cid,))
    }
    return ok(result)
