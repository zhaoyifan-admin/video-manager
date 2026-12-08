-- 子系统自有「菜单 / 角色 / 用户」管理：菜单由主系统建立，子系统管理员只做分配。
-- 角色增加 sub_code 归属，使子系统可自建/编辑本系统角色；账号仍由主系统统一维护。
-- 幂等；可重复执行。执行：mysql -u<user> -p<db> < backend/schema_subsystem_admin.sql

-- 1) sys_role.sub_code：角色归属子系统。存量角色归 main，主系统角色管理只显示 main。
SET @col = (SELECT COUNT(*) FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_role' AND COLUMN_NAME = 'sub_code');
SET @sql = IF(@col = 0,
  'ALTER TABLE sys_role ADD COLUMN sub_code VARCHAR(64) NOT NULL DEFAULT ''main'' COMMENT ''角色归属系统：main/property/school'' AFTER customer_id',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
UPDATE sys_role SET sub_code = 'main' WHERE sub_code IS NULL OR sub_code = '';

-- 2) 组件标识：两个子系统共用三个页面组件（页面按 sub_code 读取各自 API）。
INSERT IGNORE INTO sys_menu_component (sub_code, component_key, component_path, label, sort_no) VALUES
  ('property', 'SubsystemMenuManagePage',  'system/SubsystemMenuManagePage.vue',  '菜单管理', 60),
  ('property', 'SubsystemRoleManagePage',  'system/SubsystemRoleManagePage.vue',  '角色管理', 70),
  ('property', 'SubsystemUserManagePage',  'system/SubsystemUserManagePage.vue',  '用户管理', 80),
  ('school',   'SubsystemMenuManagePage',  'system/SubsystemMenuManagePage.vue',  '菜单管理', 80),
  ('school',   'SubsystemRoleManagePage',  'system/SubsystemRoleManagePage.vue',  '角色管理', 90),
  ('school',   'SubsystemUserManagePage',  'system/SubsystemUserManagePage.vue',  '用户管理', 100);

-- 3) 物业：系统管理目录 + 三个菜单。component_key 指向组件注册表。
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system', 293, 'DIR', '系统管理', '', '', '', 0, 0, 618, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system');
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-menu', (SELECT id FROM sys_menu WHERE menu_code = 'property-system'),
       'MENU', '菜单管理', '/property/system/menus', 'SubsystemMenuManagePage',
       'property:system:menu:list', 0, 0, 619, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-menu');
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-role', (SELECT id FROM sys_menu WHERE menu_code = 'property-system'),
       'MENU', '角色管理', '/property/system/roles', 'SubsystemRoleManagePage',
       'property:system:role:list', 0, 0, 620, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-role');
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-user', (SELECT id FROM sys_menu WHERE menu_code = 'property-system'),
       'MENU', '用户管理', '/property/system/users', 'SubsystemUserManagePage',
       'property:system:user:list', 0, 0, 621, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-user');

-- 4) 校务：系统管理目录 + 三个菜单。
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system', 491, 'DIR', '系统管理', '', '', '', 0, 0, 790, 1, 'school'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system');
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-menu', (SELECT id FROM sys_menu WHERE menu_code = 'school-system'),
       'MENU', '菜单管理', '/school/system/menus', 'SubsystemMenuManagePage',
       'school:system:menu:list', 0, 0, 791, 1, 'school'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-menu');
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role', (SELECT id FROM sys_menu WHERE menu_code = 'school-system'),
       'MENU', '角色管理', '/school/system/roles', 'SubsystemRoleManagePage',
       'school:system:role:list', 0, 0, 792, 1, 'school'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role');
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-user', (SELECT id FROM sys_menu WHERE menu_code = 'school-system'),
       'MENU', '用户管理', '/school/system/users', 'SubsystemUserManagePage',
       'school:system:user:list', 0, 0, 793, 1, 'school'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-user');

-- 5) 按钮权限码：菜单分配 / 角色增删改 / 用户分配角色。挂在对应 MENU 下。
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-menu-assign', (SELECT id FROM sys_menu WHERE menu_code = 'property-system-menu'),
       'BUTTON', '分配菜单', '', 'property:system:menu:assign', 0, 0, 1, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-menu-assign');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-role-create', (SELECT id FROM sys_menu WHERE menu_code = 'property-system-role'),
       'BUTTON', '新增角色', '', 'property:system:role:create', 0, 0, 1, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-role-create');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-role-update', (SELECT id FROM sys_menu WHERE menu_code = 'property-system-role'),
       'BUTTON', '编辑角色', '', 'property:system:role:update', 0, 0, 2, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-role-update');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-role-delete', (SELECT id FROM sys_menu WHERE menu_code = 'property-system-role'),
       'BUTTON', '删除角色', '', 'property:system:role:delete', 0, 0, 3, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-role-delete');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-role-assign', (SELECT id FROM sys_menu WHERE menu_code = 'property-system-role'),
       'BUTTON', '分配菜单', '', 'property:system:role:assign', 0, 0, 4, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-role-assign');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-user-assign', (SELECT id FROM sys_menu WHERE menu_code = 'property-system-user'),
       'BUTTON', '分配角色', '', 'property:system:user:assign', 0, 0, 1, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-user-assign');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-menu-assign', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-menu'),
       'BUTTON', '分配菜单', '', 'school:system:menu:assign', 0, 0, 1, 1, 'school'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-menu-assign');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-create', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-role'),
       'BUTTON', '新增角色', '', 'school:system:role:create', 0, 0, 1, 1, 'school'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-create');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-update', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-role'),
       'BUTTON', '编辑角色', '', 'school:system:role:update', 0, 0, 2, 1, 'school'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-update');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-delete', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-role'),
       'BUTTON', '删除角色', '', 'school:system:role:delete', 0, 0, 3, 1, 'school'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-delete');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-assign', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-role'),
       'BUTTON', '分配菜单', '', 'school:system:role:assign', 0, 0, 4, 1, 'school'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-assign');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-user-assign', (SELECT id FROM sys_menu WHERE menu_code = 'school-system-user'),
       'BUTTON', '分配角色', '', 'school:system:user:assign', 0, 0, 1, 1, 'school'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-user-assign');

-- 6) admin 角色补授权：平台方 admin（customer_id=1）已享受全量码，这里给按角色授权的
--    客户方 admin 也补上，保证子系统管理员进入三个页面后按钮可用。
--    有迹可查铁律：授权行落平台运营方维度(customer_id=1)，customer_id=0 旧机制已废弃。
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 1, r.id, m.id
  FROM sys_role r
  JOIN sys_menu m ON m.sub_code IN ('property', 'school')
                 AND (m.menu_code IN ('property-system', 'property-system-menu', 'property-system-role',
                                      'property-system-user', 'school-system', 'school-system-menu',
                                      'school-system-role', 'school-system-user')
                      OR m.permission_code LIKE 'property:system:%'
                      OR m.permission_code LIKE 'school:system:%')
 WHERE r.role_code = 'admin' AND r.customer_id = 1;

-- 7) 触发权限缓存刷新。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
