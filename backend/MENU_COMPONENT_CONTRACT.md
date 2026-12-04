# 菜单组件标识注册表：接口契约

菜单管理页「组件标识」下拉的数据源。组件标识按系统严格隔离：主系统菜单只能选主系统标识，子系统菜单只能选本系统标识。

## 数据模型

`sys_menu_component(id, sub_code, component_key, component_path, label, sort_no, status)`，唯一键 `(sub_code, component_key)`。

- `sub_code`：与 `sys_menu.sub_code` 一致；**`main` = 主系统**，其余为 `sys_subsystem.sub_code`（`video` / `property` / …）。单一真源见 `core/subsystem_code.py`。
- 主系统标识统一为 `main`，不是独立子系统：`sys_subsystem` 中无该记录，归属系统下拉首项为 `{code:'main', name:'主系统'}`。空参数表示调用方未指定，由 `normalize()` 归一到 `main`；**不存在任何历史别名兼容分支**。主系统验证码题型存 `sys_config.captcha_type`，切换器主系统卡片由前端内置，均不依赖子系统登记行。
- 迁移脚本：`schema_main_subsystem_code.sql`（幂等，前滚空串→main）；回滚：`rollback_main_subsystem_code.sql`。
- `component_key`：组件标识，只允许字母/数字/下划线/短横线，≤64 字符。
- `component_path`：**标识 → 前端 `src/views` 下相对路径**，≤255 字符，按 `path_type` 区分：
  - `path_type=MENU`（默认）：页面文件，如 `system/UserManagePage.vue`；
  - `path_type=DIR`：目录，如 `system/`（自动补尾部 `/`）。
  - 迁移：`schema_component_path.sql` / `rollback_component_path.sql`；分类字段迁移 `schema_component_path_type.sql` / `rollback_component_path_type.sql`。
- 平台动态路由构建期用 `import.meta.glob` 发现全部 `.vue`，运行期只按此登记路径在已发现集合内解析，不做任意路径动态 import；DIR 仍走首个可见 MENU 的 redirect，**不因 `path_type=DIR` 改变路由结构**。
- `status=1` 才出现在下拉候选中。

迁移脚本：`schema_menu_component.sql`（幂等，含 seed 现有白名单与新菜单）；回滚：`rollback_menu_component.sql`。

