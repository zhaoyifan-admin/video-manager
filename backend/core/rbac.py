"""RBAC 身份、权限与菜单读取。

设计约束：
1. 新表尚未建立或数据未迁移时，自动回退到 users.role 单角色语义，保证视频子系统不中断；
2. 超级管理员权限码用 '*' 表示全量，前端守卫按 wildcard 处理；
3. 所有查询均参数化；菜单下发的 componentPath 仅用于前端在构建期已发现的组件中解析，
   不接受任意路径动态 import，后端也不执行该路径。
"""
import json

import db

from . import cache, i18n_store
from .subsystem_code import normalize as _normalize_sub

PLATFORM_CUSTOMER_ID = 1


def _customer_id_of(user_id):
    """读取用户客户归属；避免与 customer_context 循环导入，此处内联查询。"""
    try:
        row = db.query(
            "SELECT customer_id FROM users WHERE id = %s", (user_id,), one=True
        )
        return int((row or {}).get("customer_id") or 0)
    except Exception:  # noqa: BLE001 - 缺列/缺表兼容，回退平台方语义
        return PLATFORM_CUSTOMER_ID

PERMISSION_TTL = 60
MENU_TTL = 60


def _safe_query(sql, args=None):
    """平台表不存在时返回 None，交由调用方走兼容分支；其他异常照常抛出。"""
    try:
        return db.query(sql, args)
    except Exception as exc:  # noqa: BLE001 - 明确用于缺表兼容
        message = str(exc).lower()
        if "doesn't exist" in message or "does not exist" in message or "unknown table" in message:
            return None
        if "unknown column" in message:
            return None
        raise


def _safe_json(value):
    """解析菜单的 JSON 附加参数；脏数据一律退化为空对象。"""
    if not value:
        return {}
    if isinstance(value, dict):
        return value
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _permission_version():
    row = _safe_query(
        "SELECT config_value FROM sys_config WHERE config_key = %s LIMIT 1",
        ("permission_version",),
    )
    return row[0]["config_value"] if row else "0"


def _load_roles(user_id, legacy_role):
    rows = _safe_query(
        "SELECT r.role_code FROM sys_user_role ur "
        "JOIN sys_role r ON r.id = ur.role_id "
        "WHERE ur.user_id = %s AND r.status = 1 ORDER BY r.sort_no, r.id",
        (user_id,),
    )
    if rows is None or not rows:
        # 存量账号尚未写入 sys_user_role 时，沿用 users.role
        return [legacy_role or "user"]
    return [row["role_code"] for row in rows]


def has_active_role(user_id):
    """账号是否至少绑定一个启用角色（sys_user_role 为单一真源）。

    登录入口用它拒绝「无角色」账号；旧库缺 sys_user_role/sys_role 时返回 True，
    避免迁移窗口把所有存量账号锁在门外。
    """
    rows = _safe_query(
        "SELECT 1 FROM sys_user_role ur JOIN sys_role r ON r.id = ur.role_id "
        "WHERE ur.user_id = %s AND r.status = 1 LIMIT 1",
        (user_id,),
    )
    return True if rows is None else bool(rows)


def _load_permissions(user_id, roles, version, customer_id=None):
    key = f"permissions:{user_id}:{version}"

    def loader():
        cid = _customer_id_of(user_id) if customer_id is None else int(customer_id or 0)
        # 共用角色模型下，客户方 admin 只能拿到本客户授权的菜单权限；
        # 只有平台运营方(customer_id=1)的 admin 才享受全量权限码。
        if "admin" in roles and cid == PLATFORM_CUSTOMER_ID:
            rows = _safe_query(
                "SELECT DISTINCT permission_code FROM sys_menu "
                "WHERE status = 1 AND permission_code <> ''"
            )
            if rows is None:
                return ["*"]
            return [row["permission_code"] for row in rows] or ["*"]
        rows = _safe_query(
            "SELECT DISTINCT m.permission_code FROM sys_menu m "
            "JOIN sys_role_menu rm ON rm.menu_id = m.id AND rm.customer_id = %s "
            "JOIN sys_user_role ur ON ur.role_id = rm.role_id "
            "JOIN sys_role r ON r.id = ur.role_id "
            "WHERE ur.user_id = %s AND m.status = 1 AND r.status = 1 "
            "AND m.permission_code <> ''",
            (cid, user_id),
        )
        if rows is None:
            # 旧库 sys_role_menu 无 customer_id 列时回退到不隔离语义，保证兼容。
            rows = _safe_query(
                "SELECT DISTINCT m.permission_code FROM sys_menu m "
                "JOIN sys_role_menu rm ON rm.menu_id = m.id "
                "JOIN sys_user_role ur ON ur.role_id = rm.role_id "
                "JOIN sys_role r ON r.id = ur.role_id "
                "WHERE ur.user_id = %s AND m.status = 1 AND r.status = 1 "
                "AND m.permission_code <> ''",
                (user_id,),
            )
        return [row["permission_code"] for row in rows] if rows else []

    return cache.remember(key, PERMISSION_TTL, loader)


