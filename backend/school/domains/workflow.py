"""D13 流程引擎：定义、实例、待办任务、审批流转。

设计取舍
--------
蓝图里 10 类审批（请假、报销、用章、证明、合同、采购、报修、预约、学籍异动、人事异动）
本质上都是「表单 + 固定审批链 + 条件分支」，因此用五张表自研轻量引擎，
不引入 Activiti/Flowable 的运维成本；后续如需替换，
只需保持 `wf_definition` / `wf_node` / `wf_instance` / `wf_task` / `wf_log` 的接口契约。
"""
from __future__ import annotations

from datetime import datetime

from flask import Blueprint, request

from ..auth import require_login
from ..core.governance import guard_write
from ..core.security import require_perm
from ..core.responses import fail, ok
from ..core.tenant import current_tenant, tenant_clause
from ..db import execute, query

bp = Blueprint("domain_workflow", __name__)

#: 业务类型 → 默认审批链（节点标识，逗号分隔）
DEFAULT_CHAINS = {
    "LEAVE": "TUTOR,CLASS_HEAD,DEPT_HEAD",
    "REIMBURSE": "DEPT_HEAD,FINANCE",
    "SEAL": "DEPT_HEAD,ADMIN",
    "CERTIFICATE": "DEPT_HEAD",
    "CONTRACT": "DEPT_HEAD,FINANCE,LEGAL",
    "PURCHASE": "DEPT_HEAD,FINANCE,PURCHASE",
    "REPAIR": "DEPT_HEAD",
    "BOOKING": "DEPT_HEAD",
    "STATUS_CHANGE": "CLASS_HEAD,DEPT_HEAD",
    "HR_TRANSFER": "DEPT_HEAD,HR",
}


@bp.get("/wf/todo")
@require_login  # 豁免读权限：个人待办，按 assignee_id=本人过滤
def my_todo():
    """我的待办：按处理人取未完成任务。"""
    ctx = current_tenant()
    rows = query(
        "SELECT t.id, t.task_name, t.arrive_time, t.instance_id, t.node_key, "
        "i.biz_type, i.biz_title, i.apply_user_id, i.start_time, "
        "u.username AS apply_user_name "
        "FROM wf_task t "
        "JOIN wf_instance i ON i.id = t.instance_id "
        "LEFT JOIN users u ON u.id = i.apply_user_id "
        "WHERE t.customer_id = %s AND t.assignee_id = %s AND t.status = 'PENDING' "
        "AND t.del_flag = 0 AND i.status = 'RUNNING' "
        "ORDER BY t.arrive_time DESC LIMIT 200",
        (ctx.customer_id, ctx.user_id))
    return ok(rows)


@bp.get("/wf/instances/mine")
@require_login  # 豁免读权限：本人发起的流程
def my_instances():
    """我发起的流程。"""
    ctx = current_tenant()
    where, params = tenant_clause("i")
    rows = query(
        f"SELECT i.*, d.def_name FROM wf_instance i "
        f"LEFT JOIN wf_definition d ON d.id = i.def_id "
        f"WHERE {where} AND i.apply_user_id = %s ORDER BY i.start_time DESC LIMIT 200",
        params + [ctx.user_id])
    return ok(rows)


