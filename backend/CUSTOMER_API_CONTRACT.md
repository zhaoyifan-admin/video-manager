# 多客户与跨子系统权限配置：契约（现行口径）

> 本文档是**当前唯一有效口径**，不记录历史过程与废弃方案。历史演进见 `.workbuddy/memory/` 逐日日志与 `HISTORY.md`。
> 装机与迁移顺序见 `backend/INSTALL.md`；组件标识注册表见 `backend/MENU_COMPONENT_CONTRACT.md`。

## ⚖️ 铁律：有迹可查（2026-12-08 定，最高优先级）

**任何业务数据必须有真实、可追溯的主体归属；`customer_id=0` 禁止出现。**

1. `sys_customer.id=1`（平台运营方）是平台自用数据与平台模板角色的**唯一合法归属**；历史「平台模板 `customer_id=0`」「`sys_role_menu.customer_id=0` 表示全量」机制已全部废弃。
2. 审计日志（`sys_login_log`/`sys_operate_log`/`sys_exception_log`）主体未知（未登录 / 账号不存在）时 `customer_id` 落 **NULL**，不以 0 占位；主体靠 `account_snapshot`/`operator_snapshot` + `login_ip` + `request_path` 追溯。**除这三张表外，任何表的 `customer_id` 为 NULL 同样违规。**
3. 新增写入路径禁止以 0 作客户归属哨兵或默认值；查询缺省归属一律落到真实客户（平台方即 1，见 `customer_context.PLATFORM_CUSTOMER_ID`）。
4. 平台超管判定**只看客户归属**：`users.customer_id=1` 且持 `admin` 角色或权限码含 `*`（`core/customer_context.py:is_platform_admin`）。不得用 `role.customer_id=0` 之类的角色维度判定超管。
5. 校验：`python3 backend/scripts/scan_customer_zero.py` 结论行须为「全库合规，无 customer_id=0」。

## 一、通用约定

| 项 | 规则 |
|---|---|
| 响应 | `ok(data)` → `{code:0,data,msg:''}`；`fail(msg,status)` → `{code:1,data:null,msg}` |
| 分页 | 请求 `pageNum`/`pageSize`，返回 `{items,total,pageNum,pageSize}` |
| 客户上下文 | 只信任 `users.customer_id`；**禁止**用请求体/查询参数里的 `customerId` 作为鉴权依据（仅平台超管可跨客户操作） |
| 子系统上下文 | 统一由 `sub_code` 显式传入或从挂载前缀推导（`main`/`video`/`property`/`school`）；写入审计 `sub_code` |
| 越界防护 | 非超管访问他人客户数据一律 403；未订阅子系统一律 403 |
| 缓存失效 | 权限/角色/订阅/客户归属写操作后 `bump_permission_version()`，清 `permissions:`/`menus:` 前缀 |
| 审计 | 写操作走 `audit.record_operate(module, action, success, target)`；上下文由 `g.audit_customer_id`/`g.audit_sub_code`/`g.audit_permission_code` 注入 |
| 登录约束 | 登录必须至少绑定一个启用角色（`sys_user_role`），否则拒绝；注册同事务绑定 `user` 角色 |

## 二、客户管理（`core/modules/system/customers.py`，前缀 `/api/system/customers`）

| 方法 | 路径 | 权限码 | 请求要点 | 响应与约束 |
|---|---|---|---|---|
| GET | `` | `system:customer:list` | `keyword,status,pageNum,pageSize` | `{items:[{id,code,name,shortName,contactName,status,subsystemCount}],total}`；非超管强制本客户 |
| POST | `` | `system:customer:create` | `code,name,shortName?,contactName?,contactPhone?,remark?,roleIds?` | 返回新客户 id；`code` 唯一；**不克隆角色**，`roleIds` 勾选的角色登记到 `sys_customer_role`（`role_kind=template`）；平台客户 id=1 永不删除 |
| GET | `/<id>` | `system:customer:list` | — | 客户详情；越界 403 |
| PUT | `/<id>` | `system:customer:update` | 同上（不含 `code`） | `status=0` 同步停用订阅但保留历史授权 |
| DELETE | `/<id>` | `system:customer:delete` | — | 有账号/部门/审计关联时拒绝（400 并说明数量）；成功时同事务清理该客户角色、授权与订阅 |
| GET | `/<id>/users` | `system:customer:list` | `pageNum,pageSize` | 该客户账号列表，供核对归属 |