def load_identity(user):
    """返回当前用户的 roles / permissions，供 /auth/me 与权限装饰器共用。"""
    if not user:
        return {"roles": [], "permissions": []}
    user_id = user["id"]
    legacy_role = user.get("role") or "user"
    roles = _load_roles(user_id, legacy_role)
    version = _permission_version()
    cid = _customer_id_of(user_id)
    permissions = _load_permissions(user_id, roles, version, cid)
    return {"roles": roles, "permissions": permissions}


def _component_paths():
    """组件标识 -> 前端 views 相对路径（按系统隔离），供动态路由解析。

    缓存 key 纳入 permission_version（components.py 增删改时递增），改动后立即生效；
    主系统 load_menus 的 loader 已在整树缓存内，这里主要让子系统菜单树等直调方免于每次全表查询。
    """
    version = _permission_version()
    return cache.remember(f"menus:components:{version}", MENU_TTL, _query_component_paths)


def _query_component_paths():
    rows = _safe_query(
        "SELECT sub_code, component_key, component_path FROM sys_menu_component "
        "WHERE status = 1"
    )
    return {
        (_normalize_sub(row.get("sub_code")), row["component_key"]): row.get("component_path") or ""
        for row in (rows or [])
    }


def _query_component_option_keys():
    """组件标识 -> 页面配置标识（按系统隔离），供动态路由下发 optionKey。

    未声明 option_key 的 MENU 由 _build_tree 按 <subCode>-<lookupKey> 推导，
    与 option_files._resolve_key 约定一致；缓存纳入 permission_version，
    组件管理页改动标识后立即生效。
    """
    rows = _safe_query(
        "SELECT sub_code, component_key, option_key FROM sys_menu_component "
        "WHERE status = 1 AND option_key IS NOT NULL"
    )
    return {
        (_normalize_sub(row.get("sub_code")), row["component_key"]): row["option_key"]
        for row in (rows or [])
    }


def _component_option_keys():
    version = _permission_version()
    return cache.remember(f"menus:option-keys:{version}", MENU_TTL, _query_component_option_keys)


