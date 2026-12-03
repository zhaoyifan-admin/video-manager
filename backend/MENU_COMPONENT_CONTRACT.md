# 菜单组件标识注册表：接口契约

菜单管理页「组件标识」下拉的数据源。组件标识按系统严格隔离：主系统菜单只能选主系统标识，子系统菜单只能选本系统标识。

## 数据模型

`sys_menu_component(id, sub_code, component_key, component_path, label, sort_no, status)`，唯一键 `(sub_code, component_key)`。

- `sub_code`：与 `sys_menu.sub_code` 一致；**`main` = 主系统**，其余为 `sys_subsystem.sub_code`（`video` / `property` / …）。单一真源见 `core/subsystem_code.py`。
- 主系统标识统一为 `main`，不是独立子系统：`sys_subsystem` 中无该记录，归属系统下拉首项为 `{code:'main', name:'主系统'}`。空参数表示调用方未指定，由 `normalize()` 归一到 `main`；**不存在任何历史别名兼容分支**。主系统验证码题型存 `sys_config.captcha_type`，切换器主系统卡片由前端内置，均不依赖子系统登记行。
- 迁移脚本：`schema_main_subsystem_code.sql`（幂等，前滚空串→main）；回滚：`rollback_main_subsystem_code.sql`。
- `component_key`：组件标识，只允许字母/数字/下划线/短横线，≤64 字符。
- `component_path`：**标识 → 前端 `src/views` 下 `.vue` 相对路径**（如 `system/UserManagePage.vue`），≤255 字符。平台动态路由构建期用 `import.meta.glob` 发现全部 `.vue`，运行期只按此登记路径在已发现集合内解析，不做任意路径动态 import。迁移：`schema_component_path.sql` / `rollback_component_path.sql`。
- `status=1` 才出现在下拉候选中。

迁移脚本：`schema_menu_component.sql`（幂等，含 seed 现有白名单与新菜单）；回滚：`rollback_menu_component.sql`。

## 接口（`backend/core/modules/system/components.py`，前缀 `/api/system/components`）

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/system/components?subCode=&keyword=&componentPath=&page=1&pageSize=20` | `system:component:list` | 分页列表；`subCode=all` 查全部；返回 `subsystems` 供表单下拉 |
| GET | `/api/system/components/options?subCode=` | 登录即可 | 返回该系统启用的 `{value,label,path}[]`，供菜单表单联动；菜单编辑者无需管理权限 |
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
- `apps/platform/src/views/system/ComponentManagePage.vue`：独立管理页，菜单 `system-component`（`/main/system/component`，权限 `system:component:list`）。「组件路径」下拉来自构建期 `import.meta.glob('/src/views/**/*.vue')`，只能选实际存在的 `.vue` 文件。
- `apps/platform/src/views/system/MenuManagePage.vue`：弹窗新增「归属系统」下拉；切换时组件标识下拉联动过滤，跨系统已选值自动清空。
- `apps/platform/src/router/dynamic.ts`：**不再有手写 import 与 `componentMap`**。构建期自动发现全部 `.vue`，运行期用菜单节点的 `componentPath` 在已发现集合中解析；找不到登记路径时落 `SystemPlaceholder`。路由签名纳入 `componentPath`，改登记后下次同步即生效。

## 新增页面的标准流程

1. 在 `apps/platform/src/views/` 下新建 `.vue` 页面（目录任意）。
2. 打开「组件标识管理」，选所属系统，填标识，组件路径下拉选中刚建的文件，保存。
3. 在「菜单管理」新增/编辑菜单，归属系统选对，组件标识选刚登记的项。
4. 前端 build 后动态路由自动生效；**不需要改 `router/dynamic.ts`**。

约束：登记的 `componentPath` 必须是 views 下的 `.vue` 相对路径（禁止 `..`），且必须落在构建期已发现的集合内；否则该菜单显示占位页。组件增删改会递增 `permission_version`，无需手工改版本号。