@bp.post("/wf/instances/start")
@require_login  # 豁免写权限：个人发起流程（请假/证明/报销等全员基础功能，apply_user_id=本人）
def start_instance():
    """发起流程实例。

    按业务类型取默认审批链，生成实例 + 首节点待办。
    """
    payload = request.get_json(silent=True) or {}
    biz_type = payload.get("biz_type") or ""
    biz_id = int(payload.get("biz_id") or 0)
    biz_title = payload.get("biz_title") or ""
    form_data = payload.get("form_data") or {}

    if not biz_type:
        return fail("缺少业务类型")
    if biz_type not in DEFAULT_CHAINS:
        return fail(f"暂不支持的业务类型：{biz_type}")

    ctx = current_tenant()
    chain = DEFAULT_CHAINS[biz_type].split(",")
    definition = query(
        "SELECT * FROM wf_definition WHERE customer_id = %s AND biz_type = %s "
        "AND current_flag = 1 AND status = 'ACTIVE' AND del_flag = 0 LIMIT 1",
        (ctx.customer_id, biz_type), one=True)

    now = datetime.now()
    instance_no = f"WF{biz_type}{now.strftime('%Y%m%d%H%M%S')}{ctx.user_id}"
    data = {
        "instance_no": instance_no,
        "def_id": definition["id"] if definition else 0,
        "biz_type": biz_type,
        "biz_id": biz_id,
        "biz_title": biz_title,
        "apply_user_id": ctx.user_id,
        "apply_org_id": ctx.org_id,
        "current_node_key": chain[0],
        "form_data": _to_json(form_data),
        "start_time": now,
        "status": "RUNNING",
        "customer_id": ctx.customer_id,
        "campus_id": ctx.campus_id,
        "org_id": ctx.org_id,
        "create_by": ctx.user_id,
        "update_by": ctx.user_id,
        "del_flag": 0,
    }
    cols = ", ".join(f"`{k}`" for k in data)
    placeholders = ", ".join(["%s"] * len(data))
    result = execute(f"INSERT INTO wf_instance ({cols}) VALUES ({placeholders})",
                      list(data.values()))
    instance_id = result["lastrowid"]

    _create_task(instance_id, chain[0], biz_title, ctx)
    _log(instance_id, chain[0], ctx.user_id, "SUBMIT", "发起流程", ctx)
    return ok({"id": instance_id, "instanceNo": instance_no})


def _create_task(instance_id: int, node_key: str, biz_title: str, ctx) -> None:
    """生成下一节点待办。审批人按节点类型推导，此处先落为发起人自审兜底。"""
    task_name = {
        "TUTOR": "辅导员审批", "CLASS_HEAD": "班主任审批", "DEPT_HEAD": "部门负责人审批",
        "FINANCE": "财务审核", "ADMIN": "行政审核", "LEGAL": "法务审核",
        "PURCHASE": "采购审核", "HR": "人事审核",
    }.get(node_key, f"{node_key} 审批")
    execute(
        "INSERT INTO wf_task (instance_id, node_key, task_name, assignee_id, candidate_ids, "
        "arrive_time, action, status, customer_id, campus_id, org_id, create_by, update_by, del_flag) "
        "VALUES (%s, %s, %s, %s, '', %s, 'PENDING', 'PENDING', %s, %s, %s, %s, %s, 0)",
        (instance_id, node_key, task_name, ctx.user_id, datetime.now(),
         ctx.customer_id, ctx.campus_id, ctx.org_id, ctx.user_id, ctx.user_id))


def _log(instance_id: int, node_key: str, operator_id: int, action: str,
         opinion: str, ctx) -> None:
    execute(
        "INSERT INTO wf_log (instance_id, node_key, operator_id, action, opinion, action_time, "
        "customer_id, campus_id, org_id, create_by, update_by, del_flag) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0)",
        (instance_id, node_key, operator_id, action, opinion, datetime.now(),
         ctx.customer_id, ctx.campus_id, ctx.org_id, ctx.user_id, ctx.user_id))