def _build_tree(rows, component_paths=None, option_keys=None):
    try:
        title_i18n = i18n_store.load_map("menu", [row["id"] for row in rows], "title")
    except Exception:  # 词条表未建立时退化为源文案，不阻塞菜单
        title_i18n = {}
    component_paths = component_paths or {}
    option_keys = option_keys or {}
    items = []
    for row in rows:
        # 历史菜单 component_key 留空时用 menu_code 查登记表，移除前端硬编码别名。
        lookup_key = (row.get("component_key") or "").strip() or row["menu_code"]
        items.append({
            "id": row["id"],
            "code": row["menu_code"],
            # 历史空串菜单归一为 main，与 subPermissions 口径一致。
            "subCode": _normalize_sub(row.get("sub_code")),
            "parentId": row["parent_id"] or 0,
            "type": row["menu_type"],
            "title": row["title"],
            "i18n": title_i18n.get(row["id"], {}),
            "path": row["route_path"],
            "componentKey": row["component_key"],
            "componentPath": component_paths.get(
                (_normalize_sub(row.get("sub_code")), lookup_key), ""
            ),
            # 页面配置标识：组件管理登记优先，未声明的 MENU 按 <subCode>-<lookupKey> 推导，
            # 与 option_files._resolve_key 的约定口径一致；DIR/BUTTON 不下发。
            "optionKey": (
                option_keys.get((_normalize_sub(row.get("sub_code")), lookup_key))
                or (f"{_normalize_sub(row.get('sub_code'))}-{lookup_key}"
                    if row["menu_type"] == "MENU" and lookup_key else "")
            ),
            "icon": row["icon_key"],
            "permission": row["permission_code"],
            "linkUrl": row["link_url"],
            "cache": bool(row["cache_flag"]),
            "sort": row["sort_no"],
            # 子系统菜单通过这两个字段下发布局控制：附加参数与「只注册路由、不进侧栏」。
            "componentProps": _safe_json(row.get("component_props")),
            "hidden": bool(row.get("route_hidden")),
        })
    by_parent = {}
    for item in items:
        by_parent.setdefault(item["parentId"], []).append(item)
    for children in by_parent.values():
        children.sort(key=lambda node: (node["sort"], node["id"]))

    def grow(parent_id):
        return [
            {**node, "children": grow(node["id"])}
            for node in by_parent.get(parent_id, [])
        ]

    return grow(0)


def _disabled_subsystem_menu_codes():
    """已禁用子系统关联的菜单编码；旧库没有关联字段时返回空集合，保持原行为。"""
    rows = _safe_query(
        "SELECT m.menu_code FROM sys_menu m "
        "JOIN sys_subsystem s ON s.sub_code = m.sub_code "
        "WHERE s.enabled_flag = 0"
    )
    return {row["menu_code"] for row in rows} if rows is not None else set()


def _is_main_menu(row):
    """主系统菜单树的防御过滤：只接纳 /main 路由（空路径目录由子节点决定）。

    不能按 sub_code 一刀切排除 video——视频运营管理入口虽 sub_code='video'，
    但 route_path 为 /main/video-mgmt，按规范归属主系统控制台。以路由前缀判定
    可挡住将来误设 visible_flag=1 的 /property、/video 业务菜单串进主系统侧栏。
    """
    path = (row.get("route_path") or "").strip()
    return not path or path.startswith("/main")


def load_subtree_menus(user, sub_code):
    """返回某个子系统自己的菜单树（按 sub_code 精确切分）。

    为什么不能直接复用 load_menus
    ------------------------------
    load_menus 面向主系统侧栏，`_is_main_menu` 会把 route_path 不以 /main 开头的
    菜单全部剔除（防止 property / video / school 的业务菜单串进主系统）。
    子系统前端需要的是「本子系统全部菜单」，因此这里单独按 sub_code 查询。

    平台超管（customer_id=1 且持 admin 角色）可看到该子系统的全部菜单，
    与主系统侧栏的口径保持一致。
    """
    if not user:
        return []
    cid = _customer_id_of(user["id"])
    roles = _load_roles(user["id"], user.get("role") or "user")
    # 与 load_menus 同口径的版本号失效缓存：菜单/角色/授权/组件/子系统的增删改
    # 都会递增 sys_config.permission_version，key 纳入版本号即自动失效、下次请求重查。
    version = _permission_version()
    key = f"menus:subtree:{user['id']}:{sub_code}:{version}"

    def loader():
        fields = (
            "m.id, m.menu_code, m.sub_code, m.parent_id, m.menu_type, m.title, "
            "m.route_path, m.component_key, m.icon_key, m.permission_code, "
            "m.link_url, m.cache_flag, m.sort_no, m.component_props, m.route_hidden"
        )
        if "admin" in roles and cid == PLATFORM_CUSTOMER_ID:
            rows = _safe_query(
                f"SELECT {fields} FROM sys_menu m "
                f"WHERE m.sub_code = %s AND m.status = 1 AND m.visible_flag = 1 "
                f"ORDER BY m.sort_no, m.id",
                (sub_code,),
            )
        else:
            rows = _safe_query(
                f"SELECT DISTINCT {fields} FROM sys_menu m "
                "JOIN sys_role_menu rm ON rm.menu_id = m.id AND rm.customer_id = %s "
                "JOIN sys_user_role ur ON ur.role_id = rm.role_id "
                "JOIN sys_role r ON r.id = ur.role_id "
                "WHERE ur.user_id = %s AND m.sub_code = %s AND m.status = 1 AND m.visible_flag = 1 "
                "AND r.status = 1 ORDER BY m.sort_no, m.id",
                (cid, user["id"], sub_code),
            )
            if rows is None:
                # 旧库 sys_role_menu 缺 customer_id 列时回退不隔离语义。
                rows = _safe_query(
                    f"SELECT DISTINCT {fields} FROM sys_menu m "
                    "JOIN sys_role_menu rm ON rm.menu_id = m.id "
                    "JOIN sys_user_role ur ON ur.role_id = rm.role_id "
                    "JOIN sys_role r ON r.id = ur.role_id "
                    "WHERE ur.user_id = %s AND m.sub_code = %s AND m.status = 1 AND m.visible_flag = 1 "
                    "AND r.status = 1 ORDER BY m.sort_no, m.id",
                    (user["id"], sub_code),
                )
        hidden = _disabled_subsystem_menu_codes()
        visible_rows = [row for row in (rows or []) if row["menu_code"] not in hidden]
        return _build_tree(visible_rows, _component_paths(), _component_option_keys())

    return cache.remember(key, MENU_TTL, loader)


