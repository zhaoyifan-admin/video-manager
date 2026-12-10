"""元数据驱动的通用 CRUD 蓝图工厂。

为什么要做这一层
----------------
188 张表若逐表手写 list / detail / create / update / delete 五套接口，
代码量约 9000 行且极易出现"表已建但接口漏字段"的漂移。
本模块以 `schema_def` 的表元数据为唯一事实源，自动生成标准 CRUD，
业务特殊逻辑（排课冲突检测、流程推进等）在域模块里以独立路由覆盖。

安全约束
--------
- 所有查询自动追加 `customer_id` 与 `del_flag = 0` 条件（租户隔离）
- 所有写入自动填充 `customer_id` / `campus_id` / `org_id` / `create_by` / `update_by`
- 删除为逻辑删除（`del_flag = 1`），保留审计追溯能力
- 字段白名单：只接受元数据中声明的列，多余字段直接丢弃
"""
from __future__ import annotations

from typing import Any, Callable

from flask import Blueprint, request

from ..auth import require_login
from ..core.meta import Column, Table
from ..core.responses import fail, page, ok
from ..core.datascope import catalog_entity_clauses
from ..core.tenant import current_tenant, scope_clause, tenant_clause
from ..db import execute, query
from .routing import _segment as _segment_of


def permission_segments(table_name: str) -> list[str]:
    """表名 → 权限码资源段的**候选列表**。

    平台 `sys_menu.permission_code` 的资源段登记口径并不完全统一，
    同一张表在不同菜单下可能出现不同写法，常见几种：

    - `sys_code_rule`  → `code`（取首段）
    - `sys_data_scope` → `scope`（取末段）
    - `sys_user_ext`   → `user`（取首段）
    - `edu_homework`   → `homework`（去域前缀后全段）

    因此这里给出多个候选，由权限校验层逐个尝试；全部候选都未登记时，
    该资源视为「未受功能权限约束」，不做收口（详见 governance 模块说明）。

    公开导出：`meta.py` 下发按钮权限码映射时复用同一推导，
    保证前端显隐与服务端判定使用同一口径。
    """
    parts = [part for part in str(table_name or "").split("_") if part]
    if len(parts) <= 1:
        return [str(table_name or "")]
    tail = parts[1:]
    candidates = [
        "_".join(tail),                 # edu_homework → homework
        tail[0],                        # sys_code_rule → code
        tail[-1],                       # sys_data_scope → scope
    ]
    # 去重且保持顺序
    seen: list[str] = []
    for item in candidates:
        if item and item not in seen:
            seen.append(item)
    return seen

#: 写操作时由服务端自动填充的列
SERVER_FIELDS = (
    "customer_id", "campus_id", "org_id", "create_by", "create_time",
    "update_by", "update_time", "del_flag",
)

#: 客户端永远不能直接写入的列
FORBIDDEN_FIELDS = frozenset({"id", "del_flag", "create_by", "create_time"})


