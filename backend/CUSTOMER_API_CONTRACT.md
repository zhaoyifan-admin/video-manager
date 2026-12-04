# 多客户与跨子系统权限配置：接口清单（设计稿）

> 状态：P0 DDL 已在开发库执行；P1 客户管理 / 订阅管理 / 跨系统授权树接口与前端配置台已实现；P2 统一鉴权链（`core/customer_context.py`）、切换器订阅过滤、三端 auth/me 客户字段、物业 API 订阅守卫、users/roles 接口 `customerId` 扩展、三类日志查询的客户/子系统/权限码过滤、登录/异常日志写入侧审计上下文、视频 role→权限码兼容层、物业侧栏接 `sys_menu`（含菜单结构修正脚本）、客户授权台数据范围 tab、`SubsystemItem.subscribed` 类型补全、`MenuNode.subCode` 下发与中控菜单防御过滤已实现。P0～P3 及剩余清单 4 项全部完成。
> **角色模型重构（2026-12-02）**：由「建客户自动克隆 4 个内置角色」改为「平台模板角色共用引用 + 客户自建角色并存」。新增 `sys_customer_role`（客户启用的角色 + 客户维度 data_scope），`sys_role_menu`/`sys_role_dept` 增加 `customer_id` 维度并纳入主键；授权（菜单/数据范围）按客户隔离，模板角色全局定义不被客户配置污染。配套前滚 `backend/schema_customer_role.sql` / 回滚 `backend/rollback_customer_role.sql`（均已验证双向幂等）。
> **主系统模型修正（2026-12-03）**：`sys_subsystem` 现在只登记真实子系统（video / property），`console` 占位记录与其订阅行已删除（迁移 `schema_remove_console_subsystem.sql`）。主系统验证码题型改存 `sys_config.captcha_type`（`GET/PUT /api/system/configs/captcha-type`），切换器主系统卡片由前端内置。本文下文出现的「平台客户仅订阅 console」为历史状态描述，实现上平台客户已豁免订阅约束。
> **主系统标识统一为 `main`（2026-12-03）**：单一真源为 `core/subsystem_code.py`。主系统在 `sys_menu` / `sys_menu_component` 的 `sub_code`、API 的 `subCode`/`subsystem` 参数、审计上下文与权限切片分组键中一律为 `main`；空参数表示调用方未指定，由 `normalize()` 归一到主系统。**后端已移除全部 `console` 别名兼容分支**（白名单、归一、日志过滤、挂载防御均只认 `main`）；迁移 `schema_main_subsystem_code.sql`（回滚 `rollback_main_subsystem_code.sql`）已执行：72 条菜单、18 个组件由空串改为 `main`，表默认值同步更新。**下文出现的 `console` 字面量均为历史描述，实现中已不存在。**
> 决策：角色按客户隔离（共用模型下授权按客户+角色隔离）；保持单一 Flask 入口 + 路径前缀挂载（不独立部署）；视频纳入统一 RBAC 并保留 `users.role` 兼容层。配套 DDL 见 `backend/schema_customer.sql`，物业菜单修见 `backend/schema_property_menu.sql`。
> **登录约束（2026-12-04）**：`/api/auth/login` 在密码校验通过后检查 `sys_user_role` 是否至少绑定一个启用角色，无角色账号拒绝登录（失败原因落登录日志）；`/api/auth/register` 同事务绑定主系统 `user` 角色，避免注册即产生不可登录账号。
> 全库统一响应：`ok(data)` → `{code:0, data, msg:''}`；`fail(msg, status)` → `{code:1, data:null, msg}`。分页统一 `pageNum/pageSize`，返回 `{items,total,pageNum,pageSize}`。

## 通用约定（所有新增/扩展接口）

