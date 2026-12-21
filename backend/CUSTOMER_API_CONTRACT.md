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

## ⚖️ 铁律：角色归属与子系统隐私（2026-12-09 定，最高优先级）

**主系统建立子系统管理员并分配；子系统管理员自建的角色/用户等属子系统隐私数据，主系统一律不可见、不可操作。两类角色以创建来源字段 `sys_role.created_scope` 区分。**

1. **创建来源真源**：`sys_role.created_scope`——`'main'`=主系统建立（含平台代客户建的子系统归属角色，主系统可见可管）；子系统编码（`'school'`/`'property'` 等）=该子系统管理员在其系统内自建（子系统隐私，主系统一律不下发、按 `role_id` 直访一律 403，`_ensure_main_role` 守卫）。写入路径：主系统 `roles.py` 恒写 `'main'`；子系统共用入口 `core/subsystem_admin.py` 恒写子系统编码。
2. **归属唯一真源**：树节点、列表筛选、节点计数严格按 `(customer_id, sub_code)` 同源——登记分配（`sys_customer_role`）只用于用户分配，**不参与归属展示与筛选**（分配给客户的模板角色仍挂在归属客户节点下）。
3. **可见范围**：主系统可见集合 = `created_scope='main'` 的角色（`_main_scope_where` 谓词，列表/归属树/CRUD/授权全端点强制）；平台超管按归属分组看全量，客户方仅见本客户归属角色（严格 `customer_id` 匹配）。
4. **建立规则与归属口径封闭**：`sub_code='main'` ⇔ `customer_id=1`——主系统是平台运营方专属范畴，客户只能建立其订阅子系统归属的角色（`_resolve_sub_code` 校验：main 归属仅平台运营方，客户未选子系统报「请选择归属系统」；子系统归属须「客户已订阅所选系统 + 系统全局启用」）。主系统可代任意**已订阅**客户建立子系统归属角色；客户方自建仅限本客户订阅范围。树/表单同口径：主系统节点仅平台运营方恒保留（客户节点只挂订阅子系统），表单归属系统字典按订阅接口响应的 `customerId===1` 过滤 main 项。归属不可迁移（前端 `editDisabled` + 后端保持原 `sub_code`）。
5. **存量回填口径**（`schema_role_created_scope.sql`）：`customer_id=1` 或 main 归属 → `'main'`；真实客户 × 子系统归属 → 按子系统自建处理（隔离）。
6. 例外通道：`GET /api/system/roles/options`（用户管理页角色下拉）保留「物业·/校务·」前缀机制——账号分配流程所需。**子系统隐私口径（2026-12-09 收口）：仅下发 `created_scope='main'` 的角色**（目标客户名下主系统建立的角色 + `sys_customer_role` 登记引入的角色），子系统自建私有角色（`created_scope`=子系统编码）一律不下发；**且归属口径封闭——非平台客户（customerId≠1）的下拉排除全部 main 归属角色（含登记引入的 `admin` 等平台模板）**；写入口 `users.py:_role_sources` + `_sync_account_roles` 同口径收口，私有编码与越权 main 编码显式拒绝绑定（报「包含无权分配的角色」）。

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
| GET | `/roles` | `system:customer:auth:view` | — | 已登记到本客户的角色（`sys_customer_role.enabled_flag=1`）；角色来源为平台模板（`customer_id=1`）或本客户自建；含 `subCode`（角色归属系统，`COALESCE(sub_code,'main')`）、`dataScope`、`builtIn`、`roleKind`(template/own)。**前端权限弹窗按 `subCode` 收口授权树分组**：main 归属角色显示「主系统 + 订阅系统」全分组；子系统归属角色（如校务管理员）仅显示其归属系统组，不出现主系统菜单。**子系统自建角色（`created_scope`=子系统编码）一律不出现在结果中（子系统隐私红线）** |
| GET | `/roles/available` | `system:customer:auth:view` | — | 可登记角色：平台模板 + 本客户自建，排除已登记的。**强制 `created_scope='main'` 谓词——子系统管理员自建的角色（真实客户归属 + 子系统编码）不下发** |
| POST | `/roles` | `system:customer:auth:save` | `roleId` | 只写 `sys_customer_role`（不改角色定义）；重复 400；写后递增 `permission_version` |
| DELETE | `/roles/<roleId>` | `system:customer:auth:save` | — | 只删客户维度登记与授权（`sys_customer_role`/`sys_role_menu`/`sys_role_dept`），**绝不删 `sys_role` 全局定义**；有账号占用则 400 |
| GET | `/subsystems/<subCode>/permissions` | `system:customer:auth:view` | `roleId` | 授权树；JOIN `sys_role_menu` 强制 `rm.customer_id=<id>`，SQL 强制 `m.sub_code=subCode`，跨客户/跨系统不混入。**`subCode='main'` 仅 `customer_id=1`（平台运营方）可查看，否则 403** |
| PUT | `/subsystems/<subCode>/permissions` | `system:customer:auth:save` | `roleId,menuIds[]` | 单事务替换 `(customer_id, role_id, 当前 sub_code)` 切片；逐条校验 `menu.sub_code=subCode`；写审计三元组；`bump_permission_version()`。**`subCode='main'` 仅 `customer_id=1` 可保存（主系统菜单是平台运营方专属范畴，客户侧含其登记的超级管理员只允许订阅系统菜单），否则 403** |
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
| `core/modules/system/roles.py` | `GET/POST/PUT/DELETE /api/system/roles*` | 增 `customerId` 与过滤；非超管只见本客户角色（严格 `customer_id` 匹配）；`role_code` 唯一性按 `(customer_id, role_code)`；归属非法直接拒绝（**不再接受 0**）；`GET /roles/options` 缺省取本客户归属。**角色归属与子系统隐私口径（2026-12-09）：全部端点强制 `created_scope='main'` 可见谓词——子系统管理员自建角色（`created_scope`=子系统编码）不下发、直访 403；列表/树按 `sys_role (customer_id, sub_code)` 严格筛选（登记分配不参与归属筛选）；新建走 `_resolve_sub_code`（归属口径封闭：main 仅平台运营方，客户须选已订阅子系统），主系统可代任意已订阅客户建子系统归属角色；归属不可迁移（编辑锁定）。**授权范围按角色归属系统收口（2026-12-09）：`GET/PUT /roles/<id>/menus` 的回显与保存白名单——main 归属角色 = 主系统 + 客户订阅系统（分组授权）；子系统归属角色（如校务管理员）仅其归属系统组，主系统菜单不出现（主系统除外）****。**客户维度扇出（2026-12-18）：授权写入「角色归属客户 + 登记该角色的客户 + 已绑定账号所属客户」全部维度（`_role_target_customers`），回显取各维度并集——否则主系统调整后，子系统账号仍读到自己的旧切片（按钮依旧可见）** |
| `core/modules/system/roles.py` | `GET /api/system/roles/scope-tree` | **角色归属树（归属唯一真源 + 子系统隐私口径）**：客户 → 归属系统两级，按 `sys_role (customer_id, sub_code)` 严格分组、仅计 `created_scope='main'`（主系统建立）的角色——子系统自建角色不参与树计数；登记分配（`sys_customer_role`）不参与树计数；**主系统节点仅平台运营方恒保留**（计数 0 也显示，作新建落点；客户节点只挂订阅启用的子系统，即使暂无角色也列出）；节点计数与「该客户 + 该系统」严格筛选的列表 `total` 逐条一致 |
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
| `core/subsystem_admin.py` | `assign_menus` 等 | 子系统自助授权（严格只保留本系统菜单，跨系统 ID 一律丢弃）；**主系统下发红线（2026-12-18）：主系统建立/下发的角色（`created_scope='main'`）其授权与编辑/删除一律拒绝——权限只由主系统控制，子系统只读（`_role_writable`）** |
| `video/routes/auth.py` | `video_role_level(user)` | 兼容层：按 `subPermissions.video` 推导 admin/reviewer/manager/user，`users.role` 仅兜底 |

