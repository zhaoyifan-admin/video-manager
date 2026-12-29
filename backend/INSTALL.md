# 装机与数据库迁移规范（backend SQL 唯一索引）

> 适用范围：`backend/` 下全部建表 / 迁移 / 回滚脚本。
> 铁律配套见 `CUSTOMER_API_CONTRACT.md`（有迹可查）与 `MENU_COMPONENT_CONTRACT.md`（组件注册表）。
> 校验工具：`backend/scripts/scan_customer_zero.py`（只读全库扫描）。

## 一、脚本分类（三类，互不混用）

| 类别 | 特征 | 目录约定 | 何时执行 |
|---|---|---|---|
| **A 装机基线** | 幂等、可重复执行，新装库必跑 | `sql/<分组>/schema_*.sql`（前滚）/ `rollback_*.sql`（回滚）一一对应 | 新装库按 §三 顺序全跑；存量库只补跑缺失项 |
| **A+B 双向** | 结构列已在基线 `sql/common/base_schema.sql` 中，脚本仍携带 seed 数据 | 同 A 目录 | 新装库必跑（seed 部分有效）；存量库必跑（补结构列） |
| **B 存量升级补丁** | 幂等，新装库上为 no-op，但存量库必需 | 同 A 目录，靠脚本头注释标注「存量库必跑」 | 存量库升级时按 §四 顺序补跑 |
| **C 废弃 / 备份** | 历史脚本或一次性数据快照 | 已从 `backend/` 删除（2026-12-08） | **不得执行** |

已删除清单（2026-12-08 整理）：

- `schema_main_subsystem_code.sql` / `rollback_main_subsystem_code.sql`——脚本自身已标注「历史脚本，已废弃」，主系统标识统一以 `sql/common/schema_main_code.sql`（`main`）为准。
- `_backup/` 目录（9 个一次性数据快照 SQL + 校务旧表转储）——仅供 2026-12-07 当时回溯，无任何代码引用，不可重复使用。

> 新增脚本规范：文件名 `schema_<主题>.sql` + 配套 `rollback_<主题>.sql`；脚本头必须写清「作用 / 幂等性 / 依赖 / 回滚 / 校验」；一律用 `information_schema` 判列 + `PREPARE/EXECUTE` 保证幂等；禁止手改 `backend/sql/school/schema_school.sql`（由 `backend/school/gen_schema.py` 生成）。

## 二、执行约定

1. **执行前**：确认目标库名（脚本内 `USE video_manager;`）、全库备份（`mysqldump`）、记录 `sys_config.permission_version` 当前值。
2. **执行**：所有 A/B 类脚本均幂等，重复执行安全；一次只跑一个脚本并立即验结果，避免半途失败难以定位。
3. **占位符**：`%` 在 PyMySQL 中是占位符，脚本内 LIKE 通配符须写成 `%%`（见 `sql/school/schema_school_system_admin.sql` §6）。
4. **执行后**：跑 `python3 backend/scripts/scan_customer_zero.py`（应为「全库合规，无 customer_id=0」）；权限相关改动需递增 `permission_version`（脚本内已内置），前端需 `auth.refreshMe()`。
5. **回滚**：按 `rollback_<主题>.sql` 逆向执行；涉及角色唯一键 / 授权维度的回滚会删除客户自有角色与授权，执行前必须确认可接受。

## 三、新装库执行顺序（A 类，全部必跑）

