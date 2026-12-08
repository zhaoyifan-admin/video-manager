-- 子系统管理优化 v2：区分「主系统创建的管理账号」与「子系统自建用户」；菜单页支持管理员分配权限。
-- 幂等，可重复执行。回滚：rollback_subsystem_admin_v2.sql

-- 1) users 增加账号归属字段。
--    sub_code: 账号归属系统，main=主系统管理账号，property/school=子系统自建用户。
--    is_subsystem_admin: 1=主系统创建并分配的子系统管理账号（子系统侧只读，不可删改）。
SET @col = (SELECT COUNT(*) FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'sub_code');
SET @sql = IF(@col = 0,
  'ALTER TABLE users ADD COLUMN sub_code VARCHAR(64) NOT NULL DEFAULT ''main'' COMMENT ''账号归属系统'' AFTER customer_id',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @col = (SELECT COUNT(*) FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'is_subsystem_admin');
SET @sql = IF(@col = 0,
  'ALTER TABLE users ADD COLUMN is_subsystem_admin TINYINT NOT NULL DEFAULT 0 COMMENT ''1=主系统创建分配的子系统管理账号'' AFTER sub_code',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
UPDATE users SET sub_code = 'main' WHERE sub_code IS NULL OR sub_code = '';

-- 2) 内置子系统管理角色（平台模板，主系统分配用）。拥有本系统全部菜单与按钮权限。
--    有迹可查铁律：模板角色归属平台运营方(customer_id=1)，禁止 customer_id=0。
INSERT INTO sys_role (customer_id, sub_code, role_code, role_name, data_scope, sort_no, status, built_in, remark)
SELECT 1, 'property', 'property-admin', '物业管理账号', 'ALL', 5, 1, 1, '主系统创建分配，子系统内只读'
WHERE NOT EXISTS (SELECT 1 FROM sys_role WHERE sub_code = 'property' AND role_code = 'property-admin');
INSERT INTO sys_role (customer_id, sub_code, role_code, role_name, data_scope, sort_no, status, built_in, remark)
SELECT 1, 'school', 'school-admin', '校务管理账号', 'ALL', 5, 1, 1, '主系统创建分配，子系统内只读'
WHERE NOT EXISTS (SELECT 1 FROM sys_role WHERE sub_code = 'school' AND role_code = 'school-admin');

-- 3) 用户 CRUD 按钮权限码。
--    幂等写法：父菜单用 FROM sys_menu p 取，父菜单不存在时该 INSERT 天然跳过，
--    不会因 parent_id 为 NULL 触发 IntegrityError(1048) 中断整个脚本。
--    （历史故障：school 段引用了已废弃的 school-system-user 菜单，
--      而 sys_menu.parent_id 为 NOT NULL，导致脚本在此报错中断、
--      property-admin 角色与其授权从未落库。）
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-user-create', p.id, 'BUTTON', '新增用户', '', 'property:system:user:create', 0, 0, 2, 1, 'property'
FROM sys_menu p
WHERE p.menu_code = 'property-system-user' AND p.sub_code = 'property'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-user-create');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-user-update', p.id, 'BUTTON', '编辑用户', '', 'property:system:user:update', 0, 0, 3, 1, 'property'
FROM sys_menu p
WHERE p.menu_code = 'property-system-user' AND p.sub_code = 'property'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-user-update');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-user-delete', p.id, 'BUTTON', '删除用户', '', 'property:system:user:delete', 0, 0, 4, 1, 'property'
FROM sys_menu p
WHERE p.menu_code = 'property-system-user' AND p.sub_code = 'property'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-user-delete');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-user-reset-pwd', p.id, 'BUTTON', '重置密码', '', 'property:system:user:reset-pwd', 0, 0, 5, 1, 'property'
FROM sys_menu p
WHERE p.menu_code = 'property-system-user' AND p.sub_code = 'property'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-user-reset-pwd');

-- 3.1) 校务侧同名按钮：沿用 v2 早期编码 school-system-user-*。
--      父菜单 school-system-user 已由 schema_school_system_admin.sql 改名/替换为
--      school-system-account，校务后端实际校验的也是 school:system:account:* 系列权限码
--      （见 backend/school/domains/system_admin.py）。
--      本段保留仅为存量库幂等兼容；父菜单不存在时自动跳过，不再中断脚本。
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-user-create', p.id, 'BUTTON', '新增用户', '', 'school:system:user:create', 0, 0, 2, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-user' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-user-create');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-user-update', p.id, 'BUTTON', '编辑用户', '', 'school:system:user:update', 0, 0, 3, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-user' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-user-update');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-user-delete', p.id, 'BUTTON', '删除用户', '', 'school:system:user:delete', 0, 0, 4, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-user' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-user-delete');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-user-reset-pwd', p.id, 'BUTTON', '重置密码', '', 'school:system:user:reset-pwd', 0, 0, 5, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-user' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-user-reset-pwd');

-- 4) 内置管理角色授权：本系统全部菜单/按钮（含新增的 CRUD 权限码）。
--    内核 _load_permissions 按 rm.customer_id 过滤，因此模板角色的授权需按客户维度落库：
--    平台运营方(customer_id=1)维度 + 已订阅本系统且已启用该角色的客户维度各自复制一份；
--    customer_id=0 的「全量」旧机制已废弃（平台 admin 由 rbac 内核分支直接放行）。
INSERT IGNORE INTO sys_role_menu (role_id, customer_id, menu_id)
SELECT r.id, 1, m.id FROM sys_role r JOIN sys_menu m ON m.sub_code = r.sub_code AND m.status = 1
WHERE r.role_code IN ('property-admin', 'school-admin') AND r.customer_id = 1;

-- 5) 客户启用模板管理角色，保证主系统分配时可通过 sys_customer_role 校验。
--    仅对「已订阅本系统」的客户登记，避免把 property-admin / school-admin
--    授予未订阅对应子系统的客户（与 schema_school_system_admin.sql §5.3 同口径）。
INSERT IGNORE INTO sys_customer_role (customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag)
SELECT c.id, r.id, 'template', 'ALL', 5, 1
  FROM sys_customer c
  JOIN sys_role r ON r.role_code IN ('property-admin', 'school-admin') AND r.customer_id = 1
  JOIN sys_customer_subsystem cs ON cs.customer_id = c.id AND cs.sub_code = r.sub_code
   AND cs.enabled_flag = 1 AND (cs.expires_at IS NULL OR cs.expires_at > NOW())
 WHERE c.status = 1;

-- 4.1) 客户维度授权（依赖 §5 已建立的 sys_customer_role 登记）。
--      顺序要求：必须排在 §5 之后，否则首轮执行时该步查不到客户登记而不落库。
INSERT IGNORE INTO sys_role_menu (role_id, customer_id, menu_id)
SELECT r.id, cr.customer_id, m.id
  FROM sys_role r
  JOIN sys_customer_role cr ON cr.role_id = r.id AND cr.enabled_flag = 1
  JOIN sys_menu m ON m.sub_code = r.sub_code AND m.status = 1
 WHERE r.role_code IN ('property-admin', 'school-admin') AND r.customer_id = 1;

-- 6) admin 模板角色也补上新按钮，平台超管按角色授权时可用。
INSERT IGNORE INTO sys_role_menu (role_id, customer_id, menu_id)
SELECT r.id, 1, m.id FROM sys_role r JOIN sys_menu m
  ON m.sub_code IN ('property', 'school') AND (m.permission_code LIKE 'property:system:%' OR m.permission_code LIKE 'school:system:%')
WHERE r.role_code = 'admin' AND r.customer_id = 1;

-- 7) 缓存失效。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
