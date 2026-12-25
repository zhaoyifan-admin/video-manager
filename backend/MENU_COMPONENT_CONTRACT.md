# 菜单组件标识注册表：契约（现行口径）

> 组件标识注册表是菜单管理页「组件标识」下拉的唯一数据源，也是动态路由解析的唯一依据。
> 客户/角色/数据权限口径见 `CUSTOMER_API_CONTRACT.md`；装机顺序见 `INSTALL.md`。

## 一、数据模型

`sys_menu_component(id, sub_code, component_key, component_path, path_type, option_key, label, sort_no, status, created_at)`

| 字段 | 口径 |
|---|---|
| `sub_code` | 与 `sys_menu.sub_code` 一致；**`main` = 主系统**，其余为 `sys_subsystem.sub_code`（`video`/`property`/`school`）。主系统不在 `sys_subsystem` 登记，归属下拉首项由前端内置 `{code:'main',name:'主系统'}`。单一真源 `core/subsystem_code.py`，空参数归一 `main`，**无历史别名兼容分支** |
| `component_key` | 组件标识（菜单表单下拉值），≤64 字符，字母/数字/下划线/短横线；唯一键 `(sub_code, component_key)` |
| `component_path` | 标识 → 前端 `views` 下相对路径，≤255 字符；按 `path_type` 区分 `MENU`（`.vue` 页面，如 `system/UserManagePage.vue`）/ `DIR`（目录，如 `system/`，自动补尾 `/`） |
| `option_key` | 页面 option 配置标识（仅 `MENU` 可填，≤64 字符，格式同 `option_files.KEY_RE`），唯一索引 `uk_component_option_key`（允许多个 NULL）；为 NULL 时按 `<subCode>-<componentKey>` 约定推导。供 tvue `optionFileUrl` 统一解析，页面不再硬编码 key |
| `label` | 下拉显示名 |
| `sort_no` / `status` | 排序 / `status=1` 才进入下拉候选 |

迁移：`schema_menu_component.sql`（建表与种子）→ `schema_component_path.sql`（`component_path`）→ `schema_component_path_type.sql`（`path_type`）→ `schema_component_option_key.sql`（`option_key`）；回滚一一对应（`rollback_menu_component.sql` / `rollback_component_path.sql` / `rollback_component_path_type.sql` / `rollback_component_option_key.sql`）。

> `path_type` 不在建表语句里，由 `schema_component_path_type.sql` 幂等加列——新建库必须跑完两步才算装齐。

## 二、路径与参数的两个边界（勿混）

| 载体 | 位置 | 作用 |
|---|---|---|
| `component_path` | `sys_menu_component` | **按系统登记**的前端页面路径，供动态路由解析（与具体菜单无关） |
| `component_props` | `sys_menu`（**不是**注册表） | 挂在**菜单**上的 JSON 附加参数，如 `{"resource":"xxx"}` 驱动校务/物业通用页；由 `schema_property_route.sql` 引入 |

路径必须是 views 下的相对路径（禁止 `..`）；`MENU` 必须以 `.vue` 结尾，`DIR` 不能指向 `.vue` 文件。