| # | 脚本 | 作用 | 回滚 |
|---|---|---|---|
| 1 | `sql/common/base_schema.sql` | 基础表与种子：`users`/`sys_role`/`sys_menu`/`sys_config`/`sys_dict` 等 | 无（基线） |
| 2 | `sql/common/schema_customer.sql` | 多客户基座：`sys_customer`、`sys_customer_subsystem`；`users/sys_role/sys_dept.customer_id`；三张审计日志表补 `customer_id`/`sub_code`/`permission_code` | `sql/common/rollback_customer.sql` |
| 3 | `sql/common/schema_customer_role.sql` | 角色模型：`sys_customer_role`；`sys_role_menu/sys_role_dept` 增加客户维度 | `sql/common/rollback_customer_role.sql` |
| 4 | `sql/common/schema_menu_component.sql` | 组件标识注册表 `sys_menu_component` + 菜单与授权 seed | `sql/common/rollback_menu_component.sql` |
| 5 | `sql/common/schema_component_path.sql` | `sys_menu_component.component_path`（标识 → 前端 views 路径）+ 21 条路径登记 | `sql/common/rollback_component_path.sql` |
| 6 | `sql/common/schema_component_path_type.sql` | `sys_menu_component.path_type`（DIR 目录 / MENU 页面） | `sql/common/rollback_component_path_type.sql` |
| 7 | `sql/common/schema_menu_home.sql` | `sys_menu.is_home`（每系统唯一主页） | `sql/common/rollback_menu_home.sql` |
| 8 | `sql/common/schema_notice_scope.sql` | `sys_notice.customer_id`/`sub_code`（通知按客户与系统隔离） | `sql/common/rollback_notice_scope.sql` |
| 9 | `sql/common/schema_audit_switch.sql` | `sys_config.audit_enabled`（审计总开关，默认 0 关闭） | `sql/common/rollback_audit_switch.sql` |
| 10 | `sql/main/schema_log_clear.sql` | 日志清空权限按钮（`log:*:clear`） | `sql/main/rollback_log_clear.sql` |
| 11 | `sql/common/schema_customer_zero_traceable.sql` | **有迹可查铁律**：三张日志表 `customer_id` 改 NULLable、存量 0 → NULL；`users/sys_dept/sys_role` 安全网归客户 1 | `sql/common/rollback_customer_zero_traceable.sql` |
| 12 | `sql/common/schema_main_code.sql` | 主系统标识与 URL 前缀统一 `main` | `sql/common/rollback_main_code.sql` |
| 13 | `sql/common/schema_remove_console_subsystem.sql` | 删除 `sys_subsystem` 中 console 占位行 | `sql/common/rollback_remove_console_subsystem.sql` |
| 14 | `sql/property/schema_property_menu.sql` | 物业侧栏接 `sys_menu`（菜单类型/按钮回挂/英文词条） | `sql/property/rollback_property_menu.sql` |
| 15 | `sql/property/schema_property_menu_dir.sql` | 物业「空间档案」「收费管理」→ DIR，按钮迁至子 MENU | `sql/property/rollback_property_menu_dir.sql` |
| 16 | `sql/property/schema_property_menu_children.sql` | 物业 6 个子资源页 `route_hidden=0`（侧栏可见） | `sql/property/rollback_property_menu_children.sql` |
| 17 | `sql/property/schema_property_route.sql` | `sys_menu.component_props`/`route_hidden`；物业路由后端化 | `sql/property/rollback_property_route.sql` |
| 18 | `sql/common/schema_subsystem_admin.sql` | `sys_role.sub_code`；物业侧管理菜单与权限码（`property-system-*`）；校务仅建 `school-system` 目录并清理早期死编码菜单 | `sql/common/rollback_subsystem_admin.sql` |
| 19 | `sql/common/schema_subsystem_admin_v2.sql` | `users.sub_code`/`is_subsystem_admin`；`property-admin`/`school-admin` 模板角色（归属客户 1） | `sql/common/rollback_subsystem_admin_v2.sql` |
| 20 | `sql/school/schema_school_system_admin.sql` | 校务账号/角色管理页 + 全套按钮权限码（期 2 业务写码 26 资源 + 治理写码 8 资源，§3.2 SQL 派生与 `seed_def` 同源；与后端 `school:system:account:*`/`role:*`/`menu:*` 校验对齐）+ `school-admin` 模板角色 | `sql/school/rollback_school_system_admin.sql` |
| 21 | `sql/school/schema_school.sql` | 校务 188 张业务表（**生成物，勿手改**；重新生成：`cd backend && python3 -m school.gen_schema`） | `sql/school/rollback_school.sql` |
| 22 | 校务种子 | `python3 backend/school/seed.py`（校务菜单/按钮/组件唯一事实源 `school/seed_def.py`；保留 built_in 模板角色并重灌其授权；字典/演示数据另见 `seed_demo.py`） | 无 |
| 23 | `sql/common/schema_role_created_scope.sql` | `sys_role.created_scope` 创建来源字段；存量客户×子系统角色回填为子系统自建 | `sql/common/rollback_role_created_scope.sql` |
| 24 | `sql/common/schema_user_preferences.sql` | `sys_user_profile.preferences` 用户级偏好 JSON（工作台组件布局，按账号保存）；NULL=未自定义 | `sql/common/rollback_user_preferences.sql` |
| 25 | `sql/common/schema_orphan_menu_cleanup.sql` | 清理孤儿菜单行（`parent_id` 指向已删除菜单）：归档到 `sys_menu_orphan_archive` / `sys_role_menu_orphan_archive`，同步清 i18n 词条并递增 `permission_version` | `sql/common/rollback_orphan_menu_cleanup.sql` |
| 26 | `sql/common/schema_option_file.sql` | tvue crud 页面 option 配置文件存储 `sys_option_file`（optionFileBtn/optionFileUrl 后端；标识唯一 + 内容 SHA-256 去重） | `sql/common/rollback_option_file.sql` |
| 27 | `sql/common/schema_option_file_menu.sql` | 「配置文件管理」页面菜单（挂系统管理，`system-option-file`）+ 删除按钮 + 组件注册 `OptionFilePage` + admin 角色授权 | `sql/common/rollback_option_file_menu.sql` |
| 28 | `sql/common/schema_option_file_edit.sql` | 「配置文件管理」编辑按钮（`system:option:edit`，PUT `/api/system/option-files`）+ admin 角色授权 + 权限版本递增 | `sql/common/rollback_option_file_edit.sql` |
| 29 | `sql/common/schema_component_option_key.sql` | `sys_menu_component.option_key`（页面配置标识统一管理）+ 唯一索引 + 存量硬编码 key 回填 | `sql/common/rollback_component_option_key.sql` |
| 30 | `sql/main/schema_blind_box_catalog.sql` | 主系统「盲盒图鉴」目录、页面菜单、组件标识与权限码，及 `catalog_series` / `catalog_style` 数据源表；随后执行 `python3 -m scripts.import_blind_box_catalog` 幂等导入 `backend/data/blind_box_catalog.json`（226+91 系列 / 2639+1082 款） | `sql/main/rollback_blind_box_catalog.sql` |