| 项 | 规则 |
|---|---|
| 客户上下文 | 后端只信任 `users.customer_id`，**禁止**从请求体/查询参数取 `customerId` 作为鉴权依据；平台超管（`permissions` 含 `*` 或角色 `admin` 且 `customer_id=0`）可传 `customerId` 跨客户操作 |
| 子系统上下文 | 统一由 `sub_code` 显式传入或从 `sub_path` 前缀推导；写入审计 `sub_code` 字段 |
| 越界防护 | 非超管查询/修改他人客户数据一律 403；订阅未启用的子系统一律 403 |
| 缓存失效 | 任何权限/角色/订阅/客户归属写操作后调用 `bump_permission_version()`，清 `permissions:` / `menus:` 前缀 |
| 审计 | 写操作走 `audit.record_operate(module, action, success, target)`，上下文由 `g.audit_customer_id` / `g.audit_sub_code` / `g.audit_permission_code` 注入 |

## 一、客户管理（新建 `backend/core/modules/system/customers.py`，蓝图前缀 `/api/system/customers`）

| 方法 | 路径 | 权限码 | 请求要点 | 响应与约束 |
|---|---|---|---|---|
| GET | `` | `system:customer:list` | `keyword`, `status`, `pageNum`, `pageSize` | `{items:[{id,code,name,shortName,contactName,status,subsystemCount}],total}`；非超管强制 `customer_id = g.user.customer_id` |
| POST | `` | `system:customer:create` | `code,name,shortName?,contactName?,contactPhone?,remark?,roleIds?` | 返回新客户 id；`code` 唯一校验；**不再克隆角色**，`roleIds` 勾选的模板角色登记到 `sys_customer_role`（role_kind=template，data_scope 取模板起始值）；不传则无角色，后续可在授权台补充 |
| GET | `/<id>` | `system:customer:list` | — | 客户详情；越界 403 |
| PUT | `/<id>` | `system:customer:update` | 同上字段（不含 `code`） | 200；`status=0` 时同步停用其订阅但不删除历史授权 |
| DELETE | `/<id>` | `system:customer:delete` | — | 有账号、部门或历史审计关联时拒绝删除（返回 400 并说明数量）；平台客户 id=1 永不删除；成功时同事务清理客户角色及授权、订阅记录 |
| GET | `/<id>/users` | `system:customer:list` | `pageNum,pageSize` | 该客户账号列表；用于管理员核对归属 |

## 二、子系统订阅（同文件，前缀 `/api/system/customers/<id>/subsystems`）

| 方法 | 路径 | 权限码 | 请求要点 | 响应与约束 |
|---|---|---|---|---|
| GET | `` | `system:subscription:list` | — | `[{subCode,subName,enabled,expiresAt,subscribed}]`，以 `sys_subsystem` 全表左连订阅表；`subscribed=false` 的行用于勾选 |
| PUT | `` | `system:subscription:assign` | `items:[{subCode,enabled,expiresAt?}]` | 单事务全量替换该客户订阅；`subCode` 必须在 `sys_subsystem` 存在；写入后递增版本号；审计 `module=system:subscription, action=update` |
| GET | `/active` | 仅登录 | — | 当前用户可见子系统：客户订阅启用 + 全局 `sys_subsystem.enabled_flag=1` + 用户在该 `sub_code` 下至少有一条菜单权限；**替换现有 `/api/system/subsystems/active` 的消费逻辑** |

**已实现（2026-12-02）**：三个路由均在 `customers.py`。订阅列表按 `sys_subsystem` 全表左连，额外返回 `path`/`globalEnabled`/`expired`/`remark`；保存时 `items` 按 `subCode` 去重、逐项校验编码存在、单事务全量替换，`items=[]` 即清空，成功后递增 `permission_version`。`/active` 将 console 历史菜单的空 `sub_code` 归并为 `console`，超管（权限码 `*`）只受订阅与全局启用约束。审计由 `app.py:_audit_route` 特判为 `module=system:subscription`，上下文经 `g.audit_*` 写入日志表。**本轮未切换 `/api/system/subsystems/active`**：平台客户当前仅订阅 `console`，直接切换会让现网切换器只剩控制台，待订阅数据补齐后按第四节切换。