## 三、接口（`core/modules/system/components.py`，前缀 `/api/system/components`）

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/system/components?subCode=&keyword=&componentPath=&page=1&pageSize=20` | `system:component:list` | 分页列表；`subCode=all` 查全部；返回 `subsystems` 供表单下拉 |
| GET | `/api/system/components/options?subCode=&pathType=` | 登录即可 | 该系统启用的 `{value,label,path,pathType}[]`；`pathType=DIR`/`MENU` 时只返回对应类型，供菜单表单按菜单类型过滤 |
| GET | `/api/system/components/view-paths?subCode=&pathType=` | `system:component:list` | 扫描该系统前端 `views` 下真实目录 / `.vue` 文件，返回 `{value,label}[]`；排除 `error/` 与占位页；`video` 的管理页在主系统，映射到平台 `views` |
| POST | `/api/system/components` | `system:component:create` | body：`{subCode,componentKey,componentPath,pathType,optionKey,label,sortNo,enabled}`；`optionKey` 仅 MENU 可填，校验复用 `option_files.KEY_RE`，登记时**不预建** `sys_option_file` 行 |
| PUT | `/api/system/components/<id>` | `system:component:update` | 同上；`optionKey` 变更时同事务同步 `sys_option_file.option_key`（目标 key 已存在配置则 400 拒绝；清空声明则保留正文，配置管理页标注「未关联组件」） |
| DELETE | `/api/system/components/<id>` | `system:component:delete` | 删除后已引用它的菜单仍保留原值，再次编辑保存会被校验拒绝；只删声明，不删 `sys_option_file` 正文 |

**配置标识解析口径**（`core/modules/system/option_files.py`）：`GET/POST /api/system/option-files` 支持 `?key=<显式>` 与 `?component=<componentKey>&subCode=<sub>` 两种入参，优先级为显式 key > 组件登记 `option_key` > 约定 `<subCode>-<componentKey>`；`subCode` 缺省取请求前缀对应的系统。页面推荐只传 `component`（及必要的 `subCode`），不再硬编码 key。

组件增删改递增 `permission_version`，前端菜单与路由缓存立即失效。

> 主系统验证码题型接口 `GET/PUT /api/system/configs/captcha-type` 属认证模块（`core/modules/system/configs.py`），**不属于**本注册表契约。

## 四、菜单接口联动（`core/modules/system/menus.py`）

- `GET /api/system/menus/tree` 增 `componentOptions`（按 `subCode` 分组的启用标识）与 `subsystems`（`[{code:'main',name:'主系统'}]` + 真实子系统）。
- `GET /api/system/menus` 每个节点下发 `componentPath`：按 `(subCode, componentKey)` 查登记表；`componentKey` 留空时用 `menu_code` 兜底查——**不需要前端硬编码别名**。
- 菜单新增/编辑的 `componentKey` 校验由「全局硬编码白名单」改为「按该菜单 `subCode` 查 `sys_menu_component`」，跨系统引用直接 400。
- 菜单 payload 增 `subCode`；不传时沿用旧值/默认主系统。
- `GET /api/system/menus`（当前用户可见菜单树，供动态路由）每个节点下发 `optionKey`：优先取组件登记 `sys_menu_component.option_key`，未声明的 MENU 按 `<subCode>-<lookupKey>` 推导；`lookupKey` 为 `component_key`，历史空串时用 `menu_code` 兜底。缓存 key 纳入 `permission_version`，组件标识改配置标识后立即生效。前端据此把 `optionKey` 写入 `route.meta.optionKey`，页面用 `usePageOptionFileUrl()` 动态拼出 `?key=<页面配置标识>`。

## 五、菜单结构与可见性（与组件注册表强相关）

| 规则 | 口径 |
|---|---|
| 层级 | DIR←DIR/0、MENU←DIR、BUTTON←MENU；BUTTON 必须挂在 MENU 下（挂在 DIR 会被 `_sync_buttons` 清空）；编码列名 `menu_code`（不是 `code`） |
| 路由 | MENU 的 `route_path` 必填（否则侧栏可见但动态路由不注册，点击 404）；DIR 可空（纯分组） |
| 动态路由 | DIR 带 `componentPath` 时按页面路由注册，仅无组件路径时才 redirect 到首个可见 MENU；解析在构建期 `import.meta.glob` 发现的集合内进行，找不到落 `SystemPlaceholder` |
| 侧栏可见 | `visible_flag` + `route_hidden` 共同决定；普通 DIR 若全部子节点 `route_hidden=1`，侧栏 `stripHidden` 会把它渲染成普通菜单项而非展开组 |
| 权限 | 菜单可见性最终由 RBAC 决定（菜单权限码 + 客户维度授权），组件标识**只负责渲染**，不参与鉴权 |

## 六、前端接入点

- `apps/platform/src/api.ts`：`ComponentItem`/`ComponentOption`/`SubsystemChoice` 类型，`listComponents`/`getComponentOptions`/`createComponent`/`updateComponent`/`deleteComponent`；`MenuItem.subCode`/`componentPath`。
- `views/system/ComponentManagePage.vue`：菜单 `system-component`（`/main/system/component`，权限 `system:component:list`）。「所属系统」「路径类型」用 tvue 内置 `cascader: ['componentPath']`，「组件路径」候选由 `control` 按本地缓存回填；尚未创建的路径允许手填（`filterable` + `allowCreate`），后端按类型强校验。「页面配置标识」列仅 MENU 可填，留空则按 `<subCode>-<componentKey>` 推导。
- `views/system/MenuManagePage.vue`：「菜单类型」列配 `cascader: ['componentKey']`，组件标识列配 `dicUrl: '/api/system/components/options?subCode={{subCode}}&pathType={{type}}'`：目录菜单只列目录标识、页面菜单只列页面标识，切换类型由 tvue 自动清空旧标识；归属系统由当前 tab 强制注入。
- `router/dynamic.ts`：**无手写 import、无 `componentMap`**；构建期自动发现全部 `.vue`，运行期按菜单节点的 `componentPath` 解析；路由签名纳入 `componentPath`，改登记后下次同步即生效。

## 七、新增页面的标准流程

1. 在对应系统 `apps/<app>/src/views/` 新建 `.vue` 页面，或确定其所属目录。
2. 「组件标识管理」→ 选所属系统 → 路径类型选「页面」/「目录」→ 组件路径从下拉选或手填 → 填标识与显示名 → 保存。
3. 「菜单管理」新增/编辑菜单：目录菜单只选目录标识，页面菜单只选页面标识；BUTTON 行挂 MENU 之下并填权限码。
4. 前端 build 后动态路由自动生效，**不需要改 `router/dynamic.ts`**。

> 新增台账类资源页（校务/物业通用 CRUD）还需在 `sys_menu` 挂 `component_props.resource`，并把对应权限码写进 BUTTON 行且授给 admin，否则 `load_identity` 取不到权限码而 403。

## 八、校验要点

1. 登记路径与真实文件一一对应：`GET /api/system/components/view-paths` 与 `sys_menu_component.component_path` 交叉核对，路径写错或未 build 时该菜单显示占位页。
2. 菜单引用的标识必须已登记且 `status=1`：菜单保存时后端 400 拦截。
3. 组件增删改后确认 `sys_config.permission_version` 已递增，前端 `auth.refreshMe()` 后即时生效。
