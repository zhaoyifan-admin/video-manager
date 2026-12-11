"""前端按钮级显隐走查：脚本自动核对 + 生成人工核屏矩阵。

背景
----
期 1/期 2 收紧后，前端按钮显隐由 `/meta/resources` 的 `permissions`
字段驱动（与 `guard_write` 服务端判定同源，见 design/school-api-permission-hardening.md §7.0）。
本脚本做两件事：

1. **端到端核对授权链路**：`seed_def.ROLES` 授权串 → sys_role_menu 落库
   → `/auth/me` 下发权限 → 按钮显隐判定，任何一环断裂都会在这里暴露；
2. **硬断言走查预期**：§7.1 账号矩阵的关键预期（半套授权、通配、代理回落）
   逐条断言，等价于一次自动化「页面走查」；

并生成 `design/school-button-walkthrough-matrix.md`：
12 个走查账号 × 26 个写码页面的按钮显隐期望矩阵，人工核屏时逐格对照。

用法：cd backend && ../.venv/bin/python scripts/audit_button_visibility.py
"""
from __future__ import annotations

import os
import sys

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)
sys.path.insert(1, os.path.join(BACKEND, "video"))

from school.app import create_app  # noqa: E402
from school.core.governance import write_permission_map  # noqa: E402
from school.core.crud import permission_segments  # noqa: E402
from school.core.routing import DOMAIN_ROUTES  # noqa: E402
from school.db import query  # noqa: E402
from school import seed_def  # noqa: E402
from school.seed import DEMO_USERS  # noqa: E402

#: §7.1 账号矩阵的 12 个走查账号（username → 走查定位）
WALKTHROUGH_ACCOUNTS = [
    ("principal", "R001", "全量基线"),
    ("sys_admin", "R022", "全量基线复核"),
    ("academic_admin", "R002", "edu:* 通配验证"),
    ("teacher_zhang", "R004", "精确码半套验证"),
    ("head_teacher", "R005", "stu:* 通配验证"),
    ("counselor", "R007", "精确码半套验证"),
    ("student_zhang", "R008", "个人域 + 社区"),
    ("parent_wang", "R009", "个人域"),
    ("repair_tech", "R013", "SELF 域"),
    ("asset_admin", "R012", "proc:* 通配验证"),
    ("finance_admin", "R015", "代理回落验证"),
    ("ecard_admin", "R019", "敏感域全按钮"),
]

ISSUES: list[str] = []


def check(label: str, cond: bool, detail: str = "") -> bool:
    print(f"  [{'OK  ' if cond else 'BUG '}] {label}" + (f" | {detail}" if detail else ""))
    if not cond:
        ISSUES.append(f"{label} :: {detail}")
    return cond


# ---------------------------------------------------------------------------
# 登记码全集与授权串匹配（与 seed._match_grants 同一口径）
# ---------------------------------------------------------------------------

def load_registered_codes() -> list[str]:
    """sys_menu（school 段）已登记权限码全集——运行时唯一事实。

    与 `/auth/me` 下发、`governance._registered_codes` 判定读同一张表，
    保证「期望」与「实际」不因种子/库漂移而分叉；seed_def 与库的
    同源完整性由下方第 1.5 节单独断言。
    """
    rows = query(
        "SELECT permission_code FROM sys_menu "
        "WHERE sub_code = %s AND permission_code IS NOT NULL AND permission_code <> ''",
        ["school"],
    ) or []
    return sorted({str(r["permission_code"]) for r in rows})


def held_codes(grants: list[str], registered: list[str]) -> set[str]:
    """授权串 → 应持有的登记码集合（模式匹配口径与 _match_grants 一致）。"""
    held: set[str] = set()
    for code in registered:
        if "*" in grants:
            held.add(code)
            continue
        for pattern in grants:
            if pattern.endswith(":*"):
                if code.startswith(pattern[:-1]):
                    held.add(code)
                    break
            elif pattern == code:
                held.add(code)
                break
    return held


# ---------------------------------------------------------------------------
# 资源元数据与按钮可见性
# ---------------------------------------------------------------------------

def load_meta(client) -> dict[str, dict]:
    """(登录态 client) → 表名 → meta（含 permissions）。"""
    r = client.get("/api/meta/resources")
    assert r.status_code == 200, f"/meta/resources {r.status_code}"
    items = (r.get_json() or {}).get("data") or []
    return {it["name"]: it for it in items}