## 三、子系统订阅（同文件，`/api/system/customers/<id>/subsystems`）

| 方法 | 路径 | 权限码 | 请求要点 | 响应与约束 |
|---|---|---|---|---|
| GET | `` | `system:subscription:list` | — | `[{subCode,subName,enabled,expiresAt,subscribed,globalEnabled,expired,remark}]`；`sys_subsystem` 全表左连 |
| PUT | `` | `system:subscription:assign` | `items:[{subCode,enabled,expiresAt?}]` | 单事务全量替换该客户订阅；`subCode` 必须已登记；`items=[]` 即清空；写后递增 `permission_version` |
| GET | `/active` | 仅登录 | — | 当前用户可见子系统：订阅有效 + 全局启用 + 该 `sub_code` 下至少一条菜单权限；平台方（客户 1）按全局启用放行 |

平台运营方（`customer_id=1`）**豁免订阅约束**（历史数据只订阅过主系统），新建客户（`customer_id>1`）严格执行「订阅 + 菜单权限」双条件。

## 四、跨系统授权（`core/modules/system/customer_auth.py`，`/api/system/customers/<id>`）

| 方法 | 路径 | 权限码 | 请求要点 | 响应与约束 |
|---|---|---|---|---|
| GET | `/roles` | `system:customer:auth:view` | — | 已登记到本客户的角色（`sys_customer_role.enabled_flag=1`）；角色来源为平台模板（`customer_id=1`）或本客户自建；含 `dataScope`、`builtIn`、`roleKind`(template/own) |
| GET | `/roles/available` | `system:customer:auth:view` | — | 可登记角色：平台模板 + 本客户自建，排除已登记的 |
| POST | `/roles` | `system:customer:auth:save` | `roleId` | 只写 `sys_customer_role`（不改角色定义）；重复 400；写后递增 `permission_version` |
| DELETE | `/roles/<roleId>` | `system:customer:auth:save` | — | 只删客户维度登记与授权（`sys_customer_role`/`sys_role_menu`/`sys_role_dept`），**绝不删 `sys_role` 全局定义**；有账号占用则 400 |
| GET | `/subsystems/<subCode>/permissions` | `system:customer:auth:view` | `roleId` | 授权树；JOIN `sys_role_menu` 强制 `rm.customer_id=<id>`，SQL 强制 `m.sub_code=subCode`，跨客户/跨系统不混入 |
| PUT | `/subsystems/<subCode>/permissions` | `system:customer:auth:save` | `roleId,menuIds[]` | 单事务替换 `(customer_id, role_id, 当前 sub_code)` 切片；逐条校验 `menu.sub_code=subCode`；写审计三元组；`bump_permission_version()` |
| GET | `/audit-preview` | `system:customer:auth:view` | `roleId,menuIds` | 只读预览：审计三元组 + 菜单 diff，不写库 |
| GET | `/roles/<roleId>/scope` | `system:customer:auth:view` | — | 客户维度数据范围 `{dataScope,deptIds}` |
| PUT | `/roles/<roleId>/scope` | `system:customer:auth:save` | `dataScope,deptIds[]` | 写 `sys_customer_role.data_scope` + `sys_role_dept(customer_id 维度)`；模板角色不改 `sys_role` 全局定义，自建角色同步全局 |

授权写入的**唯一入口**是「分配权限」弹窗两 tab 一次保存：`assignRoleMenus` + `updateRole({dataScope})` + `assignRoleDepts` + `auth.refreshMe()`。

## 五、数据权限（data_scope）口径