**A+B 双向脚本（3 个）**：以下脚本的结构列已包含在基线 `sql/common/base_schema.sql` 中，新装库执行时加列部分为 no-op，但仍携带基线没有的 seed 数据，**新装库与存量库都必须跑**：

| # | 脚本 | 新装库上的 no-op 部分 | 仍必需的部分 |
|---|---|---|---|
| 5 | `sql/common/schema_component_path.sql` | `sys_menu_component.component_path` 加列（基线建表即含） | 21 条组件路径登记 + 3 条客户标识 INSERT |
| 7 | `sql/common/schema_menu_home.sql` | `sys_menu.is_home` 加列（基线建表即含） | 4 条主页标记 UPDATE |
| 17 | `sql/property/schema_property_route.sql` | `component_props`/`route_hidden` 加列（基线建表即含） | 6 个子资源页 INSERT + 路由 seed + admin 补授权 |

**顺序注意事项**：

1. `sql/common/schema_component_path.sql` 已统一使用主系统标识 `main`，**不再依赖** `sql/common/schema_main_code.sql` 的先后顺序（第 5 步排在第 12 步之前亦可正常登记）。
2. `sql/common/schema_subsystem_admin_v2.sql`（第 19 步）依赖 `sql/common/schema_subsystem_admin.sql`（第 18 步）建立的 `property-system-user` 父菜单，顺序不可颠倒。校务侧按钮种子已移至 `sql/school/schema_school_system_admin.sql` §3（依赖其自身 §2 建立的 `school-system-account`/`school-system-role` 父菜单，同脚本内先后自洽）；v2 §3.1 仅做存量 `school-system-user-*` 死编码按钮清理。
3. `sql/common/schema_subsystem_admin_v2.sql` 内部 §5（客户启用模板角色）必须先于 §4.1（客户维度授权），否则首轮执行时客户登记尚未建立、客户维度授权不会落库。
4. 校务菜单/按钮双源已同源化：存量库走 `sql/school/schema_school_system_admin.sql`（第 20 步，幂等补齐），演示库最终以 `school/seed_def.py`（第 22 步全量重建）为准——两者编码/权限码/route 完全一致，`school-system-menu`（已下线的菜单授权单页）与 `school:system:user:*` 死编码在任何一源中均已废除。`seed.py` 只重建 built_in=0 演示角色，平台模板角色 school-admin（customer_id=1）被保留并在菜单重建后自动重灌授权。

