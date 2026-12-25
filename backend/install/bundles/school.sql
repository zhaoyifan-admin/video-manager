-- ========================================================================
-- 装机脚本 · 智慧校园子系统（school）
-- 由 backend/install/build_bundles.py 依据 catalog.py 生成，请勿手工编辑。
-- 说明：校务账号权限管理、188 张业务表（生成物）与菜单/演示种子
-- 执行顺序：先 common.sql，再所选系统的分组文件
-- 目标库：video_manager（全部源脚本幂等，可重复执行）
-- ========================================================================

USE video_manager;

-- ------------------------------------------------------------------------
-- [1/2] SOURCE: sql/school/schema_school_system_admin.sql
-- ------------------------------------------------------------------------
-- 校务子系统自有用户与权限管理：菜单、权限码、组件标识、school-admin 模板角色。
-- 幂等，可重复执行。回滚：rollback_school_system_admin.sql
--
-- 背景：校务系统缺少「账号与权限管理」入口。主系统把 school-admin 角色分配给
-- 校务管理员账号后，该账号需在校务系统内完成用户/角色/菜单授权。
-- 复用平台内核 backend/core/subsystem_admin.py（与物业同构，跨系统 id 一律丢弃）。
--
-- 命名说明：校务既有「用户管理」菜单（school-sys-user → sys_user_ext 校园扩展档案，
-- 管的是人-班级-校区映射）不是账号管理。本脚本新增的账号/角色管理采用
-- school-system-account / school-system-role 独立编码，按钮权限码与
-- backend/school/domains/system_admin.py 实际校验的 school:system:account:* /
-- school:system:role:* / school:system:menu:* 系列逐一对齐（早期沿用 v2 的
-- school-system-user-* 编码已随父菜单下线一并废除）。

-- ---------------------------------------------------------------------------
-- 1) 校务「权限管理」相关页面挂在既有「平台治理」目录下
--    （不新建独立 DIR，避免多一层无内容分组）
-- ---------------------------------------------------------------------------
-- 2) 两个管理页面（账号管理 / 角色管理），放在「平台治理」目录下。
--    曾有的第三个页面「菜单授权」（school-system-menu）已下线——功能与
--    角色管理页「分配菜单」弹窗完全重叠，菜单树勾选统一收敛到角色管理页内完成。
-- ---------------------------------------------------------------------------
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code, component_key, icon_key)
SELECT 'school-system-account', (SELECT id FROM sys_menu WHERE menu_code = 'school-system' AND sub_code = 'school'),
       'MENU', '账号管理', '/school/system/account-manage', 'school:system:account:list', 1, 0, 820, 1, 'school',
       'SchoolAccountManage', 'user'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-account' AND sub_code = 'school');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code, component_key, icon_key)
SELECT 'school-system-role', (SELECT id FROM sys_menu WHERE menu_code = 'school-system' AND sub_code = 'school'),
       'MENU', '角色管理', '/school/system/role-manage', 'school:system:role:list', 1, 0, 821, 1, 'school',
       'SchoolRoleManage', 'peoples'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role' AND sub_code = 'school');

-- 2.1) 存量归一：早期 schema_subsystem_admin.sql 曾以共用编码建过 school-system-role，
--      指向校务前端不存在的 SubsystemRoleManagePage（死组件）。幂等归一到专属页面口径
--      （与 school/seed_def.py MENU_TREE 同源），保证存量库与演示库菜单指向一致。
UPDATE sys_menu
   SET component_key = 'SchoolRoleManage', route_path = '/school/system/role-manage',
       title = '角色管理', permission_code = 'school:system:role:list'
 WHERE menu_code = 'school-system-role' AND sub_code = 'school'
   AND (component_key <> 'SchoolRoleManage' OR route_path <> '/school/system/role-manage');

-- ---------------------------------------------------------------------------
-- 3) 按钮级权限码（BUTTON 挂 MENU 之下；DIR 不提交按钮）
--    与校务后端实际校验的权限码逐一对齐（backend/school/domains/system_admin.py）：
--    account:create/update/delete/reset-pwd/assign、role:create/update/delete/assign、
--    menu:list/menu:assign（角色管理页「分配菜单」弹窗调用菜单树与保存接口）。
--    历史 §3 曾沿用 v2 早期 school-system-user-* 编码并整段注释，导致这些
--    权限码长期无 sys_menu 种子、无法通过角色管理分配；此处按现行编码重建。
--    「分配菜单 / 菜单树」挂 school-system-role 下（原 school-system-menu
--    授权单页已下线，分配入口收敛在角色管理页弹窗内）。
-- ---------------------------------------------------------------------------
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-account-create', p.id, 'BUTTON', '新增账号', '', 'school:system:account:create', 0, 0, 2, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-account' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-account-create');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-account-update', p.id, 'BUTTON', '编辑账号', '', 'school:system:account:update', 0, 0, 3, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-account' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-account-update');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-account-delete', p.id, 'BUTTON', '删除账号', '', 'school:system:account:delete', 0, 0, 4, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-account' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-account-delete');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-account-reset-pwd', p.id, 'BUTTON', '重置密码', '', 'school:system:account:reset-pwd', 0, 0, 5, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-account' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-account-reset-pwd');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-account-assign', p.id, 'BUTTON', '分配角色', '', 'school:system:account:assign', 0, 0, 6, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-account' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-account-assign');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-create', p.id, 'BUTTON', '新增角色', '', 'school:system:role:create', 0, 0, 2, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-role' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-create');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-update', p.id, 'BUTTON', '编辑角色', '', 'school:system:role:update', 0, 0, 3, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-role' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-update');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-delete', p.id, 'BUTTON', '删除角色', '', 'school:system:role:delete', 0, 0, 4, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-role' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-delete');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-assign', p.id, 'BUTTON', '分配菜单', '', 'school:system:role:assign', 0, 0, 5, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-role' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-assign');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-menu-list', p.id, 'BUTTON', '菜单树', '', 'school:system:menu:list', 0, 0, 6, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-role' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-menu-list');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-menu-assign', p.id, 'BUTTON', '保存菜单授权', '', 'school:system:menu:assign', 0, 0, 7, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-role' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-menu-assign');

-- ---------------------------------------------------------------------------
-- 3.2) 写动作按钮派生（与 school/seed_def.py 同源，过程记录见
--      design/school-api-permission-hardening.md §7.5）
--      源：26 个业务资源（WRITE_BUTTON_SOURCES）+ 8 个治理资源
--      （GOVERNANCE_BUTTON_SOURCES）；派生 create/update/delete 三按钮各一段。
--      派生规则：menu_code = <源 MENU 行 code>-<action>；
--                permission_code = 源码去掉 ':list' 尾换 <action>（LEFT(len-4) + action）。
--      约束：登记任意写码即取消 :list 代理回落（governance._deny_reason），
--      故每个资源必须整套登记三动作，不得只派生其中一部分。
--      演示角色（built_in=0）的授权重刷在 run_school_system_admin_migration.py
--      第 3 步（授权串在 seed_def，SQL 无法重刷）。
-- ---------------------------------------------------------------------------
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT CONCAT(m.menu_code, '-create'), m.id, 'BUTTON', '新增', '',
       CONCAT(LEFT(m.permission_code, CHAR_LENGTH(m.permission_code) - 4), 'create'),
       0, 0, 5001, 1, 'school'
FROM sys_menu m
WHERE m.sub_code = 'school' AND m.menu_type = 'MENU' AND m.status = 1
  AND m.permission_code IN (
    'school:edu:schedule:list','school:edu:score:list','school:edu:course:list',
    'school:edu:homework:list','school:edu:visit:list',
    'school:stu:attendance:list','school:stu:leave:list','school:stu:psych:list',
    'school:stu:aid:list','school:stu:punish:list',
    'school:cms:topic:list','school:cms:comment:list',
    'school:ecard:account:list','school:ecard:limit:list','school:ecard:merchant:list',
    'school:ecard:reconcile:list','school:ecard:subsidy:list','school:ecard:topup:list',
    'school:ecard:txn:list',
    'school:hr:payroll:list','school:hr:contract:list','school:adm:admit:list',
    'school:proc:purchase:list','school:proc:requirement:list',
    'school:proc:supplier:list','school:proc:repair:list',
    'school:sys:campus:list','school:sys:org:list','school:sys:user:list',
    'school:sys:scope:list','school:sys:code:list','school:sys:job:list',
    'school:sys:file:list','school:sys:template:list')
  AND NOT EXISTS (SELECT 1 FROM sys_menu x WHERE x.menu_code = CONCAT(m.menu_code, '-create'));

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT CONCAT(m.menu_code, '-update'), m.id, 'BUTTON', '编辑', '',
       CONCAT(LEFT(m.permission_code, CHAR_LENGTH(m.permission_code) - 4), 'update'),
       0, 0, 5002, 1, 'school'
FROM sys_menu m
WHERE m.sub_code = 'school' AND m.menu_type = 'MENU' AND m.status = 1
  AND m.permission_code IN (
    'school:edu:schedule:list','school:edu:score:list','school:edu:course:list',
    'school:edu:homework:list','school:edu:visit:list',
    'school:stu:attendance:list','school:stu:leave:list','school:stu:psych:list',
    'school:stu:aid:list','school:stu:punish:list',
    'school:cms:topic:list','school:cms:comment:list',
    'school:ecard:account:list','school:ecard:limit:list','school:ecard:merchant:list',
    'school:ecard:reconcile:list','school:ecard:subsidy:list','school:ecard:topup:list',
    'school:ecard:txn:list',
    'school:hr:payroll:list','school:hr:contract:list','school:adm:admit:list',
    'school:proc:purchase:list','school:proc:requirement:list',
    'school:proc:supplier:list','school:proc:repair:list',
    'school:sys:campus:list','school:sys:org:list','school:sys:user:list',
    'school:sys:scope:list','school:sys:code:list','school:sys:job:list',
    'school:sys:file:list','school:sys:template:list')
  AND NOT EXISTS (SELECT 1 FROM sys_menu x WHERE x.menu_code = CONCAT(m.menu_code, '-update'));

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT CONCAT(m.menu_code, '-delete'), m.id, 'BUTTON', '删除', '',
       CONCAT(LEFT(m.permission_code, CHAR_LENGTH(m.permission_code) - 4), 'delete'),
       0, 0, 5003, 1, 'school'
FROM sys_menu m
WHERE m.sub_code = 'school' AND m.menu_type = 'MENU' AND m.status = 1
  AND m.permission_code IN (
    'school:edu:schedule:list','school:edu:score:list','school:edu:course:list',
    'school:edu:homework:list','school:edu:visit:list',
    'school:stu:attendance:list','school:stu:leave:list','school:stu:psych:list',
    'school:stu:aid:list','school:stu:punish:list',
    'school:cms:topic:list','school:cms:comment:list',
    'school:ecard:account:list','school:ecard:limit:list','school:ecard:merchant:list',
    'school:ecard:reconcile:list','school:ecard:subsidy:list','school:ecard:topup:list',
    'school:ecard:txn:list',
    'school:hr:payroll:list','school:hr:contract:list','school:adm:admit:list',
    'school:proc:purchase:list','school:proc:requirement:list',
    'school:proc:supplier:list','school:proc:repair:list',
    'school:sys:campus:list','school:sys:org:list','school:sys:user:list',
    'school:sys:scope:list','school:sys:code:list','school:sys:job:list',
    'school:sys:file:list','school:sys:template:list')
  AND NOT EXISTS (SELECT 1 FROM sys_menu x WHERE x.menu_code = CONCAT(m.menu_code, '-delete'));

-- ---------------------------------------------------------------------------
-- 4) 组件标识注册（动态路由由组件注册表驱动，不手写 import）
-- ---------------------------------------------------------------------------
INSERT INTO sys_menu_component (sub_code, component_key, component_path, path_type, label, sort_no, status, created_at)
SELECT 'school', 'SchoolAccountManage', 'system/AccountManagePage.vue', 'MENU', '账号管理', 90, 1, NOW()
WHERE NOT EXISTS (SELECT 1 FROM sys_menu_component WHERE sub_code = 'school' AND component_key = 'SchoolAccountManage');

INSERT INTO sys_menu_component (sub_code, component_key, component_path, path_type, label, sort_no, status, created_at)
SELECT 'school', 'SchoolRoleManage', 'system/RoleManagePage.vue', 'MENU', '角色管理', 91, 1, NOW()
WHERE NOT EXISTS (SELECT 1 FROM sys_menu_component WHERE sub_code = 'school' AND component_key = 'SchoolRoleManage');

-- ---------------------------------------------------------------------------
-- 5) 校务管理账号与模板角色
--    规范（schema_subsystem_admin_v2.sql §2）：平台模板 customer_id=1 + sub_code='school'，
--    主系统按 sys_customer_role 分配给已订阅校务的客户后，子系统 admin.list_roles 才能看到它。
--    客户自建角色（如「天津大学管理员」）由客户在主系统「角色管理」里新建，
--    归属 sub_code='school'，不在本脚本范围内；主系统不负责改写客户自有角色。
-- ---------------------------------------------------------------------------
-- 5.1 平台模板角色：不存在才建（唯一键 customer_id+role_code 保证幂等），不覆盖客户自有角色
INSERT IGNORE INTO sys_role
  (customer_id, sub_code, role_code, role_name, data_scope, sort_no, status, built_in, remark)
VALUES (1, 'school', 'school-admin', '校务管理员', 'ALL', 5, 1, 1, '主系统创建分配，子系统内只读');

-- 5.2 模板角色的授权按客户维度落库（内核 _load_permissions 按 rm.customer_id 过滤）：
--     平台运营方(customer_id=1)维度 + 已订阅校务的客户维度；未订阅校务的客户（如平台运营方）不灌。
--     有迹可查铁律：模板角色归属 customer_id=1（schema_customer.sql 已取消 0 归属），匹配口径须一致。
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 1, r.id, m.id FROM sys_role r JOIN sys_menu m ON m.sub_code = 'school' AND m.status = 1
WHERE r.role_code = 'school-admin' AND r.customer_id = 1 AND r.sub_code = 'school';

INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT cs.customer_id, r.id, m.id
  FROM sys_role r
  JOIN sys_customer_subsystem cs ON cs.sub_code = 'school' AND cs.enabled_flag = 1
   AND (cs.expires_at IS NULL OR cs.expires_at > NOW())
  JOIN sys_menu m ON m.sub_code = 'school' AND m.status = 1
 WHERE r.role_code = 'school-admin' AND r.customer_id = 1 AND r.sub_code = 'school';

-- 5.3 客户启用该模板角色（仅已订阅校务的客户），保证主系统分配时可通过 sys_customer_role 校验
INSERT IGNORE INTO sys_customer_role (customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag)
SELECT cs.customer_id, r.id, 'template', 'ALL', 5, 1
  FROM sys_role r
  JOIN sys_customer_subsystem cs ON cs.sub_code = 'school' AND cs.enabled_flag = 1
   AND (cs.expires_at IS NULL OR cs.expires_at > NOW())
 WHERE r.role_code = 'school-admin' AND r.customer_id = 1 AND r.sub_code = 'school';

-- 5.3.1 登记类型校正：平台运营方(customer_id=1)的模板角色登记一律为 template，
--       客户自建角色为 own。历史数据可能把模板登记成 own，这里幂等修正。
UPDATE sys_customer_role cr JOIN sys_role r ON r.id = cr.role_id
SET cr.role_kind = 'template'
WHERE r.customer_id = 1 AND r.built_in = 1 AND cr.role_kind <> 'template';

-- 5.4 账号归属修正：持有校务角色的账号归属校务并标记为子系统管理账号（子系统侧只读）
UPDATE users u JOIN sys_user_role ur ON ur.user_id = u.id
JOIN sys_role r ON r.id = ur.role_id
SET u.is_subsystem_admin = 1, u.sub_code = 'school'
WHERE r.role_code = 'school-admin' AND r.sub_code = 'school' AND u.is_subsystem_admin = 0;

