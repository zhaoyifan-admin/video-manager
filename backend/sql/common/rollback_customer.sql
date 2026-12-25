-- 回滚 P0：多客户与子系统订阅增量结构
-- 执行方式：/usr/local/mysql/bin/mysql -u root -p < backend/sql/common/rollback_customer.sql
-- 对应前滚脚本：backend/sql/common/schema_customer.sql
-- 生成时开发库 permission_version = 104（前滚后为 105，回滚恢复为 104）
--
-- 注意：回滚会删除 P0 之后创建的客户自有角色（sys_role.customer_id > 0）及其授权关系，
--       因为恢复 sys_role 的唯一键 role_code 前必须消除跨客户同编码冲突。
--       客户、订阅、菜单授权等 P0 引入的数据一并清除；users / sys_dept 的业务数据不删除，
--       仅移除 customer_id 列（这些账号回到「无客户归属」状态）。

USE video_manager;

-- ==================== 1. 清理客户自有角色及其授权 ====================
DELETE rm FROM sys_role_menu rm
JOIN sys_role r ON r.id = rm.role_id
WHERE r.customer_id > 0;

DELETE ur FROM sys_user_role ur
JOIN sys_role r ON r.id = ur.role_id
WHERE r.customer_id > 0;

DELETE rd FROM sys_role_dept rd
JOIN sys_role r ON r.id = rd.role_id
WHERE r.customer_id > 0;

DELETE FROM sys_role WHERE customer_id > 0;

-- ==================== 2. 清理 P0 引入的菜单、授权与译文 ====================
DELETE rm FROM sys_role_menu rm
JOIN sys_menu m ON m.id = rm.menu_id
WHERE m.menu_code IN (
  'customer-root','customer-list','customer-subscription','customer-auth',
  'customer-create','customer-update','customer-delete','subscription-assign','customer-auth-save'
);

DELETE i FROM sys_i18n_en_us_menu i
JOIN sys_menu m ON m.id = i.ref_id
WHERE m.menu_code IN (
  'customer-root','customer-list','customer-subscription','customer-auth',
  'customer-create','customer-update','customer-delete','subscription-assign','customer-auth-save'
);

DELETE FROM sys_menu
WHERE menu_code IN (
  'customer-root','customer-list','customer-subscription','customer-auth',
  'customer-create','customer-update','customer-delete','subscription-assign','customer-auth-save'
);

-- ==================== 3. 删除订阅与客户表 ====================
DROP TABLE IF EXISTS sys_customer_subsystem;
DROP TABLE IF EXISTS sys_customer;

-- ==================== 4. 移除审计上下文列与索引 ====================
ALTER TABLE sys_operate_log
  DROP INDEX idx_customer,
  DROP INDEX idx_sub,
  DROP COLUMN permission_code,
  DROP COLUMN sub_code,
  DROP COLUMN customer_id;

ALTER TABLE sys_login_log
  DROP INDEX idx_customer,
  DROP COLUMN sub_code,
  DROP COLUMN customer_id;

ALTER TABLE sys_exception_log
  DROP INDEX idx_customer,
  DROP COLUMN sub_code,
  DROP COLUMN customer_id;

-- ==================== 5. 恢复 sys_role 唯一键并移除客户归属列 ====================
ALTER TABLE sys_role
  DROP INDEX uk_customer_role,
  ADD UNIQUE KEY role_code (role_code),
  DROP COLUMN customer_id;

ALTER TABLE users
  DROP INDEX idx_customer,
  DROP COLUMN customer_id;

ALTER TABLE sys_dept
  DROP COLUMN customer_id;

-- ==================== 6. 恢复权限缓存版本号 ====================
UPDATE sys_config SET config_value = 104 WHERE config_key = 'permission_version';