## 三、跨系统权限配置（新建 `backend/core/modules/system/customer_auth.py`，前缀 `/api/system/customers/<id>`）

| 方法 | 路径 | 权限码 | 请求要点 | 响应与约束 |
|---|---|---|---|---|
| GET | `/roles` | `system:customer:auth:view` | — | **已添加**到本客户的角色：`sys_customer_role.enabled_flag=1`，角色本身为主系统模板（`customer_id=0`）或本客户自建（`customer_id=本客户`），`sub_code=main`；含 `dataScope`（客户维度）、`builtIn`、`roleKind`(template/own) |
| GET | `/roles/available` | `system:customer:auth:view` | — | 可添加角色：主系统模板 + 本客户自建（`status=1, sub_code=main`），排除已登记到本客户的；`[{id,code,name,roleKind}]` |
| POST | `/roles` | `system:customer:auth:save` | `roleId` | 从已有角色（主系统模板或本客户自建）中登记一个给该客户：只写 `sys_customer_role`（不改角色定义）；重复添加 400；写入后递增 `permission_version`。**不新建角色** |
| DELETE | `/roles/<roleId>` | `system:customer:auth:save` | — | 从本客户已添加的角色中移除：仅接受本客户已登记的主系统模板或自建角色（其他情况 404）；有本客户账号占用则 400 拒绝；只删客户维度登记与授权（`sys_customer_role`/`sys_role_menu`/`sys_role_dept`），**绝不删除 `sys_role` 全局定义**；刷新权限缓存 |
| GET | `/subsystems/<subCode>/permissions` | `system:customer:auth:view` | `roleId` | 返回 `{items:[{id,code,type,title,parentId,permission,granted}],subCode,customerId}`；JOIN `sys_role_menu` 带 `rm.customer_id = <id>` 隔离，SQL 强制 `m.sub_code = %s`，杜绝跨客户/跨系统菜单混入 |
| PUT | `/subsystems/<subCode>/permissions` | `system:customer:auth:save` | `roleId`, `menuIds:[int]` | 单事务替换 `sys_role_menu` 的 `(customer_id=<id>, role_id, 当前 sub_code)` 切片；逐条校验 `menu.sub_code = subCode`；写入审计三元组；调用 `bump_permission_version()` |
| GET | `/audit-preview` | `system:customer:auth:view` | `roleId`, `menuIds` | **只读预览**：返回将写入的审计三元组与菜单 diff，不写库；当前授权按客户维度读取 |
| GET | `/roles/<roleId>/scope` | `system:customer:auth:view` | — | 客户维度数据范围 `{dataScope, deptIds}`；模板角色读 `sys_customer_role`，自建角色回退 `sys_role` |
| PUT | `/roles/<roleId>/scope` | `system:customer:auth:save` | `dataScope`, `deptIds:[int]` | 按客户维度写 `sys_customer_role.data_scope` + `sys_role_dept(customer_id维度)`；**模板角色不改 `sys_role` 全局定义**；自建角色同步全局；调用 `bump_permission_version()` |

**已实现（2026-12-02）**：新增 `customer_auth.py` 并注册到 `/api/system/customers` 前缀。角色列表只返回 `customer_id=<目标客户>` 的自有角色（不含 `customer_id=0` 的模板）；授权树 SQL 强制 `COALESCE(NULLIF(m.sub_code,''),'console') = subCode`，video 9 条 / property 15 条互不混入。保存前要求子系统全局启用且客户已订阅未过期；DELETE 限定 `menu_id IN (SELECT id FROM sys_menu WHERE 同 sub_code)`，**只替换当前子系统的授权**——实测保存 video 后 property 授权仍在。预览兼容 query（`menuIds` 逗号分隔）与 JSON body，返回 `added`/`removed`/`unchangedCount`/`warnings`，只读不写库。审计由 `app.py:_audit_route` 特判为 `module=system:customer:auth`，`g.audit_*` 写入三列，实测成功保存落库为 `(customer_id=2, sub_code=video, permission_code=system:customer:auth:save)`。