| 项 | 规则 |
|---|---|
| 取值来源（优先级） | ① `sys_customer_role.data_scope`（客户维度，`enabled_flag=1`，按 `customer_id + role_id`）→ ② `sys_role.data_scope` 兜底 → ③ `users.role` 快照兜底（`admin→ALL`/`manager→DEPT_TREE`/其他→`SELF`） |
| 多角色合并 | 取最宽：ALL > DEPT_TREE > DEPT/CUSTOM > SELF |
| 落库位置 | 数据范围是**客户维度**属性（`sys_customer_role.data_scope`），不是角色全局属性；自建角色同步写 `sys_role.data_scope` 供旧调用方兜底 |
| CUSTOM 部门 | 限定集合来自 `sys_role_dept`（`customer_id` 维度）；未配置部门时退化为仅本人 |
| 未分配部门 | DEPT / DEPT_TREE / CUSTOM 一律退化为 `SELF`（`owner=user_id`），避免越权放大 |
| 生效方式 | `@data_scope` 装饰器 → `core/audit.py:scope_clause(user, owner_field, table_alias)` 生成**参数化** SQL 片段，注入 `g.scope_sql`/`g.scope_params`；`owner_field` 必须来自白名单，禁止来自请求参数 |
| 范围外 | 视频公开可见规则 `video/routes/auth.py:visible_sql` **不接入**数据范围（历史特例，保持公开浏览） |
| 客户隔离 | 客户维度接口与日志查询强制 `customer_id = 本客户`；平台超管豁免；`dataScope`/`CUSTOM` 部门**不出现在**角色新增编辑表单 |

## 六、账号与角色接口扩展

| 文件 | 接口 | 口径 |
|---|---|---|
| `core/modules/system/users.py` | `GET/POST/PUT /api/system/users` | 增 `customerId`（仅超管可改）；写入强制客户存在且启用；`sync_user_roles()` 同事务重建 `sys_user_role` 并同步 `users.role` 快照；角色归属必须等于用户客户归属或为平台模板（客户 1） |
| `core/modules/system/roles.py` | `GET/POST/PUT/DELETE /api/system/roles*` | 增 `customerId` 与过滤；非超管只见本客户角色；`role_code` 唯一性按 `(customer_id, role_code)`；归属非法直接拒绝（**不再接受 0**）；`GET /roles/options` 缺省取本客户归属 |
| `core/modules/system/roles.py` | `GET /api/system/roles/scope-tree` | **角色归属树**：客户 → 该客户有权限的归属系统，两级结构。平台超管见全部启用客户，客户方仅见本客户；平台运营方（`customer_id=1`）恒含 `main` 主系统节点；客户节点挂 `sys_customer_subsystem` 中 `enabled_flag=1` 的已订阅系统（暂无角色也保留，作为新建角色的落点）。角色可见性与 `GET /roles` 同一谓词（`sys_role.customer_id = X` ∪ 经 `sys_customer_role` 登记给 X），`UNION` 去重后按 `(customer_id, sub_code)` 计数，**节点计数与列表 `total` 严格一致** |
| `core/modules/system/subsystems.py` | `GET /api/system/subsystems/active` | 委托第三节 `/active` 逻辑 |
| `video/routes/auth.py`、`property/routes/auth.py` | `GET /api/auth/me` | 增 `customerId` 与 `subPermissions:{[subCode]:string[]}`；`permissions` 保持扁平数组兼容旧前端 |

**账号与角色单一来源**：只在平台 `/api/system/users` 维护；子系统内建号须经主系统账号归属（`users.sub_code`/`is_subsystem_admin`）。

## 七、日志与审计

| 接口 | 方法 | 权限码 | 说明 |
|---|---|---|---|
| `GET /api/logs/operations` | GET | `log:operation:list` | 支持 `customerId`/`subCode`/`permissionCode` 过滤；非超管强制本客户（显式传他人 `customerId` → 403）；受 `@data_scope` 约束 |
| `GET /api/logs/logins` | GET | `log:login:list` | 同上（`customerId`/`subCode`/`account`） |
| `GET /api/logs/exceptions` | GET | `log:exception:list` | 同上（`customerId`/`subCode`/`exceptionType`） |
| `DELETE /api/logs/{operations\|logins\|exceptions}` | DELETE | `log:*:clear` | `mode=all` 清空可见范围内全部，`mode=filtered` 叠加当前搜索条件；查询与清空共用 `_build_where()` 保证口径一致；清空后自动留一条 `logs:* / delete` 审计 |
| `GET /api/logs/audit-enabled` | GET | 仅登录 | 审计总开关状态 |
| `PUT /api/logs/audit-enabled` | PUT | `system:audit:toggle` | 开关存 `sys_config.audit_enabled`（默认 0 关闭），切换无需重启；开启请求自身被审计，关闭请求自身不审计 |