-- 6) 平台超管（role_code='admin'）补齐校务系统管理权限码。
--    有迹可查铁律：admin 模板归属平台运营方(customer_id=1)，不再匹配 0。
-- 注意：PyMySQL 把 % 当占位符，LIKE 通配符须写成 %%。
INSERT IGNORE INTO sys_role_menu (role_id, customer_id, menu_id)
SELECT r.id, 1, m.id FROM sys_role r JOIN sys_menu m
  ON m.sub_code = 'school' AND m.permission_code LIKE 'school:system:%%'
WHERE r.role_code = 'admin' AND r.customer_id = 1;

-- ---------------------------------------------------------------------------
-- 7) 缓存失效
-- ---------------------------------------------------------------------------
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [2/2] SOURCE: sql/school/schema_school.sql
-- ------------------------------------------------------------------------
-- 智慧校园平台（school 子系统）全量幂等建表脚本
-- 由 backend/school/schema_def 元数据自动生成，请勿手工编辑。
-- 重新生成：cd backend && python3 -m school.gen_schema
-- 执行：mysql -u<user> -p<db> < backend/sql/school/schema_school.sql
--
-- 表总数：188 张（另复用平台已有表 7 张：users, sys_role, sys_user_role, sys_menu, sys_dict_type, sys_dict_item, sys_config）
-- 租户键：customer_id，对齐 sys_customer.id，与 platform/video/property 三个子系统一致
-- 公共字段：id / customer_id / campus_id / org_id / create_by / create_time /
--           update_by / update_time / del_flag / remark / ext_json

SET FOREIGN_KEY_CHECKS = 0;


-- ==================== D19 平台治理（school 自建）（10 张） ====================

CREATE TABLE IF NOT EXISTS `sys_campus` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `campus_code` VARCHAR(64) NOT NULL DEFAULT '',
  `campus_name` VARCHAR(128) NOT NULL DEFAULT '',
  `campus_short_name` VARCHAR(64) NOT NULL DEFAULT '',
  `campus_type` VARCHAR(32) NOT NULL DEFAULT 'MAIN',
  `address` VARCHAR(255) NOT NULL DEFAULT '',
  `contact_name` VARCHAR(64) NOT NULL DEFAULT '',
  `contact_phone` VARCHAR(32) NOT NULL DEFAULT '',
  `area_code` VARCHAR(32) NOT NULL DEFAULT '',
  `sort_no` INT NOT NULL DEFAULT 0,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sys_campus_customer_id_campus_code` (`customer_id`, `campus_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='校区档案';