前端装机：`pnpm install && pnpm build`（turbo 依次构建 platform/video/property/school），静态产物分别落到各 app 的 `dist/`；后端 `python3 backend/app.py`（8000 端口）。新增子系统必须在 `apps/platform/vite.config.ts` 的 `subsystemProxy` 同时加 server/preview 代理。

## 四、存量库升级顺序（B 类，按需补跑）

存量库 = 已经跑过早期版本 schema 的环境。升级时**先跑 `scan_customer_zero.py` 摸底**，再按下表补跑缺失项（全部幂等，可重复执行）：

| 场景 | 需补跑 |
|---|---|
| 主系统标识仍是 console/mainsystem/空串 | `sql/common/schema_main_code.sql` → `sql/common/schema_remove_console_subsystem.sql` → `sql/common/schema_component_path.sql`（标识归一后补登记组件路径） |
| 无客户维度（`sys_customer` / `customer_id` 缺失） | `sql/common/schema_customer.sql` → `sql/common/schema_customer_role.sql` → `sql/common/schema_customer_zero_traceable.sql` |
| 菜单无组件路径 / 无主页 / 通知无归属 | `sql/common/schema_component_path.sql` → `sql/common/schema_component_path_type.sql` → `sql/common/schema_menu_home.sql` → `sql/common/schema_notice_scope.sql` |
| 组件标识注册表缺失 | `sql/common/schema_menu_component.sql` |
| 审计/日志清空功能 | `sql/common/schema_audit_switch.sql` → `sql/main/schema_log_clear.sql` |
| 物业侧栏与路由 | `sql/property/schema_property_menu.sql` → `sql/property/schema_property_menu_dir.sql` → `sql/property/schema_property_menu_children.sql` → `sql/property/schema_property_route.sql` |
| 子系统自有管理 / 校务账号权限 | `sql/common/schema_subsystem_admin.sql` → `sql/common/schema_subsystem_admin_v2.sql` → `sql/school/schema_school_system_admin.sql` → `sql/school/schema_school.sql` → `seed.py` |
| 角色创建来源 / 子系统隐私隔离 | `sql/common/schema_role_created_scope.sql`（存量客户×子系统角色回填为子系统自建，主系统不可见；幂等可复跑） |
| 模板管理角色缺失或无授权 | `sql/common/schema_subsystem_admin_v2.sql` → `sql/school/schema_school_system_admin.sql`（幂等，可重复执行；v2 内部 §5 先于 §4.1，两条均需跑到） |
| 菜单图标缺失（三端侧栏无图标） | `sql/common/schema_menu_icons.sql`（main 3 / property 11 / school 158 条 DIR+MENU 图标补齐；按 (sub_code, menu_code) 定值更新，幂等可复跑；执行后须递增 `sys_config.permission_version`） |
| 授权树出现「无归属按钮」或回显与授权对不上 | `sql/common/schema_orphan_menu_cleanup.sql`（归档并清理 `parent_id` 指向已删菜单的孤儿行及其 `sys_role_menu` 引用；幂等可复跑；执行后须递增 `sys_config.permission_version` 并前端 `auth.refreshMe()`） |

