-- 回滚：角色模型重构（模板共用引用 + 客户自建）
-- 执行方式：/usr/local/mysql/bin/mysql -u root -p < backend/sql/common/rollback_customer_role.sql
-- 对应前滚：backend/sql/common/schema_customer_role.sql
--
-- 注意：本回滚恢复"每客户克隆角色"的旧模型。
-- 1. 为每个客户按 sys_customer_role 中启用的模板角色重建克隆角色；
-- 2. 把客户维度的授权(sys_role_menu/sys_role_dept customer_id>0)折算回克隆角色 id；
-- 3. 删除 sys_customer_role；移除 sys_role_menu/sys_role_dept 的 customer_id 列并恢复旧主键；
-- 4. 恢复权限缓存版本号。
-- 回滚后需重启后端并清前端缓存。

USE video_manager;

-- 是否已经处于"新模型"（sys_customer_role 存在）= 1；已回滚则为 0。
SET @new_model = (
  SELECT COUNT(*) FROM information_schema.tables
  WHERE table_schema = DATABASE() AND table_name = 'sys_customer_role'
);

-- ==================== 1. 为各客户重建克隆角色 ====================
-- 仅对 role_kind='template' 且客户不是平台方(1)的登记项重建；自建角色(role_kind='own')已存在于 sys_role，跳过。
SET @sql = IF(@new_model = 1, '
INSERT INTO sys_role (role_code, role_name, data_scope, sort_no, status, built_in, remark, customer_id)
SELECT t.role_code, t.role_name, cr.data_scope, cr.sort_no, cr.enabled_flag, t.built_in, t.remark, cr.customer_id
FROM sys_customer_role cr
JOIN sys_role t ON t.id = cr.role_id AND t.customer_id = 0
WHERE cr.role_kind = ''template'' AND cr.customer_id <> 1
  AND NOT EXISTS (
    SELECT 1 FROM sys_role x WHERE x.customer_id = cr.customer_id AND x.role_code = t.role_code
  )', 'SELECT ''已回滚，跳过重建克隆角色'' AS msg');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ==================== 2. 把客户维度授权折算回克隆角色 ====================
SET @sql = IF(@new_model = 1, '
INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT c.id, rm.menu_id
FROM sys_role_menu rm
JOIN sys_role t ON t.id = rm.role_id AND t.customer_id = 0
JOIN sys_customer_role cr ON cr.role_id = t.id AND cr.customer_id = rm.customer_id AND cr.role_kind = ''template''
JOIN sys_role c ON c.customer_id = cr.customer_id AND c.role_code = t.role_code
WHERE rm.customer_id > 0', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @sql = IF(@new_model = 1, '
INSERT IGNORE INTO sys_role_dept (role_id, dept_id)
SELECT c.id, rd.dept_id
FROM sys_role_dept rd
JOIN sys_role t ON t.id = rd.role_id AND t.customer_id = 0
JOIN sys_customer_role cr ON cr.role_id = t.id AND cr.customer_id = rd.customer_id AND cr.role_kind = ''template''
JOIN sys_role c ON c.customer_id = cr.customer_id AND c.role_code = t.role_code
WHERE rd.customer_id > 0', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ==================== 3. 把用户角色引用从模板角色改回客户克隆角色 ====================
UPDATE sys_user_role ur
JOIN users u ON u.id = ur.user_id AND u.customer_id > 1
JOIN sys_role t ON t.id = ur.role_id AND t.customer_id = 0
JOIN sys_role c ON c.customer_id = u.customer_id AND c.role_code = t.role_code
SET ur.role_id = c.id;

-- ==================== 4. 清理客户维度授权与客户-角色关联 ====================
SET @sql = IF(@new_model = 1, 'DELETE FROM sys_role_menu WHERE customer_id > 0', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@new_model = 1, 'DELETE FROM sys_role_dept WHERE customer_id > 0', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
DROP TABLE IF EXISTS sys_customer_role;

-- ==================== 5. 恢复 sys_role_menu / sys_role_dept 旧结构 ====================
SET @pk_cols = (
  SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index)
  FROM information_schema.statistics
  WHERE table_schema = DATABASE() AND table_name = 'sys_role_menu' AND index_name = 'PRIMARY'
);
SET @need_change = IF(@pk_cols = 'customer_id,role_id,menu_id', 1, 0);
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu DROP FOREIGN KEY fk_rm_role', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu DROP FOREIGN KEY fk_rm_menu', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu DROP PRIMARY KEY, ADD PRIMARY KEY (role_id, menu_id), DROP COLUMN customer_id', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu ADD CONSTRAINT fk_rm_role FOREIGN KEY (role_id) REFERENCES sys_role (id) ON DELETE CASCADE', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu ADD CONSTRAINT fk_rm_menu FOREIGN KEY (menu_id) REFERENCES sys_menu (id) ON DELETE CASCADE', 'SELECT ''sys_role_menu 已回滚，跳过'' AS msg');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @pk_cols = (
  SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index)
  FROM information_schema.statistics
  WHERE table_schema = DATABASE() AND table_name = 'sys_role_dept' AND index_name = 'PRIMARY'
);
SET @need_change = IF(@pk_cols = 'customer_id,role_id,dept_id', 1, 0);
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept DROP FOREIGN KEY fk_rd_role', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept DROP FOREIGN KEY fk_rd_dept', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept DROP PRIMARY KEY, ADD PRIMARY KEY (role_id, dept_id), DROP COLUMN customer_id', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept ADD CONSTRAINT fk_rd_role FOREIGN KEY (role_id) REFERENCES sys_role (id) ON DELETE CASCADE', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept ADD CONSTRAINT fk_rd_dept FOREIGN KEY (dept_id) REFERENCES sys_dept (id) ON DELETE CASCADE', 'SELECT ''sys_role_dept 已回滚，跳过'' AS msg');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ==================== 6. 恢复权限缓存版本号 ====================
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) - 1
WHERE config_key = 'permission_version' AND CAST(config_value AS UNSIGNED) > 0;