CREATE TABLE IF NOT EXISTS `sys_org` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `org_code` VARCHAR(64) NOT NULL DEFAULT '',
  `org_name` VARCHAR(128) NOT NULL DEFAULT '',
  `org_type` VARCHAR(32) NOT NULL DEFAULT '',
  `parent_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `ancestor_path` VARCHAR(500) NOT NULL DEFAULT '',
  `dept_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `leader_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `stage_scope` VARCHAR(64) NOT NULL DEFAULT '',
  `sort_no` INT NOT NULL DEFAULT 0,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sys_org_customer_id_org_code` (`customer_id`, `org_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_org_parent` (`parent_id`, `status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学校组织架构';


CREATE TABLE IF NOT EXISTS `sys_org_member` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `org_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `member_type` VARCHAR(32) NOT NULL DEFAULT '',
  `member_role` VARCHAR(32) NOT NULL DEFAULT '',
  `is_primary` TINYINT(1) NOT NULL DEFAULT 0,
  `join_date` DATE,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sys_org_member_org_id_user_id_member_type` (`org_id`, `user_id`, `member_type`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_member_user` (`user_id`, `member_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='组织成员关系';


CREATE TABLE IF NOT EXISTS `sys_data_scope` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `role_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `scope_type` VARCHAR(32) NOT NULL DEFAULT '',
  `scope_value` VARCHAR(500) NOT NULL DEFAULT '',
  `resource_type` VARCHAR(64) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sys_data_scope_role_id_scope_type_resource_type` (`role_id`, `scope_type`, `resource_type`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='数据权限范围';


CREATE TABLE IF NOT EXISTS `sys_code_rule` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `rule_code` VARCHAR(64) NOT NULL DEFAULT '',
  `rule_name` VARCHAR(128) NOT NULL DEFAULT '',
  `prefix` VARCHAR(32) NOT NULL DEFAULT '',
  `date_format` VARCHAR(32) NOT NULL DEFAULT '',
  `seq_length` INT NOT NULL DEFAULT 4,
  `seq_reset` VARCHAR(16) NOT NULL DEFAULT 'DAY',
  `current_value` BIGINT NOT NULL DEFAULT 0,
  `resource_type` VARCHAR(64) NOT NULL DEFAULT '',
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sys_code_rule_customer_id_rule_code` (`customer_id`, `rule_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='编码规则';


CREATE TABLE IF NOT EXISTS `sys_job` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `job_name` VARCHAR(128) NOT NULL DEFAULT '',
  `job_group` VARCHAR(64) NOT NULL DEFAULT 'DEFAULT',
  `invoke_target` VARCHAR(255) NOT NULL DEFAULT '',
  `cron_expression` VARCHAR(64) NOT NULL DEFAULT '',
  `misfire_policy` VARCHAR(32) NOT NULL DEFAULT 'FIRE_NOW',
  `concurrent_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  `last_run_time` DATETIME,
  `next_run_time` DATETIME,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='定时任务';


CREATE TABLE IF NOT EXISTS `sys_file` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `file_name` VARCHAR(255) NOT NULL DEFAULT '',
  `file_path` VARCHAR(500) NOT NULL DEFAULT '',
  `file_size` BIGINT NOT NULL DEFAULT 0,
  `file_ext` VARCHAR(32) NOT NULL DEFAULT '',
  `content_type` VARCHAR(128) NOT NULL DEFAULT '',
  `biz_type` VARCHAR(64) NOT NULL DEFAULT '',
  `biz_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `checksum` VARCHAR(128) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_file_biz` (`biz_type`, `biz_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='附件档案';


CREATE TABLE IF NOT EXISTS `sys_template` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `template_code` VARCHAR(64) NOT NULL DEFAULT '',
  `template_name` VARCHAR(128) NOT NULL DEFAULT '',
  `template_type` VARCHAR(32) NOT NULL DEFAULT 'IMPORT',
  `resource_type` VARCHAR(64) NOT NULL DEFAULT '',
  `file_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `field_mapping` JSON,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sys_template_customer_id_template_code` (`customer_id`, `template_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='导入导出模板';


CREATE TABLE IF NOT EXISTS `sys_tenant_profile` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `school_code` VARCHAR(64) NOT NULL DEFAULT '',
  `school_name` VARCHAR(128) NOT NULL DEFAULT '',
  `school_type` VARCHAR(32) NOT NULL DEFAULT 'MIDDLE',
  `stage` VARCHAR(32) NOT NULL DEFAULT 'MIDDLE',
  `education_years` INT NOT NULL DEFAULT 3,
  `term_pattern` VARCHAR(20) NOT NULL DEFAULT 'SEMESTER',
  `week_start` TINYINT NOT NULL DEFAULT 1,
  `principal_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `slogan` VARCHAR(255) NOT NULL DEFAULT '',
  `logo_url` VARCHAR(500) NOT NULL DEFAULT '',
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sys_tenant_profile_customer_id_school_code` (`customer_id`, `school_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学校租户档案';


CREATE TABLE IF NOT EXISTS `sys_user_ext` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `person_no` VARCHAR(64) NOT NULL DEFAULT '',
  `person_type` VARCHAR(32) NOT NULL DEFAULT '',
  `stage` VARCHAR(32) NOT NULL DEFAULT '',
  `org_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `class_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `gender` VARCHAR(8) NOT NULL DEFAULT '',
  `birthday` DATE,
  `id_card` VARCHAR(64) NOT NULL DEFAULT '',
  `phone` VARCHAR(32) NOT NULL DEFAULT '',
  `email` VARCHAR(128) NOT NULL DEFAULT '',
  `id_card_masked` TINYINT(1) NOT NULL DEFAULT 1,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sys_user_ext_customer_id_user_id` (`customer_id`, `user_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_user_ext_type` (`person_type`, `status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='校园用户扩展档案';



-- ==================== D07/D08 空间主数据与一张图（8 张） ====================

CREATE TABLE IF NOT EXISTS `spc_building` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `building_code` VARCHAR(64) NOT NULL DEFAULT '',
  `building_name` VARCHAR(128) NOT NULL DEFAULT '',
  `campus_id_ref` INT UNSIGNED NOT NULL DEFAULT 0,
  `building_type` VARCHAR(32) NOT NULL DEFAULT 'TEACHING',
  `floor_count` INT NOT NULL DEFAULT 1,
  `basement_count` INT NOT NULL DEFAULT 0,
  `total_area` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `build_year` INT NOT NULL DEFAULT 0,
  `manager_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `sort_no` INT NOT NULL DEFAULT 0,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_spc_building_customer_id_building_code` (`customer_id`, `building_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_bldg_campus` (`campus_id_ref`, `status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='楼栋档案';


CREATE TABLE IF NOT EXISTS `spc_floor` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `building_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `floor_no` INT NOT NULL DEFAULT 0,
  `floor_name` VARCHAR(64) NOT NULL DEFAULT '',
  `floor_area` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `space_count` INT NOT NULL DEFAULT 0,
  `floor_plan_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `sort_no` INT NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_spc_floor_building_id_floor_no` (`building_id`, `floor_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_floor_bldg` (`building_id`, `floor_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='楼层档案';


CREATE TABLE IF NOT EXISTS `spc_space` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `space_code` VARCHAR(64) NOT NULL DEFAULT '',
  `space_name` VARCHAR(128) NOT NULL DEFAULT '',
  `campus_id_ref` INT UNSIGNED NOT NULL DEFAULT 0,
  `building_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `floor_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `space_type` VARCHAR(32) NOT NULL DEFAULT 'CLASSROOM',
  `capacity` INT NOT NULL DEFAULT 0,
  `area` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `seat_layout` JSON,
  `teaching_stage` VARCHAR(64) NOT NULL DEFAULT '',
  `is_seatable` TINYINT(1) NOT NULL DEFAULT 1,
  `is_bookable` TINYINT(1) NOT NULL DEFAULT 1,
  `is_reservable` TINYINT(1) NOT NULL DEFAULT 1,
  `has_multimedia` TINYINT(1) NOT NULL DEFAULT 0,
  `ac_count` INT NOT NULL DEFAULT 0,
  `owner_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_spc_space_customer_id_space_code` (`customer_id`, `space_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_space_type` (`space_type`, `status`),
  KEY `idx_space_floor` (`floor_id`),
  KEY `idx_space_campus` (`campus_id_ref`, `status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='空间主数据（教室 / 房间）';


CREATE TABLE IF NOT EXISTS `spc_space_equip` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `equip_type` VARCHAR(32) NOT NULL DEFAULT '',
  `equip_name` VARCHAR(128) NOT NULL DEFAULT '',
  `equip_code` VARCHAR(64) NOT NULL DEFAULT '',
  `quantity` INT NOT NULL DEFAULT 1,
  `manufacturer` VARCHAR(128) NOT NULL DEFAULT '',
  `install_date` DATE,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_equip_space` (`space_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='空间设备绑定';


CREATE TABLE IF NOT EXISTS `spc_floor_plan` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `building_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `floor_no` INT NOT NULL DEFAULT 0,
  `plan_name` VARCHAR(128) NOT NULL DEFAULT '',
  `plan_url` VARCHAR(500) NOT NULL DEFAULT '',
  `svg_content` MEDIUMTEXT,
  `width` DECIMAL(10,2) NOT NULL DEFAULT 0,
  `height` DECIMAL(10,2) NOT NULL DEFAULT 0,
  `version_no` INT NOT NULL DEFAULT 1,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_plan_bldg` (`building_id`, `floor_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='楼层平面图';


CREATE TABLE IF NOT EXISTS `spc_booking` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `booking_no` VARCHAR(64) NOT NULL DEFAULT '',
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `apply_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `activity_title` VARCHAR(255) NOT NULL DEFAULT '',
  `booking_type` VARCHAR(32) NOT NULL DEFAULT 'CLASS',
  `start_time` DATETIME DEFAULT NULL,
  `end_time` DATETIME DEFAULT NULL,
  `head_count` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  `approve_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `approve_time` DATETIME,
  `approve_opinion` VARCHAR(500) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_spc_booking_customer_id_booking_no` (`customer_id`, `booking_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_booking_space` (`space_id`, `start_time`),
  KEY `idx_booking_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='空间预约记录';


CREATE TABLE IF NOT EXISTS `spc_booking_apply` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `apply_no` VARCHAR(64) NOT NULL DEFAULT '',
  `booking_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `apply_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `apply_title` VARCHAR(255) NOT NULL DEFAULT '',
  `apply_reason` VARCHAR(1000) NOT NULL DEFAULT '',
  `start_time` DATETIME DEFAULT NULL,
  `end_time` DATETIME DEFAULT NULL,
  `flow_instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_spc_booking_apply_customer_id_apply_no` (`customer_id`, `apply_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='空间预约申请单';


CREATE TABLE IF NOT EXISTS `spc_energy_reading` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `meter_code` VARCHAR(64) NOT NULL DEFAULT '',
  `meter_type` VARCHAR(32) NOT NULL DEFAULT '',
  `read_month` DATE DEFAULT NULL,
  `read_value` DECIMAL(14,3) NOT NULL DEFAULT 0,
  `unit` VARCHAR(16) NOT NULL DEFAULT 'kWh',
  `prev_value` DECIMAL(14,3) NOT NULL DEFAULT 0,
  `usage_value` DECIMAL(14,3) NOT NULL DEFAULT 0,
  `fee_amount` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_spc_energy_reading_customer_id_meter_code_read_month` (`customer_id`, `meter_code`, `read_month`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_energy_month` (`read_month`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='能耗抄表记录';



-- ==================== D02 教务管理（23 张） ====================

CREATE TABLE IF NOT EXISTS `edu_term` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `term_code` VARCHAR(64) NOT NULL DEFAULT '',
  `term_name` VARCHAR(128) NOT NULL DEFAULT '',
  `academic_year` VARCHAR(32) NOT NULL DEFAULT '',
  `term_seq` INT NOT NULL DEFAULT 1,
  `start_date` DATE DEFAULT NULL,
  `end_date` DATE DEFAULT NULL,
  `total_weeks` INT NOT NULL DEFAULT 20,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PLANNED',
  `is_current` TINYINT(1) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_term_customer_id_term_code` (`customer_id`, `term_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学年学期';


CREATE TABLE IF NOT EXISTS `edu_plan` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `plan_code` VARCHAR(64) NOT NULL DEFAULT '',
  `plan_name` VARCHAR(128) NOT NULL DEFAULT '',
  `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `stage` VARCHAR(32) NOT NULL DEFAULT '',
  `total_hours` INT NOT NULL DEFAULT 0,
  `total_credit` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `plan_type` VARCHAR(32) NOT NULL DEFAULT 'COURSE',
  `status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_plan_customer_id_plan_code` (`customer_id`, `plan_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教学计划';


CREATE TABLE IF NOT EXISTS `edu_course` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `course_code` VARCHAR(64) NOT NULL DEFAULT '',
  `course_name` VARCHAR(128) NOT NULL DEFAULT '',
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `course_type` VARCHAR(32) NOT NULL DEFAULT 'REQUIRED',
  `credit` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `total_hours` INT NOT NULL DEFAULT 0,
  `theory_hours` INT NOT NULL DEFAULT 0,
  `practice_hours` INT NOT NULL DEFAULT 0,
  `teacher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `stage` VARCHAR(32) NOT NULL DEFAULT '',
  `nature` VARCHAR(32) NOT NULL DEFAULT '',
  `assessment_type` VARCHAR(32) NOT NULL DEFAULT 'EXAM',
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_course_customer_id_course_code` (`customer_id`, `course_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_course_org` (`org_id_ref`, `status`),
  KEY `idx_course_name` (`course_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='课程档案';


CREATE TABLE IF NOT EXISTS `edu_class` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `class_code` VARCHAR(64) NOT NULL DEFAULT '',
  `class_name` VARCHAR(128) NOT NULL DEFAULT '',
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `stage` VARCHAR(32) NOT NULL DEFAULT '',
  `grade_name` VARCHAR(64) NOT NULL DEFAULT '',
  `homeroom_teacher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `assistant_teacher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `student_count` INT NOT NULL DEFAULT 0,
  `counselor_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `is_dormitory` TINYINT(1) NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_class_customer_id_class_code` (`customer_id`, `class_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_class_org` (`org_id_ref`, `status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='班级档案';


CREATE TABLE IF NOT EXISTS `edu_class_course` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `class_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `course_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `teacher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `weekly_hours` INT NOT NULL DEFAULT 0,
  `course_hours` INT NOT NULL DEFAULT 0,
  `credit` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `class_type` VARCHAR(32) NOT NULL DEFAULT 'REGULAR',
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_class_course_class_id_course_id_term_id` (`class_id`, `course_id`, `term_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_cc_class` (`class_id`, `term_id`),
  KEY `idx_cc_teacher` (`teacher_id`, `term_id`),
  KEY `idx_cc_course` (`course_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='班级开课计划（班级-课程-教师）';


CREATE TABLE IF NOT EXISTS `edu_period` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `period_seq` INT NOT NULL DEFAULT 0,
  `period_name` VARCHAR(64) NOT NULL DEFAULT '',
  `start_time` TIME DEFAULT NULL,
  `end_time` TIME DEFAULT NULL,
  `is_afternoon` TINYINT(1) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_period_term_id_period_seq` (`term_id`, `period_seq`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='节次定义';


CREATE TABLE IF NOT EXISTS `edu_schedule` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `class_course_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `period_seq` INT NOT NULL DEFAULT 0,
  `weekday` INT NOT NULL DEFAULT 0,
  `week_start` INT NOT NULL DEFAULT 1,
  `week_end` INT NOT NULL DEFAULT 1,
  `single_week` TINYINT(1) NOT NULL DEFAULT 0,
  `teacher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `course_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `class_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'NORMAL',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_sched_class` (`class_id`, `term_id`, `weekday`),
  KEY `idx_sched_teacher` (`teacher_id`, `term_id`, `weekday`),
  KEY `idx_sched_space` (`space_id`, `term_id`, `weekday`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='课表';


CREATE TABLE IF NOT EXISTS `edu_schedule_change` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `schedule_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `change_type` VARCHAR(32) NOT NULL DEFAULT '',
  `target_schedule_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `origin_period_seq` INT NOT NULL DEFAULT 0,
  `origin_weekday` INT NOT NULL DEFAULT 0,
  `target_period_seq` INT NOT NULL DEFAULT 0,
  `target_weekday` INT NOT NULL DEFAULT 0,
  `target_space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `apply_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `change_reason` VARCHAR(500) NOT NULL DEFAULT '',
  `change_date` DATE DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_schg_sched` (`schedule_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='调课记录';


CREATE TABLE IF NOT EXISTS `edu_substitution` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `schedule_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `substitute_teacher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `original_teacher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `sub_date` DATE DEFAULT NULL,
  `sub_reason` VARCHAR(500) NOT NULL DEFAULT '',
  `confirm_status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_sub_sched` (`schedule_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='代课记录';


CREATE TABLE IF NOT EXISTS `edu_exam_plan` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `exam_code` VARCHAR(64) NOT NULL DEFAULT '',
  `exam_name` VARCHAR(128) NOT NULL DEFAULT '',
  `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `exam_type` VARCHAR(32) NOT NULL DEFAULT 'MIDTERM',
  `exam_date` DATE DEFAULT NULL,
  `start_time` TIME DEFAULT NULL,
  `end_time` TIME DEFAULT NULL,
  `duration` INT NOT NULL DEFAULT 90,
  `total_score` DECIMAL(6,2) NOT NULL DEFAULT 100,
  `pass_score` DECIMAL(6,2) NOT NULL DEFAULT 60,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PLANNED',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_exam_plan_customer_id_exam_code` (`customer_id`, `exam_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='考试计划';


CREATE TABLE IF NOT EXISTS `edu_exam_room` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `exam_plan_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `exam_date` DATE DEFAULT NULL,
  `invigilator_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `seat_count` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PLANNED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_exroom_plan` (`exam_plan_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='考场安排';


CREATE TABLE IF NOT EXISTS `edu_exam_arrange` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `exam_plan_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `exam_room_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `class_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `seat_no` INT NOT NULL DEFAULT 0,
  `absent_reason` VARCHAR(255) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'NORMAL',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_exam_arrange_exam_plan_id_student_id` (`exam_plan_id`, `student_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_exarr_plan` (`exam_plan_id`),
  KEY `idx_exarr_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='考生名单';


CREATE TABLE IF NOT EXISTS `edu_score` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `class_course_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `course_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `class_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `total_score` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `credit` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `grade_point` DECIMAL(4,2) NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  `recorder_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `audit_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `audit_time` DATETIME,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_score_class_course_id_student_id` (`class_course_id`, `student_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_score_cc` (`class_course_id`),
  KEY `idx_score_student` (`student_id`, `term_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='成绩总表';


CREATE TABLE IF NOT EXISTS `edu_score_item` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `score_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `item_name` VARCHAR(64) NOT NULL DEFAULT '',
  `item_score` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `item_weight` DECIMAL(5,2) NOT NULL DEFAULT 0,
  `item_seq` INT NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_scoreitem_score` (`score_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='成绩分项';


CREATE TABLE IF NOT EXISTS `edu_score_rule` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `rule_name` VARCHAR(128) NOT NULL DEFAULT '',
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `stage` VARCHAR(32) NOT NULL DEFAULT '',
  `item_config` JSON,
  `pass_line` DECIMAL(6,2) NOT NULL DEFAULT 60,
  `absence_policy` VARCHAR(32) NOT NULL DEFAULT 'ZERO',
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='成绩核算规则';


CREATE TABLE IF NOT EXISTS `edu_textbook` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `isbn` VARCHAR(64) NOT NULL DEFAULT '',
  `book_name` VARCHAR(255) NOT NULL DEFAULT '',
  `author` VARCHAR(128) NOT NULL DEFAULT '',
  `publisher` VARCHAR(128) NOT NULL DEFAULT '',
  `price` DECIMAL(10,2) NOT NULL DEFAULT 0,
  `course_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `class_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `order_qty` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PLANNED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_textbook_course` (`course_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教材教辅';


CREATE TABLE IF NOT EXISTS `edu_workload` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `teacher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `workload_type` VARCHAR(32) NOT NULL DEFAULT 'TEACHING',
  `course_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `class_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `class_count` INT NOT NULL DEFAULT 0,
  `student_count` INT NOT NULL DEFAULT 0,
  `workload` DECIMAL(10,2) NOT NULL DEFAULT 0,
  `audit_status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_workload_teacher` (`teacher_id`, `term_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教学工作量';


CREATE TABLE IF NOT EXISTS `edu_lesson_visit` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `schedule_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `visit_teacher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `visited_teacher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `visit_date` DATE DEFAULT NULL,
  `visit_period_seq` INT NOT NULL DEFAULT 0,
  `rating_score` DECIMAL(5,2) NOT NULL DEFAULT 0,
  `comment_text` VARCHAR(2000) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_visit_sched` (`schedule_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='听课评课';


CREATE TABLE IF NOT EXISTS `edu_course_eval` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `class_course_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `teaching_score` DECIMAL(5,2) NOT NULL DEFAULT 0,
  `content_score` DECIMAL(5,2) NOT NULL DEFAULT 0,
  `attitude_score` DECIMAL(5,2) NOT NULL DEFAULT 0,
  `total_score` DECIMAL(5,2) NOT NULL DEFAULT 0,
  `comment_text` VARCHAR(1000) NOT NULL DEFAULT '',
  `is_anonymous` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_course_eval_class_course_id_student_id` (`class_course_id`, `student_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='课程评价';


CREATE TABLE IF NOT EXISTS `edu_enrollment` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `class_course_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `enroll_type` VARCHAR(32) NOT NULL DEFAULT 'CHOOSE',
  `score` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'ENROLLED',
  `enroll_time` DATETIME,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_enrollment_student_id_class_course_id` (`student_id`, `class_course_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_enroll_student` (`student_id`, `term_id`),
  KEY `idx_enroll_cc` (`class_course_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='选课记录';


CREATE TABLE IF NOT EXISTS `edu_credit_ledger` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `course_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `credit` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `grade_point` DECIMAL(4,2) NOT NULL DEFAULT 0,
  `earned_flag` TINYINT(1) NOT NULL DEFAULT 1,
  `source_type` VARCHAR(32) NOT NULL DEFAULT 'COURSE',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_credit_student` (`student_id`, `term_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学分台账';


CREATE TABLE IF NOT EXISTS `edu_program` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `program_code` VARCHAR(64) NOT NULL DEFAULT '',
  `program_name` VARCHAR(128) NOT NULL DEFAULT '',
  `stage` VARCHAR(32) NOT NULL DEFAULT '',
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `major_code` VARCHAR(64) NOT NULL DEFAULT '',
  `total_credit` DECIMAL(8,2) NOT NULL DEFAULT 0,
  `course_config` JSON,
  `effective_date` DATE,
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_program_customer_id_program_code` (`customer_id`, `program_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='培养方案';


CREATE TABLE IF NOT EXISTS `edu_graduation_check` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `program_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `required_credit` DECIMAL(8,2) NOT NULL DEFAULT 0,
  `earned_credit` DECIMAL(8,2) NOT NULL DEFAULT 0,
  `required_course_count` INT NOT NULL DEFAULT 0,
  `earned_course_count` INT NOT NULL DEFAULT 0,
  `fail_count` INT NOT NULL DEFAULT 0,
  `check_status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  `check_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `check_time` DATETIME,
  `check_opinion` VARCHAR(500) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_grad_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='毕业资格审核';



-- ==================== D03 学工与学生管理（16 张） ====================

CREATE TABLE IF NOT EXISTS `stu_student` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_no` VARCHAR(64) NOT NULL DEFAULT '',
  `student_name` VARCHAR(128) NOT NULL DEFAULT '',
  `gender` VARCHAR(8) NOT NULL DEFAULT '',
  `birthday` DATE,
  `id_card` VARCHAR(64) NOT NULL DEFAULT '',
  `id_card_masked` TINYINT(1) NOT NULL DEFAULT 1,
  `student_type` VARCHAR(32) NOT NULL DEFAULT 'REGULAR',
  `stage` VARCHAR(32) NOT NULL DEFAULT '',
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `class_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `enroll_date` DATE,
  `enroll_grade` VARCHAR(64) NOT NULL DEFAULT '',
  `enroll_status` VARCHAR(32) NOT NULL DEFAULT 'ENROLLED',
  `supervisor_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `dorm_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `bed_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `phone` VARCHAR(32) NOT NULL DEFAULT '',
  `email` VARCHAR(128) NOT NULL DEFAULT '',
  `address` VARCHAR(255) NOT NULL DEFAULT '',
  `nation` VARCHAR(32) NOT NULL DEFAULT '',
  `political_status` VARCHAR(32) NOT NULL DEFAULT '',
  `health_note` VARCHAR(500) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_stu_student_customer_id_student_no` (`customer_id`, `student_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_stu_class` (`class_id`, `enroll_status`),
  KEY `idx_stu_name` (`student_name`),
  KEY `idx_stu_no` (`student_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学生档案';


CREATE TABLE IF NOT EXISTS `stu_guardian_relation` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `guardian_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `relation_type` VARCHAR(32) NOT NULL DEFAULT '',
  `guardian_name` VARCHAR(128) NOT NULL DEFAULT '',
  `guardian_phone` VARCHAR(32) NOT NULL DEFAULT '',
  `is_main` TINYINT(1) NOT NULL DEFAULT 0,
  `can_query_score` TINYINT(1) NOT NULL DEFAULT 1,
  `can_consume` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_stu_guardian_relation_student_id_guardian_user_id` (`student_id`, `guardian_user_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_guard_student` (`student_id`),
  KEY `idx_guard_user` (`guardian_user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='家长绑定关系';


CREATE TABLE IF NOT EXISTS `stu_status_change` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `change_type` VARCHAR(32) NOT NULL DEFAULT '',
  `before_value` VARCHAR(500) NOT NULL DEFAULT '',
  `after_value` VARCHAR(500) NOT NULL DEFAULT '',
  `reason` VARCHAR(1000) NOT NULL DEFAULT '',
  `effective_date` DATE DEFAULT NULL,
  `flow_instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `apply_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'SUBMITTED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_status_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学籍异动记录';


CREATE TABLE IF NOT EXISTS `stu_class` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `class_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `seat_no` INT NOT NULL DEFAULT 0,
  `join_date` DATE,
  `is_leader` TINYINT(1) NOT NULL DEFAULT 0,
  `duty` VARCHAR(64) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_stu_class_class_id_student_id` (`class_id`, `student_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_stuclass_class` (`class_id`),
  KEY `idx_stuclass_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='班级成员';


CREATE TABLE IF NOT EXISTS `stu_attendance` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `class_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `attend_date` DATE DEFAULT NULL,
  `period_seq` INT NOT NULL DEFAULT 0,
  `attend_type` VARCHAR(32) NOT NULL DEFAULT '',
  `check_source` VARCHAR(32) NOT NULL DEFAULT 'MANUAL',
  `leave_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `course_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `checked_by` INT UNSIGNED NOT NULL DEFAULT 0,
  `check_time` DATETIME,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_att_student_date` (`student_id`, `attend_date`),
  KEY `idx_att_class_date` (`class_id`, `attend_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='考勤记录';


CREATE TABLE IF NOT EXISTS `stu_leave` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `leave_no` VARCHAR(64) NOT NULL DEFAULT '',
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `leave_type` VARCHAR(32) NOT NULL DEFAULT '',
  `start_time` DATETIME DEFAULT NULL,
  `end_time` DATETIME DEFAULT NULL,
  `leave_days` DECIMAL(5,1) NOT NULL DEFAULT 0,
  `reason` VARCHAR(1000) NOT NULL DEFAULT '',
  `approver_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `approve_status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  `approve_time` DATETIME,
  `flow_instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_stu_leave_customer_id_leave_no` (`customer_id`, `leave_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_leave_student` (`student_id`),
  KEY `idx_leave_status` (`approve_status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='请假记录';


CREATE TABLE IF NOT EXISTS `stu_award` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `award_name` VARCHAR(128) NOT NULL DEFAULT '',
  `award_level` VARCHAR(32) NOT NULL DEFAULT 'SCHOOL',
  `award_level_code` VARCHAR(32) NOT NULL DEFAULT '',
  `award_type` VARCHAR(32) NOT NULL DEFAULT 'HONOR',
  `award_date` DATE DEFAULT NULL,
  `issuer` VARCHAR(128) NOT NULL DEFAULT '',
  `award_grade` VARCHAR(128) NOT NULL DEFAULT '',
  `certificate_no` VARCHAR(64) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'CONFIRMED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_award_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='奖励记录';


CREATE TABLE IF NOT EXISTS `stu_punish` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `punish_name` VARCHAR(128) NOT NULL DEFAULT '',
  `punish_type` VARCHAR(32) NOT NULL DEFAULT '',
  `punish_level` VARCHAR(32) NOT NULL DEFAULT '',
  `punish_date` DATE DEFAULT NULL,
  `effective_date` DATE,
  `issuer` VARCHAR(128) NOT NULL DEFAULT '',
  `reason` VARCHAR(1000) NOT NULL DEFAULT '',
  `revoke_date` DATE,
  `revoke_reason` VARCHAR(500) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_punish_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='处分记录';


CREATE TABLE IF NOT EXISTS `stu_appeal` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `punish_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `appeal_reason` VARCHAR(1000) NOT NULL DEFAULT '',
  `evidence_url` VARCHAR(500) NOT NULL DEFAULT '',
  `flow_instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `appeal_status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  `result_opinion` VARCHAR(1000) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_appeal_punish` (`punish_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='处分申诉';


CREATE TABLE IF NOT EXISTS `stu_aid_family` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `family_code` VARCHAR(64) NOT NULL DEFAULT '',
  `household_type` VARCHAR(32) NOT NULL DEFAULT 'GENERAL',
  `annual_income` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `household_size` INT NOT NULL DEFAULT 0,
  `parent_employed` TINYINT(1) NOT NULL DEFAULT 1,
  `is_poverty` TINYINT(1) NOT NULL DEFAULT 0,
  `verify_level` VARCHAR(32) NOT NULL DEFAULT '',
  `verify_date` DATE,
  `verify_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_stu_aid_family_student_id` (`student_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='家庭情况档案';


CREATE TABLE IF NOT EXISTS `stu_aid_grant` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `aid_type` VARCHAR(32) NOT NULL DEFAULT '',
  `aid_name` VARCHAR(128) NOT NULL DEFAULT '',
  `grant_amount` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `grant_date` DATE DEFAULT NULL,
  `grant_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `grade_name` VARCHAR(64) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'GRANTED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_aidgrant_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资助发放记录';


CREATE TABLE IF NOT EXISTS `stu_aid_work` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `work_type` VARCHAR(32) NOT NULL DEFAULT '',
  `work_content` VARCHAR(1000) NOT NULL DEFAULT '',
  `work_date` DATE DEFAULT NULL,
  `worker_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `participator` VARCHAR(500) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_aidwork_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资助工作过程记录';


CREATE TABLE IF NOT EXISTS `stu_psych_record` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `record_type` VARCHAR(32) NOT NULL DEFAULT '',
  `consult_date` DATE DEFAULT NULL,
  `consult_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `risk_level` VARCHAR(32) NOT NULL DEFAULT 'LOW',
  `content` VARCHAR(2000) NOT NULL DEFAULT '',
  `advice` VARCHAR(1000) NOT NULL DEFAULT '',
  `next_follow_date` DATE,
  `is_confidential` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_psych_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='心理健康档案';


CREATE TABLE IF NOT EXISTS `stu_psych_assess` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `assess_name` VARCHAR(128) NOT NULL DEFAULT '',
  `assess_date` DATE DEFAULT NULL,
  `total_score` DECIMAL(8,2) NOT NULL DEFAULT 0,
  `level_name` VARCHAR(32) NOT NULL DEFAULT '',
  `dimension_result` JSON,
  `suggest` VARCHAR(1000) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_psychassess_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='心理测评结果';


CREATE TABLE IF NOT EXISTS `stu_moral_score` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `score_date` DATE DEFAULT NULL,
  `dimension` VARCHAR(64) NOT NULL DEFAULT '',
  `item_name` VARCHAR(128) NOT NULL DEFAULT '',
  `score_value` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `recorder_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `evidence_url` VARCHAR(500) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_moral_student` (`student_id`, `term_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='德育量化评分';


CREATE TABLE IF NOT EXISTS `stu_evaluation` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `eval_date` DATE DEFAULT NULL,
  `dimension` VARCHAR(64) NOT NULL DEFAULT '',
  `self_score` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `peer_score` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `teacher_score` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `final_score` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `comment_text` VARCHAR(1000) NOT NULL DEFAULT '',
  `evaluator_id` INT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_eval_student` (`student_id`, `term_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='综合素质评价';



-- ==================== D03 宿舍住宿（5 张） ====================

CREATE TABLE IF NOT EXISTS `drm_building` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `dorm_code` VARCHAR(64) NOT NULL DEFAULT '',
  `dorm_name` VARCHAR(128) NOT NULL DEFAULT '',
  `campus_id_ref` INT UNSIGNED NOT NULL DEFAULT 0,
  `gender_type` VARCHAR(16) NOT NULL DEFAULT 'MALE',
  `floor_count` INT NOT NULL DEFAULT 1,
  `room_count` INT NOT NULL DEFAULT 0,
  `bed_count` INT NOT NULL DEFAULT 0,
  `manager_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `sort_no` INT NOT NULL DEFAULT 0,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_drm_building_customer_id_dorm_code` (`customer_id`, `dorm_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='宿舍楼';


CREATE TABLE IF NOT EXISTS `drm_room` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `dorm_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `room_no` VARCHAR(32) NOT NULL DEFAULT '',
  `room_name` VARCHAR(128) NOT NULL DEFAULT '',
  `floor_no` INT NOT NULL DEFAULT 1,
  `capacity` INT NOT NULL DEFAULT 4,
  `bed_count` INT NOT NULL DEFAULT 0,
  `room_type` VARCHAR(32) NOT NULL DEFAULT 'STANDARD',
  `has_aircon` TINYINT(1) NOT NULL DEFAULT 0,
  `has_bathroom` TINYINT(1) NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'AVAILABLE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_drm_room_dorm_id_room_no` (`dorm_id`, `room_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_drmroom_dorm` (`dorm_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='宿舍房间';


CREATE TABLE IF NOT EXISTS `drm_bed` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `room_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `bed_no` VARCHAR(32) NOT NULL DEFAULT '',
  `occupant_student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'FREE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_drm_bed_room_id_bed_no` (`room_id`, `bed_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_bed_room` (`room_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='床位';


CREATE TABLE IF NOT EXISTS `stu_checkin` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `bed_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `room_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `checkin_date` DATE DEFAULT NULL,
  `checkout_date` DATE,
  `checkin_type` VARCHAR(32) NOT NULL DEFAULT 'MOVE_IN',
  `operator_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_checkin_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='住宿登记';


CREATE TABLE IF NOT EXISTS `drm_leave_apply` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `start_date` DATE DEFAULT NULL,
  `end_date` DATE DEFAULT NULL,
  `reason` VARCHAR(1000) NOT NULL DEFAULT '',
  `flow_instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_drmleave_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='留宿申请';



-- ==================== D04 科研与导师制（13 张） ====================

CREATE TABLE IF NOT EXISTS `res_project` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `project_code` VARCHAR(64) NOT NULL DEFAULT '',
  `project_name` VARCHAR(255) NOT NULL DEFAULT '',
  `project_type` VARCHAR(32) NOT NULL DEFAULT 'NATIONAL',
  `leader_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `member_ids` VARCHAR(1000) NOT NULL DEFAULT '',
  `start_date` DATE DEFAULT NULL,
  `end_date` DATE DEFAULT NULL,
  `total_amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PREPARING',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_res_project_customer_id_project_code` (`customer_id`, `project_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='科研项目';


CREATE TABLE IF NOT EXISTS `res_fund` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `project_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `fund_type` VARCHAR(32) NOT NULL DEFAULT '',
  `amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `fund_date` DATE DEFAULT NULL,
  `voucher_no` VARCHAR(64) NOT NULL DEFAULT '',
  `handler_id` INT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_fund_project` (`project_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='科研经费';


CREATE TABLE IF NOT EXISTS `res_expense` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `project_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `expense_type` VARCHAR(32) NOT NULL DEFAULT '',
  `amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `expense_date` DATE DEFAULT NULL,
  `voucher_no` VARCHAR(64) NOT NULL DEFAULT '',
  `auditor_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_expense_project` (`project_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='科研经费支出明细';


CREATE TABLE IF NOT EXISTS `res_achievement` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `achievement_name` VARCHAR(255) NOT NULL DEFAULT '',
  `achievement_type` VARCHAR(32) NOT NULL DEFAULT '',
  `project_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `first_author_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `author_ids` VARCHAR(1000) NOT NULL DEFAULT '',
  `publish_date` DATE DEFAULT NULL,
  `journal_name` VARCHAR(255) NOT NULL DEFAULT '',
  `level_name` VARCHAR(32) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'CONFIRMED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_ach_project` (`project_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='科研成果';


CREATE TABLE IF NOT EXISTS `res_lab` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `lab_code` VARCHAR(64) NOT NULL DEFAULT '',
  `lab_name` VARCHAR(128) NOT NULL DEFAULT '',
  `lab_type` VARCHAR(32) NOT NULL DEFAULT '',
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `director_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `open_flag` TINYINT(1) NOT NULL DEFAULT 1,
  `equipment_count` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_res_lab_customer_id_lab_code` (`customer_id`, `lab_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='实验室与科研平台';


CREATE TABLE IF NOT EXISTS `res_supervisor` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `teacher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `title` VARCHAR(64) NOT NULL DEFAULT '',
  `supervisor_type` VARCHAR(32) NOT NULL DEFAULT '',
  `student_capacity` INT NOT NULL DEFAULT 0,
  `current_count` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_res_supervisor_customer_id_teacher_id` (`customer_id`, `teacher_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='导师信息';


CREATE TABLE IF NOT EXISTS `res_thesis_topic` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `topic_name` VARCHAR(255) NOT NULL DEFAULT '',
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `supervisor_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `topic_type` VARCHAR(32) NOT NULL DEFAULT 'UNDERGRADUATE',
  `select_date` DATE DEFAULT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT 'OPEN',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_topic_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学位论文选题';


CREATE TABLE IF NOT EXISTS `res_defense` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `topic_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `defense_date` DATE DEFAULT NULL,
  `defense_place` VARCHAR(255) NOT NULL DEFAULT '',
  `committee_ids` VARCHAR(1000) NOT NULL DEFAULT '',
  `score` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `opinion` VARCHAR(1000) NOT NULL DEFAULT '',
  `result` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_defense_topic` (`topic_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='论文答辩';


CREATE TABLE IF NOT EXISTS `emp_intention` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `job_type` VARCHAR(32) NOT NULL DEFAULT '',
  `industry` VARCHAR(128) NOT NULL DEFAULT '',
  `position` VARCHAR(128) NOT NULL DEFAULT '',
  `city` VARCHAR(64) NOT NULL DEFAULT '',
  `salary_expect` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `unit_name` VARCHAR(255) NOT NULL DEFAULT '',
  `update_date` DATE DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_intention_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='就业意向';


CREATE TABLE IF NOT EXISTS `emp_employment` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `unit_name` VARCHAR(255) NOT NULL DEFAULT '',
  `unit_nature` VARCHAR(32) NOT NULL DEFAULT 'OTHER',
  `unit_industry` VARCHAR(128) NOT NULL DEFAULT '',
  `unit_city` VARCHAR(64) NOT NULL DEFAULT '',
  `position` VARCHAR(128) NOT NULL DEFAULT '',
  `employ_date` DATE DEFAULT NULL,
  `contract_type` VARCHAR(32) NOT NULL DEFAULT 'LABOR',
  `salary` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `is_matched` TINYINT(1) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_employ_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='就业去向登记';


CREATE TABLE IF NOT EXISTS `emp_recruit` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `recruit_title` VARCHAR(255) NOT NULL DEFAULT '',
  `unit_name` VARCHAR(255) NOT NULL DEFAULT '',
  `unit_nature` VARCHAR(32) NOT NULL DEFAULT 'OTHER',
  `industry` VARCHAR(128) NOT NULL DEFAULT '',
  `city` VARCHAR(64) NOT NULL DEFAULT '',
  `position_count` INT NOT NULL DEFAULT 0,
  `job_description` TEXT,
  `salary_range` VARCHAR(128) NOT NULL DEFAULT '',
  `publish_date` DATE DEFAULT NULL,
  `expire_date` DATE,
  `contact_name` VARCHAR(64) NOT NULL DEFAULT '',
  `contact_phone` VARCHAR(32) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'PUBLISHED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_recruit_status` (`status`, `publish_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='招聘信息';


CREATE TABLE IF NOT EXISTS `emp_agreement` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `recruit_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `unit_name` VARCHAR(255) NOT NULL DEFAULT '',
  `agreement_no` VARCHAR(64) NOT NULL DEFAULT '',
  `sign_date` DATE DEFAULT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_agreement_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='三方协议';


CREATE TABLE IF NOT EXISTS `emp_dispatch` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `unit_name` VARCHAR(255) NOT NULL DEFAULT '',
  `position` VARCHAR(128) NOT NULL DEFAULT '',
  `mentor_name` VARCHAR(64) NOT NULL DEFAULT '',
  `mentor_phone` VARCHAR(32) NOT NULL DEFAULT '',
  `start_date` DATE DEFAULT NULL,
  `end_date` DATE DEFAULT NULL,
  `check_status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  `check_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_dispatch_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='派遣与实习管理';



-- ==================== D05 招生与入学（6 张） ====================

CREATE TABLE IF NOT EXISTS `adm_plan` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `plan_code` VARCHAR(64) NOT NULL DEFAULT '',
  `plan_name` VARCHAR(128) NOT NULL DEFAULT '',
  `plan_type` VARCHAR(32) NOT NULL DEFAULT '',
  `stage` VARCHAR(32) NOT NULL DEFAULT '',
  `enroll_year` INT NOT NULL DEFAULT 0,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `major_code` VARCHAR(64) NOT NULL DEFAULT '',
  `major_name` VARCHAR(128) NOT NULL DEFAULT '',
  `plan_count` INT NOT NULL DEFAULT 0,
  `tuition` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `start_date` DATE DEFAULT NULL,
  `end_date` DATE DEFAULT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PLANNED',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_adm_plan_customer_id_plan_code` (`customer_id`, `plan_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='招生计划';


CREATE TABLE IF NOT EXISTS `adm_enroll` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `plan_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `candidate_no` VARCHAR(64) NOT NULL DEFAULT '',
  `candidate_name` VARCHAR(128) NOT NULL DEFAULT '',
  `gender` VARCHAR(8) NOT NULL DEFAULT '',
  `id_card` VARCHAR(64) NOT NULL DEFAULT '',
  `phone` VARCHAR(32) NOT NULL DEFAULT '',
  `source_school` VARCHAR(255) NOT NULL DEFAULT '',
  `score` DECIMAL(8,2) NOT NULL DEFAULT 0,
  `volunteer_no` INT NOT NULL DEFAULT 0,
  `register_date` DATETIME DEFAULT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT 'SUBMITTED',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_adm_enroll_candidate_no_plan_id` (`candidate_no`, `plan_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_enroll_plan` (`plan_id`, `status`),
  KEY `idx_enroll_candidate` (`candidate_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='报名记录';


CREATE TABLE IF NOT EXISTS `adm_score` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `enroll_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `subject_name` VARCHAR(64) NOT NULL DEFAULT '',
  `score` DECIMAL(8,2) NOT NULL DEFAULT 0,
  `full_score` DECIMAL(8,2) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_admscore_enroll` (`enroll_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='中考成绩明细';


CREATE TABLE IF NOT EXISTS `adm_admit` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `enroll_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `plan_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `admit_no` VARCHAR(64) NOT NULL DEFAULT '',
  `admit_score` DECIMAL(8,2) NOT NULL DEFAULT 0,
  `rank_no` INT NOT NULL DEFAULT 0,
  `class_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `admit_date` DATE DEFAULT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT 'ADMITTED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_admit_enroll` (`enroll_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='录取结果';


CREATE TABLE IF NOT EXISTS `adm_checkin` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `admit_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `checkin_date` DATE DEFAULT NULL,
  `checkin_status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  `dorm_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `bed_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `operator_id` INT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_checkin_admit` (`admit_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='新生报到';


CREATE TABLE IF NOT EXISTS `adm_notice` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `notice_title` VARCHAR(255) NOT NULL DEFAULT '',
  `plan_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `notice_content` MEDIUMTEXT,
  `publish_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `publish_date` DATETIME DEFAULT NULL,
  `view_count` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PUBLISHED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_admnotice_plan` (`plan_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='招生公告';



-- ==================== D06 人事与师资（10 张） ====================

CREATE TABLE IF NOT EXISTS `hr_employee` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `employee_no` VARCHAR(64) NOT NULL DEFAULT '',
  `employee_name` VARCHAR(128) NOT NULL DEFAULT '',
  `gender` VARCHAR(8) NOT NULL DEFAULT '',
  `id_card` VARCHAR(64) NOT NULL DEFAULT '',
  `phone` VARCHAR(32) NOT NULL DEFAULT '',
  `email` VARCHAR(128) NOT NULL DEFAULT '',
  `employee_type` VARCHAR(32) NOT NULL DEFAULT '',
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `position_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `title` VARCHAR(64) NOT NULL DEFAULT '',
  `title_level` VARCHAR(32) NOT NULL DEFAULT '',
  `hire_date` DATE DEFAULT NULL,
  `work_status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  `political_status` VARCHAR(32) NOT NULL DEFAULT '',
  `education` VARCHAR(64) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_hr_employee_customer_id_employee_no` (`customer_id`, `employee_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_emp_org` (`org_id_ref`, `work_status`),
  KEY `idx_emp_name` (`employee_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教职工档案';


CREATE TABLE IF NOT EXISTS `hr_position` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `position_code` VARCHAR(64) NOT NULL DEFAULT '',
  `position_name` VARCHAR(128) NOT NULL DEFAULT '',
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `position_type` VARCHAR(32) NOT NULL DEFAULT '',
  `headcount` INT NOT NULL DEFAULT 0,
  `actual_count` INT NOT NULL DEFAULT 0,
  `position_level` VARCHAR(32) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_hr_position_customer_id_position_code` (`customer_id`, `position_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='岗位编制';


CREATE TABLE IF NOT EXISTS `hr_contract` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `employee_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `contract_no` VARCHAR(64) NOT NULL DEFAULT '',
  `contract_type` VARCHAR(32) NOT NULL DEFAULT '',
  `sign_date` DATE DEFAULT NULL,
  `start_date` DATE DEFAULT NULL,
  `end_date` DATE DEFAULT NULL,
  `trial_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `contract_file_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_contract_emp` (`employee_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='劳动合同';


CREATE TABLE IF NOT EXISTS `hr_transfer` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `employee_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `change_type` VARCHAR(32) NOT NULL DEFAULT '',
  `before_org_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `after_org_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `before_position_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `after_position_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `before_title` VARCHAR(64) NOT NULL DEFAULT '',
  `after_title` VARCHAR(64) NOT NULL DEFAULT '',
  `effective_date` DATE DEFAULT NULL,
  `reason` VARCHAR(500) NOT NULL DEFAULT '',
  `flow_instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'SUBMITTED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_transfer_emp` (`employee_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='人事异动';


CREATE TABLE IF NOT EXISTS `hr_attendance` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `employee_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `attend_date` DATE DEFAULT NULL,
  `period_seq` INT NOT NULL DEFAULT 0,
  `attend_type` VARCHAR(32) NOT NULL DEFAULT '',
  `check_source` VARCHAR(32) NOT NULL DEFAULT 'GATE',
  `work_hours` DECIMAL(5,2) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_hratt_emp_date` (`employee_id`, `attend_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教职工考勤';


CREATE TABLE IF NOT EXISTS `hr_payroll` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `employee_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `payroll_month` VARCHAR(16) NOT NULL DEFAULT '',
  `base_salary` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `post_salary` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `performance_salary` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `allowance` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `deduction` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `tax` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `total_amount` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `pay_date` DATE,
  `status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_hr_payroll_employee_id_payroll_month` (`employee_id`, `payroll_month`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_payroll_emp` (`employee_id`, `payroll_month`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='薪酬代发';


CREATE TABLE IF NOT EXISTS `hr_performance` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `employee_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `assess_name` VARCHAR(128) NOT NULL DEFAULT '',
  `assess_type` VARCHAR(32) NOT NULL DEFAULT '',
  `assess_date` DATE DEFAULT NULL,
  `final_score` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `level_name` VARCHAR(32) NOT NULL DEFAULT '',
  `award_name` VARCHAR(128) NOT NULL DEFAULT '',
  `assessor_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_perf_emp` (`employee_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='考核评优';


CREATE TABLE IF NOT EXISTS `hr_title` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `employee_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `title_level` VARCHAR(32) NOT NULL DEFAULT '',
  `title_name` VARCHAR(64) NOT NULL DEFAULT '',
  `apply_date` DATE DEFAULT NULL,
  `review_status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  `reviewer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `review_date` DATE,
  `flow_instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_title_emp` (`employee_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='职称评审';


CREATE TABLE IF NOT EXISTS `hr_training` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `training_name` VARCHAR(255) NOT NULL DEFAULT '',
  `training_type` VARCHAR(32) NOT NULL DEFAULT '',
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `start_date` DATE DEFAULT NULL,
  `end_date` DATE DEFAULT NULL,
  `credit_hours` DECIMAL(5,2) NOT NULL DEFAULT 0,
  `participant_ids` VARCHAR(2000) NOT NULL DEFAULT '',
  `place` VARCHAR(255) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'PLANNED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='培训发展';


CREATE TABLE IF NOT EXISTS `hr_workload` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `employee_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `workload_type` VARCHAR(32) NOT NULL DEFAULT '',
  `workload` DECIMAL(10,2) NOT NULL DEFAULT 0,
  `audit_status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_hrwork_emp` (`employee_id`, `term_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教职工工作量';



-- ==================== D07 资产管理（5 张） ====================

CREATE TABLE IF NOT EXISTS `ast_category` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `category_code` VARCHAR(64) NOT NULL DEFAULT '',
  `category_name` VARCHAR(128) NOT NULL DEFAULT '',
  `parent_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `fixed_flag` TINYINT(1) NOT NULL DEFAULT 1,
  `depreciation_years` INT NOT NULL DEFAULT 0,
  `salvage_rate` DECIMAL(5,2) NOT NULL DEFAULT 0,
  `ancestor_path` VARCHAR(500) NOT NULL DEFAULT '',
  `sort_no` INT NOT NULL DEFAULT 0,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ast_category_customer_id_category_code` (`customer_id`, `category_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资产分类';


CREATE TABLE IF NOT EXISTS `ast_item` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `asset_code` VARCHAR(64) NOT NULL DEFAULT '',
  `asset_name` VARCHAR(255) NOT NULL DEFAULT '',
  `category_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `brand` VARCHAR(128) NOT NULL DEFAULT '',
  `model` VARCHAR(128) NOT NULL DEFAULT '',
  `serial_no` VARCHAR(128) NOT NULL DEFAULT '',
  `price` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `net_value` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `unit` VARCHAR(32) NOT NULL DEFAULT '',
  `quantity` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `purchase_date` DATE,
  `start_use_date` DATE,
  `custodian_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `fund_source` VARCHAR(32) NOT NULL DEFAULT '',
  `depreciation_method` VARCHAR(32) NOT NULL DEFAULT 'STRAIGHT',
  `status` VARCHAR(32) NOT NULL DEFAULT 'IN_USE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ast_item_customer_id_asset_code` (`customer_id`, `asset_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_ast_cat` (`category_id`, `status`),
  KEY `idx_ast_space` (`space_id`),
  KEY `idx_ast_org` (`org_id_ref`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资产台账';


CREATE TABLE IF NOT EXISTS `ast_transaction` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `asset_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `txn_type` VARCHAR(32) NOT NULL DEFAULT '',
  `from_org_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `to_org_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `from_space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `to_space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `handler_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `txn_date` DATE DEFAULT NULL,
  `reason` VARCHAR(500) NOT NULL DEFAULT '',
  `flow_instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_asttxn_asset` (`asset_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资产变动事务';


CREATE TABLE IF NOT EXISTS `ast_check` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `check_code` VARCHAR(64) NOT NULL DEFAULT '',
  `check_name` VARCHAR(128) NOT NULL DEFAULT '',
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `check_date` DATE DEFAULT NULL,
  `total_count` INT NOT NULL DEFAULT 0,
  `checked_count` INT NOT NULL DEFAULT 0,
  `normal_count` INT NOT NULL DEFAULT 0,
  `profit_count` INT NOT NULL DEFAULT 0,
  `loss_count` INT NOT NULL DEFAULT 0,
  `checker_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ast_check_customer_id_check_code` (`customer_id`, `check_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资产盘点';


CREATE TABLE IF NOT EXISTS `ast_maintain` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `asset_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `maintain_type` VARCHAR(32) NOT NULL DEFAULT '',
  `plan_date` DATE DEFAULT NULL,
  `start_date` DATE,
  `end_date` DATE,
  `vendor_name` VARCHAR(255) NOT NULL DEFAULT '',
  `cost` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `maintainer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `content` VARCHAR(1000) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'PLANNED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_astmaint_asset` (`asset_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资产维保';



-- ==================== D07 采购与报修（10 张） ====================

CREATE TABLE IF NOT EXISTS `proc_supplier` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `supplier_code` VARCHAR(64) NOT NULL DEFAULT '',
  `supplier_name` VARCHAR(255) NOT NULL DEFAULT '',
  `contact_name` VARCHAR(64) NOT NULL DEFAULT '',
  `contact_phone` VARCHAR(32) NOT NULL DEFAULT '',
  `address` VARCHAR(255) NOT NULL DEFAULT '',
  `supplier_type` VARCHAR(32) NOT NULL DEFAULT '',
  `tax_no` VARCHAR(64) NOT NULL DEFAULT '',
  `bank_account` VARCHAR(128) NOT NULL DEFAULT '',
  `credit_level` VARCHAR(32) NOT NULL DEFAULT '',
  `cooperation_count` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_proc_supplier_customer_id_supplier_code` (`customer_id`, `supplier_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='供应商';


CREATE TABLE IF NOT EXISTS `proc_requirement` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `req_code` VARCHAR(64) NOT NULL DEFAULT '',
  `req_title` VARCHAR(255) NOT NULL DEFAULT '',
  `apply_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `category_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `budget_amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `expect_date` DATE DEFAULT NULL,
  `demand_desc` VARCHAR(1000) NOT NULL DEFAULT '',
  `flow_instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_proc_requirement_customer_id_req_code` (`customer_id`, `req_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购需求';


CREATE TABLE IF NOT EXISTS `proc_purchase` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `purchase_no` VARCHAR(64) NOT NULL DEFAULT '',
  `requirement_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `supplier_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `total_amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `order_date` DATE DEFAULT NULL,
  `expect_date` DATE,
  `purchase_type` VARCHAR(32) NOT NULL DEFAULT 'DIRECT',
  `contract_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_proc_purchase_customer_id_purchase_no` (`customer_id`, `purchase_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购订单';


CREATE TABLE IF NOT EXISTS `proc_receipt` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `purchase_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `receipt_no` VARCHAR(64) NOT NULL DEFAULT '',
  `goods_name` VARCHAR(255) NOT NULL DEFAULT '',
  `spec` VARCHAR(255) NOT NULL DEFAULT '',
  `unit` VARCHAR(32) NOT NULL DEFAULT '',
  `quantity` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `unit_price` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `receipt_date` DATE DEFAULT NULL,
  `receiver_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `quality_status` VARCHAR(32) NOT NULL DEFAULT 'PASS',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_receipt_purchase` (`purchase_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购到货验收';


CREATE TABLE IF NOT EXISTS `proc_contract` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `contract_no` VARCHAR(64) NOT NULL DEFAULT '',
  `contract_name` VARCHAR(255) NOT NULL DEFAULT '',
  `supplier_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `purchase_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `sign_date` DATE DEFAULT NULL,
  `start_date` DATE,
  `end_date` DATE,
  `contract_file_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `flow_instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_proc_contract_customer_id_contract_no` (`customer_id`, `contract_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购合同';


CREATE TABLE IF NOT EXISTS `proc_repair_order` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `order_no` VARCHAR(64) NOT NULL DEFAULT '',
  `title` VARCHAR(255) NOT NULL DEFAULT '',
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `asset_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `repair_type` VARCHAR(32) NOT NULL DEFAULT '',
  `urgency` VARCHAR(32) NOT NULL DEFAULT 'NORMAL',
  `apply_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `contact_phone` VARCHAR(32) NOT NULL DEFAULT '',
  `description` VARCHAR(1000) NOT NULL DEFAULT '',
  `report_time` DATETIME DEFAULT NULL,
  `dispatcher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `worker_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `accept_time` DATETIME,
  `finish_time` DATETIME,
  `duration_minutes` INT NOT NULL DEFAULT 0,
  `cost` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `material_cost` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `rating_score` DECIMAL(5,2) NOT NULL DEFAULT 0,
  `rating_comment` VARCHAR(500) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  `flow_instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_proc_repair_order_customer_id_order_no` (`customer_id`, `order_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_repair_status` (`status`, `urgency`),
  KEY `idx_repair_space` (`space_id`),
  KEY `idx_repair_worker` (`worker_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='报修工单';


CREATE TABLE IF NOT EXISTS `proc_repair_log` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `order_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `action_type` VARCHAR(32) NOT NULL DEFAULT '',
  `operator_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `action_content` VARCHAR(1000) NOT NULL DEFAULT '',
  `action_time` DATETIME DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_repairlog_order` (`order_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工单处理日志';


CREATE TABLE IF NOT EXISTS `proc_repair_plan` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `plan_name` VARCHAR(255) NOT NULL DEFAULT '',
  `plan_type` VARCHAR(32) NOT NULL DEFAULT '',
  `target_type` VARCHAR(32) NOT NULL DEFAULT '',
  `target_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `cycle_type` VARCHAR(32) NOT NULL DEFAULT '',
  `cycle_value` INT NOT NULL DEFAULT 1,
  `executor_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `start_date` DATE DEFAULT NULL,
  `end_date` DATE,
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='维修保养计划';


CREATE TABLE IF NOT EXISTS `proc_clean` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `clean_area` VARCHAR(255) NOT NULL DEFAULT '',
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `cleaner_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `clean_date` DATE DEFAULT NULL,
  `clean_type` VARCHAR(32) NOT NULL DEFAULT '',
  `work_hours` DECIMAL(5,2) NOT NULL DEFAULT 0,
  `check_score` DECIMAL(5,2) NOT NULL DEFAULT 0,
  `check_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'DONE',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_clean_date` (`clean_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='保洁记录';


CREATE TABLE IF NOT EXISTS `proc_green` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `green_area` VARCHAR(255) NOT NULL DEFAULT '',
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `plant_name` VARCHAR(128) NOT NULL DEFAULT '',
  `care_type` VARCHAR(32) NOT NULL DEFAULT '',
  `care_date` DATE DEFAULT NULL,
  `keeper_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `work_content` VARCHAR(1000) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_green_date` (`care_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='绿化养护';



-- ==================== D07 餐饮管理（5 张） ====================

CREATE TABLE IF NOT EXISTS `cat_canteen` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `canteen_code` VARCHAR(64) NOT NULL DEFAULT '',
  `canteen_name` VARCHAR(128) NOT NULL DEFAULT '',
  `campus_id_ref` INT UNSIGNED NOT NULL DEFAULT 0,
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `manager_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `stall_count` INT NOT NULL DEFAULT 0,
  `seat_count` INT NOT NULL DEFAULT 0,
  `business_hours` VARCHAR(64) NOT NULL DEFAULT '',
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_cat_canteen_customer_id_canteen_code` (`customer_id`, `canteen_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='食堂';


CREATE TABLE IF NOT EXISTS `cat_stall` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `canteen_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `stall_name` VARCHAR(128) NOT NULL DEFAULT '',
  `stall_type` VARCHAR(32) NOT NULL DEFAULT '',
  `merchant_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `operator_name` VARCHAR(64) NOT NULL DEFAULT '',
  `capacity` INT NOT NULL DEFAULT 0,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_stall_canteen` (`canteen_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='档口';


CREATE TABLE IF NOT EXISTS `cat_dish` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `dish_name` VARCHAR(128) NOT NULL DEFAULT '',
  `stall_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `price` DECIMAL(10,2) NOT NULL DEFAULT 0,
  `cost` DECIMAL(10,2) NOT NULL DEFAULT 0,
  `dish_type` VARCHAR(32) NOT NULL DEFAULT '',
  `allergens` VARCHAR(255) NOT NULL DEFAULT '',
  `nutrition` JSON,
  `sales_count` INT NOT NULL DEFAULT 0,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_dish_stall` (`stall_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='菜品';


CREATE TABLE IF NOT EXISTS `cat_menu` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `canteen_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `menu_date` DATE DEFAULT NULL,
  `meal_type` VARCHAR(32) NOT NULL DEFAULT '',
  `stall_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `dish_ids` VARCHAR(2000) NOT NULL DEFAULT '',
  `total_price` DECIMAL(10,2) NOT NULL DEFAULT 0,
  `publish_status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_menu_date` (`canteen_id`, `menu_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='每日菜单';


CREATE TABLE IF NOT EXISTS `cat_safety` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `canteen_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `stall_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `check_date` DATE DEFAULT NULL,
  `inspector_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `check_score` DECIMAL(5,2) NOT NULL DEFAULT 0,
  `issue_desc` VARCHAR(1000) NOT NULL DEFAULT '',
  `rectify_deadline` DATE,
  `rectify_result` VARCHAR(1000) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_catsafe_date` (`check_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='食品安全检查';



-- ==================== D07 交通班车（5 张） ====================

CREATE TABLE IF NOT EXISTS `traf_line` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `line_code` VARCHAR(64) NOT NULL DEFAULT '',
  `line_name` VARCHAR(128) NOT NULL DEFAULT '',
  `line_type` VARCHAR(32) NOT NULL DEFAULT '',
  `campus_id_ref` INT UNSIGNED NOT NULL DEFAULT 0,
  `start_point` VARCHAR(128) NOT NULL DEFAULT '',
  `end_point` VARCHAR(128) NOT NULL DEFAULT '',
  `stop_ids` VARCHAR(2000) NOT NULL DEFAULT '',
  `total_distance` DECIMAL(10,2) NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_traf_line_customer_id_line_code` (`customer_id`, `line_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='班车线路';


CREATE TABLE IF NOT EXISTS `traf_stop` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `stop_code` VARCHAR(64) NOT NULL DEFAULT '',
  `stop_name` VARCHAR(128) NOT NULL DEFAULT '',
  `longitude` DECIMAL(10,6) NOT NULL DEFAULT 0,
  `latitude` DECIMAL(10,6) NOT NULL DEFAULT 0,
  `address` VARCHAR(255) NOT NULL DEFAULT '',
  `stop_type` VARCHAR(32) NOT NULL DEFAULT '',
  `sort_no` INT NOT NULL DEFAULT 0,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_traf_stop_customer_id_stop_code` (`customer_id`, `stop_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='班车站点';


CREATE TABLE IF NOT EXISTS `traf_vehicle` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `plate_no` VARCHAR(32) NOT NULL DEFAULT '',
  `vehicle_type` VARCHAR(32) NOT NULL DEFAULT '',
  `brand` VARCHAR(64) NOT NULL DEFAULT '',
  `seat_count` INT NOT NULL DEFAULT 0,
  `driver_name` VARCHAR(64) NOT NULL DEFAULT '',
  `driver_phone` VARCHAR(32) NOT NULL DEFAULT '',
  `driver_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `purchase_date` DATE,
  `insurance_expire` DATE,
  `inspect_expire` DATE,
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_traf_vehicle_customer_id_plate_no` (`customer_id`, `plate_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='班车车辆';


CREATE TABLE IF NOT EXISTS `traf_trip` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `line_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `vehicle_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `trip_no` VARCHAR(64) NOT NULL DEFAULT '',
  `depart_time` DATETIME DEFAULT NULL,
  `arrive_time` DATETIME DEFAULT NULL,
  `driver_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `seat_total` INT NOT NULL DEFAULT 0,
  `seat_used` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PLANNED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_trip_line` (`line_id`, `depart_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='班次行程';


CREATE TABLE IF NOT EXISTS `traf_apply` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `apply_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `trip_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `line_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `start_stop_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `end_stop_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `apply_date` DATE DEFAULT NULL,
  `reason` VARCHAR(500) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_trafapply_user` (`apply_user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='乘车申请';



-- ==================== D15 财务与收费（7 张） ====================

CREATE TABLE IF NOT EXISTS `fin_fee_item` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `fee_code` VARCHAR(64) NOT NULL DEFAULT '',
  `fee_name` VARCHAR(128) NOT NULL DEFAULT '',
  `fee_type` VARCHAR(32) NOT NULL DEFAULT '',
  `amount` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `unit` VARCHAR(32) NOT NULL DEFAULT '',
  `applicable_stage` VARCHAR(64) NOT NULL DEFAULT '',
  `charge_cycle` VARCHAR(32) NOT NULL DEFAULT 'TERM',
  `is_optional` TINYINT(1) NOT NULL DEFAULT 0,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_fin_fee_item_customer_id_fee_code` (`customer_id`, `fee_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='收费项目';


CREATE TABLE IF NOT EXISTS `fin_fee_bill` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `bill_no` VARCHAR(64) NOT NULL DEFAULT '',
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `fee_item_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `amount` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `discount` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `actual_amount` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `bill_date` DATE DEFAULT NULL,
  `due_date` DATE,
  `status` VARCHAR(32) NOT NULL DEFAULT 'UNPAID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_fin_fee_bill_customer_id_bill_no` (`customer_id`, `bill_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_bill_student` (`student_id`, `status`),
  KEY `idx_bill_term` (`term_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='账单';


CREATE TABLE IF NOT EXISTS `fin_payment` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `payment_no` VARCHAR(64) NOT NULL DEFAULT '',
  `bill_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `amount` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `pay_method` VARCHAR(32) NOT NULL DEFAULT '',
  `pay_time` DATETIME DEFAULT NULL,
  `cashier_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `receipt_no` VARCHAR(64) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'SUCCESS',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_fin_payment_customer_id_payment_no` (`customer_id`, `payment_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_payment_bill` (`bill_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='缴费记录';


CREATE TABLE IF NOT EXISTS `fin_arrears` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `bill_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `total_amount` DECIMAL(12,2) NOT NULL DEFAULT 0,
  `overdue_days` INT NOT NULL DEFAULT 0,
  `first_overdue_date` DATE,
  `level_name` VARCHAR(32) NOT NULL DEFAULT 'LOW',
  `notify_count` INT NOT NULL DEFAULT 0,
  `last_notify_date` DATE,
  `status` VARCHAR(32) NOT NULL DEFAULT 'OPEN',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_arrears_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='欠费台账';


CREATE TABLE IF NOT EXISTS `fin_voucher` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `voucher_no` VARCHAR(64) NOT NULL DEFAULT '',
  `voucher_date` DATE DEFAULT NULL,
  `voucher_type` VARCHAR(32) NOT NULL DEFAULT '',
  `summary` VARCHAR(255) NOT NULL DEFAULT '',
  `debit_amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `credit_amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `source_type` VARCHAR(32) NOT NULL DEFAULT '',
  `source_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `creator_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `auditor_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_fin_voucher_customer_id_voucher_no` (`customer_id`, `voucher_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='财务凭证';


CREATE TABLE IF NOT EXISTS `fin_budget` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `budget_code` VARCHAR(64) NOT NULL DEFAULT '',
  `budget_name` VARCHAR(128) NOT NULL DEFAULT '',
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `budget_year` INT NOT NULL DEFAULT 0,
  `budget_type` VARCHAR(32) NOT NULL DEFAULT '',
  `total_amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `used_amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_fin_budget_customer_id_budget_code` (`customer_id`, `budget_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='预算';


CREATE TABLE IF NOT EXISTS `fin_reimburse` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `reimburse_no` VARCHAR(64) NOT NULL DEFAULT '',
  `apply_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `expense_type` VARCHAR(32) NOT NULL DEFAULT '',
  `amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `invoice_count` INT NOT NULL DEFAULT 0,
  `cost_center` VARCHAR(64) NOT NULL DEFAULT '',
  `flow_instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_fin_reimburse_customer_id_reimburse_no` (`customer_id`, `reimburse_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='经费报销';



-- ==================== D09 校园社区与信息发布（10 张） ====================

CREATE TABLE IF NOT EXISTS `cms_notice` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `notice_code` VARCHAR(64) NOT NULL DEFAULT '',
  `notice_title` VARCHAR(255) NOT NULL DEFAULT '',
  `notice_content` MEDIUMTEXT,
  `notice_type` VARCHAR(32) NOT NULL DEFAULT '',
  `publish_scope` VARCHAR(32) NOT NULL DEFAULT '',
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `publisher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `publish_date` DATETIME DEFAULT NULL,
  `top_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `need_read_confirm` TINYINT(1) NOT NULL DEFAULT 0,
  `attach_file_ids` VARCHAR(1000) NOT NULL DEFAULT '',
  `view_count` INT NOT NULL DEFAULT 0,
  `read_count` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PUBLISHED',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_cms_notice_customer_id_notice_code` (`customer_id`, `notice_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_cmsnotice_scope` (`publish_scope`, `status`),
  KEY `idx_cmsnotice_date` (`publish_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='校园公告';


CREATE TABLE IF NOT EXISTS `cms_notice_target` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `notice_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `target_type` VARCHAR(32) NOT NULL DEFAULT '',
  `target_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `target_name` VARCHAR(128) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_cmstarget_notice` (`notice_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='公告定向对象';


CREATE TABLE IF NOT EXISTS `cms_notice_read` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `notice_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `reader_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `read_time` DATETIME DEFAULT NULL,
  `confirm_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `feedback` VARCHAR(1000) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_cms_notice_read_notice_id_reader_id` (`notice_id`, `reader_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_cmsread_notice` (`notice_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='公告回执';


CREATE TABLE IF NOT EXISTS `cms_board` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `board_code` VARCHAR(64) NOT NULL DEFAULT '',
  `board_name` VARCHAR(128) NOT NULL DEFAULT '',
  `parent_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `board_type` VARCHAR(32) NOT NULL DEFAULT '',
  `sort_no` INT NOT NULL DEFAULT 0,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_cms_board_customer_id_board_code` (`customer_id`, `board_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='公告栏分组';


CREATE TABLE IF NOT EXISTS `cms_topic` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `board_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `title` VARCHAR(255) NOT NULL DEFAULT '',
  `content` MEDIUMTEXT,
  `author_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `topic_type` VARCHAR(32) NOT NULL DEFAULT '',
  `is_top` TINYINT(1) NOT NULL DEFAULT 0,
  `is_essence` TINYINT(1) NOT NULL DEFAULT 0,
  `reply_count` INT NOT NULL DEFAULT 0,
  `view_count` INT NOT NULL DEFAULT 0,
  `like_count` INT NOT NULL DEFAULT 0,
  `last_reply_time` DATETIME,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PUBLISHED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_cmstopic_board` (`board_id`, `status`),
  KEY `idx_cmstopic_author` (`author_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='论坛话题';


CREATE TABLE IF NOT EXISTS `cms_comment` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `topic_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `parent_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `content` VARCHAR(2000) NOT NULL DEFAULT '',
  `author_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `reply_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `like_count` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PUBLISHED',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_cmscomment_topic` (`topic_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='论坛回复';


CREATE TABLE IF NOT EXISTS `cms_reaction` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `target_type` VARCHAR(32) NOT NULL DEFAULT '',
  `target_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `reaction_type` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_cms_reaction_target_type_target_id_user_id_reaction_type` (`target_type`, `target_id`, `user_id`, `reaction_type`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_cmsreaction_target` (`target_type`, `target_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='点赞记录';


CREATE TABLE IF NOT EXISTS `cms_report` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `target_type` VARCHAR(32) NOT NULL DEFAULT '',
  `target_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `reporter_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `report_reason` VARCHAR(1000) NOT NULL DEFAULT '',
  `report_type` VARCHAR(32) NOT NULL DEFAULT '',
  `handle_result` VARCHAR(500) NOT NULL DEFAULT '',
  `handler_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `handle_time` DATETIME,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_cmsreport_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='内容举报';


CREATE TABLE IF NOT EXISTS `cms_sensitive` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `word` VARCHAR(128) NOT NULL DEFAULT '',
  `word_type` VARCHAR(32) NOT NULL DEFAULT '',
  `replace_word` VARCHAR(128) NOT NULL DEFAULT '',
  `level` TINYINT(1) NOT NULL DEFAULT 1,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_cms_sensitive_customer_id_word` (`customer_id`, `word`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='敏感词库';


CREATE TABLE IF NOT EXISTS `cms_alumnus` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `alumnus_no` VARCHAR(64) NOT NULL DEFAULT '',
  `name` VARCHAR(128) NOT NULL DEFAULT '',
  `gender` VARCHAR(8) NOT NULL DEFAULT '',
  `enroll_year` INT NOT NULL DEFAULT 0,
  `graduate_year` INT NOT NULL DEFAULT 0,
  `class_name` VARCHAR(128) NOT NULL DEFAULT '',
  `major_name` VARCHAR(128) NOT NULL DEFAULT '',
  `current_company` VARCHAR(255) NOT NULL DEFAULT '',
  `current_position` VARCHAR(128) NOT NULL DEFAULT '',
  `current_city` VARCHAR(64) NOT NULL DEFAULT '',
  `contact_phone` VARCHAR(32) NOT NULL DEFAULT '',
  `email` VARCHAR(128) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_cms_alumnus_customer_id_alumnus_no` (`customer_id`, `alumnus_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='校友档案';



-- ==================== D10 图书与文献（8 张） ====================

CREATE TABLE IF NOT EXISTS `lib_book` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `isbn` VARCHAR(64) NOT NULL DEFAULT '',
  `book_name` VARCHAR(255) NOT NULL DEFAULT '',
  `author` VARCHAR(255) NOT NULL DEFAULT '',
  `publisher` VARCHAR(128) NOT NULL DEFAULT '',
  `publish_date` DATE,
  `category_code` VARCHAR(64) NOT NULL DEFAULT '',
  `category_name` VARCHAR(128) NOT NULL DEFAULT '',
  `price` DECIMAL(10,2) NOT NULL DEFAULT 0,
  `language` VARCHAR(32) NOT NULL DEFAULT 'ZH',
  `summary` VARCHAR(2000) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_lib_book_customer_id_isbn` (`customer_id`, `isbn`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_libbook_name` (`book_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='馆藏图书';


CREATE TABLE IF NOT EXISTS `lib_copy` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `book_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `copy_no` VARCHAR(64) NOT NULL DEFAULT '',
  `barcode` VARCHAR(64) NOT NULL DEFAULT '',
  `shelf_no` VARCHAR(64) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  `acquire_date` DATE,
  `price` DECIMAL(10,2) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_lib_copy_customer_id_copy_no` (`customer_id`, `copy_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_libcopy_book` (`book_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='馆藏副本';


CREATE TABLE IF NOT EXISTS `lib_lend` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `copy_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `reader_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `lend_date` DATE DEFAULT NULL,
  `due_date` DATE DEFAULT NULL,
  `return_date` DATE,
  `renew_count` INT NOT NULL DEFAULT 0,
  `overdue_days` INT NOT NULL DEFAULT 0,
  `fine_amount` DECIMAL(10,2) NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_liblend_reader` (`reader_id`, `status`),
  KEY `idx_liblend_copy` (`copy_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='借阅记录';


CREATE TABLE IF NOT EXISTS `lib_reserve` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `book_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `reader_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `reserve_date` DATETIME DEFAULT NULL,
  `queue_no` INT NOT NULL DEFAULT 1,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_libreserve_book` (`book_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='预约记录';


CREATE TABLE IF NOT EXISTS `lib_seat` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `seat_code` VARCHAR(64) NOT NULL DEFAULT '',
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `floor_no` INT NOT NULL DEFAULT 1,
  `seat_row` INT NOT NULL DEFAULT 0,
  `seat_col` INT NOT NULL DEFAULT 0,
  `seat_type` VARCHAR(32) NOT NULL DEFAULT '',
  `has_power` TINYINT(1) NOT NULL DEFAULT 0,
  `has_network` TINYINT(1) NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT 'FREE',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_lib_seat_customer_id_seat_code` (`customer_id`, `seat_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='自习座位';


CREATE TABLE IF NOT EXISTS `lib_seat_booking` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `seat_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `reader_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `booking_date` DATE DEFAULT NULL,
  `start_time` TIME DEFAULT NULL,
  `end_time` TIME DEFAULT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_libseatbk_seat` (`seat_id`, `booking_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='座位预约';


CREATE TABLE IF NOT EXISTS `lib_reader` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `reader_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `card_no` VARCHAR(64) NOT NULL DEFAULT '',
  `reader_type` VARCHAR(32) NOT NULL DEFAULT '',
  `max_books` INT NOT NULL DEFAULT 10,
  `max_days` INT NOT NULL DEFAULT 30,
  `deposit_amount` DECIMAL(10,2) NOT NULL DEFAULT 0,
  `borrow_count` INT NOT NULL DEFAULT 0,
  `overdue_count` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  `issue_date` DATE,
  `expire_date` DATE,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_lib_reader_customer_id_card_no` (`customer_id`, `card_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='读者证';


CREATE TABLE IF NOT EXISTS `lib_purchase` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `book_name` VARCHAR(255) NOT NULL DEFAULT '',
  `isbn` VARCHAR(64) NOT NULL DEFAULT '',
  `publisher` VARCHAR(128) NOT NULL DEFAULT '',
  `price` DECIMAL(10,2) NOT NULL DEFAULT 0,
  `apply_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `apply_reason` VARCHAR(1000) NOT NULL DEFAULT '',
  `apply_date` DATE DEFAULT NULL,
  `purchase_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `purchase_date` DATE,
  `quantity` INT NOT NULL DEFAULT 1,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_libpurchase_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='荐购与采购';



-- ==================== D11 一卡通与支付（7 张） ====================

CREATE TABLE IF NOT EXISTS `ecard_account` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `card_no` VARCHAR(64) NOT NULL DEFAULT '',
  `holder_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `holder_name` VARCHAR(128) NOT NULL DEFAULT '',
  `holder_type` VARCHAR(32) NOT NULL DEFAULT '',
  `balance` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `credit_limit` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `campus_id_ref` INT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  `open_date` DATE,
  `expire_date` DATE,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ecard_account_customer_id_card_no` (`customer_id`, `card_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_ecard_user` (`holder_user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='一卡通账户';


CREATE TABLE IF NOT EXISTS `ecard_topup` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `card_no` VARCHAR(64) NOT NULL DEFAULT '',
  `topup_no` VARCHAR(64) NOT NULL DEFAULT '',
  `amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `gift_amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `pay_method` VARCHAR(32) NOT NULL DEFAULT '',
  `topup_time` DATETIME DEFAULT NULL,
  `operator_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ecard_topup_customer_id_topup_no` (`customer_id`, `topup_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='充值记录';


CREATE TABLE IF NOT EXISTS `ecard_txn` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `txn_no` VARCHAR(64) NOT NULL DEFAULT '',
  `card_no` VARCHAR(64) NOT NULL DEFAULT '',
  `merchant_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `merchant_name` VARCHAR(128) NOT NULL DEFAULT '',
  `txn_type` VARCHAR(32) NOT NULL DEFAULT '',
  `amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `balance_after` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `txn_time` DATETIME DEFAULT NULL,
  `device_no` VARCHAR(64) NOT NULL DEFAULT '',
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ecard_txn_customer_id_txn_no` (`customer_id`, `txn_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_ecardtxn_card` (`card_no`, `txn_time`),
  KEY `idx_ecardtxn_merchant` (`merchant_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='消费流水';


CREATE TABLE IF NOT EXISTS `ecard_subsidy` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `card_no` VARCHAR(64) NOT NULL DEFAULT '',
  `subsidy_type` VARCHAR(32) NOT NULL DEFAULT '',
  `subsidy_name` VARCHAR(128) NOT NULL DEFAULT '',
  `amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `grant_date` DATE DEFAULT NULL,
  `grant_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `valid_start` DATE,
  `valid_end` DATE,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_ecardsub_card` (`card_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='补贴发放';


CREATE TABLE IF NOT EXISTS `ecard_limit` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `limit_name` VARCHAR(128) NOT NULL DEFAULT '',
  `scope_type` VARCHAR(32) NOT NULL DEFAULT '',
  `scope_value` VARCHAR(500) NOT NULL DEFAULT '',
  `limit_type` VARCHAR(32) NOT NULL DEFAULT '',
  `limit_amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `warn_threshold` DECIMAL(5,2) NOT NULL DEFAULT 80,
  `status` VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='消费限额规则';


CREATE TABLE IF NOT EXISTS `ecard_merchant` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `merchant_code` VARCHAR(64) NOT NULL DEFAULT '',
  `merchant_name` VARCHAR(128) NOT NULL DEFAULT '',
  `merchant_type` VARCHAR(32) NOT NULL DEFAULT '',
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `canteen_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `manager_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `settle_cycle` VARCHAR(32) NOT NULL DEFAULT 'DAILY',
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ecard_merchant_customer_id_merchant_code` (`customer_id`, `merchant_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='商户';


CREATE TABLE IF NOT EXISTS `ecard_reconcile` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `reconcile_date` DATE DEFAULT NULL,
  `merchant_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `total_count` INT NOT NULL DEFAULT 0,
  `total_amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `system_amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `actual_amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `diff_amount` DECIMAL(14,2) NOT NULL DEFAULT 0,
  `diff_reason` VARCHAR(500) NOT NULL DEFAULT '',
  `auditor_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_ecardrec_date` (`reconcile_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='对账记录';



-- ==================== D12 安防与应急（7 张） ====================

CREATE TABLE IF NOT EXISTS `sec_device` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `device_code` VARCHAR(64) NOT NULL DEFAULT '',
  `device_name` VARCHAR(128) NOT NULL DEFAULT '',
  `device_type` VARCHAR(32) NOT NULL DEFAULT '',
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `vendor` VARCHAR(128) NOT NULL DEFAULT '',
  `model` VARCHAR(128) NOT NULL DEFAULT '',
  `ip_address` VARCHAR(64) NOT NULL DEFAULT '',
  `online_status` TINYINT(1) NOT NULL DEFAULT 1,
  `last_heartbeat` DATETIME,
  `install_date` DATE,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sec_device_customer_id_device_code` (`customer_id`, `device_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='安防设备';


CREATE TABLE IF NOT EXISTS `sec_access_log` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `device_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `card_no` VARCHAR(64) NOT NULL DEFAULT '',
  `user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `user_name` VARCHAR(128) NOT NULL DEFAULT '',
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `access_time` DATETIME DEFAULT NULL,
  `direction` VARCHAR(16) NOT NULL DEFAULT '',
  `access_type` VARCHAR(32) NOT NULL DEFAULT '',
  `access_result` VARCHAR(32) NOT NULL DEFAULT '',
  `fail_reason` VARCHAR(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_seclog_time` (`access_time`),
  KEY `idx_seclog_user` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='门禁记录';


CREATE TABLE IF NOT EXISTS `sec_visitor` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `visitor_name` VARCHAR(128) NOT NULL DEFAULT '',
  `id_card` VARCHAR(64) NOT NULL DEFAULT '',
  `phone` VARCHAR(32) NOT NULL DEFAULT '',
  `visit_reason` VARCHAR(500) NOT NULL DEFAULT '',
  `host_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `host_org_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `visit_space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `arrive_time` DATETIME DEFAULT NULL,
  `leave_time` DATETIME,
  `plate_no` VARCHAR(32) NOT NULL DEFAULT '',
  `plate_pic_url` VARCHAR(500) NOT NULL DEFAULT '',
  `id_pic_url` VARCHAR(500) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  `operator_id` INT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_visitor_time` (`arrive_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='访客登记';


CREATE TABLE IF NOT EXISTS `sec_patrol` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `patrol_name` VARCHAR(128) NOT NULL DEFAULT '',
  `route_name` VARCHAR(255) NOT NULL DEFAULT '',
  `patrol_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `shift_type` VARCHAR(32) NOT NULL DEFAULT '',
  `start_time` DATETIME DEFAULT NULL,
  `end_time` DATETIME,
  `check_point_count` INT NOT NULL DEFAULT 0,
  `checked_count` INT NOT NULL DEFAULT 0,
  `abnormal_count` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_patrol_time` (`start_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='巡更值班';


CREATE TABLE IF NOT EXISTS `sec_hazard` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `hazard_type` VARCHAR(32) NOT NULL DEFAULT '',
  `hazard_level` VARCHAR(32) NOT NULL DEFAULT '',
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `description` VARCHAR(1000) NOT NULL DEFAULT '',
  `discover_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `discover_date` DATE DEFAULT NULL,
  `rectify_deadline` DATE,
  `rectify_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `rectify_result` VARCHAR(1000) NOT NULL DEFAULT '',
  `rectify_date` DATE,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_hazard_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='消防隐患';


CREATE TABLE IF NOT EXISTS `sec_emergency` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `emergency_name` VARCHAR(255) NOT NULL DEFAULT '',
  `emergency_type` VARCHAR(32) NOT NULL DEFAULT '',
  `level_name` VARCHAR(32) NOT NULL DEFAULT '',
  `plan_content` MEDIUMTEXT,
  `duty_person` VARCHAR(500) NOT NULL DEFAULT '',
  `duty_phone` VARCHAR(128) NOT NULL DEFAULT '',
  `drill_date` DATE,
  `next_drill_date` DATE,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='应急预案';


CREATE TABLE IF NOT EXISTS `sec_incident` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `incident_title` VARCHAR(255) NOT NULL DEFAULT '',
  `incident_type` VARCHAR(32) NOT NULL DEFAULT '',
  `incident_level` VARCHAR(32) NOT NULL DEFAULT '',
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `occur_time` DATETIME DEFAULT NULL,
  `reporter_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `description` VARCHAR(2000) NOT NULL DEFAULT '',
  `handle_result` VARCHAR(2000) NOT NULL DEFAULT '',
  `handler_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `handle_time` DATETIME,
  `flow_instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_incident_time` (`occur_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='安全事件';



-- ==================== D13 流程引擎（5 张） ====================

CREATE TABLE IF NOT EXISTS `wf_definition` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `def_code` VARCHAR(64) NOT NULL DEFAULT '',
  `def_name` VARCHAR(128) NOT NULL DEFAULT '',
  `biz_type` VARCHAR(32) NOT NULL DEFAULT '',
  `version_no` INT NOT NULL DEFAULT 1,
  `def_json` JSON,
  `current_flag` TINYINT(1) NOT NULL DEFAULT 1,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_wf_definition_customer_id_def_code_version_no` (`customer_id`, `def_code`, `version_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='流程定义';


CREATE TABLE IF NOT EXISTS `wf_node` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `def_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `node_key` VARCHAR(64) NOT NULL DEFAULT '',
  `node_name` VARCHAR(128) NOT NULL DEFAULT '',
  `node_type` VARCHAR(32) NOT NULL DEFAULT '',
  `approver_type` VARCHAR(32) NOT NULL DEFAULT '',
  `approver_value` VARCHAR(500) NOT NULL DEFAULT '',
  `node_order` INT NOT NULL DEFAULT 1,
  `condition_expr` VARCHAR(500) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_wfnode_def` (`def_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='流程节点';


CREATE TABLE IF NOT EXISTS `wf_instance` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `instance_no` VARCHAR(64) NOT NULL DEFAULT '',
  `def_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `biz_type` VARCHAR(32) NOT NULL DEFAULT '',
  `biz_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `biz_title` VARCHAR(255) NOT NULL DEFAULT '',
  `apply_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `apply_org_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `current_node_key` VARCHAR(64) NOT NULL DEFAULT '',
  `form_data` JSON,
  `start_time` DATETIME DEFAULT NULL,
  `end_time` DATETIME,
  `duration_minutes` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_wf_instance_customer_id_instance_no` (`customer_id`, `instance_no`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_wfinst_apply` (`apply_user_id`, `status`),
  KEY `idx_wfinst_biz` (`biz_type`, `biz_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='流程实例';


CREATE TABLE IF NOT EXISTS `wf_task` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `node_key` VARCHAR(64) NOT NULL DEFAULT '',
  `task_name` VARCHAR(128) NOT NULL DEFAULT '',
  `assignee_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `candidate_ids` VARCHAR(500) NOT NULL DEFAULT '',
  `arrive_time` DATETIME DEFAULT NULL,
  `handle_time` DATETIME,
  `action` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  `opinion` VARCHAR(1000) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_wftask_assignee` (`assignee_id`, `status`),
  KEY `idx_wftask_instance` (`instance_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='待办任务';


CREATE TABLE IF NOT EXISTS `wf_log` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `instance_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `node_key` VARCHAR(64) NOT NULL DEFAULT '',
  `operator_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `action` VARCHAR(32) NOT NULL DEFAULT '',
  `opinion` VARCHAR(1000) NOT NULL DEFAULT '',
  `action_time` DATETIME DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_wflog_instance` (`instance_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='流程日志';



-- ==================== D14 活动与组织（8 张） ====================

CREATE TABLE IF NOT EXISTS `evt_activity` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `activity_code` VARCHAR(64) NOT NULL DEFAULT '',
  `activity_title` VARCHAR(255) NOT NULL DEFAULT '',
  `activity_type` VARCHAR(32) NOT NULL DEFAULT '',
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `start_time` DATETIME DEFAULT NULL,
  `end_time` DATETIME DEFAULT NULL,
  `signup_start` DATETIME,
  `signup_end` DATETIME,
  `max_count` INT NOT NULL DEFAULT 0,
  `signup_count` INT NOT NULL DEFAULT 0,
  `need_checkin` TINYINT(1) NOT NULL DEFAULT 1,
  `description` MEDIUMTEXT,
  `creator_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_evt_activity_customer_id_activity_code` (`customer_id`, `activity_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_evt_time` (`start_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='校园活动';


CREATE TABLE IF NOT EXISTS `evt_signup` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `activity_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `user_name` VARCHAR(128) NOT NULL DEFAULT '',
  `signup_time` DATETIME DEFAULT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_evt_signup_activity_id_user_id` (`activity_id`, `user_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_evtsignup_act` (`activity_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='活动报名';


CREATE TABLE IF NOT EXISTS `evt_checkin` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `activity_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `check_time` DATETIME DEFAULT NULL,
  `check_method` VARCHAR(32) NOT NULL DEFAULT '',
  `check_address` VARCHAR(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_evt_checkin_activity_id_user_id` (`activity_id`, `user_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_evtcheck_act` (`activity_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='活动签到';


CREATE TABLE IF NOT EXISTS `evt_award` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `activity_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `award_name` VARCHAR(128) NOT NULL DEFAULT '',
  `award_level` VARCHAR(32) NOT NULL DEFAULT '',
  `user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `award_date` DATE DEFAULT NULL,
  `certificate_url` VARCHAR(500) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_evtaward_act` (`activity_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='活动评优';


CREATE TABLE IF NOT EXISTS `vol_record` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `activity_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `vol_type` VARCHAR(32) NOT NULL DEFAULT '',
  `hours` DECIMAL(5,2) NOT NULL DEFAULT 0,
  `vol_date` DATE DEFAULT NULL,
  `org_name` VARCHAR(128) NOT NULL DEFAULT '',
  `certificate_no` VARCHAR(64) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_vol_user` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='志愿服务记录';


CREATE TABLE IF NOT EXISTS `stu_union` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `union_code` VARCHAR(64) NOT NULL DEFAULT '',
  `union_name` VARCHAR(128) NOT NULL DEFAULT '',
  `union_type` VARCHAR(32) NOT NULL DEFAULT '',
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `leader_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `member_count` INT NOT NULL DEFAULT 0,
  `recruit_status` VARCHAR(32) NOT NULL DEFAULT '',
  `description` VARCHAR(1000) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_stu_union_customer_id_union_code` (`customer_id`, `union_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学生组织';


CREATE TABLE IF NOT EXISTS `club_info` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `club_code` VARCHAR(64) NOT NULL DEFAULT '',
  `club_name` VARCHAR(128) NOT NULL DEFAULT '',
  `club_type` VARCHAR(32) NOT NULL DEFAULT '',
  `union_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `leader_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `member_count` INT NOT NULL DEFAULT 0,
  `max_member` INT NOT NULL DEFAULT 0,
  `recruit_start` DATE,
  `recruit_end` DATE,
  `description` VARCHAR(2000) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_club_info_customer_id_club_code` (`customer_id`, `club_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='社团档案';


CREATE TABLE IF NOT EXISTS `club_member` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `club_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `member_role` VARCHAR(32) NOT NULL DEFAULT '',
  `join_date` DATE DEFAULT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_club_member_club_id_user_id` (`club_id`, `user_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_clubmember_club` (`club_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='社员';



-- ==================== D16 数据中心与预警（5 张） ====================

CREATE TABLE IF NOT EXISTS `dwt_indicator` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `indicator_code` VARCHAR(64) NOT NULL DEFAULT '',
  `indicator_name` VARCHAR(128) NOT NULL DEFAULT '',
  `domain_code` VARCHAR(64) NOT NULL DEFAULT '',
  `data_source` VARCHAR(64) NOT NULL DEFAULT '',
  `calc_type` VARCHAR(32) NOT NULL DEFAULT '',
  `calc_expr` VARCHAR(1000) NOT NULL DEFAULT '',
  `unit` VARCHAR(32) NOT NULL DEFAULT '',
  `compare_type` VARCHAR(32) NOT NULL DEFAULT 'YOY',
  `target_value` DECIMAL(18,4) NOT NULL DEFAULT 0,
  `warn_threshold` DECIMAL(18,4) NOT NULL DEFAULT 0,
  `dimension` VARCHAR(32) NOT NULL DEFAULT '',
  `refresh_cycle` VARCHAR(32) NOT NULL DEFAULT 'DAY',
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_dwt_indicator_customer_id_indicator_code` (`customer_id`, `indicator_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='指标定义';


CREATE TABLE IF NOT EXISTS `dwt_report` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `report_code` VARCHAR(64) NOT NULL DEFAULT '',
  `report_name` VARCHAR(128) NOT NULL DEFAULT '',
  `report_type` VARCHAR(32) NOT NULL DEFAULT '',
  `domain_code` VARCHAR(64) NOT NULL DEFAULT '',
  `query_config` JSON,
  `layout_json` JSON,
  `permission_code` VARCHAR(128) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_dwt_report_customer_id_report_code` (`customer_id`, `report_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='报表定义';


CREATE TABLE IF NOT EXISTS `dwt_warn_rule` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `rule_name` VARCHAR(128) NOT NULL DEFAULT '',
  `warn_type` VARCHAR(32) NOT NULL DEFAULT '',
  `indicator_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `condition_expr` VARCHAR(1000) NOT NULL DEFAULT '',
  `warn_level` VARCHAR(32) NOT NULL DEFAULT '',
  `notify_channel` VARCHAR(255) NOT NULL DEFAULT '',
  `notify_role` VARCHAR(255) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='预警规则';


CREATE TABLE IF NOT EXISTS `dwt_warn_record` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `rule_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `warn_type` VARCHAR(32) NOT NULL DEFAULT '',
  `warn_level` VARCHAR(32) NOT NULL DEFAULT '',
  `target_type` VARCHAR(32) NOT NULL DEFAULT '',
  `target_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `target_name` VARCHAR(128) NOT NULL DEFAULT '',
  `warn_content` VARCHAR(1000) NOT NULL DEFAULT '',
  `trigger_value` DECIMAL(18,4) NOT NULL DEFAULT 0,
  `threshold_value` DECIMAL(18,4) NOT NULL DEFAULT 0,
  `warn_date` DATE DEFAULT NULL,
  `handle_status` VARCHAR(32) NOT NULL DEFAULT '',
  `handle_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `handle_time` DATETIME,
  `handle_result` VARCHAR(1000) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_warnrecord_type` (`warn_type`, `handle_status`),
  KEY `idx_warnrecord_target` (`target_type`, `target_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='预警记录';


CREATE TABLE IF NOT EXISTS `dwt_dashboard` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `dashboard_code` VARCHAR(64) NOT NULL DEFAULT '',
  `dashboard_name` VARCHAR(128) NOT NULL DEFAULT '',
  `scope_type` VARCHAR(32) NOT NULL DEFAULT '',
  `scope_value` VARCHAR(255) NOT NULL DEFAULT '',
  `layout_json` JSON,
  `role_codes` VARCHAR(500) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_dwt_dashboard_customer_id_dashboard_code` (`customer_id`, `dashboard_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='驾驶舱配置';



-- ==================== D17 消息中心（5 张） ====================

CREATE TABLE IF NOT EXISTS `msg_template` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `template_code` VARCHAR(64) NOT NULL DEFAULT '',
  `template_name` VARCHAR(128) NOT NULL DEFAULT '',
  `biz_type` VARCHAR(32) NOT NULL DEFAULT '',
  `channel_type` VARCHAR(32) NOT NULL DEFAULT '',
  `title_tpl` VARCHAR(255) NOT NULL DEFAULT '',
  `content_tpl` TEXT,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_msg_template_customer_id_template_code` (`customer_id`, `template_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='消息模板';


CREATE TABLE IF NOT EXISTS `msg_channel` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `channel_code` VARCHAR(64) NOT NULL DEFAULT '',
  `channel_name` VARCHAR(128) NOT NULL DEFAULT '',
  `channel_type` VARCHAR(32) NOT NULL DEFAULT '',
  `config_json` JSON,
  `daily_limit` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_msg_channel_customer_id_channel_code` (`customer_id`, `channel_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='消息通道配置';


CREATE TABLE IF NOT EXISTS `msg_task` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `task_name` VARCHAR(128) NOT NULL DEFAULT '',
  `template_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `channel_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `biz_type` VARCHAR(32) NOT NULL DEFAULT '',
  `biz_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `receiver_ids` VARCHAR(2000) NOT NULL DEFAULT '',
  `receiver_count` INT NOT NULL DEFAULT 0,
  `title` VARCHAR(255) NOT NULL DEFAULT '',
  `content` TEXT,
  `send_time` DATETIME,
  `success_count` INT NOT NULL DEFAULT 0,
  `fail_count` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_msgtask_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='消息发送任务';


CREATE TABLE IF NOT EXISTS `msg_record` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `task_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `template_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `receiver_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `receiver_name` VARCHAR(128) NOT NULL DEFAULT '',
  `receiver_contact` VARCHAR(128) NOT NULL DEFAULT '',
  `channel_type` VARCHAR(32) NOT NULL DEFAULT '',
  `title` VARCHAR(255) NOT NULL DEFAULT '',
  `content` TEXT,
  `send_time` DATETIME DEFAULT NULL,
  `read_time` DATETIME,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  `error_msg` VARCHAR(500) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_msgrecord_receiver` (`receiver_id`, `status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='消息发送记录';


CREATE TABLE IF NOT EXISTS `msg_subscription` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `biz_type` VARCHAR(32) NOT NULL DEFAULT '',
  `biz_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `channel_type` VARCHAR(32) NOT NULL DEFAULT '',
  `notify_level` VARCHAR(32) NOT NULL DEFAULT 'ALL',
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_msg_subscription_user_id_biz_type_biz_id_channel_type` (`user_id`, `biz_type`, `biz_id`, `channel_type`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_msgsub_user` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='消息订阅配置';



-- ==================== D18 教学资源与在线学习（7 张） ====================

CREATE TABLE IF NOT EXISTS `edu_resource` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `resource_code` VARCHAR(64) NOT NULL DEFAULT '',
  `resource_name` VARCHAR(255) NOT NULL DEFAULT '',
  `resource_type` VARCHAR(32) NOT NULL DEFAULT '',
  `subject` VARCHAR(64) NOT NULL DEFAULT '',
  `stage` VARCHAR(32) NOT NULL DEFAULT '',
  `grade_range` VARCHAR(64) NOT NULL DEFAULT '',
  `file_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `file_size` BIGINT NOT NULL DEFAULT 0,
  `file_ext` VARCHAR(32) NOT NULL DEFAULT '',
  `duration` INT NOT NULL DEFAULT 0,
  `cover_url` VARCHAR(500) NOT NULL DEFAULT '',
  `uploader_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `download_count` INT NOT NULL DEFAULT 0,
  `view_count` INT NOT NULL DEFAULT 0,
  `share_scope` VARCHAR(32) NOT NULL DEFAULT '',
  `tags` VARCHAR(500) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  `publish_time` DATETIME,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_resource_customer_id_resource_code` (`customer_id`, `resource_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_resource_type` (`resource_type`, `status`),
  KEY `idx_resource_uploader` (`uploader_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教学资源库';


CREATE TABLE IF NOT EXISTS `edu_question_bank` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `question_code` VARCHAR(64) NOT NULL DEFAULT '',
  `subject` VARCHAR(64) NOT NULL DEFAULT '',
  `question_type` VARCHAR(32) NOT NULL DEFAULT '',
  `content` TEXT,
  `options_json` JSON,
  `answer` TEXT,
  `analysis` TEXT,
  `difficulty` INT NOT NULL DEFAULT 3,
  `knowledge_point` VARCHAR(255) NOT NULL DEFAULT '',
  `source` VARCHAR(128) NOT NULL DEFAULT '',
  `uploader_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `use_count` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_question_bank_customer_id_question_code` (`customer_id`, `question_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_qb_subject` (`subject`, `question_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='题库';


CREATE TABLE IF NOT EXISTS `edu_online_course` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `course_code` VARCHAR(64) NOT NULL DEFAULT '',
  `course_name` VARCHAR(255) NOT NULL DEFAULT '',
  `teacher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `cover_url` VARCHAR(500) NOT NULL DEFAULT '',
  `intro` VARCHAR(2000) NOT NULL DEFAULT '',
  `outline` TEXT,
  `chapter_count` INT NOT NULL DEFAULT 0,
  `student_count` INT NOT NULL DEFAULT 0,
  `total_minutes` INT NOT NULL DEFAULT 0,
  `start_date` DATE,
  `end_date` DATE,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_online_course_customer_id_course_code` (`customer_id`, `course_code`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='在线课程';


CREATE TABLE IF NOT EXISTS `edu_homework` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `homework_title` VARCHAR(255) NOT NULL DEFAULT '',
  `online_course_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `class_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `teacher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `content` TEXT,
  `resource_ids` VARCHAR(2000) NOT NULL DEFAULT '',
  `question_ids` VARCHAR(2000) NOT NULL DEFAULT '',
  `assign_date` DATETIME DEFAULT NULL,
  `due_date` DATETIME DEFAULT NULL,
  `total_score` DECIMAL(6,2) NOT NULL DEFAULT 100,
  `submit_count` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_hw_class` (`class_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='在线作业';


CREATE TABLE IF NOT EXISTS `edu_homework_submit` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `homework_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `content` TEXT,
  `file_ids` VARCHAR(2000) NOT NULL DEFAULT '',
  `submit_time` DATETIME,
  `score` DECIMAL(6,2) NOT NULL DEFAULT 0,
  `teacher_comment` VARCHAR(1000) NOT NULL DEFAULT '',
  `review_time` DATETIME,
  `reviewer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_homework_submit_homework_id_student_id` (`homework_id`, `student_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_hwsub_hw` (`homework_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='作业提交';


CREATE TABLE IF NOT EXISTS `edu_wrong_question` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `student_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `question_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `subject` VARCHAR(64) NOT NULL DEFAULT '',
  `wrong_reason` VARCHAR(500) NOT NULL DEFAULT '',
  `wrong_count` INT NOT NULL DEFAULT 1,
  `last_wrong_date` DATE DEFAULT NULL,
  `mastered` TINYINT(1) NOT NULL DEFAULT 0,
  `review_count` INT NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_edu_wrong_question_student_id_question_id` (`student_id`, `question_id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_wrong_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='错题本';


CREATE TABLE IF NOT EXISTS `edu_qa` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `question_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `title` VARCHAR(255) NOT NULL DEFAULT '',
  `content` TEXT,
  `course_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `teacher_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `reply_count` INT NOT NULL DEFAULT 0,
  `view_count` INT NOT NULL DEFAULT 0,
  `last_reply_time` DATETIME,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_qa_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='在线答疑';



-- ==================== 校历与日历（3 张） ====================

CREATE TABLE IF NOT EXISTS `cal_holiday` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `holiday_name` VARCHAR(128) NOT NULL DEFAULT '',
  `holiday_date` DATE DEFAULT NULL,
  `holiday_type` VARCHAR(32) NOT NULL DEFAULT '',
  `day_type` VARCHAR(32) NOT NULL DEFAULT '',
  `days` INT NOT NULL DEFAULT 1,
  `description` VARCHAR(500) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_holiday_date` (`holiday_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='节假日';


CREATE TABLE IF NOT EXISTS `cal_schedule` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `schedule_title` VARCHAR(255) NOT NULL DEFAULT '',
  `schedule_type` VARCHAR(32) NOT NULL DEFAULT '',
  `start_time` DATETIME DEFAULT NULL,
  `end_time` DATETIME DEFAULT NULL,
  `space_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `owner_user_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id_ref` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `remind_before` INT NOT NULL DEFAULT 0,
  `content` VARCHAR(2000) NOT NULL DEFAULT '',
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`),
  KEY `idx_cal_time` (`start_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='校历日程';


CREATE TABLE IF NOT EXISTS `cal_attendance_period` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `customer_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `campus_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `org_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `create_by` INT UNSIGNED DEFAULT 0,
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_by` INT UNSIGNED DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `del_flag` TINYINT(1) NOT NULL DEFAULT 0,
  `remark` VARCHAR(500) DEFAULT '',
  `ext_json` JSON,
  `period_name` VARCHAR(64) NOT NULL DEFAULT '',
  `stage` VARCHAR(32) NOT NULL DEFAULT '',
  `start_time` TIME DEFAULT NULL,
  `end_time` TIME DEFAULT NULL,
  `late_grace_minutes` INT NOT NULL DEFAULT 0,
  `early_grace_minutes` INT NOT NULL DEFAULT 0,
  `check_type` VARCHAR(32) NOT NULL DEFAULT '',
  `sort_no` INT NOT NULL DEFAULT 0,
  `status` VARCHAR(32) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_cust_del` (`customer_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='考勤时段';


SET FOREIGN_KEY_CHECKS = 1;