def visible_buttons(perm_map: dict | None, held: set[str]) -> dict[str, bool]:
    """资源 permissions 映射 + 持有码 → 三按钮可见性（与前端 hasPermission 同口径）。"""
    if not perm_map:
        return {"create": True, "update": True, "delete": True}
    return {
        action: (perm_map[action] in held or "*" in held)
        for action in ("create", "update", "delete")
    }


def has(client, username: str):
    """按 username 取演示账号 user_id 并构造登录态 client。"""
    rows = query("SELECT id FROM users WHERE username = %s", [username])
    assert rows, f"演示账号不存在：{username}"
    c = client
    with c.session_transaction() as s:
        s["user_id"] = rows[0]["id"]
    return c


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------

def main() -> int:
    app = create_app()
    client = app.test_client()

    grants_by_role = {code: grants for code, _, _, _, grants in seed_def.ROLES}
    role_of_user = {username: role for username, _, role, _ in DEMO_USERS}

    print("\n===== 1. 授权链路端到端：ROLES 串 → /auth/me 下发权限 =====")
    registered = load_registered_codes()
    print(f"  sys_menu（school 段）登记码：{len(registered)} 个")
    session_cache: dict[str, object] = {}
    for username, role_code, _loc in WALKTHROUGH_ACCOUNTS:
        c = app.test_client()
        row = query("SELECT id FROM users WHERE username = %s", [username])
        if not row:
            check(f"{username} 账号存在", False, "seed 未建该账号")
            continue
        with c.session_transaction() as s:
            s["user_id"] = row[0]["id"]
        me = (c.get("/api/auth/me").get_json() or {}).get("data") or {}
        perms = set(me.get("permissions") or [])
        expect = held_codes(grants_by_role[role_code], registered)
        # school 段比对：/auth/me 可能混有平台侧码，只断言 school:* 集合一致
        got_school = {p for p in perms if p == "*" or p.startswith("school:")}
        missing = expect - got_school
        extra = got_school - expect - {"*"} if "*" not in expect else set()
        ok = not missing and not extra
        check(
            f"{username}（{role_code}）权限码下发一致",
            ok,
            "" if ok else f"缺失={sorted(missing)[:3]} 多余={sorted(extra)[:3]}",
        )
        if "*" in expect:
            check(f"{username} 持全量 *", "*" in perms)
        session_cache[username] = (row[0]["id"], perms)

    print("\n===== 1.5 种子同源完整性：seed_def 登记码 ⊆ sys_menu =====")
    seed_codes = {row[6] for row in seed_def.MENU_TREE if row[6]}
    db_codes = set(registered)
    missing_in_db = seed_codes - db_codes
    check("seed_def 登记码全部落库", not missing_in_db, f"库缺={sorted(missing_in_db)[:5]}")
    db_only = db_codes - seed_codes
    # 治理域按钮码：2026-12-08 会话手工插入演示库、全仓库无脚本登记（已知漂移项，
    # 待决：补种子或清理），在此显式圈出，其余库独有码一律判 BUG。
    governance_write = {c for c in db_only if c.startswith("school:sys:") and not c.endswith(":list")}
    others = db_only - governance_write
    check("库独有码仅治理按钮漂移项", not others, f"其他={sorted(others)[:8]}")
    if governance_write:
        print(f"  [NOTE] 库独有治理按钮码 {len(governance_write)} 个（无脚本登记，待补种子或清理）")
        print(f"         {sorted(governance_write)[:6]} ...")

    print("\n===== 2. 资源元数据 permissions 与 governance 判定同源 =====")
    admin_c = app.test_client()
    admin_row = query("SELECT id FROM users WHERE username = 'sys_admin'")
    with admin_c.session_transaction() as s:
        s["user_id"] = admin_row[0]["id"]
    meta = load_meta(admin_c)
    mismatch = 0
    for table in seed_def_menu_tables():
        prefix = DOMAIN_ROUTES.get(table.domain)
        if not prefix:
            continue
        expect = write_permission_map(prefix, permission_segments(table.name))
        if meta.get(table.name, {}).get("permissions") != expect:
            mismatch += 1
            print(f"  [BUG ] {table.name}: meta={meta[table.name].get('permissions')} != governance={expect}")
    check("188 资源 permissions 同源", mismatch == 0, f"mismatches={mismatch}")

    print("\n===== 3. 走查硬断言（§7.1 账号矩阵关键预期） =====")
    held_of = {u: p for u, (_, p) in session_cache.items()}

    def buttons(username: str, table: str) -> dict[str, bool]:
        return visible_buttons(meta[table]["permissions"], held_of[username])

    def assert_buttons(label, username, table, expect_actions):
        got = {a for a, v in buttons(username, table).items() if v}
        check(label, got == set(expect_actions), f"实际可见={sorted(got)}")

    # 全量基线
    assert_buttons("principal 全按钮：成绩", "principal", "edu_score", ["create", "update", "delete"])
    assert_buttons("sys_admin 全按钮：一卡通账户", "sys_admin", "ecard_account", ["create", "update", "delete"])
    # R002 edu:* 通配
    assert_buttons("academic_admin 全按钮：课表", "academic_admin", "edu_schedule", ["create", "update", "delete"])
    assert_buttons("academic_admin 全按钮：成绩", "academic_admin", "edu_score", ["create", "update", "delete"])
    # R004 半套：score 有 create/update 无 delete；homework 全套；attendance 有 create/update 无 delete
    assert_buttons("teacher_zhang 成绩：新增/编辑可见、删除不可见", "teacher_zhang", "edu_score", ["create", "update"])
    assert_buttons("teacher_zhang 作业：全按钮", "teacher_zhang", "edu_homework", ["create", "update", "delete"])
    assert_buttons("teacher_zhang 考勤：新增/编辑可见、删除不可见", "teacher_zhang", "stu_attendance", ["create", "update"])
    assert_buttons("teacher_zhang 课表：无按钮（已登记写码、无写授权）", "teacher_zhang", "edu_schedule", [])
    # R005 stu:* 通配
    assert_buttons("head_teacher 全按钮：处分", "head_teacher", "stu_punish", ["create", "update", "delete"])
    assert_buttons("head_teacher 成绩：无按钮", "head_teacher", "edu_score", [])
    # R007 半套：attendance/leave create+update；aid create+update 无 delete
    assert_buttons("counselor 资助：新增/编辑可见、删除不可见", "counselor", "stu_aid_grant", ["create", "update"])
    assert_buttons("counselor 考勤：新增/编辑可见、删除不可见", "counselor", "stu_attendance", ["create", "update"])
    # R008 个人域 + 社区
    assert_buttons("student_zhang 社区：发帖/编辑可见、删除不可见", "student_zhang", "cms_topic", ["create", "update"])
    assert_buttons("student_zhang 请假：仅新增可见", "student_zhang", "stu_leave", ["create"])
    assert_buttons("student_zhang 成绩：无按钮", "student_zhang", "edu_score", [])
    assert_buttons("student_zhang 充值：无按钮", "student_zhang", "ecard_topup", [])
    # R009 个人域
    assert_buttons("parent_wang 请假：仅新增可见", "parent_wang", "stu_leave", ["create"])
    # R013 SELF 域
    assert_buttons("repair_tech 报修：新增/编辑可见、删除不可见", "repair_tech", "proc_repair_order", ["create", "update"])
    # R012 proc:* 通配
    for t in ("proc_purchase", "proc_requirement", "proc_supplier", "proc_repair_order"):
        assert_buttons(f"asset_admin 全按钮：{t}", "asset_admin", t, ["create", "update", "delete"])
    # R015 代理回落：fin 域未登记写码 → 持 fin:* 即可见；ecard reconcile 仅 update
    assert_buttons("finance_admin 账单（代理）：全按钮", "finance_admin", "fin_fee_bill", ["create", "update", "delete"])
    assert_buttons("finance_admin 对账：仅编辑可见", "finance_admin", "ecard_reconcile", ["update"])
    # R019 ecard:* 敏感域全按钮
    for t in ("ecard_account", "ecard_limit", "ecard_merchant", "ecard_reconcile",
              "ecard_subsidy", "ecard_topup", "ecard_txn"):
        assert_buttons(f"ecard_admin 全按钮：{t}", "ecard_admin", t, ["create", "update", "delete"])

    print("\n===== 4. 生成人工核屏矩阵 =====")
    path = generate_matrix(meta, held_of, grants_by_role)
    print(f"  已生成：{path}")

    print("\n===== 5. 读放行矩阵（E 组路由级越权自动化：26 资源 × 12 账号） =====")
    # 每个账号对其「应有列表权」的资源 GET 200；无 :list 码的资源 GET 必须 403。
    # 这是走查矩阵的读侧对照：矩阵管按钮显隐，本节管页面数据的可达性。
    read_tables = sorted(write_code_tables(meta).values())
    mismatches = 0
    for username, role_code, _loc in WALKTHROUGH_ACCOUNTS:
        if username not in held_of:
            continue
        c = app.test_client()
        with c.session_transaction() as s:
            s["user_id"] = session_cache[username][0]
        held = held_of[username]
        for table in read_tables:
            item = meta[table]
            url = f"/api{item['url']}?pageSize=1"
            r = c.get(url)
            # 期望可读 = 持该资源 :list 码或 *（与路由挂码口径一致）
            list_code = str(item["permissions"]["create"]).rsplit(":", 1)[0] + ":list"
            expect_ok = "*" in held or list_code in held
            got_ok = r.status_code == 200
            if expect_ok != got_ok:
                mismatches += 1
                print(f"  [BUG ] {username} GET {url}: HTTP {r.status_code} 期望"
                      f"{'200' if expect_ok else '403'}")
    check("读放行矩阵全量一致", mismatches == 0,
          f"{len(read_tables)} 资源 × 12 账号，mismatches={mismatches}")

    print("\n================ 汇总 ================")
    if ISSUES:
        print(f"发现 {len(ISSUES)} 个问题：")
        for item in ISSUES:
            print(f"  - {item}")
        return 1
    print("全部通过")
    return 0