def load_menus(user):
    """返回当前用户可见菜单树；未授权角色返回空树而非报错。"""
    if not user:
        return []
    version = _permission_version()
    key = f"menus:{user['id']}:{version}"
    roles = _load_roles(user["id"], user.get("role") or "user")

    def loader():
        cid = _customer_id_of(user["id"])
        if "admin" in roles and cid == PLATFORM_CUSTOMER_ID:
            rows = _safe_query(
                "SELECT id, menu_code, sub_code, parent_id, menu_type, title, route_path, "
                "component_key, icon_key, permission_code, link_url, cache_flag, sort_no "
                "FROM sys_menu WHERE status = 1 AND visible_flag = 1 "
                "ORDER BY sort_no, id"
            )
        else:
            rows = _safe_query(
                "SELECT DISTINCT m.id, m.menu_code, m.sub_code, m.parent_id, m.menu_type, m.title, "
                "m.route_path, m.component_key, m.icon_key, m.permission_code, "
                "m.link_url, m.cache_flag, m.sort_no "
                "FROM sys_menu m "
                "JOIN sys_role_menu rm ON rm.menu_id = m.id AND rm.customer_id = %s "
                "JOIN sys_user_role ur ON ur.role_id = rm.role_id "
                "JOIN sys_role r ON r.id = ur.role_id "
                "WHERE ur.user_id = %s AND m.status = 1 AND m.visible_flag = 1 "
                "AND r.status = 1 ORDER BY m.sort_no, m.id",
                (cid, user["id"]),
            )
            if rows is None:
                # 旧库无 customer_id 列时回退不隔离语义。
                rows = _safe_query(
                    "SELECT DISTINCT m.id, m.menu_code, m.sub_code, m.parent_id, m.menu_type, m.title, "
                    "m.route_path, m.component_key, m.icon_key, m.permission_code, "
                    "m.link_url, m.cache_flag, m.sort_no "
                    "FROM sys_menu m "
                    "JOIN sys_role_menu rm ON rm.menu_id = m.id "
                    "JOIN sys_user_role ur ON ur.role_id = rm.role_id "
                    "JOIN sys_role r ON r.id = ur.role_id "
                    "WHERE ur.user_id = %s AND m.status = 1 AND m.visible_flag = 1 "
                    "AND r.status = 1 ORDER BY m.sort_no, m.id",
                    (user["id"],),
                )
        hidden = _disabled_subsystem_menu_codes()
        visible_rows = [
            row for row in (rows or [])
            if row["menu_code"] not in hidden and _is_main_menu(row)
        ]
        return _build_tree(visible_rows, _component_paths(), _component_option_keys())

    return cache.remember(key, MENU_TTL, loader)