## 九、前端接入点

| 应用 | 位置 | 要点 |
|---|---|---|
| platform | `views/system/CustomerManagePage.vue` | 客户列表 + 订阅勾选 + 按子系统切片的授权树（三栏钻取、审计预览）；权限弹窗两 tab（菜单与按钮 / 数据权限）一次保存。**授权树分组双重收口**：① 客户维度——主系统组仅 `customerId=1`（平台运营方）显示，其他客户（含登记给客户的超级管理员）只显示订阅系统组；② 角色维度——子系统归属角色仅其归属系统组（主系统菜单不出现） |
| platform | `views/system/RoleManagePage.vue` | **角色管理左树右表（主系统红线口径）**：左侧 `el-tree` 挂「客户 → 归属系统」两级归属树（主系统节点恒显示，平台模板子系统节点按可见角色出现；节点带角色数），右侧 `tvue-crud` 列表。**筛选真源分离**：`customerId` 由树选中态承担（独立存 `scopeSelection`，不写入 `v-model:search`——`useCrudSearch` 的 `replaceSearch` 会整体替换 search 对象）；`subCode` 归搜索表单真源（树点击系统节点时代填进 search），`keyword` 来自搜索表单。**表单恢复 tvue 内置 `cascader` 联动（原有功能与接口）**：`customerId` 列带 `cascader:['subCode']`，`subCode` 列走 `dicUrl: /api/system/customers/{{customerId}}/subsystems` + `dicFormatter`（main + 启用订阅项），客户变化自动重载字典；新建时子系统归属仅限平台模板（后端 403 强校验），编辑锁定（`editDisabled`，归属不可迁移）。**「分配权限」弹窗分组树按角色归属系统收口**：main 归属角色 = 主系统 + 订阅系统全分组；子系统归属角色仅其归属系统组（名称取订阅项），主系统菜单不显示 |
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
