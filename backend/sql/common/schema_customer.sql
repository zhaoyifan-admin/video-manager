-- 多客户（租户）与子系统订阅：增量幂等 DDL
-- 执行方式：/usr/local/mysql/bin/mysql -u root -p < backend/sql/common/schema_customer.sql
-- 与 backend/sql/common/base_schema.sql 同范式（CREATE TABLE IF NOT EXISTS + information_schema 幂等补列 + INSERT IGNORE seed）
-- 不改动现有表语义；独立文件，可重复执行。执行后递增 permission_version 清权限缓存。
-- 决策依据：角色按客户隔离；保持单一 Flask 入口 + 路径前缀挂载；视频纳入统一 RBAC 并保留 role 兼容层。

USE video_manager;

-- ==================== 1. 客户主体 ====================
CREATE TABLE IF NOT EXISTS sys_customer (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '客户 ID',
  customer_code VARCHAR(64) NOT NULL UNIQUE COMMENT '客户编码：稳定键',
  customer_name VARCHAR(64) NOT NULL COMMENT '客户名称',
  short_name    VARCHAR(16) NOT NULL DEFAULT '' COMMENT '简称',
  contact_name  VARCHAR(50) NOT NULL DEFAULT '' COMMENT '联系人',
  contact_phone VARCHAR(30) NOT NULL DEFAULT '' COMMENT '联系电话',
  status        TINYINT(1) NOT NULL DEFAULT 1 COMMENT '状态：1 启用 / 0 停用',
  remark        VARCHAR(255) NOT NULL DEFAULT '' COMMENT '备注',
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  KEY idx_status (status)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='客户（租户）主体：账号、角色、部门均归属客户';

-- 固定 id=1 为平台运营方：存量账号补列时 DEFAULT 1 指向本行，不产生无主账号。
INSERT IGNORE INTO sys_customer
  (id, customer_code, customer_name, short_name, status, remark)
VALUES
  (1, 'platform', '平台运营方', '平台', 1, '内置客户：平台超管与内置角色归属，不对外交付');

-- ==================== 2. 客户与子系统订阅 ====================
CREATE TABLE IF NOT EXISTS sys_customer_subsystem (
  id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '订阅 ID',
  customer_id  INT UNSIGNED NOT NULL COMMENT '客户 ID，指向 sys_customer.id',
  sub_code     VARCHAR(64) NOT NULL COMMENT '子系统编码，对应 sys_subsystem.sub_code',
  enabled_flag TINYINT(1) NOT NULL DEFAULT 1 COMMENT '订阅状态：1 启用 / 0 暂停',
  expires_at   DATETIME NULL COMMENT '到期时间，NULL 表示长期有效',
  remark       VARCHAR(255) NOT NULL DEFAULT '' COMMENT '备注',
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  UNIQUE KEY uk_customer_sub (customer_id, sub_code),
  KEY idx_sub (sub_code)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='客户-子系统订阅：决定该客户可见与可用的子系统';

-- 主系统（管理控制台）是平台底座，所有客户天然可用，不参与订阅；
-- 视频/物业等真实子系统按 sys_subsystem 登记，由管理员逐客户授权订阅。

-- ==================== 3. 幂等补列：客户归属 ====================
-- users.customer_id：存量账号补列后归到平台客户，由管理员再逐个迁移到目标客户。
SET @uc_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'users' AND column_name = 'customer_id'
);
SET @uc_ddl = IF(
  @uc_exists = 0,
  'ALTER TABLE users ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 1 COMMENT ''所属客户 ID，指向 sys_customer.id；1 为平台运营方'' AFTER id',
  'SELECT ''users.customer_id 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @uc_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
-- 索引单独补：列已存在但索引缺失的库也能补齐。
SET @uc_idx = (
  SELECT COUNT(*) FROM information_schema.statistics
  WHERE table_schema = DATABASE() AND table_name = 'users' AND index_name = 'idx_customer'
);
SET @uc_idx_ddl = IF(
  @uc_idx = 0,
  'ALTER TABLE users ADD KEY idx_customer (customer_id)',
  'SELECT ''users.idx_customer 已存在，跳过'' AS msg'
);
PREPARE stmt FROM @uc_idx_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- sys_role.customer_id：0 表示平台内置角色（模板/平台方专用），>0 表示客户自有角色。
SET @rc_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_role' AND column_name = 'customer_id'
);
SET @rc_ddl = IF(
  @rc_exists = 0,
  'ALTER TABLE sys_role ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT ''所属客户 ID：0 平台内置角色，>0 客户自有角色'' AFTER id',
  'SELECT ''sys_role.customer_id 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @rc_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 角色编码唯一键改为（客户, 编码）复合唯一：不同客户可各有一套 manager / operator。
SET @rc_uniq = (
  SELECT COUNT(*) FROM information_schema.statistics
  WHERE table_schema = DATABASE() AND table_name = 'sys_role' AND index_name = 'uk_customer_role'
);
SET @rc_uniq_ddl = IF(
  @rc_uniq = 0,
  'ALTER TABLE sys_role DROP INDEX role_code, ADD UNIQUE KEY uk_customer_role (customer_id, role_code)',
  'SELECT ''sys_role.uk_customer_role 已存在，跳过'' AS msg'
);
PREPARE stmt FROM @rc_uniq_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 存量四个内置角色归入平台客户维度（customer_id=0），保持 admin/reviewer/manager/user 编码不变。
UPDATE sys_role SET customer_id = 0 WHERE customer_id = 0 OR customer_id IS NULL;

-- sys_dept.customer_id：部门树按客户隔离，CUSTOM 数据范围只在客户内部生效。
SET @dc_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'customer_id'
);
SET @dc_ddl = IF(
  @dc_exists = 0,
  'ALTER TABLE sys_dept ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 1 COMMENT ''所属客户 ID，指向 sys_customer.id；1 为平台运营方'' AFTER id',
  'SELECT ''sys_dept.customer_id 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @dc_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- ==================== 4. 幂等补列：审计上下文 ====================
-- 三列同批新增，以首列是否存在作为整批判定；缺列的历史库一次补齐。
SET @ol_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_operate_log' AND column_name = 'customer_id'
);
SET @ol_ddl = IF(
  @ol_exists = 0,
  'ALTER TABLE sys_operate_log ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT ''操作人所属客户 ID，未登录为 0'' AFTER operator_id, ADD COLUMN sub_code VARCHAR(64) NOT NULL DEFAULT '''' COMMENT ''操作所在子系统编码，空为主系统'' AFTER customer_id, ADD COLUMN permission_code VARCHAR(100) NOT NULL DEFAULT '''' COMMENT ''命中的功能权限码'' AFTER sub_code, ADD KEY idx_customer (customer_id, created_at), ADD KEY idx_sub (sub_code)',
  'SELECT ''sys_operate_log 审计上下文字段已存在，跳过'' AS msg'
);
PREPARE stmt FROM @ol_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @ll_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_login_log' AND column_name = 'customer_id'
);
SET @ll_ddl = IF(
  @ll_exists = 0,
  'ALTER TABLE sys_login_log ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT ''登录账号所属客户 ID，失败且账号不存在为 0'' AFTER user_id, ADD COLUMN sub_code VARCHAR(64) NOT NULL DEFAULT '''' COMMENT ''登录入口子系统编码，空为主系统'' AFTER customer_id, ADD KEY idx_customer (customer_id, created_at)',
  'SELECT ''sys_login_log 审计上下文字段已存在，跳过'' AS msg'
);
PREPARE stmt FROM @ll_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @el_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_exception_log' AND column_name = 'customer_id'
);
SET @el_ddl = IF(
  @el_exists = 0,
  'ALTER TABLE sys_exception_log ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT ''触发账号所属客户 ID，未登录为 0'' AFTER user_id, ADD COLUMN sub_code VARCHAR(64) NOT NULL DEFAULT '''' COMMENT ''发生异常的子系统编码，空为主系统'' AFTER customer_id, ADD KEY idx_customer (customer_id, created_at)',
  'SELECT ''sys_exception_log 审计上下文字段已存在，跳过'' AS msg'
);
PREPARE stmt FROM @el_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- ==================== 5. 中控配置台菜单与按钮 ====================
-- component_key 留空，与 property-* seed 一致；路由组件由前端动态路由白名单注册。
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sub_code, sort_no, visible_flag, cache_flag)
VALUES
  ('customer-root',        '',              'DIR',    '客户与授权',        '/main/customer',            '', 'user',        '',                             '', 700, 1, 0),
  ('customer-list',        'customer-root', 'MENU',   '客户管理',          '/main/customer/list',       '', 'office-building', 'system:customer:list',       '', 701, 1, 0),
  -- 订阅与跨系统权限都依赖「先选定客户」，已并入客户管理页的行内按钮；
  -- 菜单保留仅为承载权限码（授权树仍可勾选），visible_flag=0 避免出现空壳页。
  ('customer-subscription','customer-root', 'MENU',   '子系统订阅',        '/main/customer/subscription','', 'app-store',    'system:subscription:list',     '', 702, 0, 0),
  ('customer-auth',        'customer-root', 'MENU',   '跨系统权限配置',    '/main/customer/auth',       '', 'lock',         'system:customer:auth:view',    '', 703, 0, 0),
  ('customer-create',      'customer-list', 'BUTTON', '新增客户',          '',                              '', '',           'system:customer:create',       '', 704, 0, 0),
  ('customer-update',      'customer-list', 'BUTTON', '编辑客户',          '',                              '', '',           'system:customer:update',       '', 705, 0, 0),
  ('customer-delete',      'customer-list', 'BUTTON', '删除客户',          '',                              '', '',           'system:customer:delete',       '', 706, 0, 0),
  ('subscription-assign',  'customer-subscription', 'BUTTON', '保存订阅',  '',                              '', '',           'system:subscription:assign',   '', 707, 0, 0),
  ('customer-auth-save',   'customer-auth', 'BUTTON', '保存权限',          '',                              '', '',           'system:customer:auth:save',    '', 708, 0, 0);