def seed_def_menu_tables():
    """ALL_TABLES 里注册进 catalog 的表（与 domains/__init__ 口径一致）。"""
    from school.schema_def import ALL_TABLES

    return [t for t in ALL_TABLES if DOMAIN_ROUTES.get(t.domain)]


def write_code_tables(meta: dict) -> dict:
    """meta → 权限码基座 → 表名 的映射（显式写码登记的资源集合）。

    meta.permissions 的 create 为显式码（非 :list）的资源即 WRITE_BUTTON_SOURCES
    登记的 26 资源；同一权限码可约束主表与子表（edu_score_rule 等），分别成行。
    """
    result: dict[str, str] = {}
    for name, item in meta.items():
        p = item.get("permissions")
        if not p:
            continue
        create = str(p["create"] or "")
        if create and not create.endswith(":list"):
            result[create.rsplit(":", 1)[0]] = name
    return result


def generate_matrix(meta, held_of, grants_by_role) -> str:
    """生成 12 账号 × 26 写码页面的按钮显隐期望矩阵（人工核屏对照用）。"""
    code_to_table = write_code_tables(meta)

    lines = [
        "# 前端按钮级显隐走查矩阵（自动生成，人工核屏对照用）",
        "",
        "> 生成脚本：`backend/scripts/audit_button_visibility.py`（2026-12-10）",
        "> 依据：`seed_def.WRITE_BUTTON_SOURCES` 26 资源 × 12 走查账号。",
        "> ✅=按钮可见　·　—=按钮隐藏。人工核屏时逐格对照，与预期不符即记缺陷单。",
        "",
    ]
    for username, role_code, loc in WALKTHROUGH_ACCOUNTS:
        grants = grants_by_role[role_code]
        lines += [
            f"## {username}（{role_code} · {'/'.join(grants[:2])}{'…' if len(grants) > 2 else ''}）",
            "",
            f"走查定位：{loc}",
            "",
            "| 资源（页面） | 新增 | 编辑 | 删除 |",
            "|---|---|---|---|",
        ]
        for base_code in sorted(code_to_table):
            table = code_to_table[base_code]
            item = meta[table]
            marks = []
            for action in ("create", "update", "delete"):
                code = item["permissions"][action]
                marks.append("✅" if code in held_of[username] or "*" in held_of[username] else "—")
            # 行标题用「表名（权限码）」：同一权限码可能约束主表与子表
            # （如 edu_score 与 edu_score_rule 均命中 school:edu:score:*），
            # 表名放前避免歧义。
            lines.append(f"| {table}（{base_code}:*） | {marks[0]} | {marks[1]} | {marks[2]} |")
        lines.append("")

    out = os.path.join(BACKEND, "..", "design", "school-button-walkthrough-matrix.md")
    out = os.path.normpath(out)
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return out


if __name__ == "__main__":
    sys.exit(main())
