-- 校务子系统自有用户与权限管理：菜单、权限码、组件标识、school-admin 模板角色。
-- 幂等，可重复执行。回滚：rollback_school_system_admin.sql
--
-- 背景：校务系统缺少「账号与权限管理」入口。主系统把 school-admin 角色分配给
-- 校务管理员账号后，该账号需在校务系统内完成用户/角色/菜单授权。
-- 复用平台内核 backend/core/subsystem_admin.py（与物业同构，跨系统 id 一律丢弃）。
--
-- 命名说明：校务既有「用户管理」菜单（school-sys-user → sys_user_ext 校园扩展档案，
-- 管的是人-班级-校区映射）不是账号管理。本脚本新增的账号管理沿用
-- schema_subsystem_admin.sql 已建立的 school-system-user/-role/-menu 编码，
-- 在其上改为专属页面口径（SchoolAccountManage/SchoolRoleManage/SchoolMenuGrant），
-- 避免同一菜单出现两套编码。

-- ---------------------------------------------------------------------------
-- 1) 校务「权限管理」相关页面挂在既有「平台治理」目录下
--    （不新建独立 DIR，避免多一层无内容分组）
-- ---------------------------------------------------------------------------
-- 2) 三个管理页面（账号管理 / 角色管理 / 菜单授权）
--    放在「平台治理」目录下，与既有业务配置页并列。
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

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code, component_key, icon_key)
SELECT 'school-system-menu', (SELECT id FROM sys_menu WHERE menu_code = 'school-system' AND sub_code = 'school'),
       'MENU', '菜单授权', '/school/system/menu-grant', 'school:system:menu:list', 1, 0, 822, 1, 'school',
       'SchoolMenuGrant', 'menu'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-menu' AND sub_code = 'school');

-- ---------------------------------------------------------------------------
-- 3) 按钮级权限码（BUTTON 挂 MENU 之下；DIR 不提交按钮）
--    编码沿用 schema_subsystem_admin_v2.sql 已建立的按钮行，保证对存量库幂等。
-- ---------------------------------------------------------------------------
-- INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
--                       visible_flag, cache_flag, sort_no, status, sub_code)
-- SELECT 'school-system-user-create', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-user' AND sub_code = 'school'),
--        'BUTTON', '新增账号', '', 'school:system:user:create', 0, 0, 2, 1, 'school'
-- WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-user-create' AND sub_code = 'school');
--
-- INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
--                       visible_flag, cache_flag, sort_no, status, sub_code)
-- SELECT 'school-system-user-update', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-user' AND sub_code = 'school'),
--        'BUTTON', '编辑账号', '', 'school:system:user:update', 0, 0, 3, 1, 'school'
-- WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-user-update' AND sub_code = 'school');
--
-- INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
--                       visible_flag, cache_flag, sort_no, status, sub_code)
-- SELECT 'school-system-user-delete', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-user' AND sub_code = 'school'),
--        'BUTTON', '删除账号', '', 'school:system:user:delete', 0, 0, 4, 1, 'school'
-- WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-user-delete' AND sub_code = 'school');
--
-- INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
--                       visible_flag, cache_flag, sort_no, status, sub_code)
-- SELECT 'school-system-user-reset-pwd', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-user' AND sub_code = 'school'),
--        'BUTTON', '重置密码', '', 'school:system:user:reset-pwd', 0, 0, 5, 1, 'school'
-- WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-user-reset-pwd' AND sub_code = 'school');
--
-- INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
--                       visible_flag, cache_flag, sort_no, status, sub_code)
-- SELECT 'school-system-user-assign', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-user' AND sub_code = 'school'),
--        'BUTTON', '分配角色', '', 'school:system:user:assign', 0, 0, 6, 1, 'school'
-- WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-user-assign' AND sub_code = 'school');
--
-- INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
--                       visible_flag, cache_flag, sort_no, status, sub_code)
-- SELECT 'school-system-role-create', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-role' AND sub_code = 'school'),
--        'BUTTON', '新增角色', '', 'school:system:role:create', 0, 0, 2, 1, 'school'
-- WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-create' AND sub_code = 'school');
--
-- INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
--                       visible_flag, cache_flag, sort_no, status, sub_code)
-- SELECT 'school-system-role-update', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-role' AND sub_code = 'school'),
--        'BUTTON', '编辑角色', '', 'school:system:role:update', 0, 0, 3, 1, 'school'
-- WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-update' AND sub_code = 'school');
--
-- INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
--                       visible_flag, cache_flag, sort_no, status, sub_code)
-- SELECT 'school-system-role-delete', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-role' AND sub_code = 'school'),
--        'BUTTON', '删除角色', '', 'school:system:role:delete', 0, 0, 4, 1, 'school'
-- WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-delete' AND sub_code = 'school');
--
-- INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
--                       visible_flag, cache_flag, sort_no, status, sub_code)
-- SELECT 'school-system-role-assign', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-role' AND sub_code = 'school'),
--        'BUTTON', '分配菜单', '', 'school:system:role:assign', 0, 0, 5, 1, 'school'
-- WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-assign' AND sub_code = 'school');
--
-- INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
--                       visible_flag, cache_flag, sort_no, status, sub_code)
-- SELECT 'school-system-menu-assign', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-menu' AND sub_code = 'school'),
--        'BUTTON', '分配菜单', '', 'school:system:menu:assign', 0, 0, 2, 1, 'school'
-- WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-menu-assign' AND sub_code = 'school');

-- ---------------------------------------------------------------------------
-- 4) 组件标识注册（动态路由由组件注册表驱动，不手写 import）
-- ---------------------------------------------------------------------------
INSERT INTO sys_menu_component (sub_code, component_key, component_path, path_type, label, sort_no, status, created_at)
SELECT 'school', 'SchoolAccountManage', 'system/AccountManagePage.vue', 'MENU', '账号管理', 90, 1, NOW()
WHERE NOT EXISTS (SELECT 1 FROM sys_menu_component WHERE sub_code = 'school' AND component_key = 'SchoolAccountManage');

INSERT INTO sys_menu_component (sub_code, component_key, component_path, path_type, label, sort_no, status, created_at)
SELECT 'school', 'SchoolRoleManage', 'system/RoleManagePage.vue', 'MENU', '角色管理', 91, 1, NOW()
WHERE NOT EXISTS (SELECT 1 FROM sys_menu_component WHERE sub_code = 'school' AND component_key = 'SchoolRoleManage');

INSERT INTO sys_menu_component (sub_code, component_key, component_path, path_type, label, sort_no, status, created_at)
SELECT 'school', 'SchoolMenuGrant', 'system/MenuGrantPage.vue', 'MENU', '菜单授权', 92, 1, NOW()
WHERE NOT EXISTS (SELECT 1 FROM sys_menu_component WHERE sub_code = 'school' AND component_key = 'SchoolMenuGrant');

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
SELECT r.id, 1, m.id FROM sys_role r JOIN sys_menu m ON m.sub_code = 'school' AND m.status = 1
WHERE r.role_code = 'school-admin' AND r.customer_id = 1 AND r.sub_code = 'school';

INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT r.id, cs.customer_id, m.id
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