class Resource:
    """一张表对应的 CRUD 处理器。"""

    def __init__(self, table: Table, prefix: str = ""):
        self.table = table
        self.name = table.name
        self.label = table.label
        self.domain = table.domain
        self._columns = {c.name: c for c in table.columns}
        self._business = [c for c in table.business_columns]
        #: 路由前缀（sys / edu / fin …）与权限码资源段候选列表，
        #: 用于推导功能权限码 `school:<prefix>:<segment>:<action>`。
        #: 资源段口径与平台 `sys_menu.permission_code` 保持一致。
        self.prefix = prefix
        self.segments = permission_segments(table.name)

    def _read_guard(self) -> str | None:
        """读权限守卫（期 1 读收敛在 catalog 侧的补全）。

        list/detail 挂码：资源已登记页面级码时要求持码，未登记子表放行
        （与写侧「未登记不收口」口径一致）。options 子路由豁免——外键下拉
        候选是页面渲染依赖，与 meta.py 的豁免同理由。
        """
        from .governance import check_read_permission

        return check_read_permission(self.prefix, self.segments)

    def _guard(self, method: str) -> str | None:
        """写权限守卫：功能权限 + 治理特权 + 不可做清单三段判定。

        返回 ``None`` 表示放行；返回字符串表示拒绝原因。
        判定码统一写审计上下文（期 3b）：拒绝留痕同样要记录「缺什么码」。
        """
        from .governance import check_write_permission, effective_write_code

        code = effective_write_code(self.name, self.prefix, self.segments, method)
        if code:
            from flask import g

            g.audit_permission_code = code
        return check_write_permission(self.name, self.prefix, self.segments, method)

    # ---------------- 字段处理 ----------------

    def _clean_payload(self, payload: dict, *, creating: bool) -> dict:
        """按元数据白名单过滤入参，并填充服务端字段。"""
        data: dict[str, Any] = {}
        for key, value in (payload or {}).items():
            if key in FORBIDDEN_FIELDS or key not in self._columns:
                continue
            data[key] = value

        ctx = current_tenant()
        if creating:
            data["customer_id"] = ctx.customer_id
            data["create_by"] = ctx.user_id
            data["update_by"] = ctx.user_id
            data.setdefault("del_flag", 0)
            if "campus_id" in self._columns and not data.get("campus_id"):
                data["campus_id"] = ctx.campus_id
            if "org_id" in self._columns and not data.get("org_id"):
                data["org_id"] = ctx.org_id
        else:
            data["update_by"] = ctx.user_id
        return data

    def _build_where(self, args: dict) -> tuple[str, list]:
        """构造查询 WHERE 条件：租户隔离 + 数据权限 + 业务过滤。"""
        where = ["1 = 1"]
        params: list = []

        tenant_sql, tenant_params = tenant_clause()
        where.append(f"AND {tenant_sql.strip()}")
        params.extend(tenant_params)

        scope_sql, scope_params = scope_clause(self._columns)
        if scope_sql:
            where.append(f"AND {scope_sql.strip()}")
            params.extend(scope_params)

        # 实体锚点数据范围（期 3a）：hr/finance 两域表的 employee_id/student_id
        # 锚点与 org_id_ref 直锚，scope_clause 覆盖不到的行级缺口由 datascope 补齐。
        for entity_sql, entity_params in catalog_entity_clauses(self.table.domain, self._columns):
            where.append(f"AND {entity_sql.strip()}")
            params.extend(entity_params)

        # 通用业务过滤：xxxList 逗号分隔多值，xxx 单值
        for key, value in (args or {}).items():
            if not key.endswith("List") or not value:
                continue
            column = key[:-4]
            if column not in self._columns:
                continue
            values = [v.strip() for v in str(value).split(",") if v.strip()]
            if not values:
                continue
            placeholders = ", ".join(["%s"] * len(values))
            where.append(f"AND `{column}` IN ({placeholders})")
            params.extend(values)

        for key, value in (args or {}).items():
            if key.endswith("List") or not value:
                continue
            if key in ("pageNum", "pageSize", "sortBy", "sortOrder", "keyword"):
                continue
            column = key
            if column not in self._columns:
                continue
            where.append(f"AND `{column}` = %s")
            params.append(value)

        return " ".join(where), params

    def _keyword_clause(self, keyword: str) -> tuple[str, list]:
        """关键词模糊搜索：在若干文本列上做 OR LIKE。"""
        if not keyword:
            return "", []
        text_cols = [
            c.name for c in self._business
            if "CHAR" in c.sql_type.upper() and c.name != "ext_json"
        ][:6]
        if not text_cols:
            return "", []
        parts = [f"(`{c}` LIKE %s OR" for c in text_cols[:-1]]
        parts.append(f"`{text_cols[-1]}` LIKE %s)")
        clause = " AND " + " ".join(parts)
        return clause, [f"%{keyword}%"] * len(text_cols)

    # ---------------- CRUD ----------------

    @require_login
    def list(self):
        """列表查询（分页 + 过滤 + 关键词 + 排序）。

        读权限守卫（期 1 读收敛 catalog 侧补全）：已登记页面级码的资源
        要求持码；未登记子表与 options 豁免。
        """
        reason = self._read_guard()
        if reason:
            return fail(reason, status=403)
        args = request.args.to_dict()
        page_num = max(1, _to_int(args.get("pageNum"), 1))
        page_size = min(500, max(1, _to_int(args.get("pageSize"), 20)))
        sort_by = args.get("sortBy") or self.table.default_sort
        sort_order = "ASC" if str(args.get("sortOrder", "")).lower() == "asc" else "DESC"
        if sort_by not in self._columns:
            sort_by = self.table.default_sort

        where, params = self._build_where(args)
        keyword_sql, keyword_params = self._keyword_clause(args.get("keyword", "").strip())
        params = params + keyword_params

        total = query(f"SELECT COUNT(*) AS c FROM `{self.name}` WHERE {where}{keyword_sql}", params, one=True)
        total_count = int(total["c"] if total else 0)

        rows = query(
            f"SELECT * FROM `{self.name}` WHERE {where}{keyword_sql} "
            f"ORDER BY `{sort_by}` {sort_order}, id DESC LIMIT %s OFFSET %s",
            params + [page_size, (page_num - 1) * page_size],
        )
        return page(rows, total_count, page_num, page_size)

    @require_login
    def options(self):
        """下拉选项：返回 id + 主显示字段。"""
        args = request.args.to_dict()
        where, params = self._build_where(args)
        limit = min(500, max(1, _to_int(args.get("limit"), 200)))
        label_col = self._options_label_column()
        rows = query(
            f"SELECT id, `{label_col}` AS label FROM `{self.name}` WHERE {where} ORDER BY id DESC LIMIT %s",
            params + [limit],
        )
        return ok(rows)

    def _options_label_column(self) -> str:
        """挑选用于下拉展示的列：优先 *_name / *_title / *_code。"""
        names = [c.name for c in self._business]
        for suffix in ("_name", "_title", "_code", "_no", "name", "title"):
            for name in names:
                if name.endswith(suffix):
                    return name
        return self.table.columns[0].name if self.table.columns else "id"

    @require_login
    def detail(self, record_id: int):
        """详情查询。"""
        reason = self._read_guard()
        if reason:
            return fail(reason, status=403)
        where, params = self._build_where({})
        row = query(
            f"SELECT * FROM `{self.name}` WHERE {where} AND id = %s",
            params + [record_id], one=True,
        )
        if not row:
            return fail("记录不存在", 404)
        return ok(row)

    @require_login
    def create(self):
        """新增。"""
        reason = self._guard("POST")
        if reason:
            return fail(reason, status=403)
        payload = request.get_json(silent=True) or {}
        data = self._clean_payload(payload, creating=True)
        if not data:
            return fail("缺少必要参数")
        cols = ", ".join(f"`{k}`" for k in data)
        placeholders = ", ".join(["%s"] * len(data))
        result = execute(
            f"INSERT INTO `{self.name}` ({cols}) VALUES ({placeholders})",
            list(data.values()),
        )
        return ok({"id": result["lastrowid"]})

    @require_login
    def update(self, record_id: int):
        """更新。"""
        reason = self._guard("PUT")
        if reason:
            return fail(reason, status=403)
        payload = request.get_json(silent=True) or {}
        data = self._clean_payload(payload, creating=False)
        if not data:
            return fail("没有需要更新的字段")
        where, params = self._build_where({})
        exists = query(
            f"SELECT id FROM `{self.name}` WHERE {where} AND id = %s",
            params + [record_id], one=True,
        )
        if not exists:
            return fail("记录不存在", 404)
        sets = ", ".join(f"`{k}` = %s" for k in data)
        execute(
            f"UPDATE `{self.name}` SET {sets} WHERE id = %s",
            list(data.values()) + [record_id],
        )
        return ok({"id": record_id})

    @require_login
    def delete(self, record_id: int):
        """逻辑删除。"""
        reason = self._guard("DELETE")
        if reason:
            return fail(reason, status=403)
        where, params = self._build_where({})
        exists = query(
            f"SELECT id FROM `{self.name}` WHERE {where} AND id = %s",
            params + [record_id], one=True,
        )
        if not exists:
            return fail("记录不存在", 404)
        ctx = current_tenant()
        execute(
            f"UPDATE `{self.name}` SET del_flag = 1, update_by = %s WHERE id = %s",
            [ctx.user_id, record_id],
        )
        return ok({"id": record_id})

    @require_login
    def schema(self):
        """返回该资源的字段元数据，供前端动态渲染表单与表格。"""
        fields = []
        for col in self._business:
            fields.append({
                "name": col.name,
                "label": col.comment or col.name,
                "type": _widget_of(col),
                "required": col.required,
                "default": col.default,
                "advanced": col.advanced,
                "dictCode": col.dict_code,
            })
        return ok({
            "resource": self.name,
            "label": self.label,
            "domain": self.domain,
            "fields": fields,
        })


