-- 角色模型重构：模板角色共用引用 + 客户自建角色并存
-- 执行方式：/usr/local/mysql/bin/mysql -u root -p < backend/sql/common/schema_customer_role.sql
-- 对应回滚：backend/sql/common/rollback_customer_role.sql
--
-- 设计要点：
-- 1. sys_role 保留两种角色：customer_id=0 平台内置模板（admin/manager/reviewer/user），
--    customer_id>0 客户自建角色；不再在建客户时克隆模板角色到客户名下。
-- 2. 新增 sys_customer_role：客户"启用"的角色清单（引用模板或自建），承载该客户下
--    这个角色的数据范围（data_scope），实现"角色共用、数据范围按客户隔离"。
-- 3. sys_role_menu / sys_role_dept 增加 customer_id 列并纳入主键，授权按客户维度隔离；
--    customer_id=0 的行表示平台方自身的授权（历史 seed 授权均落此维度）。
-- 4. 幂等：所有补列/改主键/建表/迁移均通过 information_schema 判断，可重复执行。
-- 5. 迁移：把历史"克隆角色"(customer_id>0) 的菜单/部门授权折算到共用模板角色的
--    customer_id 维度；克隆角色无用户引用时直接删除，有引用时保留并登记为自建角色。
--    执行后递增 permission_version 清权限缓存。

USE video_manager;

-- ==================== 1. sys_customer_role：客户启用的角色 ====================
CREATE TABLE IF NOT EXISTS sys_customer_role (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键',
  customer_id   INT UNSIGNED NOT NULL COMMENT '客户 ID，指向 sys_customer.id',
  role_id       INT UNSIGNED NOT NULL COMMENT '角色 ID，指向 sys_role.id（模板 0 或自建 >0）',
  role_kind     VARCHAR(16) NOT NULL DEFAULT 'template' COMMENT '来源：template 平台模板 / own 客户自建',
  data_scope    VARCHAR(20) NOT NULL DEFAULT 'SELF' COMMENT '该客户下此角色的数据范围：ALL/DEPT/DEPT_TREE/SELF/CUSTOM',
  sort_no       INT NOT NULL DEFAULT 0 COMMENT '排序号',
  enabled_flag  TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用：1 启用 / 0 停用',
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  UNIQUE KEY uk_customer_role (customer_id, role_id),
  KEY idx_customer (customer_id, enabled_flag),
  CONSTRAINT fk_cr_customer FOREIGN KEY (customer_id) REFERENCES sys_customer (id) ON DELETE CASCADE,
  CONSTRAINT fk_cr_role FOREIGN KEY (role_id) REFERENCES sys_role (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='客户-角色关联：共用模板角色的启用与按客户的数据范围';

-- ==================== 2. sys_role_menu 增加 customer_id 维度 ====================
SET @col_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_role_menu' AND column_name = 'customer_id'
);
SET @sql = IF(@col_exists = 0,
  'ALTER TABLE sys_role_menu ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT ''授权所属客户：0 平台方，>0 客户'' AFTER role_id',
  'SELECT ''sys_role_menu.customer_id 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 主键改为 (customer_id, role_id, menu_id)：主键被外键引用，需先删外键，改完再重建。
SET @pk_cols = (
  SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index)
  FROM information_schema.statistics
  WHERE table_schema = DATABASE() AND table_name = 'sys_role_menu' AND index_name = 'PRIMARY'
);
-- 注意：MySQL 外键名在 schema 内全局唯一，DROP 与 ADD 同名不能在一条 ALTER 中完成，故拆步。
SET @need_change = IF(@pk_cols = 'role_id,menu_id', 1, 0);
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu DROP FOREIGN KEY fk_rm_role', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu DROP FOREIGN KEY fk_rm_menu', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu DROP PRIMARY KEY, ADD PRIMARY KEY (customer_id, role_id, menu_id)', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu ADD CONSTRAINT fk_rm_role FOREIGN KEY (role_id) REFERENCES sys_role (id) ON DELETE CASCADE', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu ADD CONSTRAINT fk_rm_menu FOREIGN KEY (menu_id) REFERENCES sys_menu (id) ON DELETE CASCADE', 'SELECT ''sys_role_menu 主键已是客户维度，跳过'' AS msg');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ==================== 3. sys_role_dept 增加 customer_id 维度 ====================
SET @col_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_role_dept' AND column_name = 'customer_id'
);
SET @sql = IF(@col_exists = 0,
  'ALTER TABLE sys_role_dept ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT ''授权所属客户：0 平台方，>0 客户'' AFTER role_id',
  'SELECT ''sys_role_dept.customer_id 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @pk_cols = (
  SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index)
  FROM information_schema.statistics
  WHERE table_schema = DATABASE() AND table_name = 'sys_role_dept' AND index_name = 'PRIMARY'
);
SET @need_change = IF(@pk_cols = 'role_id,dept_id', 1, 0);
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept DROP FOREIGN KEY fk_rd_role', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept DROP FOREIGN KEY fk_rd_dept', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept DROP PRIMARY KEY, ADD PRIMARY KEY (customer_id, role_id, dept_id)', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept ADD CONSTRAINT fk_rd_role FOREIGN KEY (role_id) REFERENCES sys_role (id) ON DELETE CASCADE', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept ADD CONSTRAINT fk_rd_dept FOREIGN KEY (dept_id) REFERENCES sys_dept (id) ON DELETE CASCADE', 'SELECT ''sys_role_dept 主键已是客户维度，跳过'' AS msg');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ==================== 4. 存量数据迁移 ====================
-- 4.1 为每个客户登记其"启用"的模板角色（沿用原克隆角色的数据范围作为起始值）。
--     仅登记该客户名下存在克隆角色的模板，避免给所有客户灌入 4 个模板造成角色页再膨胀。
INSERT IGNORE INTO sys_customer_role (customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag)
SELECT r.customer_id, t.id, 'template', r.data_scope, r.sort_no, r.status
FROM sys_role r
JOIN sys_role t ON t.customer_id = 0 AND t.role_code = r.role_code
WHERE r.customer_id > 0 AND r.built_in = 1;