## 接口（`backend/core/modules/system/components.py`，前缀 `/api/system/components`）

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/system/components?subCode=&keyword=&componentPath=&page=1&pageSize=20` | `system:component:list` | 分页列表；`subCode=all` 查全部；返回 `subsystems` 供表单下拉 |
| GET | `/api/system/components/options?subCode=&pathType=` | 登录即可 | 返回该系统启用的 `{value,label,path,pathType}[]`，`pathType` 传 `DIR`/`MENU` 时只返回对应类型，供菜单表单按菜单类型过滤；菜单编辑者无需管理权限 |
| GET | `/api/system/components/view-paths?subCode=&pathType=` | `system:component:list` | 扫描该系统前端 `views` 下的真实目录 / `.vue` 文件，返回 `{value,label}[]`；`pathType=DIR` 返回目录（以 `/` 结尾），`MENU` 返回文件。排除 `error/` 与占位页；`video` 因管理页在主系统，映射到平台 `views` |
| POST | `/api/system/components` | `system:component:create` | body：`{subCode, componentKey, componentPath, label, sortNo, enabled}` |
| PUT | `/api/system/components/<id>` | `system:component:update` | 同上 |
| DELETE | `/api/system/components/<id>` | `system:component:delete` | 删除后已引用它的菜单仍保留原值，但再次编辑保存会被校验拒绝 |
| GET | `/api/system/configs/captcha-type` | 登录即可 | 读取主系统验证码题型 |
| PUT | `/api/system/configs/captcha-type` | `system:config:update` | 主系统验证码题型（存 `sys_config`），与子系统题型分离 |

组件增删改均递增 `permission_version`，使前端菜单与路由缓存立即失效。

## 菜单接口变更（`menus.py`）

- `GET /api/system/menus/tree` 在原有 `items` / `componentWhitelist` 基础上新增：
  - `componentOptions`: `Record<subCode, {value,label,path}[]>`，按系统分组的启用标识，带登记的前端路径；
  - `subsystems`: `[{code, name}]`，首项 `{code:'main', name:'主系统'}`；仅列真实子系统 + 主系统。
- `GET /api/system/menus`（RBAC 可见菜单树）每个节点额外下发 `componentPath`：按 `(subCode, componentKey)` 查登记表；菜单 `componentKey` 留空时改用 `menu_code` 查，因此不需要前端硬编码别名。
- 菜单新增/编辑（`POST/PUT /api/system/menus`）的 `componentKey` 校验从「全局硬编码白名单」改为「按该菜单 `subCode` 查 `sys_menu_component`」，跨系统引用直接 400。
- 菜单 payload 新增 `subCode` 字段；不传时沿用旧值/默认主系统。

## 前端接入点

- `apps/platform/src/api.ts`：`ComponentItem` / `ComponentOption` / `SubsystemChoice` 类型，`listComponents` / `getComponentOptions` / `createComponent` / `updateComponent` / `deleteComponent`；`MenuItem.subCode` / `componentPath`。
- `apps/platform/src/views/system/ComponentManagePage.vue`：独立管理页，菜单 `system-component`（`/main/system/component`，权限 `system:component:list`）。新增「路径类型」列（DIR=目录 / MENU=页面）；「所属系统」与「路径类型」均配置 tvue 内置 `cascader: ['componentPath']`，「组件路径」列配 `dicUrl: '/api/system/components/view-paths?subCode={{subCode}}&pathType={{pathType}}'` + `dicFormatter`：任一父列变化时由组件自行清空路径并重载对应候选（目录列文件夹、页面列 `.vue`）；尚未创建的路径允许手动填写（`filterable` + `allowCreate`），后端按类型强校验格式。
- `apps/platform/src/views/system/MenuManagePage.vue`：「菜单类型」列配置 `cascader: ['componentKey']`，组件标识列配 `dicUrl: '/api/system/components/options?subCode={{subCode}}&pathType={{type}}'`：目录菜单只列目录标识、页面菜单只列页面标识，切换类型时由 tvue 自动清空旧标识；后端 `_validate` 同步强校验，绕过前端下拉混选会 400。归属系统由当前 tab 强制注入。
- `apps/platform/src/router/dynamic.ts`：**不再有手写 import 与 `componentMap`**。构建期自动发现全部 `.vue`，运行期用菜单节点的 `componentPath` 在已发现集合中解析；找不到登记路径时落 `SystemPlaceholder`。路由签名纳入 `componentPath`，改登记后下次同步即生效。

## 新增页面的标准流程

1. 在对应系统的 `apps/<app>/src/views/` 下新建 `.vue` 页面，或确定其所属目录。
2. 打开「组件标识管理」，选所属系统：
   - 页面：路径类型选「页面」，组件路径从下拉选 `.vue` 文件，或手动填写新文件路径；
   - 目录：路径类型选「目录」，组件路径从下拉选文件夹，或手动填写目录路径（自动补 `/`）。
3. 填标识与显示名称后保存。
4. 在「菜单管理」新增/编辑菜单：类型选「目录」时只能选目录标识，「菜单」时只能选页面标识。
5. 前端 build 后动态路由自动生效；**不需要改 `router/dynamic.ts`**。

约束：登记的 `componentPath` 必须是 views 下的相对路径（禁止 `..`）；`MENU` 必须以 `.vue` 结尾，`DIR` 不能是 `.vue` 文件。平台路由还会按构建期已发现的集合解析，页面路径写错或尚未 build 时该菜单显示占位页。目录标识仅用于结构表达与菜单候选过滤，不改变动态路由的 redirect 行为。组件增删改会递增 `permission_version`，无需手工改版本号。