def _widget_of(col: Column) -> str:
    """由 SQL 类型推断前端控件类型。"""
    upper = col.sql_type.upper()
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


def _to_int(value: Any, fallback: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


# ---------------------------------------------------------------------------
# 蓝图注册
# ---------------------------------------------------------------------------

def register_resource(blueprint: Blueprint, resource: Resource, url_prefix: str) -> None:
    """把一个资源的标准 CRUD 注册到蓝图上。

    `url_prefix` 形如 `sys/campuses`，首段为路由前缀（权限码的模块段）。
    资源段（权限码的资源段）由表名推导，不取 URL 片段——
    平台 `sys_menu.permission_code` 的登记口径是表名去首段，两者不一致。
    """
    parts = [part for part in str(url_prefix or "").split("/") if part]
    if parts and not resource.prefix:
        resource.prefix = parts[0]
    rule = f"/{url_prefix}"
    # 端点名带动作后缀，避免同一表的多条规则互相覆盖
    blueprint.add_url_rule(rule, methods=["GET"], endpoint=f"{resource.name}__list",
                          view_func=resource.list)
    blueprint.add_url_rule(rule, methods=["POST"], endpoint=f"{resource.name}__create",
                          view_func=resource.create)
    blueprint.add_url_rule(f"{rule}/options", methods=["GET"],
                          endpoint=f"{resource.name}__options", view_func=resource.options)
    blueprint.add_url_rule(f"{rule}/schema", methods=["GET"],
                          endpoint=f"{resource.name}__schema", view_func=resource.schema)
    blueprint.add_url_rule(f"{rule}/<int:record_id>", methods=["GET"],
                          endpoint=f"{resource.name}__detail", view_func=resource.detail)
    blueprint.add_url_rule(f"{rule}/<int:record_id>", methods=["PUT"],
                          endpoint=f"{resource.name}__update", view_func=resource.update)
    blueprint.add_url_rule(f"{rule}/<int:record_id>", methods=["DELETE"],
                          endpoint=f"{resource.name}__delete", view_func=resource.delete)


def register_all(blueprint: Blueprint, tables: list[Table], url_of: Callable[[Table], str]) -> None:
    """批量注册资源路由。"""
    for table in tables:
        register_resource(blueprint, Resource(table), url_of(table))