日志返回项含 `customerId`/`subCode`（操作日志另有 `permissionCode`）；归属未知时 `customerId` 为 `null`。`audit_enabled` 列入 `configs.py:INTERNAL_KEYS`，通用配置页只读，只能经专用接口切换。

## 八、内部函数（供各子系统复用）

| 位置 | 函数 | 职责 |
|---|---|---|
| `core/customer_context.py` | `customer_id_of(user)` / `is_platform_customer(cid)` / `is_platform_admin(user)` | 客户归属与超管判定（口径见铁律第 4 条） |
| `core/customer_context.py` | `resolve_context(user, request)` | 推导审计三元组写入 `g.audit_*`；未登录时 `customer_id=None`（落 NULL，不写 0） |
| `core/customer_context.py` | `require_subscribed(sub_code)` / `has_subscription(user, sub_code)` | 订阅守卫，未订阅 403；平台方恒放行 |
| `core/customer_context.py` | `permissions_for(user, sub_code)` / `sub_permissions(user)` / `active_subsystem_codes(user)` | 权限按子系统切片与切换器数据源 |
| `core/audit.py` | `record_operate/record_login/record_exception` | 三类审计写入（总开关关闭时一律不写） |
| `core/audit.py` | `effective_scope(user)` / `scope_clause(...)` / `visible_dept_ids(...)` | 数据范围计算与参数化 SQL 生成（见第五节） |
| `core/rbac.py` | `load_identity(user)` | 返回 `{roles,permissions}`；客户方 admin 只拿本客户授权菜单，平台方 admin 走全量分支 |
| `core/subsystem_admin.py` | `assign_menus` 等 | 子系统自助授权（严格只保留本系统菜单，跨系统 ID 一律丢弃） |
| `video/routes/auth.py` | `video_role_level(user)` | 兼容层：按 `subPermissions.video` 推导 admin/reviewer/manager/user，`users.role` 仅兜底 |

## 九、前端接入点

| 应用 | 位置 | 要点 |
|---|---|---|
| platform | `views/system/CustomerManagePage.vue` | 客户列表 + 订阅勾选 + 按子系统切片的授权树（三栏钻取、审计预览）；权限弹窗两 tab（菜单与按钮 / 数据权限）一次保存 |
| platform | `views/system/RoleManagePage.vue` | **角色管理左树右表**：左侧 `el-tree` 挂「客户 → 归属系统」两级归属树（节点带角色数），右侧 `tvue-crud` 列表。树选中态独立存 `scopeSelection`，**不写入 `v-model:search`**——`useCrudSearch` 的 `replaceSearch` 会用表单值整体替换 search 对象，写进去会被搜索/重置冲掉；请求时树选中态与搜索表单的 `keyword` 合并下发。搜索区**不再重复**「归属客户/归属系统」两列（筛选已由树承担，避免两处真源），但新增/编辑弹窗的归属选择与 `cascader`/`dicUrl` 联动完整保留 |
| platform | `api.ts` | 客户/订阅/授权树/审计预览接口；日志项 `customerId` 为 `number \| null`（归属未知）；`listRoleScopeTree()` 返回 `RoleScopeCustomerNode[]`（含 `children: RoleScopeSystemNode[]`） |
| platform | `views/system/{Operation,Login,Exception}LogPage.vue` | 客户/子系统/权限码搜索与展示列；共享审计总开关（`stores/audit.ts` + `composables/useAuditToggle.ts`） |
| platform | `router/dynamic.ts` | 按菜单下发的 `componentPath` 解析，无手写 import/`componentMap` |
| property / school | `layout/*` + `api.ts` | 侧栏消费各系统 `/api/system/menus`；硬编码定义仅作降级 |
| 三端 | `packages/shared` `CurrentUser` | 增 `customerId?`、`subPermissions?` |

## 十、迁移与校验

- 装机/升级顺序见 `backend/INSTALL.md`（A 装机基线 22 步 / B 存量升级补丁）。
- 有迹可查相关脚本：`schema_customer.sql` → `schema_customer_role.sql` → `schema_customer_zero_traceable.sql`。
- 每轮变更后必跑：`python3 backend/scripts/scan_customer_zero.py`（应报「全库合规」）。
- 越权自测：客户 A 账号访问客户 B 数据 403；未订阅子系统直接访问 403；无角色账号登录被拒。