@bp.post("/wf/tasks/<int:task_id>/handle")
@require_login
@guard_write("wf_task", "wf", ("task",), "PUT")
def handle_task(task_id: int):
    """审批任务：同意 / 驳回 / 转办。

    同意后推进到下一节点，链尾则结束实例；驳回直接结束实例。
    """
    payload = request.get_json(silent=True) or {}
    action = payload.get("action") or "APPROVE"
    opinion = payload.get("opinion") or ""

    ctx = current_tenant()
    task = query(
        "SELECT * FROM wf_task WHERE id = %s AND customer_id = %s AND del_flag = 0",
        (task_id, ctx.customer_id), one=True)
    if not task:
        return fail("待办任务不存在", 404)
    if task["status"] != "PENDING":
        return fail("该任务已处理")
    if int(task["assignee_id"] or 0) != ctx.user_id:
        return fail("无权处理他人的待办", 403)

    instance = query(
        "SELECT * FROM wf_instance WHERE id = %s AND customer_id = %s AND del_flag = 0",
        (task["instance_id"], ctx.customer_id), one=True)
    if not instance:
        return fail("流程实例不存在", 404)

    now = datetime.now()
    execute(
        "UPDATE wf_task SET status = 'DONE', action = %s, opinion = %s, handle_time = %s, "
        "update_by = %s WHERE id = %s",
        (action, opinion, now, ctx.user_id, task_id))

    if action == "REJECT":
        execute(
            "UPDATE wf_instance SET status = 'REJECTED', end_time = %s, "
            "duration_minutes = TIMESTAMPDIFF(MINUTE, start_time, %s), update_by = %s WHERE id = %s",
            (now, now, ctx.user_id, instance["id"]))
        _log(instance["id"], task["node_key"], ctx.user_id, "REJECT", opinion, ctx)
        return ok({"id": task_id, "instanceStatus": "REJECTED"})

    chain = DEFAULT_CHAINS.get(instance["biz_type"], "").split(",")
    try:
        position = chain.index(task["node_key"])
    except ValueError:
        position = len(chain) - 1
    next_node = chain[position + 1] if position + 1 < len(chain) else ""

    if next_node:
        execute(
            "UPDATE wf_instance SET current_node_key = %s, update_by = %s WHERE id = %s",
            (next_node, ctx.user_id, instance["id"]))
        _create_task(instance["id"], next_node, instance["biz_title"], ctx)
        _log(instance["id"], task["node_key"], ctx.user_id, "APPROVE", opinion, ctx)
        return ok({"id": task_id, "instanceStatus": "RUNNING", "nextNode": next_node})

    execute(
        "UPDATE wf_instance SET status = 'APPROVED', end_time = %s, "
        "duration_minutes = TIMESTAMPDIFF(MINUTE, start_time, %s), update_by = %s WHERE id = %s",
        (now, now, ctx.user_id, instance["id"]))
    _log(instance["id"], task["node_key"], ctx.user_id, "APPROVE", opinion, ctx)
    return ok({"id": task_id, "instanceStatus": "APPROVED"})


@bp.get("/wf/instances/<int:instance_id>/detail")
@require_login
@require_perm("school:wf:instance:list")
def instance_detail(instance_id: int):
    """流程实例详情：含任务轨迹与操作日志。"""
    ctx = current_tenant()
    instance = query(
        "SELECT * FROM wf_instance WHERE id = %s AND customer_id = %s AND del_flag = 0",
        (instance_id, ctx.customer_id), one=True)
    if not instance:
        return fail("流程实例不存在", 404)
    tasks = query(
        "SELECT * FROM wf_task WHERE instance_id = %s AND del_flag = 0 ORDER BY id",
        (instance_id,))
    logs = query(
        "SELECT l.*, u.username FROM wf_log l LEFT JOIN users u ON u.id = l.operator_id "
        "WHERE l.instance_id = %s AND l.del_flag = 0 ORDER BY l.id", (instance_id,))
    return ok({"instance": instance, "tasks": tasks, "logs": logs})


@bp.get("/wf/statistics")
@require_login
@require_perm("school:wf:instance:list")
def statistics():
    """流程统计：按状态与业务类型汇总。"""
    ctx = current_tenant()
    by_status = query(
        "SELECT status, COUNT(*) AS cnt FROM wf_instance "
        "WHERE customer_id = %s AND del_flag = 0 GROUP BY status", (ctx.customer_id,))
    by_type = query(
        "SELECT biz_type, COUNT(*) AS cnt FROM wf_instance "
        "WHERE customer_id = %s AND del_flag = 0 GROUP BY biz_type", (ctx.customer_id,))
    avg = query(
        "SELECT AVG(duration_minutes) AS avg_minutes FROM wf_instance "
        "WHERE customer_id = %s AND del_flag = 0 AND status IN ('APPROVED','REJECTED')",
        (ctx.customer_id,), one=True)
    return ok({
        "byStatus": by_status,
        "byType": by_type,
        "avgMinutes": round(float(avg["avg_minutes"] or 0), 1) if avg else 0,
    })


def _to_json(value) -> str:
    import json
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)