UPDATE sys_menu m
JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.parent_code <> '' AND m.parent_id = 0;

-- 平台超管获得全部新增菜单与按钮。
INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1
  AND (m.menu_code = 'customer-root' OR m.permission_code LIKE 'system:customer:%' OR m.permission_code LIKE 'system:subscription:%')
WHERE r.role_code = 'admin' AND r.customer_id = 0;

-- 内置英文译文：中文源文案仍在 sys_menu.title，此处只补译文。
INSERT INTO sys_i18n_en_us_menu (ref_id, field, value)
SELECT m.id, 'title', seed.trans
FROM sys_menu m
JOIN (
  SELECT 'customer-root' AS code, 'Customers & access' AS trans
  UNION ALL SELECT 'customer-list', 'Customers'
  UNION ALL SELECT 'customer-subscription', 'Subscriptions'
  UNION ALL SELECT 'customer-auth', 'Cross-system permissions'
  UNION ALL SELECT 'customer-create', 'Create customer'
  UNION ALL SELECT 'customer-update', 'Edit customer'
  UNION ALL SELECT 'customer-delete', 'Delete customer'
  UNION ALL SELECT 'subscription-assign', 'Save subscriptions'
  UNION ALL SELECT 'customer-auth-save', 'Save permissions'
) seed ON seed.code = m.menu_code
ON DUPLICATE KEY UPDATE value = VALUES(value);