-- 4.2 把克隆角色(id>0)的菜单授权折算到共用模板角色(t.id)的客户维度。
--     IGNORE 处理目标已存在的冲突（幂等重跑）。
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT r.customer_id, t.id, rm.menu_id
FROM sys_role r
JOIN sys_role t ON t.customer_id = 0 AND t.role_code = r.role_code
JOIN sys_role_menu rm ON rm.role_id = r.id AND rm.customer_id = 0
WHERE r.customer_id > 0 AND r.built_in = 1;

-- 4.3 同理迁移部门授权。
INSERT IGNORE INTO sys_role_dept (customer_id, role_id, dept_id)
SELECT r.customer_id, t.id, rd.dept_id
FROM sys_role r
JOIN sys_role t ON t.customer_id = 0 AND t.role_code = r.role_code
JOIN sys_role_dept rd ON rd.role_id = r.id AND rd.customer_id = 0
WHERE r.customer_id > 0 AND r.built_in = 1;

-- 4.4 清理克隆角色的旧授权行（customer_id=0 且 role_id 指向克隆角色）。
DELETE rm FROM sys_role_menu rm
JOIN sys_role r ON r.id = rm.role_id
WHERE r.customer_id > 0 AND r.built_in = 1 AND rm.customer_id = 0;

DELETE rd FROM sys_role_dept rd
JOIN sys_role r ON r.id = rd.role_id
WHERE r.customer_id > 0 AND r.built_in = 1 AND rd.customer_id = 0;

-- 4.5 克隆角色的用户引用重定向到对应模板角色。
--     克隆角色判定 = customer_id>0 且 built_in=1（建客户时的自动克隆）。
--     先删掉"用户已持有对应模板角色"的重复引用，避免重定向时主键冲突。
DELETE ur FROM sys_user_role ur
JOIN sys_role clone ON clone.id = ur.role_id AND clone.customer_id > 0 AND clone.built_in = 1
JOIN sys_role tpl ON tpl.customer_id = 0 AND tpl.role_code = clone.role_code
JOIN sys_user_role exist ON exist.user_id = ur.user_id AND exist.role_id = tpl.id;

UPDATE sys_user_role ur
JOIN sys_role clone ON clone.id = ur.role_id AND clone.customer_id > 0 AND clone.built_in = 1
JOIN sys_role tpl ON tpl.customer_id = 0 AND tpl.role_code = clone.role_code
SET ur.role_id = tpl.id;

-- 4.6 删除全部克隆角色（此时已无用户/授权引用）。
DELETE FROM sys_role WHERE customer_id > 0 AND built_in = 1;

-- 4.7 真正的自建角色（customer_id>0 且 built_in=0）登记为 own。
INSERT IGNORE INTO sys_customer_role (customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag)
SELECT r.customer_id, r.id, 'own', r.data_scope, r.sort_no, r.status
FROM sys_role r
WHERE r.customer_id > 0 AND r.built_in = 0;

-- 4.8 平台方登记：平台运营方(customer_id=1)启用全部 4 个模板角色，数据范围取模板自身。
INSERT IGNORE INTO sys_customer_role (customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag)
SELECT 1, r.id, 'template', r.data_scope, r.sort_no, r.status
FROM sys_role r WHERE r.customer_id = 0;

-- ==================== 5. 取消平台模板归属（2026-12-07，幂等） ====================
-- 「平台角色模板」虚拟归属(customer_id=0)取消：内置角色统一归属平台运营方(id=1)，
-- 每条角色数据都有真实客户归属可查；跨客户复用走 sys_customer_role 登记记录。
-- 依赖本脚本 §1-§4 建立的 sys_customer_role 与客户维度授权结构，故放在 §4.8 之后。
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

-- ==================== 6. 递增权限缓存版本 ====================
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';

-- ==================== 校验输出 ====================
SELECT 'sys_customer_role' AS tbl, COUNT(*) AS rows_count FROM sys_customer_role
UNION ALL SELECT 'sys_role_menu(customer>0)', COUNT(*) FROM sys_role_menu WHERE customer_id > 0
UNION ALL SELECT 'sys_role(customer>0)', COUNT(*) FROM sys_role WHERE customer_id > 0;