## 五、每次变更后的统一校验

1. `python3 backend/scripts/scan_customer_zero.py` → 结论行须为「全库合规，无 customer_id=0」。
2. 权限相关改动：确认 `sys_config.permission_version` 已递增，前端 `auth.refreshMe()` 后菜单即时生效。
3. 组件路径相关改动：确认 `sys_menu_component.component_path` 指向的 `.vue` 存在（`GET /api/system/components/view-paths` 可列真实路径），否则动态路由落占位页。
4. 跨客户越权自测：客户 A 账号访问客户 B 数据必须 403；未订阅子系统的直接访问必须 403。
5. 模板管理角色自测：`SELECT role_code, customer_id FROM sys_role WHERE role_code IN ('property-admin','school-admin')` 应各有一行 `customer_id=1`；对应 `sys_role_menu` 按 `customer_id` 分组应同时存在平台维度（1）与已订阅客户维度两组授权；`sys_customer_role` 中只应登记已订阅该子系统的客户。
6. 脚本执行中途报错时，先定位报错语句再重跑——幂等脚本重跑安全，但报错点之后的语句需确认已执行（可用上述第 5 项核对）。

## 六、按系统归类与装机确认程序

`backend/` 下全部 SQL 已按「公共预设 + 各系统」物理归档到 `backend/sql/<分组>/`（前滚与回滚同目录成对存放），并合并生成可执行分组脚本：

| 分组 | 生成文件 | 覆盖内容 |
|---|---|---|
| 公共预设 | `install/bundles/common.sql` / `rollback_common.sql` | 建库与全系统公共基线 `sql/common/base_schema.sql`、多客户、组件标识、通知隔离、审计开关、主系统标识 `main`、子系统自有管理基座、页面配置标识、三端菜单图标等 22 个脚本 |
| 平台（main） | `install/bundles/main.sql` / `rollback_main.sql` | 日志清空权限按钮、盲盒图鉴菜单/组件标识/数据源表（+ 数据导入附加步骤；公共基线已建立平台基础表） |
| 视频（video） | `install/bundles/video.sql` / `rollback_video.sql` | 视频业务表与菜单已包含在公共基线，本文件为系统专属扩展入口 |
| 物业（property） | `install/bundles/property.sql` / `rollback_property.sql` | 侧栏、目录层级、子资源页与路由后端化 4 个脚本 |
| 智慧校园（school） | `install/bundles/school.sql` / `sql/school/rollback_school.sql` | 校务账号权限管理 + 188 张业务表（生成物）；执行后另跑 `python3 -m school.seed` |

- **清单单一真源**：`backend/install/catalog.py` 定义分组、执行顺序与校务种子命令；`python3 backend/install/build_bundles.py` 校验清单覆盖 `backend/` 全部脚本后重建 10 个合并文件。`{{DB_NAME}}` 在生成时统一替换为 `video_manager`。新增脚本须先登记 `catalog.py` 再重新生成。
- **确认程序**：项目根目录 `install.py`（Windows 双击 `install.bat`），交互式选择要装机的系统，展示执行计划并二次确认；执行顺序恒为 `common.sql` → 所选系统分组文件（按 `§三` 依赖顺序），最后自动运行 `scan_customer_zero.py`。`--systems main,video` / `--all` / `--common-only` 可免交互，`--dry-run` 只打印计划，`--rollback` 执行对应系统回滚（须输入 `YES` 确认）。
- 合并文件幂等，可重复执行；`setup.py` 仍负责机器环境初始化（venv、依赖、`config.py`、前端构建与冒烟验收），二者可独立或组合使用。