-- ==================== 6. 缓存失效 ====================
-- 菜单、权限、字典缓存统一按版本号失效；接口写操作也会调用 bump_permission_version()。
UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';

-- ==================== 7. 取消平台模板归属（2026-12-07，幂等） ====================
-- 「平台角色模板」虚拟归属(customer_id=0)取消：内置角色统一归属平台运营方(id=1)，
-- 每条角色数据都有真实客户归属可查；跨客户复用走 sys_customer_role 登记记录。
UPDATE sys_role SET customer_id = 1 WHERE customer_id = 0;
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 1, role_id, menu_id FROM sys_role_menu WHERE customer_id = 0;
DELETE FROM sys_role_menu WHERE customer_id = 0;
INSERT IGNORE INTO sys_role_dept (customer_id, role_id, dept_id)
SELECT 1, role_id, dept_id FROM sys_role_dept WHERE customer_id = 0;
DELETE FROM sys_role_dept WHERE customer_id = 0;
-- 内置角色登记给已存在客户（不含平台运营方自身，其已有登记），客户可按需在授权台移除。
INSERT IGNORE INTO sys_customer_role (customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag)
SELECT c.id, r.id, 'template', r.data_scope, r.sort_no, 1
FROM sys_customer c
JOIN sys_role r ON r.customer_id = 1 AND r.built_in = 1
WHERE c.id <> 1;
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';