## 四、现有接口扩展（不新增路由，只改字段与过滤）

| 文件 | 接口 | 改动 |
|---|---|---|
| `core/modules/system/users.py` | `GET/POST/PUT /api/system/users` | **已实现**：列表/详情增加 `customerId`；新增/编辑接受 `customerId`（仅超管可改），写入时强制 `customerId` 存在且客户启用；`sync_user_roles()` 增加客户校验：角色 `customer_id` 必须等于用户 `customer_id` 或为 0；导入账号继承操作人客户归属 |
| `core/modules/system/roles.py` | `GET/POST/PUT/DELETE /api/system/roles*` | **已实现**：列表/详情增加 `customerId` 与过滤；非超管只看本客户角色 + 内置模板（内置模板只读）；`role_code` 唯一性按 `(customer_id, role_code)` 判定；授权/部门/菜单接口同步加客户归属守卫 |
| `core/modules/system/roles.py` | `GET/PUT /api/system/roles/<id>/menus` | 增加可选 `subCode` 参数；传值时按 `m.sub_code` 过滤并返回该字段（供中控配置台复用，避免两套接口） |
| `core/modules/system/subsystems.py` | `GET /api/system/subsystems/active` | 改为委托第二节的 `/active` 逻辑：按当前用户客户 + 订阅 + 权限过滤 |
| `backend/video/routes/auth.py` + `backend/property/routes/auth.py` | `GET /api/auth/me` | 响应增加 `customerId` 与 `subPermissions:{[subCode]:string[]}`；`permissions` 保持现有扁平数组不动，兼容既有前端 |

## 五、日志查询扩展（`core/modules/log/__init__.py`）

> **已实现（2026-12-02）**：实际路由沿用复数形式 `/api/logs/operations|logins|exceptions`，返回项同步增加 `customerId` / `subCode`（操作日志另有 `permissionCode`）；主系统日志 `subCode=main`，历史 console/mainsystem/空串已在 `schema_main_code.sql` 一次性归一。

| 接口 | 新增查询参数 | 约束 |
|---|---|---|
| `GET /api/logs/operations` | `customerId`, `subCode`, `permissionCode` | 非平台超管强制本客户（显式其他 `customerId` 返回 403）；`@data_scope` 保留；超管精确过滤 |
| `GET /api/logs/logins` | `customerId`, `subCode` | 同上 |
| `GET /api/logs/exceptions` | `customerId`, `subCode` | 同上 |

### 日志清空（2026-12-03 新增）

> 三个日志页提供受控清空：`DELETE /api/logs/operations|logins|exceptions?mode=all|filtered`。
> `mode=filtered` 叠加当前搜索条件（与 GET 同参数），`mode=all` 清空可见范围内全部。
> 权限码 `log:*:clear`（BUTTON 行，迁移 `schema_log_clear.sql`），默认仅超管拥有。
> 删除范围受 `@data_scope` + 客户隔离双重约束；查询与清空共用 `_build_where()` 保证口径一致。
> 清空后由 `after_request` 自动在 `sys_operate_log` 留一条 `logs:* / delete` 审计（含 clear 权限码）；
> 即「清空操作日志」后仍会剩下这一条留痕。前端二次确认：全部清空需输入「清空」。

| 接口 | 方法 | 权限码 | 返回 |
|---|---|---|---|
| `/api/logs/operations` | DELETE | `log:operation:clear` | `{deleted:number}` |
| `/api/logs/logins` | DELETE | `log:login:clear` | `{deleted:number}` |
| `/api/logs/exceptions` | DELETE | `log:exception:clear` | `{deleted:number}` |

### 审计总开关（2026-12-03 新增）

> 全局一个总开关，控制操作 / 登录 / 异常三类日志是否写入；默认 `0`（关闭），即系统默认不记录任何日志。
> 存 `sys_config.audit_enabled`（`core/audit_config.py`，版本号 + 缓存失效，切换无需重启；
> 缺表/缺行/异常一律降级为关闭）。三个 `record_*` 入口统一检查开关，关闭时一律不写。
> `audit_enabled` 已加入 `configs.py:INTERNAL_KEYS`，通用配置页只读，防止用 `system:config:update` 绕过专用权限码。

| 接口 | 方法 | 权限码 | 返回 |
|---|---|---|---|
| `/api/logs/audit-enabled` | GET | 仅需登录 | `{enabled:boolean}` |
| `/api/logs/audit-enabled` | PUT | `system:audit:toggle` | `{enabled:boolean}`（enabled 兼容 JSON body / query / form 三种传参；`get_json(force=True)` 兜底漏带 Content-Type 的调用） |

> 迁移 `schema_audit_switch.sql` / `rollback_audit_switch.sql`。权限按钮挂在「参数配置」菜单下，
> 超管 `'*'` 通配自动拥有。语义边界：开启请求自身被 `after_request` 审计（+1），关闭请求自身不被审计，
> 符合「关闭不记录」字面语义。前端三个日志页共享同一开关（`stores/audit.ts` + `composables/useAuditToggle.ts`）。

## 六、内部函数（非 HTTP，供各子系统复用）

| 位置 | 函数签名 | 职责 |
|---|---|---|
| `core/customer_context.py`（新建，**已实现**） | `resolve_context(user, request)` → `{customer_id, sub_code, permission_code}` | 由登录用户与请求路径前缀推导审计上下文，写入 `g.audit_*`（不覆盖已显式设置的值）；未登录返回 0/空 |
| `core/customer_context.py` | `require_subscribed(sub_code)` / `has_subscription(user, sub_code)` | 校验订阅，失败 403；平台客户 id=1 恒放行。物业 `app.py:before_request` 已对 `/api/*`（除 `/api/auth/*`）调用 `has_subscription` |
| `core/customer_context.py` | `permissions_for(user, sub_code)` / `sub_permissions(user)` | 从 `load_identity()` 结果按 `sys_menu.sub_code` 分组，生成 `subPermissions`；空 sub_code 归并为 main |
| `core/customer_context.py` | `active_subsystem_codes(user, customer_id=None)` | 切换器数据源：平台客户返回全部启用子系统；新客户按订阅 + 该 sub_code 菜单权限过滤 |

**P2 关键取舍（已实现，2026-12-02）**：开发库平台客户（id=1）历史上仅订阅 console。若切换器严格按订阅过滤，现网会只剩控制台。因此 `active_subsystem_codes` 与 `has_subscription` 对平台客户 **豁免订阅约束**（返回全部全局启用子系统）；新建客户（customer_id>1）才执行「订阅启用未过期 + 全局启用 + 该 sub_code 至少一条菜单权限」过滤。物业身份接口 `/api/auth/*` 不参与订阅守卫，保证未订阅客户仍能取到登录态与权限后由前端引导。视频子系统为历史特例，不接入订阅守卫，维持公开可见规则。
| `core/audit.py` | `record_operate()` / `record_login()` / `record_exception()` 扩展（**均已实现**） | 三类日志写入 `customer_id`/`sub_code`（操作日志另有 `permission_code`）；`g.audit_*` 优先，登录按 user_id 查归属，异常未登录记 0/0；登录/异常即使未登录也按请求路径记录入口，物业登录请求体带 `subsystem: property` |
| `backend/video/auth.py` | `video_role_level(user)`（兼容层，**已实现**） | 优先读 `subPermissions.video` 中的 `video:audit:*` / `video:admin:*` 推导 admin/reviewer/manager/user；`users.role` 仅作兜底；`can_audit`/`visible_sql`/`is_super_admin`/`role_level` 与审核中心 manager 分支均改用此函数；`/video/api/auth/me` 额外下发 `effectiveRole` |
| video | `src/stores/auth.ts` + `useAuth.ts` + `App.vue` + 两个弹窗（**已实现**） | 统一消费 `effectiveRole`（后端兼容层推导，`role` 快照兜底）做 `isSuperAdmin`/`canAudit` 判定，中控按权限码授权后 UI 入口即时生效 |

## 七、前端接入点（仅列改动目标，不含实现）

| 应用 | 文件 | 改动 |
|---|---|---|
| platform | `src/views/system/CustomerManagePage.vue`（新建） | 客户列表 + 订阅勾选 + 按子系统切片的授权树（三栏钻取、常驻上下文条、审计预览）**已实现**；权限配置弹窗 `el-tabs` 增「数据权限」tab（**已实现**）：角色信息 + 5 权限类型按钮 + CUSTOM 部门多选，标题优先后端词条；数据范围属角色整体、不随子系统切片切换，切换角色时重新读取；底部一次保存 `saveCustomerPermissions` + `updateRole(dataScope)` + `assignRoleDepts`，CUSTOM 无部门时拦截 |
| platform | `src/api.ts` | 客户 / 订阅 / 授权树 / 审计预览接口**已实现**；`SubsystemItem.subscribed` **已实现**（后端 `_subsystem` 按当前客户订阅状态返回，平台方恒 true）；三类日志项补 `customerId`/`subCode`/`permissionCode` **已实现** |
| platform | `src/views/system/OperationLogPage.vue` / `LoginLogPage.vue` / `ExceptionLogPage.vue` | 增加客户 / 子系统 / 权限码搜索与展示列，参数直传后端 **已实现** |
| platform | `src/router/dynamic.ts` + `componentMap` | 客户页组件白名单**已注册**；空 `component_key` 时按 `menu_code` 兜底查找；`MenuNode.subCode` **已实现**：后端 `load_menus` 下发 `subCode`（历史空值归一 main）并按 `/main` 路由前缀防御过滤（保留视频管理入口、挡住误设可见的其他子系统业务菜单），前端 `dynamic.ts` 同口径二次过滤 |
| platform / property / video | `packages/shared/src/index.ts` `CurrentUser` | 增加 `customerId?`、`subPermissions?`，三端 auth/me 后端已下发（视频 `UserAccount` 有索引签名，自动兼容） |
| platform | `src/components/SystemSwitcher.vue` | 无需改动：后端 `/active` 已按订阅过滤，前端继续消费同一接口即自动生效 |
| property | `src/layout/PropertyLayout.vue` + `src/api.ts` | **已实现**：侧栏消费 `/property/api/system/menus`（后端按 `subCode=property` + 用户权限过滤），图标/路径/顺序/i18n 取自 `sys_menu`，硬编码定义仅作接口不可用时的降级 |
| property | `backend/property/routes/menus.py` + `backend/schema_property_menu.sql`（新建） | **已实现**：菜单接口 + 幂等结构修正脚本（业务入口 BUTTON→MENU、按钮回挂父菜单、英文词条、版本号自增）；物业菜单 `visible_flag` 保持 0 以免串入平台侧栏 |
| video | `src/stores/auth.ts` + `src/App.vue` | **已实现（P3）**：`/video/api/auth/me` 下发 `effectiveRole`（后端 `video_role_level()` 按权限码推导），`canAudit`/超管判定改用该 getter，原 `role` 仅兜底 |

## 八、实施顺序与验证要点

1. **P0** 执行 `schema_customer.sql`；验证重复执行无报错、内置角色 `customer_id=0`、日志表三列齐全。
2. **P1** 客户/订阅接口 + 中控配置台；验证客户 A 订阅仅 video、客户 B 订阅 video+property、客户 C 无默认订阅。
3. **P2** 统一鉴权链与切换器过滤；验证客户 A 用户看不到物业入口，直接访问 `/property/*` 返回 403。
4. **P3** 视频兼容层 + 全链路审计；验证原 `users.role=reviewer` 账号在 RBAC 授权移除后失去审核按钮，恢复授权后重新出现。
5. 每阶段变更后递增 `permission_version` 并调用前端 `auth.refreshMe()`，避免沿用登录时旧权限。
